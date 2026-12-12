# Changelog

## Unreleased

- RIPLpy 0.6.6 and the previous 1.0 candidate lost the minus sign on
  `beta4` in 3,119 Myers–Swiatecki shell-correction rows from the RIPL-4
  GitHub table. Reload the source data and regenerate affected exports with
  the corrected reader.
- Combinatorial `get_total_density()` now uses RHOOBS, the total level
  density for the selected parity or sum of parities. The raw RHOTOT column
  remains available as `rho_tot` and is identified as state density.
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
