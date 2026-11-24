# Full pipeline

After [preparation](preparation.md), run the complete pipeline with:

```bash
make docker-run
```

With no arguments, the `core` container runs the `run` command: BDOT, borders, PRG, KIUT, CEEB, merge and postprocessing, in that order. Compose first starts PostgreSQL, waits for its health check, and runs Alembic migrations (`db-migrate`) before the pipeline starts. PVGIS, PVGIS merger and report are **not** part of this run; see [runner commands](../reference/runners.md).

> Note the difference from `make docker-start`: that target creates `input/` and `output/` and then runs `docker compose up core` in the foreground. `make docker-run` uses `docker compose run --rm core`, so the container is removed when the run ends. Both end up running the same default pipeline.

To run a single stage instead, pass it through `ARGS`, for example `make docker-run ARGS="bdot"`. Stage order matters; the pipeline order above is the supported starting point.

## What you need before it finishes

- The [preparation](preparation.md) steps: `.env`, TERC, CEEB files in place, `input/` and `output/` created.
- Network access to the remote services used by BDOT, borders, PRG and KIUT.
- Time for the manual inventory handoff below — the pipeline pauses partway through postprocessing and waits for you.

## Outputs

- Imported and merged data in PostgreSQL (Compose volume `db-volume`).
- Files under `output/`, in per-TERC directories. Sampling writes the inventory templates `inwentaryzacja.xlsx` and `wylosowane.xlsx` under `output/<terc>/postprocessing/`.
- Configured merge CSV/Excel outputs under the merge output path. The standalone Excel report is a separate `report` command, not part of this run.

## Manual inventory handoff

Postprocessing pauses after sampling. Complete the inventory workbooks and place the resulting `.xlsx` files in:

```text
input/<terc>/postprocessing/inventory_files/
```

Then follow the CLI prompt to continue, or quit and rerun `make docker-run` to resume. The CLI validates the files: an exact `Zrobione` column and at least one nonblank completed row are required, and Excel temporary files (`~$...`) are ignored. If validation fails, a non-interactive run stays paused. A paused run also depends on its saved global-value snapshot; if that snapshot is missing, restart from the beginning (below).

## Resume and failure handling

- **Normal rerun** (`make docker-run` again): a paused postprocessing state resumes directly; otherwise, if the building-data fetch (BDOT through KIUT) already completed for this TERC, it is skipped and CEEB and merge run again before postprocessing.
- **Restart from scratch:** `make docker-run ARGS="run --force-from-start"` bypasses both shortcuts and reruns every stage. Treat reruns as data-changing operations — CEEB reloads replace the corresponding tables — and keep backups when appropriate.
- **A stage fails:** fix the cause (database connection, input path, remote service availability — see [Troubleshooting](troubleshooting.md)), then rerun. The resume rules above mean you usually do not repeat completed fetch stages.
- Closing or stopping the container mid-run leaves the checkpoint state as it was; rerun to resume as described.

Live imports, remote services and the manual inventory workflow were not exercised during documentation verification; they require your input data and reachable services.
