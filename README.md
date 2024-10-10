# DataFusion

## Make setup
Check if make is already installed
```bash
make --version
```

If not, install make
```bash
sudo apt install make
```

## Make stages

Install virtual environment and all dependencies
```bash
make install
```
If you are developing DataFusion it is recommended to use editable mode.
```bash
make install EDITABLE=yes
```
which  allows you to install a package in such a way that any changes made to
the source code are immediately reflected in the installed package without the
need to reinstall it.

Run linters check (black, pylama)
```bash
make lint
```
Remove temporary files such as .venv, .mypy_cache, .pytest_cache etc.
```bash
make clean
```
Build airflow environment in Docker. Firstly, it removes the containers if they exist, then build new ones
```bash
make build-airflow
```
Compose postgres database in Docker and do migrations
```bash
make build-database
```

## Creating project environment

You can create virtual environment using make:

```bash
make install
```

or manually:
```bash
# Create and source virtual Environment
python -m venv .venv
source .venv/bin/active

# Install all requirements and dependencies
pip install .
pip install .[dev]

# Init pre-commit hook
pre-commit install
```

## Preparing `config.ini` file
Create config.ini file from the template
```bash
cp template-config.ini config.ini
```

and fill it by your own parameters following the defined structure:
```ini
[bdot]
nr_powiatu = Powiat number
nr_wojewodztwa = Voivodeship number
layer_name = Name of the layer from which the data will be extracted (default: OT_BUBD_A)
tmp_table_name = Name of database temporary table name
tmp_table_schema = Name of database temporary schema name
geom_col_name = Name of nested element in GML, contained geometry data (the most common: geometria, geometry, wkb_geometry)
```

## Database migration

1. Make changes to model class in `datafusion/database/models/` directory