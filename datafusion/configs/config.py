import logging
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.kiut_config import KIUTConfig
from datafusion.configs.pvgis_config import PVGISConfig
from datafusion.configs.report_config import ReportConfig
from datafusion.configs.teryt_config import TerytConfig

_logger = logging.getLogger(__name__)


class Config(BaseModel):
    bdot: BDOTConfig
    teryt: TerytConfig
    kiut: KIUTConfig
    borders: BordersConfig
    ceeb: CEEBConfig
    address: AddressConfig
    report: ReportConfig
    pvgis: PVGISConfig

    @classmethod
    def from_yml(cls, yml_path: Path) -> Self:
        if not yml_path.exists():
            raise FileNotFoundError(f"Error: {yml_path} does not exist")
        if yml_path.suffix != ".yml":
            raise ValueError(f"Path {yml_path} is not a yml file")
        try:
            with open(yml_path, "r") as f:
                config = yaml.safe_load(f)
                return Config(**config)
        except yaml.YAMLError as e:
            _logger.error("Error parsing YML file: %s %s", yml_path, e)
