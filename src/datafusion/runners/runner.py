"""Abstract base class for datafusion runners."""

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
    """Base contract for runners using a source configuration and database engine.

    Args:
        config: Configuration for the runner's dataset or processing step.
        engine: SQLAlchemy engine used for database access.
    """

    def __init__(
        self,
        config: ConfigT,
        engine: Engine,
    ) -> None:
        """Initialize the runner with a configuration and database engine.

        Args:
            config: Configuration for the runner's dataset or processing step.
            engine: SQLAlchemy engine used for database access.
        """
        self.config: ConfigT = config
        self.engine = engine

    @abstractmethod
    def run(self) -> bool | None:
        """Execute the runner's operation.

        Returns:
            An implementation-specific boolean result, or None.
        """
        pass
