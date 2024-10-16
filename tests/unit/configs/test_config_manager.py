import configparser
from pathlib import Path

import pytest

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.config_manager import ConfigManager
from datafusion.configs.exceptions import ConfigManagerValidationException
from datafusion.configs.kiut_config import KIUTConfig, KIUTImportParams
from datafusion.configs.teryt_config import TerytConfig
from tests.mock_configs import (
    BDOT_CONFIG,
    BORDER_CONFIG,
    CEEB_CONFIG,
    CEEB_MOCK_FILE,
    KIUT_CONFIG,
    KIUT_IMPORT_PARAMS,
    TERYT_CONFIG,
    ResourcesSubDirectory,
)
from tests.utils import get_resources


@pytest.fixture
def config_manager() -> ConfigManager:
    return ConfigManager(
        bdot=BDOTConfig(**BDOT_CONFIG),
        teryt=TerytConfig(**TERYT_CONFIG),
        border=BordersConfig(**BORDER_CONFIG),
        kiut_config=KIUTConfig(**KIUT_CONFIG),
        kiut_import_params=KIUTImportParams(**KIUT_IMPORT_PARAMS),
        ceeb=CEEBConfig(**CEEB_CONFIG),
    )


def test_config_manager_single_instance(config_manager: ConfigManager) -> None:
    second_instance = ConfigManager(
        bdot=BDOTConfig(
            url="dummy_url",
            nr_powiatu="99",
            nr_wojewodztwa="9999",
            layer_name="dummy_layer_name",
            tmp_table_name="dummy_table_name",
            tmp_table_schema="dummy_table_schema",
            geom_col_name="dummy_geom_col_name",
            source_column_map={"dummy_key": "dummy_value"},
        ),
        ceeb=CEEBConfig(
            file_path=str(
                get_resources(f"{ResourcesSubDirectory.CEEB}/{CEEB_MOCK_FILE}")
            ),
            tmp_table_schema="tmp",
        ),
        teryt=TerytConfig(terc_urzedowy_xml_path=get_resources("kiut/TERC_Urzedowy")),
        border=BordersConfig(
            url="https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries",
            layer_name="A05_Granice_jednostek_ewidencyjnych",
            tmp_table_name="tmp_administative_boundaries",
            wfs_version="1.1.0",
            timeout="600",
            tmp_table_schema="tmp",
        ),
        kiut_config=KIUTConfig(
            number_of_slices_of_image_side=50,
        ),
        kiut_import_params=KIUTImportParams(
            terc="2212011",
        ),
    )

    assert config_manager.bdot.url == second_instance.bdot.url
    assert config_manager.bdot.nr_powiatu == second_instance.bdot.nr_powiatu
    assert config_manager.bdot.nr_wojewodztwa == second_instance.bdot.nr_wojewodztwa
    assert config_manager.bdot.layer_name == second_instance.bdot.layer_name
    assert config_manager.bdot.tmp_table_name == second_instance.bdot.tmp_table_name
    assert config_manager.bdot.tmp_table_schema == second_instance.bdot.tmp_table_schema
    assert config_manager.bdot.geom_col_name == second_instance.bdot.geom_col_name
    assert (
        config_manager.bdot.source_column_map == second_instance.bdot.source_column_map
    )


@pytest.mark.parametrize(
    "path, expected_exception",
    [
        pytest.param(
            Path("dummy_path"),
            "Path: dummy_path does not exist or it is not an 'ini' extension.",
            id="invalid path",
        ),
        pytest.param(
            Path(__file__),
            f"Path: {Path(__file__)} does not exist or it is not an 'ini' extension.",
            id="invalid extension",
        ),
    ],
)
def test_from_config_ini_path(path: Path, expected_exception: str) -> None:
    with pytest.raises(ConfigManagerValidationException) as e_info:
        ConfigManager.from_config_ini(path)
    assert str(e_info.value) == expected_exception


@pytest.mark.parametrize(
    "section_list, expected_exception",
    [
        pytest.param(
            ["invalid_section_name"],
            "Sections defined in config file are invalid: ['invalid_section_name']",
            id="invalid section",
        ),
    ],
)
def test_validate_sections(
    config_manager: ConfigManager, section_list: list[str], expected_exception: str
) -> None:
    config = configparser.ConfigParser()
    for s in section_list:
        config.add_section(s)
        config.set(s, "dummy_option", "dummy_value")
    with pytest.raises(ConfigManagerValidationException) as e_info:
        config_manager._validate_sections(config)
    assert str(e_info.value) == expected_exception
