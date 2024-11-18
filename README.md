# DataFusion (English version)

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
  nr_powiatu: '2212'
  nr_wojewodztwa: '22'
  layer_name: OT_BUBD_A
  tmp_table_name: bdot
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
  terc: '2212011'
  terc_urzedowy_xml_path: tests/resources/kiut/TERC_Urzedowy.xml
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
  terc: "2212011"
  ceeb_devices_file_path: datafusion_input/ceeb_devices.csv
  ceeb_class_file_path: datafusion_input/ceeb_classes.csv
  tmp_table_schema: tmp

pvgis:
#Latitude, in decimal degrees, south is negative.
  lat: 52.403
#Longitude, in decimal degrees, west is negative.
  lon: 20.916
#Nominal power of the PV system, in kW.
  peakpower: 1.
#Sum of system losses, in percent.
  loss: 14
# First year of the output of hourly averages.
  startyear: 2023
#Final year of the output of hourly averages.
  endyear: 2023
  radius: 500
  output_path: pvgis_results

report:
  terc: '2212011'
  output_path: datafusion/report/

address:
  teryt: "22"
  url: https://opendata.geoportal.gov.pl/prg/adresy/
  # url: file:///home/akartashov/projects/datafusion/22_Punkty_Adresowe.zip
  layer_name: PRG_PunktAdresowy
  tmp_table_name: tmp_address_point_22
  tmp_table_schema: tmp
  geometry_column_name: pozycja

data_analyzer:
  terc: '2212011'
  output_path: report_output

```

## Prepare .env file
To setup environment variables for the project:
```bash

  cp template.env .env
```

All fields are required, example below:
```
POSTGRES_PORT=5432
POSTGRES_HOST=localhost
POSTGRES_DB="postgres"
POSTGRES_USER="postgres"
POSTGRES_PASSWORD="postgres"
POSTGRES_DB_AIRFLOW=airflow
LOG_CFG=logging.yml
```

## Database migration

1. Make changes to model class in `datafusion/database/models/` directory
2. Setup up the project ROOT dir as your current working directory
3. Setup environmental variables in your bash session properly. If you are
    using .env file you can type the command bellow to have you env var set.
    ```bash
    export $(cat .env | xargs)
    ```
4. If you have not set up Alembic in the project, you need to initialize it
    ```bash
    alembic init alembic
   ```
   Otherwise, make sure that you are at the top of the migration tree
    ```bash
   alembic upgrade head
   ```
5. Create new migration script
    ```bash
   alembic revision --autogenerate -m "Brief description of your changes"
   ```
   This command add a new migration scirpt to `datafusion/alembic/versions` directory.
   Please manually revieew the newly created file and make sure you add it to git repository
6. Run the migration script
```bash
alembic upgrade head
```


## CLI

You can use a CLI to run datafusion

#### To import data to your database, run below commands in defined order:
Read data from Topographic Objects Database ([source](https://www.geoportal.gov.pl/en/data/topographic-objects-database-bdot10k/)):
```bash
bdot -c config.yml
```
Read data from Administrative Boundaries - parts of National Register of Boundaries database ([source](https://www.geoportal.gov.pl/en/data/national-register-of-boundaries/))
```bash
borders -c config.yml
```
Read data from Utilities Network ([source](https://www.geoportal.gov.pl/en/data/utilities-network-gesut/))
```bash
kiut -c config.yml
```
Read data from xlsx file, prepared by user, which contains heating data ([source](https://www.gunb.gov.pl/podmenu/1713), available in polish only)
```bash
ceeb -c config.yml
```
Read data from National Register of Boundaries database ([source](https://www.geoportal.gov.pl/en/data/national-register-of-boundaries/))
```bash
prg -c config.yml
```

Read data from PVGIS ([source](https:https://https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/api-non-interactive-service_en))
```bash
pvgis -c config.yml
```

Merge address data with PVGIS data
```bash
pvgis_merger -c config.yml
```

Download data from a database and save it to excel
```bash
report -c config.yml
```

> **_NOTE:_**  Running commands in different order may invoke errors. Each script could be depended on the another one.

# DataFusion (wersja polska)

## Instalacja `make`

Sprawdź, czy make jest już zainstalowany
```bash
make --version
```
Jeśli nie, zainstaluj go
```bash
sudo apt install make
```

## Komendy `make`
Zainstaluj wirtualne środowisko oraz wszystkie zależności
```bash
make install
```
Jeśli rozwijasz DataFusion, zaleca się użycie trybu edytowalnego:
```bash
make install EDITABLE=yes
```
który pozwala na instalację pakietu w sposób umożliwiający natychmiastowe odzwierciedlenie
wszelkich zmian w kodzie źródłowym w zainstalowanym pakiecie, bez konieczności ponownej instalacji.

Uruchom sprawdzanie stylu kodu (`black`, `pylama`)
```bash
make lint
```

Usuń pliki tymczasowe, takie jak `.venv`, `.mypy_cache`, `.pytest_cache` itp.
```bash
make clean
```

Zbuduj środowisko airflow w Dockerze. Najpierw usuwa istniejące kontenery, jeśli istnieją, a następnie buduje nowe
```bash
make build-airflow
```

Skonfiguruj bazę danych Postgres w Dockerze i wykonaj migracje
```bash
make build-database
```

## Tworzenie środowiska projektu
Możesz utworzyć środowisko wirtualne za pomocą `make`:
```bash
make install
```
lub ręcznie:
```bash
# Utwórz i aktywuj wirtualne środowisko
python -m venv .venv
source .venv/bin/activate

