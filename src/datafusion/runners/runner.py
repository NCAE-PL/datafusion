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
    """Define the common interface for configured data-processing runners."""

    def __init__(
        self,
        config: ConfigT,
        engine: Engine,
    ) -> None:
        """Initialize a runner.

        Args:
            config: Configuration used by the concrete runner.
            engine: SQLAlchemy engine used by the concrete runner.
        """
        self.config: ConfigT = config
        self.engine = engine

    @abstractmethod
    def run(self) -> bool | None:
        """Execute the runner-specific workflow.

        Returns:
            A completion indicator when the concrete runner exposes one; otherwise, ``None``.

        Raises:
            NotImplementedError: If a concrete subclass does not implement the method.
        """
        pass
