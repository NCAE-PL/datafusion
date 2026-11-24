# Configuration

The main entry point is `configs/config.yml`. It composes YAML files using `!include`. Included paths are relative to the file containing the directive, including for nested includes. For example, the checked-in entry point contains:

```yaml
global: !include global.yml
bdot: !include data_sources/bdot.yml
```

The configuration loader accepts `.yml`, `.yaml` and `.json`; JSON does not use the YAML include directive. It validates the resulting sections using the models in `src/datafusion/configs/`.

## Global settings

Set the territorial unit's TERC code in `configs/global.yml`. Keep the code quoted to preserve leading zeroes. That file also selects the temporary database schema. The loader supplies global defaults to applicable sections, but an explicit value in a section takes precedence. TERC defaults are supplied to BDOT, KIUT, CEEB, address, borders, merge and postprocessing; the temporary schema is supplied to BDOT, CEEB, address, borders and PVGIS. Input/output defaults (`input` / `output`) are supplied to merge and postprocessing. See `GlobalConfig` and `Config._inject_global_config` in `src/datafusion/configs/` for the complete current rules.

## File layout

| Path | Purpose |
| --- | --- |
| `configs/data_sources/bdot.yml` | Topographic building data |
| `configs/data_sources/borders.yml` | Administrative boundaries |
| `configs/data_sources/kiut.yml` | Utility networks |
| `configs/data_sources/ceeb.yml` | Heating input files and columns |
| `configs/data_sources/address.yml` | Address data |
| `configs/data_sources/pvgis.yml` | Solar data |
| `configs/processing/merge_config.yml` | Merge settings and nested parameter includes |
| `configs/processing/merge_params/` | CEEB, BDOT and joining parameters |
| `configs/postprocessing.yml` | Postprocessing settings |

Review the actual files and corresponding configuration models for available options and defaults. Database and logging environment variables are separate from this YAML configuration; start with `template.env` as described in [preparation](../user-guide/preparation.md). For the reasoning behind merge and postprocessing thresholds, see [Design rationale](design-rationale.md).

## Loading in Python

See the [configuration API reference](../api/configuration.md) for loader signatures and parameters.

```python
from pathlib import Path
from datafusion.configs.config import Config

config = Config.from_file(Path("configs/config.yml"))
print(config.global_config.terc)
```

Loading validates the entire configuration and can check input files, including CEEB files. A missing file or invalid section may therefore prevent loading even when working with another dataset. For tests using an in-memory mapping, `Config.from_dict(mapping, validate_files=False)` disables CEEB file validation; it is not a substitute for production input checks.
