from dataclasses import dataclass

from tests.utils import get_resources

CEEB_DEVICES_MOCK_FILE = "ceeb_devices.csv"
CEEB_CLASSES_MOCK_FILE = "ceeb_classes.csv"
BDOT_MOCK_MAPPER = "bdot_mapper.json"
# BDOT_MOCK_MAPPER = {
#     "funogolnabudynku": "funkcja_ogolna",
#     "funszczegolowabudynku": "funkcja_szczegolowa",
#     "liczbakondygnacji": "liczba_kondygnacji",
#     "kodkst": "kst",
#     "zabytek": "czy_zabytek",
# }


@dataclass(frozen=True)
class ResourcesSubDirectory:
    BDOT: str = "bdot"
    CEEB: str = "ceeb"


TEST_DATABASE_CONFIG: dict[str, str] = {
    "POSTGRES_HOST": "localhost",
    "POSTGRES_DB": "test_postgres",
    "POSTGRES_USER": "test_postgres",
    "POSTGRES_PASSWORD": "test_postgres",
    "POSTGRES_PORT": "7777",
}


BDOT_CONFIG: dict[str, str] = {
    "nr_powiatu": "1863",
    "nr_wojewodztwa": "18",
    "layer_name": "OT_BUBD_A",
    "tmp_table_name": "bdot",
    "tmp_table_schema": "tmp",
    "geom_col_name": "geometria",
}


TERYT_CONFIG: dict[str, str] = {
    "terc_urzedowy_xml_path": "tests/resources/kiut/TERC_Urzedowy.xml",
}


BORDER_CONFIG: dict[str, str | int | float] = {
    "url": "https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries",
    "layer_name": "A05_Granice_jednostek_ewidencyjnych",
    "tmp_table_name": "tmp_administative_boundaries",
    "wfs_version": "1.1.0",
    "timeout": 600,
    "tmp_table_schema": "tmp",
}


KIUT_CONFIG: dict[str, str | int | float] = {
    "terc_urzedowy_xml_path": str(get_resources("kiut/TERC_Urzedowy")),
    "terc": "2212011",
    "layers": ["przewod_cieplowniczy", "przewod_gazowy"],
    "polygonization": {
        "grid_existence_threshold": 0.005,
        "method": "ANALYZE_COLORS_ON_MAP",
        "background_rgba": "0, 0, 0, 0",
    },
    "wms": {
        "bbox_size": 500,
        "image_size": 1000,
        "url": "https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaUzbrojeniaTerenu",
        "version": "1.3.0",
        "srid": 2180,
    },
    "number_of_slices_of_image_side": 50,
}


CEEB_CONFIG: dict[str, str] = {
    "terc": "2212011",
    "ceeb_devices_file_path": str(
        get_resources(f"{ResourcesSubDirectory.CEEB}/{CEEB_DEVICES_MOCK_FILE}")
    ),
    "ceeb_class_file_path": str(
        get_resources(f"{ResourcesSubDirectory.CEEB}/{CEEB_CLASSES_MOCK_FILE}")
    ),
    "tmp_table_schema": "tmp",
}


CONFIG = {
    "bdot": BDOT_CONFIG,
    "kiut": KIUT_CONFIG,
    "ceeb": CEEB_CONFIG,
    "borders": BORDER_CONFIG,
    "teryt": TERYT_CONFIG,
}

ADDRESS_CONFIG = {
    "teryt": "02",
    "url": "https://opendata.geoportal.gov.pl/prg/adresy/",
    "layer_name": "PRG_PunktAdresowy",
    "tmp_table_name": "tmp_address_point_02",
    "tmp_table_schema": "tmp",
    "geometry_column_name": "pozycja",
}

REPORT_CONFIG = {
    "terc": "1863011",
}

PVGIS_CONFIG = {
    "lat": 52.403,
    "lon": 20.916,
    "peakpower": 1.0,
    "loss": 14,
    "startyear": 2023,
    "endyear": 2023,
    "radius": 500.0,
}


DATA_ANALYZER_CONFIG = {
    "terc": "2212011",
}
