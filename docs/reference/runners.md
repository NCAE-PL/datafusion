# Runner commands

These are the individual commands behind the two user journeys. Most users only need [`make docker-run`](../user-guide/pipeline.md) or [`make docker-gui`](../user-guide/gui.md); run individual stages when you need to repeat or inspect one step.

Run commands from the project root after [preparation](../user-guide/preparation.md). Locally installed commands accept `-c` / `--config` to select a configuration file; `--help` displays their options. Inside Docker, run the same names through the `core` container:

```bash
make docker-run ARGS="bdot"
# equivalent:
docker compose run --rm core bdot
```

The `gui` entry point is different: it starts a graphical application and does not implement CLI help or the `-c` option. See the [GUI workflow](../user-guide/gui.md).

## Complete pipeline

`run` executes BDOT, borders, PRG, KIUT, CEEB, merge and postprocessing in that order. It requires a migrated database, configured source inputs and access to the relevant remote services. Postprocessing can pause for manual inventory. If `run --help` lists a different sequence, the order above governs. PVGIS, PVGIS merger and report are separate commands, not steps of `run`.

The runner records completed building-data fetches by TERC. On a normal rerun, a paused postprocessing state resumes directly; otherwise a completed building-data fetch is skipped and CEEB and merge run again. `run --force-from-start` bypasses these shortcuts and restarts the pipeline. Treat reruns as data-changing operations and retain backups when appropriate.

## Individual commands

Registered entry points (`[project.scripts]` in `pyproject.toml`), in pipeline order where applicable:

| Command | Prerequisites and input | Main output |
| --- | --- | --- |
| `bdot` | Configured TERC and BDOT download access | Building data imported into PostgreSQL |
| `borders` | Configured boundaries WFS | Administrative boundaries in PostgreSQL |
| `prg` | Configured address WFS | Address points in PostgreSQL |
| `kiut` | Configured territorial data and network services | Utility network data in PostgreSQL |
| `ceeb` | Configured CEEB devices and classes files | CEEB data in PostgreSQL; existing corresponding tables are replaced |
| `merge` | Relevant imported source data and merge settings | Merged data; configured CSV/Excel outputs |
| `postprocessing` | Source imports and merge completed | Sampling, inventory templates and subsequent estimation outputs; may pause for field inventory |
| `pvgis` | Configured PVGIS parameters and network access | Solar data in PostgreSQL |
| `pvgis_merger` | PVGIS and address data available | Merged solar/address data |
| `report` | Required imported data and database access | Excel report under the configured output root |
| `run` | Pipeline prerequisites above | Complete pipeline outputs, or a paused state awaiting inventory |
| `gui` | Working graphical display | Graphical application (no `-c` / `--help`) |

Dataset purpose, inputs and configuration are described together in [Datasets](datasets.md) and [Configuration](configuration.md). Inspect each command's `--help` and its configuration before running individual stages — these commands can depend on data from previous stages, and the aggregate order above is the supported starting point. Every command takes `-c` / `--config` (default `configs/config.yml`) and loads it through `Config.from_file`, which accepts `.yml`, `.yaml` and `.json` alike.

## Inventory handoff

Sampling produces inventory templates under the city-specific output directory. Place completed `.xlsx` inventory files in `<input root>/<terc>/postprocessing/inventory_files/` and follow the CLI prompt to continue, or quit and rerun to resume. CLI validation checks the `Zrobione` column and completed rows; non-interactive execution remains paused if validation fails. In GUI mode the resume flow does not perform the same CLI validation, so check files before resuming. A paused state also depends on its saved global-value snapshot; if missing, restart from the beginning.

Live imports, remote services and the manual inventory workflow were not exercised during documentation verification.
