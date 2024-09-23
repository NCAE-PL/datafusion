import configparser
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Self

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.default_paths import CONFIG_INI_PATH
from datafusion.configs.exceptions import ConfigManagerValidationException

_DEFAULT_CONFIG_SECTIONS = ["bdot", "kiut", "ceeb", "pvgis"]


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

    def _validate_config_ini_structure(self, config: configparser.ConfigParser) -> None:
        self._validate_config_ini_structure(config)

    @staticmethod
    def _validate_sections(config: configparser.ConfigParser) -> None:
        diff = [s for s in config.sections() if s in _DEFAULT_CONFIG_SECTIONS]
        if diff:
            raise ConfigManagerValidationException(
                f"Sections defined in config file are invalid: {diff}"
            )


config_manager: Final = ConfigManager.from_config_ini(CONFIG_INI_PATH)
