import os
from pathlib import Path

from pydantic import BaseModel, field_validator


class GlobalConfig(BaseModel):
    """
    Global configuration containing shared settings across all modules.

    Attributes:
        terc (str): TERC (Territorial Electronic Register of Territorial Units)
                   number - identification code of territorial unit in Poland
        output_folder (Path): Unified output folder for all modules
    """

    terc: str
    output_folder: Path = Path(os.environ.get("LOCAL_OUTPUT_DIR", "output"))
    input_folder: Path = Path(os.environ.get("LOCAL_INPUT_DIR", "input"))

    @field_validator("output_folder", mode="before")
    @classmethod
    def validate_output_folder(cls, value: str | Path) -> Path:
        """Convert string to Path if necessary."""
        if isinstance(value, str):
            return Path(value)
        return value
