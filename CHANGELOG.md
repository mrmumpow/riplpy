# Changelog

## Unreleased

### New since 0.6.6

- `RiplLibrary` queries a chosen installation without loading whole sections.
  Each result carries its units, citation and source-file checksum, and a manifest
  that can be replayed.
- RIPL-3 and RIPL-4 directories are both read. The release is detected, or chosen
  with `version=`.
- The `riplpy` command queries data sets, replays manifests and writes tables or
  JSON Lines.
- `compare_chain()` compares mass models along an isotope chain and writes a
  bundle that can be verified later (`riplpy[analysis]`).
- Function tools and an MCP server give AI agents the same queries
  (`riplpy[mcp]`).
- Nuclides can be given as `'68Ge'`, `'Ge-68'`, `32068`, `(32, 68)` or
  `{'sym': 'Ge', 'N': 36}`.
- `to_dataframe()`, `to_csv()`, `to_json()`, `to_list()`, `to_numpy()` and
  `to_records()` return every source fit of a nuclide, not only the first. The
  RIPL-4 table of SLO fits with uncertainties gives 478 rows instead of 163. Pass
  `all_fits=False` for one row per nuclide.

- `riplpy.load()` takes about a second and 0.1 GB of memory instead of a minute and
  8 GB. The discrete levels and the spin-dependent level densities of an element
  are read when they are first used. Lookups, filters and exports are called as before.
  The `data` of these tables is a mapping that reads on demand, not a `dict`; use
  `dict(db.data)` where a `dict` is required.

### Corrections

- RIPLpy 0.6.6 and the previous 1.0 candidate lost the minus sign on
  `beta4` in 3,119 Myers–Swiatecki shell-correction rows from the RIPL-4
  GitHub table. Reload the source data and regenerate affected exports with
  the corrected reader.
- Combinatorial `get_total_density()` now uses RHOOBS, the total level
  density for the selected parity or sum of parities. The raw RHOTOT column
  remains available as `rho_tot` and is identified as state density.
- The previous 1.0 candidate rejected proton numbers above 118, which hid 1975
  rows of the FRDM2012, HFB-27 and WS4 mass tables and 516 nuclides of the GDR
  systematics. Every element in `riplpy.elements`, up to 140, is accepted again,
  with systematic names such as ununennium (`Uue`) for 119. Element 134 is now
  named untriquadium; it carried the name of 135.
- The EMPIRE reader now puts the pairing correction in `Deltaf` and
  preserves third-barrier heights in source files that provide them. Level
  schemes now preserve gamma counts, energy shifts, and band assignments
  when written to ASCII. `gamma.to_level_index` indexes the zero-based
  levels list, and `gamma.to_level_number` retains the RIPL number.
- Legacy Mengoni–Nakajima shell corrections are keyed by the correct
  nuclide. RIPLpy reads both observed ATOMKI radial table layouts and the
  Coulomb record in optical reference 5420 from the 2026 summary file.
- Pass `model=` or `wave=` when using a complete nuclide selector with
  the convenience getters. Ambiguous positional arguments and fractional
  proton or mass numbers raise an error. Reloading a partial installation
  no longer leaves tables from the previous installation accessible.

### Results that change

Regenerate exports that used any of these tables.

- **D1M strength functions.** In RIPLpy 0.6.6, `gamma.gsf.load_all()` (also run by
  `gamma.load(include_heavy=True)`) read the D1M E1 and M1 files into the same
  `fE1` field, and the file read last won. For Fe-56 the first value could be
  4.305e-13 MeV^-3 (M1) instead of 2.59e-12 MeV^-3 (E1). It now reads E1 only.
  `gamma.d1m.load_element(..., multipolarity='m1')` also returned M1 strength as
  `fE1`; the fields are now `fM1` and `fM1_T`.
- **Unreported values.** The previous 1.0 candidate read dashes in the RIPL-3
  p-wave resonance table as 0.0. The spacings of Tc-99, Nd-146 and Nd-148 are now
  `None`. The RIPL-4 table of SLO fits with uncertainties prints one V-51
  uncertainty as `NaN`. It is now `None`, and queries and JSON Lines exports of
  that table no longer fail.
