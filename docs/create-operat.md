# `creating_operat_losowania.py` logic

Source file: `src/datafusion/postprocessing/creating_operat_losowania.py`  
Input tables: `heat_source_result` + `non_merged_bdot`  
Output table: `operat_losowania`

## High-level flow

1. Load `heat_source_result` (as `revised_inventory`) and `non_merged_bdot`.
2. Normalize configured text columns (strip; optional lowercase).
3. Recompute connectivity flags (`heat_connected`, `gas_connected`, `h3_connectivity`) from `co_source`/`cwu_source`.
4. Build **Operat A**:
   - Keep only `typ_deklaracji == "A"` and non-public buildings.
   - Optionally replace solar values in `co_source`/`cwu_source` with electric heating.
   - Detect low-share groups (by `weight`) and set `cwu_source = co_source` in those groups.
   - Add `losowania = "A"`.
5. Build **Operat B**:
   - Keep all `typ_deklaracji == "B"`.
   - Also move non-residential tourism rows from declaration A to B (`typ_deklaracji` changed to `"B"`).
   - For residential B rows, recalculate `pow_uzytkowa_m2` from `pow_obrysu_m2`:
     - if equal within tolerance: `pow_uzytkowa_m2 = 0.5 * pow_obrysu_m2`
     - otherwise: `pow_uzytkowa_m2 = pow_obrysu_m2`
   - Detect low-share groups (by record count) and set `cwu_source = co_source` in those groups.
   - Add `losowania = "B"`.
6. Concatenate A + B and append `non_merged_bdot` rows with `losowania = "brak"`.
7. Classify building type into new column `Rodzaj_budynku` (general-function map, then specific-function map, default `"inny"`).
8. Optional `kamienica` rule can overwrite `Rodzaj_budynku` to `"kamienica"` based on monument/kamienica flags.
9. Save final dataframe to DB as `operat_losowania`.

## Columns modified from `heat_source_result`

These columns exist in your input schema and can be changed by this step:

- `co_source`
  - Text normalization (if configured for this column).
  - In Operat A only, optional solar-to-electric replacement.

- `cwu_source`
  - Text normalization (if configured).
  - In Operat A, optional solar-to-electric replacement.
  - In Operat A and B, for low-share groups: overwritten with `co_source`.

- `heat_connected`
  - Recomputed from scratch for all rows in `revised_inventory`.
  - `True` when `co_source` or `cwu_source` is district heating (`"Miejska sieć ciepłownicza"`), else `False`.

- `gas_connected`
  - Recomputed from scratch for all rows in `revised_inventory`.
  - `True` when `co_source` or `cwu_source` is gas boiler (`"Kocioł gazowy"`), else `False`.

- `h3_connectivity`
  - Reset to `False` for all rows, then set `True` together with `heat_connected` for district-heating-connected rows.

- `typ_deklaracji`
  - Trimmed in B-building logic (`str.strip()`).
  - For non-residential tourism rows moved from A to B, value is changed from `"A"` to `"B"`.

- `pow_uzytkowa_m2`
  - Modified only for residential rows included in Operat B, using `pow_obrysu_m2` and tolerance rules.

## Columns added

- `losowania` (new):
  - `"A"` for Operat A rows
  - `"B"` for Operat B rows
  - `"brak"` for appended `non_merged_bdot` rows

- `Rodzaj_budynku` (new):
  - Derived classification label (for example: `jednorodzinny`, `wielorodzinny`, `handlowy`, `biuro`, `przemysł`, `nie_ujęte`, `inny`).
  - Can be overwritten to `"kamienica"` if optional kamienica rules are enabled and matched.

## Notes

- Group definitions used for low-share cleanup:
  - Operat A groups: `co_source`, `cwu_source`, `kategoria_funkcjonalna_top_down`, `h3_connectivity`
  - Operat B groups: `co_source`, `cwu_source`, `h3_connectivity`
- Thresholds come from config:
  - `threshold_a_ratio` (default `0.03`)
  - `threshold_b_ratio` (default `0.01`)
  - `float_tol` (default `0.0`)
