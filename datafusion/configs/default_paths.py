import os
from pathlib import Path

from datafusion import ROOT_DIR

_CONFIG_YML_PATH: Path = ROOT_DIR / "config.yml"


def get_config_yml_path() -> Path:
    return _CONFIG_YML_PATH


def get_airflow_config_absolute_path() -> Path:
    project_path = os.getenv("DATAFUSION_HOME")
    return Path(project_path) / "datafusion_input" / "configs"
