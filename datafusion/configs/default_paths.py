from pathlib import Path

from datafusion import ROOT_DIR

_JSONS_PATH: Path = ROOT_DIR / "datafusion" / "jsons"
_CONFIG_INI_PATH: Path = ROOT_DIR / "config.ini"


def get_jsons_path() -> Path:
    return _JSONS_PATH


def get_config_ini_path() -> Path:
    return _CONFIG_INI_PATH