- **RIPL-3 strength functions.** `Str` is `None` for the 34 nuclides whose s-wave
  strength function is printed as 0.00, as it is for the same nuclides in RIPL-4.
- **Bk-243 fission path.** The BSkG3 file gives two paths for this nuclide. RIPLpy returns
  the one that agrees with the BSkG3 barrier table, not the other one as before.
- **Bk-282 level density.** The T-HFB file gives two tables for this nuclide, which differ
  above 17 MeV, and none for Bk-292. RIPLpy returns the first, not the second as before.
- **ATOMKI alpha potentials.** `ZP` is `None` for the 2404 files that do not give the charge
  of the projectile. It was 0.
- **Experimental photon strength.** `f` is read from the column labeled as strength.
  Two photonuclear files (He-4 and Se-78) gave the energy bin width instead.
- **Home folder.** `~` is expanded in `RIPL_LOCATION` and in `~/.riplpyrc`.
- **Selectors.** NumPy integers work in every selector. `in_ripl()`, `in_sections()` and
  `in_dbs()` take names and pairs such as `'Pb-208'` and `(82, 208)`, which returned
  `False` before. So do `get()`, `set()`, `remove()`, `get_fits()` and `in` on a loaded
  table, where `get('Pb-208')` said that the nuclide was not in the database.
  `Element(Z=26.9)` and filters that can match nothing, such as
  `filter(Z='82')`, raise an error.
- **Optical references.** With the older optical files of RIPL-4, whose reference numbers
  lead to other papers, the pages of `RiplLibrary`, the command line and the agent tools
  carry `warnings`. `load()` already warned.
- **Chosen release.** With `version='ripl4'` or `'ripl3'`, `load()` no longer replaces an
  absent table by the one of the other release. `RiplLibrary` already worked this way.
- **Missing level densities.** `get_total_density()` raises an error when the block of a
  parity could not be read. It used to count as zero.
- **Level schemes.** A scheme that lacks one of the gamma transitions announced in the
  file is left out with a warning, like a scheme that lacks levels.
- **Element files.** A level or level-density table with several elements cannot be
  saved as `z026.dat`, the name of the file for one element. Reopening such a folder
  listed the nuclides of the other elements twice.
- **Failed saves.** When an entry cannot be written, `save()` raises the error and
  leaves an existing file unchanged instead of cutting it off.
- **Edited tables.** `set()`, `insert()`, `remove()` and `clear()` also change the
  stored fits of the experimental GDR and RIPL-3 resonance tables, so that exports and
  `save()` use the new values. Loading a GDR file again replaces the fits.
- **Damaged files.** `riplpy.load()` names a table or section that it cannot read
  and gives the reason. Before, the tables of that section were absent without a word.
- **Blank lines.** Blank lines in a mass, density, level-parameter or fission
  barrier table are skipped. One of them used to stop the whole section.
- **Constant-temperature fits.** `T`, `dT`, `U0` and `dU0` are `None` for the 317
  nuclides without a fit, and `sigma` is `None` for the 2224 nuclides whose spin
  cutoff was not determined. RIPL prints zeros there. Saving a table writes the
  zeros back.
- **Mass-table placeholders.** `Rch` is `None` in the 2217 D1M rows that print
  9.999. The deformations and radius are `None` in 196 HFB-27 rows that print
  -99.999 and 0.000. `Esh` is `None` in the RIPL-4 WS4 table, whose column
  repeats the binding energy with opposite sign. `Esh_column` holds the number
  as printed. Saving a table writes the original numbers back.
- **Optical deformations.** Rows for the same nuclide, level and multipole are
  kept. Earlier versions returned 1423 of the 1643 rows in the RIPL-4 table.
  `get_deformations()` and `deformations.get_all()` return every row.
  `get_deformation()` still returns the first row in the file.
- **Optical library files.** The potentials, the index and the reference list are
  read from `optical/om-summary-2026/`. The index and list used before gave a wrong
  author for 467 of 581 entries. The potentials used before lacked 2417, 5417 and
  5420 and differ in seven others. K of the W-183 ground-state band was 0 instead of 1/2 in
  610, 1481 and 1487. 1486, 2420, 2421 and 4610 hold other values.
  An index is never combined with a reference list from another folder.
  Citations no longer have spaces inside words where the source wraps a line.
