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

## Preparing `config.yml` file
Create config.ini file from the template
```bash
cp template_config.yml config.yml
```

and fill it by your own parameters following the defined structure:

```yml
---
bdot:
  nr_powiatu: '1863'
  nr_wojewodztwa: '18'
  layer_name: OT_BUDB_A
  tmp_table_name: bdot
  tmp_table_schema: tmp
  geom_col_name: geometria

teryt:
  terc_urzedowy_xml_path: tests/resources/kiut/TERC_Urzedowy.xml

borders:
  url: https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries
  layer_name: A05_Granice_jednostek_ewidencyjnych
  tmp_table_name: tmp_administative_boundaries
  wfs_version: 1.1.0
  timeout: 600
  tmp_table_schema: tmp

kiut:
  terc: '2212011'
  layers:
    - przewod_cieplowniczy
    - przewod_gazowy
  polygonization:
    grid_existence_threshold: 0.005
    method: ANALYZE_COLORS_ON_MAP
    background_rgba: 0, 0, 0, 0
  wms:
    bbox_size: 500
    image_size: 1000
    url: https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaUzbrojeniaTerenu
    version: 1.3.0
    srid: 2180
  number_of_slices_of_image_side: 50

ceeb:
  file_path: tests/resources/ceeb/ceeb.csv
  tmp_table_schema: tmp
```

## Database migration

1. Make changes to model class in `datafusion/database/models/` directory

## CLI

You can use a CLI to run datafusion

Once you have activated environment, use the following commands to run:

```bash
bdot -c config.yml
````
This imports BDOT data to your DB
```bash
borders -c config.yml
````
This imports administrative borders to DB
```bash
kiut -c config.yml
````
This imports KIUT data to DB
```bash
ceeb -c config.yml
```
This import CEEB data to DB
