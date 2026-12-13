"""A row that cannot be read is left out with a warning, in every table.

The samples follow the published layouts. In each the last record is damaged, as
after an interrupted download or an edit with the wrong program.
"""
import warnings
from pathlib import Path

import pytest

from riplpy import Nuclide, densities, fission, gamma, library, masses, optical, resonances


def _file(parser):
    """Read a file with a database class or a function and return its records."""
    def read(path):
        if not isinstance(parser, type):
            db = parser(str(path))
            return getattr(db, 'data', db)
        db = parser()
        db.load(str(path))
        return db.data
    return read


_MASS = '   1   1 H  2     7.289     0.000{}\n   1   2 H  2    1x.136     0.000{}\n'
_PEAKS = '  23.69    5.26   0.341    3.71                                   0.341  21.5 - 27.0  1986Var\n'
_ERRORS = '                   0.16    0.79   0.031    0.65                                   0.031\n'
_BLOCK = ('   ***\n   *  Z= 92 A={}: Positive-Parity Spin-dependent Level Density [MeV-1] b2 = 0.3 b2 = 0.3 '
          'b30= 0.0 b40= 0.1 Icr=  18.5  *\n   ***\n U[MeV]  T[MeV]  NCUMUL   RHOOBS   RHOTOT     J=00\n{}')
_LEVELS = '   0.25  0.116  7.00E+00 5.00E+01 4.75E+02 2.31E+00\n'
_PATH = '      0.188      0.046      0.000      0.000      0.000      -1\n'
_STRENGTH = ' Z=   8 A=  {} E1 PSF in MeV-3\n   E[MeV]   U=000MeV    U=002MeV\n{}'

