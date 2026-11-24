# Local setup

For working on the code itself. Ordinary Docker users do not need any of this — see [preparation](../user-guide/preparation.md) instead.

## Prerequisites

- Python 3.12 or later
- GDAL command-line tools (`ogr2ogr` and `gdalinfo`)
- A reachable PostgreSQL/PostGIS database (the supplied Compose `db` service is enough)
- `uv` is used by the Makefile when available, with a pip fallback

## Install

Run commands from the repository root:

```bash
cp template.env .env
make check-tools
make install-dev
```

`make install-dev` creates `.venv`, syncs all extras (with uv) and installs pre-commit hooks. `make install` installs only the main dependencies. CI instead uses `uv sync --python 3.12 --extra dev`.

Set the TERC and dataset configuration as in user [preparation](../user-guide/preparation.md#3-set-the-terc-code); the same `configs/` tree drives local runs.

## Database

Configure `.env` from `template.env`, then either start only the database and migrate it yourself:

=== "uv"

    ```bash
    docker compose up -d db
    uv run --no-sync alembic upgrade head
    ```

=== "pip"

    ```bash
    docker compose up -d db
    source .venv/bin/activate
    alembic upgrade head
    ```

or use the convenience target — read its warning first:

```bash
make build-database
```

**Warning:** `make build-database-fresh` runs `docker compose down --volumes --remove-orphans` before starting the database and applying migrations. This removes Compose volumes and can destroy existing database data; back up anything needed first. Plain `make build-database` keeps existing data; prefer `alembic upgrade head` against an existing database. See [Database and migrations](database.md).

## Documentation site

=== "uv"

    ```bash
    uv sync --extra docs
    make docs        # local preview
    make docs-build  # strict build into site/
    ```

=== "pip"

    ```bash
    source .venv/bin/activate
    pip install ".[docs]"
    make docs        # local preview
    make docs-build  # strict build into site/
    ```

## Verification limits

The docs extra and strict site build were exercised in a clean Python 3.12 environment, and GDAL command availability was checked locally. Starting Docker services, running migrations against a live database, GUI display setup, and installing platform-specific GDAL packages were not verified as part of this check.
