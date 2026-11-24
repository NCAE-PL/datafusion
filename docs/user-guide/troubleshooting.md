# Troubleshooting and Windows

## Windows without WSL

`make` is not assumed on Windows, so use `docker compose` directly from PowerShell in the project root. This mirrors the Make targets:

```powershell
Copy-Item template.env .env
New-Item -ItemType Directory -Force input, output

# Full pipeline (equivalent of: make docker-run)
docker compose run --rm core

# A single stage (equivalent of: make docker-run ARGS="bdot")
docker compose run --rm core bdot

# Stop everything / inspect state
docker compose down
docker compose ps
docker compose logs -f
```

Do the rest of [preparation](preparation.md) the same way: `.env`, TERC in `configs/global.yml`, CEEB files under `input/`.

The **GUI on Windows without WSL is not verified and is treated as unsupported**: the Compose file mounts the Unix X11 socket (`/tmp/.X11-unix`) and the template sets `DISPLAY=:0`, neither of which gives a Windows host a display. An X server for Windows (for example VcXsrv) with a matching `DISPLAY` (for example `host.docker.internal:0`) might work, but it has not been tested — do not rely on it. Use the pipeline commands above on Windows, or WSL/Linux/macOS for the [GUI workflow](gui.md).

## Common problems

- **GUI values are blank or a run fails to start:** check `configs/global.yml`, `configs/data_sources/ceeb.yml` and the full `configs/config.yml`. Check the seven-digit TERC and that both CEEB input paths exist and have a supported extension. File-extension checks do not validate file contents.
- **Database or imports fail:** check the `.env` database settings, that PostgreSQL/PostGIS is up (`docker compose ps`), input paths, and remote service availability. Inspect the GUI log panel or CLI output for the failing stage.
- **`make docker-run` cannot find `input/` or `output/`:** only `make docker-start` creates them. Run `mkdir -p input output` (PowerShell: `New-Item -ItemType Directory -Force input, output`) and retry.
- **Inventory resume does not proceed:** put completed `.xlsx` files in the configured *input* directory (`input/<terc>/postprocessing/inventory_files/`), not the output directory containing the templates. Check for an exact `Zrobione` column and completed nonblank rows. CLI validation reports unusable files or rows; GUI resume does not perform that validation.
- **A paused run reports a missing global-values snapshot:** the database checkpoint is incomplete. Restart the pipeline from the beginning rather than relying on a previously exported CSV.

## Reruns

A normal rerun resumes paused postprocessing, or skips the already completed building-data fetch while rerunning CEEB and merge:

```bash
make docker-run
# Windows without WSL:
docker compose run --rm core
```

To bypass these shortcuts and restart every stage:

```bash
make docker-run ARGS="run --force-from-start"
# Windows without WSL:
docker compose run --rm core run --force-from-start
```

A forced restart is data-changing: retain backups as appropriate. See the [full pipeline](pipeline.md) and [GUI workflow](gui.md) pages for the handoff and resume details.
