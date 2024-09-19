import configparser
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Self

from datafusion import ROOT_DIR
from datafusion.configs.bdot_config import BDOTConfig


class ConfigManagerMeta(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            instance = super().__call__(*args, **kwargs)
            cls._instances[cls] = instance
        return cls._instances[cls]


@dataclass(frozen=True)
class ConfigManager(metaclass=ConfigManagerMeta):
    bdot: BDOTConfig

    @classmethod
    def from_config_ini(cls, path: Path) -> Self:
        config = configparser.ConfigParser()
        config.read(path)
        bdot_config = BDOTConfig(**config["bdot"])
        return cls(bdot_config)


config_manager: Final = ConfigManager.from_config_ini(ROOT_DIR / "config.ini")
