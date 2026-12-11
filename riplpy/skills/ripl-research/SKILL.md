---
name: ripl-research
description: Query, compare, and cite installed RIPL-3 or RIPL-4 data with RIPLpy. Use for nuclear masses, discrete levels, resonance parameters, photon strength, level densities, optical tables, or reproducible model comparisons.
license: BSD-3-Clause
---

# Query RIPL data

Use a configured RIPLpy MCP server or RIPLpy 1.x with a local RIPL installation.

1. Find the release and dataset using `list_datasets` over MCP or `riplpy doctor` and `riplpy catalog` in the shell. Use `describe_dataset` or `riplpy describe DATASET` to check the model, fields, units, and supported slices.
2. Query the exact nuclide using integer Z and A. Specify A=0 only when the user wants a natural composition entry. Pick the dataset explicitly when comparing experimental and calculated values. On RIPL-3, the experimental MLO table is distinct from RIPL-4 SMLO.
3. Preserve source references and uncertainties. Use all fits when a nuclide has repeated measurements. For spectra and level-density arrays, request relevant energy bounds. For spin-dependent densities, pass the source spin label as a string, such as `3/2`, and select parity when needed.
4. Cite the release, dataset or model, relative filename, archive member when present, and record reference when supplied. Include units on quantitative results. Retain the query manifest when the result needs to be reproduced, then verify it with `riplpy replay manifest.json`.

`not_in_release` means the catalog does not assign the dataset to that release. `missing_file` means the selected installation or partition lacks its source. `record_not_found` identifies a lookup with no matching record. JSON null represents an unreported field. Report these distinctions and suggest an alternative model only when it is relevant to the user's question.

Use `compare_records` or `riplpy compare` to preserve independent provenance for each side. Check that both fields measure comparable quantities before interpreting their difference. Reuse the returned checksum when paging, and reduce the scope if a tool reports `result_too_large`.