# Name: reader, text, and number of records that are left
SAMPLES = {
    'ame20': (masses.ame20.Database, _MASS.format('', ''), 1),
    'bskg3': (masses.bskg3.Database, _MASS.format('', ''), 1),
    'd1m': (masses.d1m.Database, _MASS.format('', ''), 1),
    'hfb27': (masses.hfb27.Database, _MASS.format('', ''), 1),
    'ws4': (masses.ws4.Database, _MASS.format('', ''), 1),
    'matter density': (
        masses.density_bskg3.Database,
        '   1   1    1  0.100\n  0.000' + '  0.00000E+00' * 10 + '\n'
        '   1   2    2  0.100\n  0.000' + '  0.00000E+00' * 10 + '\n  0.1x0' + '  0.00000E+00' * 10 + '\n', 1),
    'matter density, end missing': (
        masses.density_d1m.Database,
        '   1   1    1  0.100\n  0.000' + '  0.00000E+00' * 10 + '\n'
        '   1   2    2  0.100\n  0.000' + '  0.00000E+00' * 10 + '\n', 1),
    'resonances': (
        resonances.swave.Database,
        '  11  12  23  Na   0  1.5 +     6.959   1.000E+05   2.000E+04\n'
        '  12  12  24  Mg   0  0.0 +     7.330   4.800E+x5   7.000E+04\n', 1),
    'resonances, RIPL-3': (
        resonances.swave.Database,
        '# Resonance data for s-wave resonances\n'
        ' 11 Na  23  1.5   6.960  1.00E+02  2.00E+01   0.25  0.15    -     -  *07I\n'
        ' 12 Mg  24  0.    7.331  4.80E+0x  7.00E+01   0.00  0.00    -     -  *07I\n', 1),
    'BSkG3 barriers': (
        fission.bskg3.Database,
        ' 90 110 200' + '     2.311  0.66  0.04  0.04' * 5 + '\n'
        ' 90 111 201' + '     2.311  0.66  0.04  0.04' * 4 + '     0.7\n', 1),
    'D1M barriers': (
        fission.d1m.Database,
        ' Z   N   A   | Binner  B20   B22   B30 |   Bouter  B20   B22   B30\n'
        ' 90 140 230     6.624  0.75  0.00  0.45     6.629  0.77  0.00  0.47\n'
        ' ** 141 231     6.175  0.36  0.00  0.10     5.959  0.50  0.00  0.26\n', 1),
    'EMPIRE barriers': (
        fission.empire.Database,
        '  80 198 Hg    S    16.6 \n  80 199 Hg    S    1x.2 \n'
        'a12341234aaXXXXaa12345678\nThe corresponding fortran format is (a1,2i4)\n', 1),
    'empirical barriers': (
        fission.empirical.Database, '  80 196 Hg    S    16.9  .2\n  80 198 Hg    S    16.6  .x\n', 1),
    'empirical barriers, RIPL-3': (
        fission.empirical.Database,
        '# Z   A  s   Syma    Ea     hwa   Symb    Eb     hwb    Deltaf\n'
        '  80 196 Hg    S    16.9 \n  80 1x8 Hg    S    16.6 \n', 1),
    'fission path': (
        fission.hfbpath.read_ascii_file,
        '# Z=  92 A=  206 U    nbeta=   1 Egs=   -1550.587 MeV\n' + _PATH +
        '# Z=  92 A=  2x7 U    nbeta=   1 Egs=   -1550.587 MeV\n' + _PATH, 1),
    'fission path, RMF': (
        fission.rmf.read_ascii_file,
        '# Z = 94  A = 240 Pu  nbeta=   2  Egs= 0.000 MeV  E(0+)= 0.0000 MeV\n'
        '       0.000       0.000      -0.000       8.126     127.010\n', 1),
    'saddle-point density': (
        lambda path: fission.nld_fis.read_ascii_file(path, 'Max1'),
        _BLOCK.format(206, _LEVELS) + _BLOCK.format('2x7', _LEVELS), 1),
    'combinatorial density': (
        densities.hfb.Database, _BLOCK.format(206, _LEVELS) + _BLOCK.format('2x7', _LEVELS), 1),
    'recommended dipole resonances': (
        gamma.exp.SLO_Database, '   3   6 Li   ' + _PEAKS + '   3   7 Li   ' + _PEAKS.replace('5.26', '5.x6'), 1),
    'dipole resonances with uncertainties': (
        gamma.exp.SLO_Database,
        '# FORMAT(2I4,1X,A2,A3,1X,9F8.3,A22,/,15X,9F8.3)\n'
        '   3   6 Li 2   ' + _PEAKS + '   3   7 Li 0   ' + _PEAKS + _ERRORS, 1),
    'dipole resonance systematics': (
        gamma.systematics.Database,
        '   8  16   23.700    5.360    0.981                               0.981   27.964             1\n'
        '   8  17   23.400    5.x80    0.739                               0.739   21.816             1\n', 1),
    'legacy dipole resonances': (
        gamma.legacy_exp.Database,
        '  23  51 V   1  2  17.90  53.30   3.60  21.00  40.70   7.10  ref1\n'
        '  23  5x V   1  2  17.90  53.30   3.60  21.00  40.70   7.10  ref1\n', 1),
    'D1M strength': (
        gamma.d1m.Database,
        _STRENGTH.format('12', '    0.100   3.849E-12   1.944E-10\n')
        + _STRENGTH.format('1x', '    0.100   3.849E-12   1.944E-10\n'), 1),
    'SMLO E1 strength': (
        gamma.smlo_e1.Database,
        '# Z = 26, A = 56\n# No. of entries:  2\n#   E         T=0.0       T=0.2\n'
        '    0.100   0.145E-11   0.683E-11\n    0.200   0.581E-x1   0.131E-10\n', 1),
    'TLO strength': (
        gamma.tlo.Database,
        ' Z= 26 A= 56 bet = 0.1 gam = 10 EFF\n E a b\n 0.1 0.0 1.0E-9\n'
        ' Z= 26 A= 5x bet = 0.1 gam = 10 EFF\n E a b\n 0.1 0.0 1.0E-9\n', 1),
    'RIPL-3 strength': (
        gamma.gsf.Database, ' Z=  26 A=  56 Fe\n  U[MeV]  fE1[mb/MeV]\n    0.100   1.000E-05\n    0.2x0   1.000E-05\n', 1),
    'optical index': (
        optical.index.read_index,
        '   1   n    CC rig.   no   no   93-93  237-237    .0- 30.0     1  P.G.Young\n'
        '   2   n    CC vib.   no   no   8x-82  208-208    .0-200.0     2  H.Vonach\n', 1),
    'optical deformations': (
        optical.deformations.read_deformations,
        '   3   7 Li   0.477612  0.5 -1 2   0.763388  ENSDF(BE2)  \n'
        '   4  10 Be   3.368x30  2.0  1 2   1.140000  Raman2      \n', 1),
    'alpha potential of 2013': (
        optical.rop2013.read,
        'Target: Z = 21  A =  45\n' + '  2.0' * 12 + '\nTarget: Z = 2x  A =  46\n' + '  2.0' * 12 + '\n', 1),
}


@pytest.mark.parametrize('name', SAMPLES)
def test_damaged_record_is_left_out_with_a_warning(tmp_path, name):
    parser, text, expected = SAMPLES[name]
    path = tmp_path / 'table.dat'
    path.write_text(text)
    with pytest.warns(UserWarning, match=r'row.*table\.dat could not be read'):
        assert len(_file(parser)(path)) == expected


def test_rows_under_a_damaged_heading_do_not_join_the_record_before(tmp_path):
    path = tmp_path / 'table.dat'
    for name, rows in (('saddle-point density', lambda entry: entry['positive_parity']['U']),
                       ('D1M strength', lambda entry: entry.U), ('TLO strength', lambda entry: entry.U),
                       ('alpha potential of 2013', lambda entry: entry.E)):
        parser, text, _ = SAMPLES[name]
        path.write_text(text)
        with pytest.warns(UserWarning):
            entry, = _file(parser)(path).values()
        assert len(rows(entry)) == 1, name


