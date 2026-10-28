# Vendored lpm-sampling

- Upstream: https://github.com/M-Colley/lpm-sampling
- Version: 0.1.0
- Commit: `63b578d9354ea461d481126390520f56407ea74f`
- Vendored: 2026-10-26
- License: MIT, copyright (c) 2026 Mark Colley (see `LICENSE`).

DataFusion bundles this library so sampling does not require a separate package
installation or access to GitHub. NumPy is its only runtime dependency and is
already a DataFusion dependency.

## Contents and local changes

The five upstream modules (`__init__.py`, `lpm.py`, `probabilities.py`, `geo.py`,
`balance.py`) are included with `LICENSE`, `PROVENANCE.md`, and `CHANGELOG.md`.
Local adaptations are limited to type annotations, naming/formatting to match
DataFusion's checks, and documentation import paths. The sampling algorithms and
random-number generation are unchanged.

The upstream property tests live in `tests/unit/lpm_sampling/`, using the bundled
package directly instead of modifying `sys.path`. Upstream's standalone test
drivers are omitted; run them with pytest from the DataFusion repository root.
The nested Git repository, examples, CI configuration, and R comparison harness
are not part of this copy.

## Updating

1. Obtain a reviewed upstream revision in a separate checkout.
2. Replace the five modules and refresh the three upstream documents above.
3. Reapply the local adaptations, update the commit/version recorded here, and
   refresh the tests in `tests/unit/lpm_sampling/`.
4. Run the property tests and DataFusion's Ruff, ty, and Pyright checks.
5. Build a DataFusion wheel and confirm the modules and licensing documents ship.

Keep the independent-implementation boundary described in `PROVENANCE.md` intact.
