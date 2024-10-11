from dataclasses import dataclass

from tests.utils import get_resources

CEEB_MOCK_FILE = "ceeb.csv"
BDOT_MOCK_MAPPER = "bdot_mapper.json"


@dataclass(frozen=True)
class ResourcesSubDirectory:
    BDOT: str = "bdot"
    CEEB: str = "ceeb"


TEST_DATABASE_CONFIG: dict[str, str] = {
    "POSTGRES_HOST_ADDRESS": "localhost",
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
    "terc_urzedowy_xml_path": "tests/assets/TERC_Urzedowy_2024-09-30.xml",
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
    "number_of_slices_of_image_side": 50,
}

KIUT_IMPORT_PARAMS: dict[str, str | list[str]] = {
    "terc": "2212011",
    "layers": ["przewod_cieplowniczy", "przewod_gazowy"],
}

CEEB_CONFIG: dict[str, str] = {
    "file_path": get_resources(f"{ResourcesSubDirectory.CEEB}/{CEEB_MOCK_FILE}"),
    "tmp_table_schema": "tmp",
}