def test_damaged_spin_label_is_not_read_as_another_spin(tmp_path):
    path = tmp_path / 'table.dat'
    path.write_text(_BLOCK.format(206, _LEVELS) + _BLOCK.format(207, _LEVELS).replace('J=00', 'J=0x'))
    with pytest.warns(UserWarning, match='1 row of'):
        data = _file(densities.hfb.Database)(path)
    assert data[Nuclide(Z=92, A=206)].positive_parity.spin_labels == ['00']
    assert data[Nuclide(Z=92, A=207)].positive_parity is None


@pytest.mark.parametrize('name', ['saddle-point density', 'combinatorial density'])
@pytest.mark.parametrize('missing', ['Z= 92 A=207', 'U[MeV]'])
def test_missing_heading_line_does_not_mix_two_blocks(tmp_path, name, missing):
    path = tmp_path / 'table.dat'
    second = ''.join(line for line in _BLOCK.format(207, _LEVELS).splitlines(True) if missing not in line)
    path.write_text(_BLOCK.format(206, _LEVELS) + second)
    with pytest.warns(UserWarning, match=r'row.*table\.dat could not be read'):
        data = _file(SAMPLES[name][0])(path)
    block = getattr(data[Nuclide(Z=92, A=206)], 'positive_parity', None) or data[Nuclide(Z=92, A=206)]['positive_parity']
    assert (block['U'] if isinstance(block, dict) else block.U) == [0.25]


@pytest.mark.parametrize('read, heading, number', [
    (fission.hfbpath.read_ascii_file, '# Z=  92 A=  206 U    nbeta=   1 Egs=   -1550.587 MeV\n', '-1550.587'),
    (fission.rmf.read_ascii_file, '# Z = 94  A = 240 Pu  nbeta=   1  Egs= 0.000 MeV  E(0+)= 0.0000 MeV\n', '0.0000'),
    (fission.rmf.read_ascii_file, '# Z = 94  A = 240 Pu  nbeta=   1  Egs= 0.000 MeV  E(0+)= 0.0000 MeV\n', '   1'),
])
def test_damaged_number_in_a_heading_is_not_shortened(tmp_path, read, heading, number):
    path = tmp_path / 'table.dat'
    path.write_text(heading.replace(number, number[:-1] + 'x' if number.strip() != '1' else '  1x') + _PATH)
    with pytest.warns(UserWarning, match=r'row.*table\.dat could not be read'):
        assert len(read(str(path))) == 0


@pytest.mark.parametrize('read, text', [
    (optical.references.read_references, '  1.  P.G.Young, Report LA-UR (1997)\n  2.  H.Vonach, Rep'),
    (optical.rop2013.read, 'Target: Z = 21  A =  45\n' + '  2.0' * 12 + '\n r_R(fm) =  1.18'),
])
def test_text_that_ends_inside_a_line_is_reported(tmp_path, read, text):
    path = tmp_path / 'table.dat'
    path.write_text(text)
    with pytest.warns(UserWarning, match=r'table\.dat ends inside a line'):
        read(str(path))


def test_damaged_potential_profile_is_reported(tmp_path):
    path = tmp_path / optical.atomki.filename_for(26, 56)
    path.write_text('Potential for AP =   4 and AT =  56 (non-magic)\n'
                    'JR0 =  279.874 MeV*fm^3, r_rms =  4.5033 fm, lambda =  1.3256 for JR =  371.0\n'
                    ' 1.17707\n   0.025 -1.98e+02\n   0.050 -1.9x+02\n')
    with pytest.warns(UserWarning, match='1 row of'):
        assert optical.atomki.load_nucleus(26, 56, directory=str(tmp_path)).r == [0.025]


def test_stars_are_a_value_that_is_not_given(tmp_path):
    """Fortran prints stars when a number does not fit. One uncertainty in RIPL-4 has them."""
    path = tmp_path / 'table.dat'
    path.write_text('# FORMAT(2I4,1X,A2,A3,1X,9F8.3,A22,/,15X,9F8.3)\n'
                    '   3   6 Li 2   ' + _PEAKS + _ERRORS.replace('   0.65', ' ******'))
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        entry = _file(gamma.exp.SLO_Database)(path)[Nuclide(Z=3, A=6)]
    assert (entry.dSr1, entry.dCSp1) == (0.031, None)


def test_published_tables_are_read_without_a_warning(ripl_path):
    release = library.RiplLibrary.open(ripl_path).release
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        for name, spec in library._DATASETS.items():
            for pattern in spec.paths(release):
                path = Path(ripl_path) / pattern.format(Z=92, A=238)
                if path.is_file():
                    assert len(_file(spec.parser)(path)) > 0, name
