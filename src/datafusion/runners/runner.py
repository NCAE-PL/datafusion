from abc import ABC, abstractmethod

from sqlalchemy.engine import Engine

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.kiut_config import KIUTConfig
from datafusion.configs.merge_config import MergeConfig
from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.configs.pvgis_config import PVGISConfig

CONFIG = BDOTConfig | CEEBConfig | KIUTConfig | BordersConfig | PVGISConfig | MergeConfig | PostprocessingConfig


class Runner[ConfigT: CONFIG](ABC):
    def __init__(
        self,
        config: ConfigT,
        engine: Engine,
    ) -> None:
        self.config: ConfigT = config
        self.engine = engine

    @abstractmethod
    def run(self) -> bool | None:
        pass