# Zainstaluj wszystkie wymagania i zależności
pip install .
pip install .[dev]

# Zainicjuj hook pre-commit
pre-commit install
```


## Przygotowanie pliku config.yml

Utwórz plik `config.yml` z szablonu
```bash
cp template_config.yml config.yml
```
i wypełnij go własnymi parametrami, zgodnie z poniższą strukturą:

```bash
---
bdot:
  nr_powiatu: '2212'
  nr_wojewodztwa: '22'
  layer_name: OT_BUBD_A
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
  terc: "2212011"
  ceeb_devices_file_path: datafusion_input/ceeb_devices.csv
  ceeb_class_file_path: datafusion_input/ceeb_classes.csv
  tmp_table_schema: tmp

pvgis:
  lat: 52.403
  lon: 20.916
  peakpower: 1.
  loss: 14
  startyear: 2023
  endyear: 2023
  radius: 500

report:
  terc: '2212011'
  output_path: datafusion/report/

address:
  teryt: "22"
  url: https://opendata.geoportal.gov.pl/prg/adresy/
  # url: file:///home/akartashov/projects/datafusion/22_Punkty_Adresowe.zip
  layer_name: PRG_PunktAdresowy
  tmp_table_name: tmp_address_point_22
  tmp_table_schema: tmp
  geometry_column_name: pozycja

data_analyzer:
  terc: '2212011'
  output_path: report_output
```

## Przygotowanie pliku.env
Aby utworzyć plik .env można posłużyć się template w repozytorium:
```bash

  cp template.env .env
