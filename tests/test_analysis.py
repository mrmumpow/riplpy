"""Reproducible comparison and portable analysis bundle tests."""

from hashlib import sha256
import json
from shutil import copytree

import pytest

from riplpy import QueryError, RiplLibrary
from riplpy.analysis import AnalysisBundle, compare_chain
from riplpy.cli import main
from riplpy.masses import ame20, frdm12, frdm95


@pytest.fixture
def mass_installations(tmp_path):
    old, new = tmp_path / 'old', tmp_path / 'new'
    (old / 'masses').mkdir(parents=True)
    (new / 'masses').mkdir(parents=True)
    for root, data, filename, values in (
        (old, frdm95, 'mass-frdm95.dat', [(-65.0, 68), (-69.0, 70)]),
        (new, frdm12, 'mass-frdm12.dat', [(-66.0, 68), (-64.0, 69)]),
    ):
        (root / 'masses' / filename).write_text(''.join(
            data.writer.write([32, A, 'Ge', 0, 0.0, 0.0, model, 0.0, 0.0, 0.0, 0.0, 0.0]) + '\n'
            for model, A in values
        ))
    (new / 'masses/mass-ame20.dat').write_text(''.join(
        ame20.writer.write([32, A, 'Ge', flag, mass, error]) + '\n'
        for A, flag, mass, error in [(68, 2, -67.0, 0.002), (69, 1, -63.5, 0.04)]
    ))
    return RiplLibrary.open(old), RiplLibrary.open(new)


def test_chain_declares_comparable_quantities_and_preserves_missing_inputs(mass_installations):
    old, new = mass_installations
    comparison = compare_chain(new, 'masses.frdm2012', 'masses.frdm1995', element='germanium',
                               other_library=old, reference_dataset='masses.ame20')
    assert comparison.summary == {
        'rows': 3, 'paired_models_or_tables': 1, 'measured_reference': 1, 'recommended_reference': 1,
    }
    assert comparison.rows[0]['left_minus_right'] == -1.0
    assert comparison.rows[0]['left_minus_reference'] == 1.0
    assert comparison.rows[0]['reference_uncertainty'] == 0.002
    assert comparison.rows[2]['reference_status'] == 'missing'
    assert comparison.rows[2]['left_minus_right'] is None
    assert comparison.rows[0]['left_uncertainty'] is None
    with pytest.raises(QueryError) as incompatible:
        compare_chain(new, 'masses.frdm2012', 'resonances.swave', element='Ge')
    assert incompatible.value.code == 'incompatible_quantity'
    no_experiment = compare_chain(new, 'masses.frdm2012', 'masses.frdm2012',
                                  element=32, left_field='Mexp')
    assert no_experiment.rows[0]['left_status'] == 'unreported'
    assert no_experiment.rows[0]['left'] is None


def test_bundle_cli_replays_relocated_input_and_checks_artifact_and_row_integrity(
        mass_installations, tmp_path, capsys):
    parquet = pytest.importorskip('pyarrow.parquet')
    pytest.importorskip('matplotlib')
    old, new = mass_installations
    output = tmp_path / 'comparison'
    assert main(['compare-chain', 'masses.frdm2012', 'masses.frdm1995',
                 '--path', str(new.path), '--other-path', str(old.path), '--element', '32',
                 '--reference', 'masses.ame20', '--bundle', str(output), '--ro-crate']) == 0
    assert json.loads(capsys.readouterr().out)['summary']['rows'] == 3
    assert (output / 'residuals.png').read_bytes().startswith(b'\x89PNG')
    assert (output / 'ro-crate-metadata.json').is_file()
    table = parquet.read_table(output / 'comparison.parquet')
    assert table.num_rows == 3
    assert json.loads(table.schema.metadata[b'riplpy.units'])['left'] == 'MeV'
    relocated = copytree(old.path, tmp_path / 'relocated')
    assert main(['bundle', 'verify', str(output), '--source', f'ripl3={relocated}',
                 '--source', f'ripl4={new.path}']) == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified['verified_artifacts'] == 6
    assert verified['reproduced'] == ['README.md', 'comparison.csv', 'comparison.parquet', 'manifest.json']
    assert verified['checksum_only'] == ['residuals.png', 'ro-crate-metadata.json']

    source = relocated / 'masses/mass-frdm95.dat'
    original = source.read_bytes()
    source.write_bytes(original + b'\n')
    with pytest.raises(QueryError) as changed:
        AnalysisBundle(output).verify({'ripl3': relocated, 'ripl4': new})
    assert changed.value.code == 'source_changed'
    source.write_bytes(original)

    csv_file = output / 'comparison.csv'
    csv_file.write_bytes(csv_file.read_bytes() + b'changed\n')
    with pytest.raises(QueryError) as changed:
        AnalysisBundle(output).verify({'ripl3': relocated, 'ripl4': new})
    assert changed.value.code == 'artifact_changed'
    index_path = output / 'bundle.json'
    index = json.loads(index_path.read_text())
    index['artifacts']['comparison.csv'] = sha256(csv_file.read_bytes()).hexdigest()
    index_path.write_text(json.dumps(index))
    with pytest.raises(QueryError) as changed:
        AnalysisBundle(output).verify({'ripl3': relocated, 'ripl4': new})
    assert changed.value.code == 'result_changed'


