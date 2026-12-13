"""A row that cannot be read is left out with a warning, in every table.

The samples follow the published layouts. In each the last record is damaged, as
after an interrupted download or an edit with the wrong program.
"""
import warnings
from pathlib import Path

import pytest

from riplpy import library, masses, resonances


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
}


@pytest.mark.parametrize('name', SAMPLES)
def test_damaged_record_is_left_out_with_a_warning(tmp_path, name):
    parser, text, expected = SAMPLES[name]
    path = tmp_path / 'table.dat'
    path.write_text(text)
    with pytest.warns(UserWarning, match=r'row.*table\.dat could not be read'):
        assert len(_file(parser)(path)) == expected


def test_published_tables_are_read_without_a_warning(ripl_path):
    release = library.RiplLibrary.open(ripl_path).release
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        for name, spec in library._DATASETS.items():
            for pattern in spec.paths(release):
                path = Path(ripl_path) / pattern.format(Z=92, A=238)
                if path.is_file():
                    assert len(_file(spec.parser)(path)) > 0, name