```

Wszystkie pola są wymagane, przykład poniżej:
```
POSTGRES_PORT=5432
POSTGRES_HOST=localhost
POSTGRES_DB="postgres"
POSTGRES_USER="postgres"
POSTGRES_PASSWORD="postgres"
POSTGRES_DB_AIRFLOW=airflow
LOG_CFG=logging.yml
```


## Migracja bazy danych

1. Jeśli potrzebujesz, wprowadź zmiany do klasy modelu w katalogu `datafusion/database/models/`,
2. Ustaw katalog główny projektu jako aktualny katalog roboczy,
3. Ustaw zmienne środowiskowe w swojej sesji bash. Jeśli używasz pliku `.env`, wpisz poniższą komendę, aby ustawić zmienne:
```bash
export $(cat .env | xargs)
```
4. Jeśli nie skonfigurowano `Alembic` w projekcie, należy go zainicjować:
```bash
alembic init alembic
```
W przeciwnym razie upewnij się, że jesteś na szczycie drzewa migracji:
```bash
alembic upgrade head
```
5. Utwórz nowy skrypt migracji:
```bash
alembic revision --autogenerate -m "Krótki opis wprowadzonych zmian"
```
Ta komenda dodaje nowy skrypt migracji w katalogu datafusion/alembic/versions.
Przejrzyj nowo utworzony plik ręcznie i upewnij się, że dodałeś go do repozytorium git.
6. Uruchom skrypt migracji

```bash
alembic upgrade head
```

## CLI

Możesz użyć interfejsu wiersza poleceń (CLI) do uruchomienia `datafusion`
#### Aby zaimportować dane do swojej bazy danych, uruchom poniższe polecenia w określonej kolejności:

Wczytaj dane z Bazy Danych Obiektów Topograficznych ([źródło](https://www.geoportal.gov.pl/pl/dane/baza-danych-obiektow-topograficznych-bdot10k/)):
```bash
bdot -c config.yml
```

Wczytaj dane z Granic Administracyjnych — część Państwowego Rejestru Granic ([źródło](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/))
```bash
borders -c config.yml
```

Wczytaj dane z Sieci Uzbrojenia Terenu ([źródło](https://www.geoportal.gov.pl/pl/dane/uzbrojenie-terenu-gesut/))
```bash
kiut -c config.yml
```

Wczytaj dane z pliku xlsx, przygotowanego przez użytkownika, który zawiera dane o ogrzewaniu ([źródło](https://www.gunb.gov.pl/podmenu/1713))
```bash
ceeb -c config.yml

```

Wczytaj dane z Krajowego Rejestru Granic ([źródło](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/))
```bash
prg -c config.yml
```


Pobierz dane z PVGIS ([źródło](https:https://https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/api-non-interactive-service_en))
```bash
pvgis -c config.yml
```
Połącz dane adresowe z danymi PVGIS
```bash
pvgis_merger -c config.yml
```

Pobierz dane z bazy i zapisz je do pliku
```bash
report -c config.yml
```

> **_UWAGA:_** Uruchamianie komend w innej kolejności może powodować błędy. Każdy skrypt może być zależny od poprzedniego.

## Tworzenie dokumentacji
Do tworzenia dokumentacji korzystamy ze sphinxa i rozszerzenia sphinx-intl
Makefile w katalogu `docs` jest stworzony automatycznie przez narzędzie sphinx
i dlatego jest w oddzielnym katalogu, aby nie powodować konfliktów z głównym Makefilem.

Przykłady
   * https://www.sphinx-doc.org/en/master/usage/advanced/intl.html
   * https://www.codingwiththomas.com/blog/my-sphinx-best-practice-for-a-multiversion-documentation-in-different-languages

Zainstaluj wymagania opcjonalne docs:
```bash
pip install -e ".[docs]"
```

Przejdź do katalogu docs
```bash
cd docs
```

Uruchom tworzenie tekstu do tłumaczeń:
```bash
make gettext
```

Uruchom aktualizacje plików po z tłumaczeniami:
```bash
sphinx-intl update -p _build/gettext -l pl
```

W katalogu `docs/locales/pl/LC_MESSAGES` znajdziesz pliki po które trzeba przetłumaczyć, zaktualizować.

Po ich zapisaniu uruchom:
aby mieć dokumentacje po polsku
```bash
make -e SPHINXOPTS="-D language='pl'" html
```
lub aby mieć dokumentacje po angielsku
```bash
make -e SPHINXOPTS="-D language='en'" html
```
Dokumentajca utworzy się w katalogu `docs/_build`

Czasem sphinx się zacina i trzeba wyczyścić build
```bash
make clean
```