def _record_checksum(bundle, name):
    index = json.loads((bundle / 'bundle.json').read_text())
    index['artifacts'][name] = sha256((bundle / name).read_bytes()).hexdigest()
    (bundle / 'bundle.json').write_text(json.dumps(index))


@pytest.fixture
def bundle(mass_installations, tmp_path):
    pytest.importorskip('pyarrow.parquet')
    pytest.importorskip('matplotlib')
    old, new = mass_installations
    result = compare_chain(new, 'masses.frdm2012', 'masses.frdm1995', element=32,
                           other_library=old, reference_dataset='masses.ame20')
    return result.write_bundle(tmp_path / 'bundle'), {'ripl3': old, 'ripl4': new}


def _edit_parquet(path, edit):
    import pyarrow as pa
    from pyarrow import parquet

    table = parquet.read_table(path)
    parquet.write_table(edit(table, pa), path)


@pytest.mark.parametrize('edit', [
    # One residual raised by 1000 MeV.
    lambda table, pa: pa.Table.from_pylist(
        [{**row, 'left_minus_right': row['left_minus_right'] and row['left_minus_right'] + 1000}
         for row in table.to_pylist()], schema=table.schema),
    lambda table, pa: table.slice(1),
    lambda table, pa: table.replace_schema_metadata({
        **table.schema.metadata, b'riplpy.units': b'{"left": "keV"}'}),
    lambda table, pa: table.drop_columns(['reference_status']),
], ids=['value', 'missing row', 'units', 'missing column'])
def test_verification_compares_the_parquet_table_with_the_sources(bundle, edit):
    """An index rebuilt after the edit must not make the altered table pass."""
    path, sources = bundle
    AnalysisBundle(path).verify(sources)
    _edit_parquet(path / 'comparison.parquet', edit)
    _record_checksum(path, 'comparison.parquet')
    with pytest.raises(QueryError, match='comparison.parquet') as changed:
        AnalysisBundle(path).verify(sources)
    assert changed.value.code == 'result_changed'


def test_verification_reports_an_unreadable_parquet_table(bundle):
    path, sources = bundle
    (path / 'comparison.parquet').write_bytes(b'not a parquet file')
    _record_checksum(path, 'comparison.parquet')
    with pytest.raises(QueryError, match='comparison.parquet') as changed:
        AnalysisBundle(path).verify(sources)
    assert changed.value.code == 'invalid_bundle'


def test_verification_rebuilds_the_summary(bundle):
    path, sources = bundle
    readme = path / 'README.md'
    readme.write_text(readme.read_text(encoding='utf-8').replace('1 paired', '9 paired'), encoding='utf-8')
    _record_checksum(path, 'README.md')
    with pytest.raises(QueryError, match='README.md') as changed:
        AnalysisBundle(path).verify(sources)
    assert changed.value.code == 'result_changed'


def test_verification_checks_the_summary_and_units_of_the_manifest(bundle):
    path, sources = bundle
    manifest = json.loads((path / 'manifest.json').read_text())
    manifest['units']['left'] = 'keV'
    (path / 'manifest.json').write_text(json.dumps(manifest))
    _record_checksum(path, 'manifest.json')
    with pytest.raises(QueryError, match='manifest') as changed:
        AnalysisBundle(path).verify(sources)
    assert changed.value.code == 'result_changed'
