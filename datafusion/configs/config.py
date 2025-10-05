import json
import logging
from pathlib import Path

import yaml
from pydantic import BaseModel

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.data_analyzer_config import DataAnalyzerConfig
from datafusion.configs.global_config import GlobalConfig
from datafusion.configs.kiut_config import KIUTConfig
from datafusion.configs.merge_config import MergeConfig
from datafusion.configs.pvgis_config import PVGISConfig
from datafusion.configs.report_config import ReportConfig

_logger = logging.getLogger(__name__)


class ConfigException(Exception):
    pass


_ALLOWED_EXTENSION = [".json", ".yml", ".yaml"]


class Config(BaseModel):
    global_config: GlobalConfig
    bdot: BDOTConfig
    kiut: KIUTConfig
    borders: BordersConfig
    ceeb: CEEBConfig
    address: AddressConfig
    report: ReportConfig
    pvgis: PVGISConfig
    data_analyzer: DataAnalyzerConfig
    merge_config: MergeConfig

    @classmethod
    def from_file(cls, path: Path):
        config = None
        if not path.exists or path.suffix not in _ALLOWED_EXTENSION:
            raise ConfigException(
                f"File: {path} does not exist or it is not "
                f"in expected extensions: {_ALLOWED_EXTENSION}"
            )
        if path.suffix == ".json":
            config = cls.from_json(path)
        elif path.suffix in [".yml", ".yaml"]:
            config = cls.from_yml(path)
        return config

    @classmethod
    def from_yml(cls, yml_path: Path):
        try:
            with open(yml_path, "r") as f:
                config = yaml.safe_load(f)

                # Extract global config
                global_config_data = config.pop("global", {})
                global_config = GlobalConfig(**global_config_data)

                # Inject global TERC into sub-configs that need it
                terc = global_config.terc

                # Update configs that use TERC
                if "bdot" in config:
                    config["bdot"]["terc"] = terc
                if "kiut" in config:
                    config["kiut"]["terc"] = terc
                if "ceeb" in config:
                    config["ceeb"]["terc"] = terc
                if "address" in config:
                    config["address"]["terc"] = terc
                if "report" in config:
                    config["report"]["terc"] = terc
                if "data_analyzer" in config:
                    config["data_analyzer"]["terc"] = terc
                if "merge_config" in config:
                    config["merge_config"]["terc"] = terc

                # Add global_config back to the config dict
                config["global_config"] = global_config

                return Config(**config)
        except yaml.YAMLError as e:
            _logger.error("Error parsing YML file: %s %s", yml_path, e)

    @classmethod
    def from_json(cls, json_path: Path):
        try:
            with open(json_path, "r") as f:
                config = json.load(f)

                # Extract global config
                global_config_data = config.pop("global", {})
                global_config = GlobalConfig(**global_config_data)

                # Inject global TERC into sub-configs that need it
                terc = global_config.terc

                # Update configs that use TERC
                if "bdot" in config:
                    config["bdot"]["terc"] = terc
                if "kiut" in config:
                    config["kiut"]["terc"] = terc
                if "ceeb" in config:
                    config["ceeb"]["terc"] = terc
                if "address" in config:
                    config["address"]["terc"] = terc
                if "report" in config:
                    config["report"]["terc"] = terc
                if "data_analyzer" in config:
                    config["data_analyzer"]["terc"] = terc
                if "merge_config" in config:
                    config["merge_config"]["terc"] = terc

                # Add global_config back to the config dict
                config["global_config"] = global_config

                return Config(**config)
        except json.JSONDecodeError as e:
            _logger.error("Error parsing JSON file: %s %s", json_path, e)
