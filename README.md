# DataFusion

DataFusion is a Python-based data integration platform designed to gather, combine, and analyze Polish geospatial and complementary datasets. Its primary goal is to create a unified and comprehensive view of building data, heating sources, and solar potential to support climate data analysis and energy transition planning.

## Quick Start

### Prerequisites

- Python 3.12+
- GDAL (for geospatial processing)
- Docker (for Airflow and database)
- Optionally PostgreSQL 13+ with PostGIS 3+ if not using Docker

### Installation

# Install dependencies
make install

# For development install development dependencies and pre-commit hooks
make install-dev
```

### Configuration

1. Copy the environment template:
```bash
cp template.env .env
```

2. Configure your `.env` file with database and logging settings:
```env
POSTGRES_PORT=5432
POSTGRES_HOST=localhost
POSTGRES_DB="postgres"
POSTGRES_USER="postgres"
POSTGRES_PASSWORD="postgres"
POSTGRES_DB_AIRFLOW=airflow
LOG_CFG=logging.yml
```

3. Copy and configure the config file:
```bash
cp template_config.yml config.yml
```

4. Setup database:
```bash
make build-database
```

See [Configuration](#configuration) for detailed config options.

---

## Basic Usage

### CLI Commands

Import data to your database using the following commands (run in order):

| Command | Description | Source |
|---------|-------------|--------|
| `bdot -c config.yml` | Topographic Objects Database | [Geoportal](https://www.geoportal.gov.pl/en/data/topographic-objects-database-bdot10k/) |
| `borders -c config.yml` | Administrative Boundaries | [Geoportal](https://www.geoportal.gov.pl/en/data/national-register-of-boundaries/) |
| `kiut -c config.yml` | Utilities Network (heating, gas) | [Geoportal](https://www.geoportal.gov.pl/en/data/utilities-network-gesut/) |
| `ceeb -c config.yml` | Heating devices data | [GUNB](https://www.gunb.gov.pl/podmenu/1713) |
| `prg -c config.yml` | National Register of Boundaries | [Geoportal](https://www.geoportal.gov.pl/en/data/national-register-of-boundaries/) |
| `pvgis -c config.yml` | Solar potential data | [PVGIS](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/) |
| `pvgis_merger -c config.yml` | Merge address with PVGIS data | - |
| `report -c config.yml` | Generate Excel report | - |
| `merge -c config.yml` | Merge CEEB with BDOT data | - |
| `start` | Launch DataFusion GUI | - |
| `all_runner -c config.yml` | Run full pipeline | - |

> **Note:** Running commands out of order may cause errors due to dependencies.

### Graphical User Interface (GUI)

DataFusion provides a graphical user interface for easy pipeline execution:

```bash
start
```

The GUI allows you to:
- Enter a TERC code (territorial division code)
- Launch the full data processing pipeline
- Monitor pipeline execution and logs
- View completion status and errors

TERC codes can be searched on the [eTeryt](https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/wyszukiwanie/wyszukiwanie.aspx?contrast=default) website.

### Configuration

The config file uses a global `terc` code that is automatically used across all sections.

```yaml
# Global configuration
global:
  terc: "2212011"

bdot:
  layer_name: OT_BUBD_A
  tmp_table_name: bdot10k
  tmp_table_schema: tmp
  geom_col_name: geometria

borders:
  url: https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries
  layer_name: A05_Granice_jednostek_ewidencyjnych
  tmp_table_name: tmp_administative_boundaries
  wfs_version: 1.1.0
  timeout: 600
  tmp_table_schema: tmp

kiut:
  terc_urzedowy_xml_path: tests/resources/kiut/TERC_Urzedowy.xml
  layers:
    - przewod_gazowy
    - przewod_cieplowniczy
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
  ceeb_devices_file_path: path/to/devices.csv
  ceeb_class_file_path: path/to/classes.csv
  tmp_table_schema: tmp

address:
  url: https://mapy.geoportal.gov.pl/wss/ext/KrajowaIntegracjaNumeracjiAdresowej
  layer_name: ms:prg-adresy
  tmp_table_name: tmp_address_point_02
  tmp_table_schema: tmp
  geometry_column_name: msgeometry
  wfs_version: 2.0.0
  timeout: 600
  srid: 2180

report:
  output_path: path/to/report

pvgis:
  lat: 54.577803833671275
  lon: 16.853082386620372
  peakpower: 1.
  loss: 14
  startyear: 2023
  endyear: 2023
  radius: 500.
  tmp_table_schema: tmp
  output_path: path/to/pvgis

merge_config:
  h3_resolution: 7
  gini_in_topsis: FALSE
  gini_lorenz: FALSE
  gini_method: "trapz"
  classification_method: "topsis"
  coord_system: "EPSG:2180"
  complex_distance: 10
  string_max_distance: 0.1
  string_param: 1
  string_method: "cosine"
  expanded_logs: TRUE
  trash_threshold: 0.25
  h3_name: "h3_index"
  avg_flat: 68.3
  output_path: path/to/merge/output
```

---

## Development

### Available Make Targets

| Target | Description |
|--------|-------------|
| `make help` | Show available targets |
| `make check-tools` | Verify GDAL tools (ogr2ogr, gdalinfo) are available |
| `make install` | Create venv and install main dependencies |
| `make install-dev` | Install dev dependencies and pre-commit hooks |
| `make lint` | Run ruff formatter and linter |
| `make test` | Run tests with coverage |
| `make clean` | Remove temporary files and venv |
| `make build-airflow` | Build and start Airflow services |
| `make build-database` | Build database and run migrations |
| `make docs` | Build Sphinx documentation |

### Database Migrations

1. Make changes to models in `datafusion/database/models/`
2. Ensure your `.env` is loaded:
```bash
export $(cat .env | xargs)
```
3. Create a new migration:
```bash
alembic revision --autogenerate -m "Brief description"
```
4. Apply migrations:
```bash
alembic upgrade head
```

### Building Documentation

```bash
make docs
```

Documentation will be available at `docs/build/index.html`.

### Project Structure

```
datafusion/
├── runners/           # CLI entry points
├── readers/           # Data extraction logic
├── database/          # SQLAlchemy models and sessions
├── configs/           # Pydantic configuration schemas
├── utils/             # Helper functions
├── alembic/           # Database migrations
├── reporting/         # Excel report generation
├── kiut/              # Utilities network processing
├── pvgis/             # Solar potential data processing
├── postprocessing/    # Data post-processing
└── ceeb_bdot_merger/  # CEEB and BDOT merging
```

### Running Tests

```bash
make test
```

### Code Style

This project uses [ruff](https://docs.astral.sh/ruff/) for linting and formatting:

```bash
make lint
```

---

## Docker Services

### Database

```bash
make build-database
```

This creates a PostgreSQL database with PostGIS extension.

### Airflow

```bash
make build-airflow
```

Starts Airflow webserver, scheduler, triggerer, and CLI services.

---

## License

IDEA NCBJ
