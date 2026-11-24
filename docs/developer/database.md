# Database and migrations

Models are in `src/datafusion/database/models/`; `Base` supplies naming conventions. Alembic uses `alembic.ini`, revisions in `src/datafusion/alembic/versions/`, and the database URL from project settings. `spatial_ref_sys` is excluded from autogeneration. Configure `.env` from `template.env` before running database commands from the repository root:

=== "uv"

    ```bash
    make build-database
    uv run --no-sync alembic upgrade head
    uv run --no-sync alembic revision --autogenerate -m "describe change"
    ```

=== "pip"

    ```bash
    make build-database
    source .venv/bin/activate
    alembic upgrade head
    alembic revision --autogenerate -m "describe change"
    ```

**Warning:** `make build-database-fresh` runs `docker compose down --volumes --remove-orphans` before starting the database and applying migrations. This removes Compose volumes and can destroy existing database data; back up anything needed first. Plain `make build-database` keeps existing data; to migrate an existing database without that reset, use `make build-database` or `alembic upgrade head` instead. Review generated revisions, including PostGIS-specific changes, before applying or committing them. Existing revisions also contain database procedures, so model autogeneration alone does not describe every schema change. PostgreSQL/PostGIS and a working connection are required; these commands were not exercised against a live database during this documentation pass.

To inspect the Compose database directly:

```bash
docker exec -it datafusion-db psql -U postgres -d postgres
```
