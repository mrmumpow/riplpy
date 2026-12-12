# -*- coding: utf-8 -*-
"""Regression tests: what riplpy reads and writes must agree with the raw RIPL files.

A reader that cuts a column in the wrong place still round-trips: it reads the
wrong number, writes the wrong number, and reads the same wrong number back.
The only check that catches that is a comparison with the raw file made by code
that does not share the reader's format string. Each test here therefore parses
the raw file with its own small parser (fixed column slices or whitespace
tokens, no ``fortranformat``, no riplpy reader) and compares every row.

The tests that need real data use the ``ripl_path`` fixture (RIPL-4 GitHub
layout) and skip when it is absent. Each also has a small synthetic version that
runs anywhere, using lines copied verbatim from the published files.
"""

import os

import pytest

import riplpy.masses as masses
from riplpy.collections import Nuclide


# ---------------------------------------------------------------------------
# HFB-27 mass table
# ---------------------------------------------------------------------------

# Fixed column slices of mass-hfb27.dat (format 2i4,1x,a2,1x,i1,3f10.3,2f8.3,f8.3).
_HFB27_SPANS = {
    'Z': (0, 4), 'A': (4, 8), 'flag': (12, 13),
    'Mexp': (13, 23), 'Err': (23, 33), 'Mth': (33, 43),
    'beta20': (43, 51), 'beta40': (51, 59), 'Rch': (59, 67),
}

# 238U and 208Pb, copied from the RIPL-4 file masses/mass-hfb27.dat.
_HFB27_SAMPLE = (
    '  82 208 Pb 2   -21.749     0.001   -21.566   0.000   0.000   5.502\n'
    '  92 238 U  2    47.308     0.001    47.391   0.280   0.130   5.838\n'
)


def _blank_or_float(text):
    text = text.strip()
    return float(text) if text else None


def _raw_hfb27(path):
    """Independent fixed-column parse of an HFB-27 file: {(Z, A): {field: value}}."""
    rows = {}
    with open(path, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            if line.startswith('#') or not line.strip():
                continue
            row = {name: line[a:b] for name, (a, b) in _HFB27_SPANS.items()}
            key = (int(row.pop('Z')), int(row.pop('A')))
            rows[key] = {name: _blank_or_float(text) for name, text in row.items()}
    return rows


class TestHFB27Writer:

    def test_save_keeps_quadrupole_deformation(self, tmp_path):
        """The written file must carry beta20, not shift beta40 and Rch left."""
        source = tmp_path / 'source.dat'
        source.write_text(_HFB27_SAMPLE)
        db = masses.hfb27.load(file_path=str(source))

        saved = tmp_path / 'saved.dat'
        db.save(str(saved))

        assert _raw_hfb27(saved) == _raw_hfb27(source)
        reloaded = masses.hfb27.load(file_path=str(saved)).get(Nuclide(Z=92, A=238))
        assert (reloaded.beta20, reloaded.beta40, reloaded.Rch) == (0.28, 0.13, 5.838)

    def test_save_keeps_blank_theory_columns_blank(self, tmp_path):
        """A blank value in the source stays blank in the written file."""
        source = tmp_path / 'source.dat'
        source.write_text('  82 208 Pb 2   -21.749     0.001                                 \n')
        db = masses.hfb27.load(file_path=str(source))
        saved = tmp_path / 'saved.dat'
        db.save(str(saved))
        assert _raw_hfb27(saved) == _raw_hfb27(source)

    def test_save_reproduces_every_row_of_the_source_file(self, ripl_path, tmp_path):
        source = os.path.join(ripl_path, 'masses', 'mass-hfb27.dat')
        saved = tmp_path / 'hfb27-saved.dat'
        masses.hfb27.load(directory=ripl_path).save(str(saved))

        raw, written = _raw_hfb27(source), _raw_hfb27(saved)

        assert set(written) == set(raw)
        different = [key for key in raw if raw[key] != written[key]]
        assert not different, (
            f'{len(different)} of {len(raw)} rows differ after save; first: '
            f'{different[0]} raw={raw[different[0]]} written={written[different[0]]}'
        )
