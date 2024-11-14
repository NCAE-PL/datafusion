from abc import ABC, abstractmethod

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.kiut_config import KIUTConfig

CONFIG = BDOTConfig | CEEBConfig | KIUTConfig | BordersConfig


class Runner(ABC):
    def __init__(
        self,
        config: CONFIG,
        session: Session,
        engine: Engine,
    ) -> None:
        self.config = config
        self.session = session
        self.engine = engine

    @abstractmethod
    def run(self) -> None:
        pass
