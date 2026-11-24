# GUI workflow

After [preparation](preparation.md), start the graphical application with:

```bash
make docker-gui
```

This runs `scripts/run-gui-docker.sh`, which starts the Compose `gui` service. Compose starts PostgreSQL, runs Alembic migrations (`db-migrate`), then launches the GUI. Outside Docker, the same application is the `gui` entry point run from the project environment; it does not accept `-c` or `--help`.

## Display prerequisites

The container displays the window on your host, so a working graphical display is required:

- **Linux:** an X11 session with `DISPLAY` set (the template uses `DISPLAY=:0`); Compose mounts `/tmp/.X11-unix` into the container.
- **macOS:** [XQuartz](https://www.xquartz.org/) must be installed. The helper script checks for it, starts it if needed, allows Docker connections, and sets `DISPLAY=host.docker.internal:0`. If XQuartz is missing it prints the install command (`brew install --cask xquartz`) and stops.
- **Windows without WSL:** there is no verified path — the Compose X11 socket mount and `DISPLAY=:0` do not provide a Windows display. See [Troubleshooting](troubleshooting.md); treat the Windows GUI as unsupported until verified with an X server such as VcXsrv.

## Inputs

The form loads initial values from `configs/global.yml` and `configs/data_sources/ceeb.yml`. Enter a seven-digit TERC and the paths to the CEEB devices and classes files. The GUI checks that both files exist and have a `.csv`, `.xlsx` or `.xls` extension; it does not check their contents. Values entered in the form override the configuration in memory for that run only — they are not written back to the YAML files.

Start the run from the window and follow progress in its log panel; errors are shown there too.

## Results

Results are the same as the [pipeline journey](pipeline.md): imported and merged data in PostgreSQL, and files under `output/<terc>/`, including the sampling templates `inwentaryzacja.xlsx` and `wylosowane.xlsx` under `output/<terc>/postprocessing/`.

## Inventory handoff and resume differences

Postprocessing pauses after sampling and the GUI reports the inventory input directory. Complete the inventory and put the resulting Excel workbooks in `input/<terc>/postprocessing/inventory_files/`, then choose **Wznów**. Alternatively choose **Zamknij i wznów później**, restart the GUI with `make docker-gui`, and resume the paused run for the same TERC.

One difference from the command line matters: **GUI resume does not perform the CLI's inventory validation.** Check the workbooks yourself before resuming — the CLI expects `.xlsx` files with an exact `Zrobione` column and at least one nonblank completed row. Closing the GUI during work is also not a guarantee of graceful cancellation.

The GUI display, live imports and manual inventory handoff were not exercised during documentation verification; they require a working display, database, input data and relevant remote services.
