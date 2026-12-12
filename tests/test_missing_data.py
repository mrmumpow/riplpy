# -*- coding: utf-8 -*-
"""Tests that databases left empty by missing data files are reported.

A database whose data file is absent from the RIPL tree is loaded as empty
(or None) so that the rest of RIPL still loads. These tests check that
riplpy.load() says so with a warning shown by default, and that
riplpy.missing_databases() lists them, without listing the heavy tables
that load() skips on purpose.
"""

import warnings

import pytest

import riplpy
from riplpy.db import _DbAccessor
from riplpy.exceptions import MissingDataWarning, NucleusNotFoundError


@pytest.mark.parametrize('quick', [False, True])
def test_partial_reload_drops_stale_mass_tables_and_loads_later_models(
        monkeypatch, tmp_path, quick):
    monkeypatch.setattr(riplpy, 'sections', ('masses',))
    monkeypatch.setattr(riplpy.config, '_ripl_version_override', None)
    monkeypatch.setattr(riplpy.masses, 'db', _DbAccessor())
    first = tmp_path / 'first' / 'masses'
    second = tmp_path / 'second' / 'masses'
    for path in (first, second):
        path.mkdir(parents=True)
    frdm = '  26  56 Fe 2   -60.607     0.000   -60.530     0.130   0.117   0.000   0.030  -0.007\n'
    (first / 'mass-ame20.dat').write_text('  26  56 Fe 2   -60.607     0.000\n')
    (first / 'mass-frdm12.dat').write_text(frdm)
    (second / 'mass-frdm12.dat').write_text(frdm.replace('-60.530', '-60.531'))

    with pytest.warns(MissingDataWarning):
        riplpy.load(first.parent, quick=quick, version='ripl4')
    assert riplpy.get_mass('Fe56') == -60.607
    assert riplpy.get_mass(26, 56, 'frdm12') == -60.530
    with pytest.warns(MissingDataWarning, match=r'masses\.ame20'):
        riplpy.load(second.parent, quick=quick, version='ripl4')
    assert 'masses.ame20' in riplpy.missing_databases(second.parent)
    assert 'masses.frdm2012' not in riplpy.missing_databases(second.parent)
    with pytest.raises(NucleusNotFoundError):
        riplpy.get_mass('Fe56')
    assert riplpy.get_mass('Fe56', model='frdm12') == -60.531


@pytest.fixture(scope="module")
def missing(ripl_path):
    """Load RIPL once, capturing the warning, and return (warning, list)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        riplpy.load(directory=ripl_path)
    record = [w for w in caught if issubclass(w.category, MissingDataWarning)]
    return record, riplpy.missing_databases()


def test_load_warns_with_missing_names(missing):
    """The warning text names every database that missing_databases() lists."""
    record, names = missing
    if not names:
        assert record == []
        pytest.skip("This RIPL tree has every data file; nothing to report")
    assert len(record) == 1
    message = str(record[-1].message)
    for name in names:
        assert name in message


def test_missing_databases_are_empty(missing):
    """Every listed database is really None or empty."""
    _, names = missing
    for name in names:
        section, db_name = name.split('.')
        value = getattr(getattr(riplpy, section).db, db_name)
        assert value is None or len(value) == 0


def test_skipped_heavy_tables_not_listed(missing):
    """Tables that load() skips by default are not reported as missing."""
    _, names = missing
    for name in ('gamma.gsf', 'gamma.tlo', 'gamma.psf',
                 'fission.hfbpath_bskg3', 'fission.nld_fis',
                 'masses.density_bskg3'):
        assert name not in names


def test_loaded_databases_not_listed(missing):
    """Databases that loaded entries are not reported."""
    _, names = missing
    assert len(riplpy.masses.db.ame20) > 0
    assert 'masses.ame20' not in names
