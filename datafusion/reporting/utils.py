from pathlib import Path

from datafusion import ROOT_DIR

_BUILDING_PARAMETERS_PATH: str = ROOT_DIR / "datafusion" / "reporting" / "building_parameters.xlsx"


def get_building_parameters_path() -> Path:
    return Path(_BUILDING_PARAMETERS_PATH)
