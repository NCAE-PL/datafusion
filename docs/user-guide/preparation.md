# Preparation

Do this once before either user journey — the [full pipeline](pipeline.md) or the [GUI](gui.md). Run all commands from the project root. You do not need Python or GDAL installed locally for the Docker journeys; those are only needed for [local development](../developer/setup.md).

## 1. Install Docker

Install Docker with the Compose plugin and start the Docker daemon (Docker Desktop on macOS/Windows, the Docker service on Linux). Check it works:

```bash
docker ps
docker compose version
```

## 2. Create `.env`

Copy the template and edit the copy for your environment:

=== "Linux / macOS"

    ```bash
    cp template.env .env
    ```

=== "Windows (PowerShell)"

    ```powershell
    Copy-Item template.env .env
    ```

The template sets `POSTGRES_HOST=localhost` for local processes and `DOCKER_POSTGRES_HOST=db` for Compose services, plus the database name, user, password and port. Use appropriate credentials and keep `.env` and sensitive input data out of version control. On CIS (`cis.gov.pl`) / NCBJ infrastructure, see the [CIS / NCBJ infrastructure notes](../cis_gov.md) for environment-specific settings.

## 3. Set the TERC code

Find your territorial unit code in the official [eTeryt search](https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/wyszukiwanie/wyszukiwanie.aspx?contrast=default). Set the seven-digit code in `configs/global.yml`, quoted so leading zeroes are preserved:

```yaml
terc: "0207011" # Kamienna Góra
```

The same file selects the temporary database schema (`tmp_table_schema`, default `tmp`). The loader injects the TERC into the BDOT, KIUT, CEEB, address, borders, merge and postprocessing sections unless a section sets its own value. See [Configuration](../reference/configuration.md).

## 4. Place the CEEB files

CEEB is the one dataset you must supply as local files. In `configs/data_sources/ceeb.yml`, `ceeb_devices_file_path` and `ceeb_class_file_path` point at the devices and classes files (checked-in defaults: `input/devices.csv` and `input/classes.csv`). CSV, XLSX and XLS are accepted. Put the files at those paths. The other datasets are fetched from remote services during the run; see [Datasets](../reference/datasets.md).

## 5. Create the input/output directories

The Compose `core` and `gui` services mount `./input` and `./output` from the project root. `make docker-start` creates them for you, but `make docker-run` and `make docker-gui` do not, so create them first:

=== "Linux / macOS"

    ```bash
    mkdir -p input output
    ```

=== "Windows (PowerShell)"

    ```powershell
    New-Item -ItemType Directory -Force input, output
    ```

Results appear under `output/` (per-TERC subdirectories, for example `output/<terc>/postprocessing/`), and completed inventory files are handed back through `input/`; both journeys explain exactly where. The database itself persists in the Compose named volume `db-volume` — do not remove volumes unless you intend to delete the stored data.

## Next step

- Run everything from the command line: [Full pipeline](pipeline.md)
- Run everything from a window: [GUI workflow](gui.md)
