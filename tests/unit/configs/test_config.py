"""Tests for the top-level Config composition and loading."""

import pytest

from datafusion.configs.config import Config, ConfigError
from tests.mock_configs import (
    ADDRESS_CONFIG,
    BDOT_CONFIG,
    BORDER_CONFIG,
    CEEB_CONFIG,
    KIUT_CONFIG,
    MERGE_CONFIG,
    POSTPROCESSING_CONFIG,
    PVGIS_CONFIG,
)


def _base_config_dict() -> dict:
    return {
        "global": {
            "terc": "1111111",
            "tmp_table_schema": "tmp_global",
            "output_folder": "output/global",
            "input_folder": "input/global",
        },
        "bdot": dict(BDOT_CONFIG),
        "kiut": dict(KIUT_CONFIG),
        "borders": dict(BORDER_CONFIG),
        "ceeb": dict(CEEB_CONFIG),
        "address": dict(ADDRESS_CONFIG),
        "pvgis": dict(PVGIS_CONFIG),
        "merge_config": dict(MERGE_CONFIG),
        "postprocessing": dict(POSTPROCESSING_CONFIG),
    }


def test_from_dict_uses_section_precedence_and_builds_config() -> None:
    """Test that section values take precedence over global values."""
    config_dict = _base_config_dict()
    config_dict["bdot"]["terc"] = "9999999"
    config_dict["bdot"]["tmp_table_schema"] = "local_schema"

    config = Config.from_dict(config_dict, validate_files=False)

    assert isinstance(config, Config)
    assert config.bdot.terc == "9999999"
    assert config.bdot.tmp_table_schema == "local_schema"
    assert config.address.terc == "0201011"
    assert config.merge_config.output_path is not None
    assert config.merge_config.output_path.name == "global"


def test_from_dict_propagates_avg_flat_to_heat_source_analysis_params() -> None:
    """Test that avg_flat propagates to heat source analysis params."""
    config_dict = _base_config_dict()
    config_dict["merge_config"]["avg_flat"] = 60.0

    config = Config.from_dict(config_dict, validate_files=False)

    assert config.merge_config.avg_flat == 60.0
    assert config.merge_config.heat_source_analysis_params.avg_apartment_area == 60.0


def test_from_dict_propagates_legacy_trash_treshold_to_heat_source_analysis_params() -> None:
    """Test that the legacy trash_treshold propagates to heat source analysis params."""
    config_dict = _base_config_dict()
    config_dict["merge_config"]["trash_treshold"] = 0.4

    config = Config.from_dict(config_dict, validate_files=False)

    assert config.merge_config.trash_threshold == 0.4
    assert config.merge_config.heat_source_analysis_params.trash_threshold == 0.4


def test_from_dict_reads_heat_source_analysis_params_nested_in_joining_params() -> None:
    """Test that nested heat source analysis params are read from joining params."""
    config_dict = _base_config_dict()
    config_dict["merge_config"]["joining_params"]["heat_source_analysis_params"] = {"trash_threshold": 0.35}

    config = Config.from_dict(config_dict, validate_files=False)

    assert config.merge_config.heat_source_analysis_params.trash_threshold == 0.35


def test_from_dict_rejects_unknown_fields() -> None:
    """Test that unknown config fields raise ConfigError."""
    config_dict = _base_config_dict()
    config_dict["bdot"]["unknown_key"] = "boom"

    with pytest.raises(ConfigError, match="Config validation failed"):
        Config.from_dict(config_dict, validate_files=False)


def test_from_file_invalid_extension(tmp_path) -> None:
    """Test that loading a file with an invalid extension raises ConfigError."""
    invalid = tmp_path / "config.txt"
    invalid.write_text("x", encoding="utf-8")

    with pytest.raises(ConfigError, match="expected extensions"):
        Config.from_file(invalid)


def test_from_yml_include_missing_file_raises(tmp_path) -> None:
    """Test that a missing !include file raises ConfigError."""
    config_file = tmp_path / "config.yml"
    config_file.write_text("global: !include missing.yml\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="Included file not found"):
        Config.from_yml(config_file)


def test_from_json_invalid_syntax_raises(tmp_path) -> None:
    """Test that invalid JSON syntax raises ConfigError."""
    config_file = tmp_path / "config.json"
    config_file.write_text('{"global": ', encoding="utf-8")

    with pytest.raises(ConfigError, match="Error parsing JSON file"):
        Config.from_json(config_file)