- **Optical potentials.** Level columns of the rigid-soft and soft-deformed
  coupled-channel potentials are read in the documented order. Earlier versions
  misread 135 of 221 levels. `fermi_energy` is `None` when the source gives it as
  a function of mass; use `fermi_energy_at(A)`. A potential that cannot be read
  is reported in a warning.
- **SMLO E1 strength.** The second resonance in the file header is available as
  `Er2`, `Wr2` and `S2`.
- **Density lookups.** `get_density_at_energy()` and `get_total_density()` raise
  `ValueError` for an energy outside the table. They returned the value at the
  nearest end.

### Queries and analysis bundles

- A query manifest records a checksum of the returned values and units. Replay
  stops with `result_changed` when they differ, and reports its checks in
  `verification`. Manifests without this checksum still replay, with
  `verification.result` set to `not_recorded`.
- `bundle verify` rebuilds the manifest, CSV, Parquet table and summary and
  compares them with the stored files. An altered Parquet table with an updated
  checksum no longer passes. The report lists files checked only by checksum.
  A bundle written by another RIPLpy version passes when this version returns the
  same numbers from the same source files.
- The column labels of D1M and SMLO strength arrays are described with their
  quantity and unit. D1M E1 columns are excitation energies, not temperatures.

### Interface

- `get_level_density()` and `get_level_densities()` accept
  `model='egsm_norm'`, which has one factor for each element.
- `get_gdrs()` takes `model` and `skip_missing` as keywords only. The order of
  the positional arguments differed from the other batch functions.
- Loading a directory that does not exist raises `RiplFileNotFoundError`, a
  `FileNotFoundError`. Tables missing from an existing directory are still
  skipped with a warning.
- Selecting a release that the directory does not hold, such as `ripl3` for
  RIPL-4 files, raises an error. It returned empty tables. A load that fails
  leaves the selected release unchanged.
- Functions that take a list of nuclides, such as `get_masses()`, raise a
  `ValueError` for a single nuclide such as `(82, 208)`.
- **BSkG3 fission barriers.** The energy and deformations of a barrier or isomer
  that the table does not give are `None`. They were 0.0: 847 of 2449 nuclides
  have no outer barrier and 1863 have no second one.
- **Damaged files.** In every table, a row with an unreadable value is left out
  whole, and a warning names the file and the number of rows. Most tables skipped
  such a row, or returned part of it, without telling the user. The rows under a
  damaged or missing heading no longer join the nuclide before it. The published
  RIPL-3 and RIPL-4 files give no such warning. A row that is missing altogether
  can be noticed only in tables that state their number of rows.
- `get_total_density()` raises a `ValueError` for a parity other than 1, -1 or
  `None`. It returned 0.0.
- `find_omp()`, `get_deformation()` and `get_deformations()` accept element
  symbols. `get_deformation()` lists the levels of the nuclide when the requested
  one is absent. `to_records('optical.rop2013')` works.
- Exported EGSM normalization factors give the element as `Z` and `symbol`
  instead of the text `<Element(z=11, symbol=Na, name=Sodium)>`.
- `python -m riplpy` runs the command line.
- `Nuclide()` raises a `ValueError` when its fields contradict each other, such
  as `Z=82, N=126, A=200`.
- `riplpy.levels.load()` and the other section loaders give a warning that names
  the tables they found no files for.
- The last row of a table file that is cut off is left out with a warning. A
  shortened number was read as a value.
- A `RIPL_LOCATION` that is not a directory gives a warning that names the folder
  used instead.
- `insert_level()` inserts in energy order and renumbers the gamma transitions
  and completeness limits, so each still refers to the same level.

### Files

- Unpacked gamma archives are cached under the checksum of the archive. Two RIPL
  installations no longer share one cache entry. Folders left in the cache by
  earlier versions are not used and can be deleted.
- Saved EGSM and spin-dependent density tables use the published column
  positions. Earlier versions wrote wider columns that fixed-format readers
  would misread.
- Saved tables print element symbols in the RIPL columns: one-letter symbols
  start in the first one, and elements beyond 118 give the last two digits of Z.
- Saved strength files state the unit of their values, also available as
  `fE1_unit`.
- The wheel and the source archive contain the section guides.
