"""Define the global configuration model with settings shared across modules."""

from pathlib import Path

from pydantic import BaseModel


class GlobalConfig(BaseModel):
    """Global configuration containing shared settings across all modules.

    Attributes:
        terc (str): TERC (Territorial Electronic Register of Territorial Units)
                   number - identification code of territorial unit in Poland
        tmp_table_schema (str): Default schema for temporary database tables.
        output_folder (Path): Unified output folder for all modules.
        input_folder (Path): Unified input folder for all modules.
    """

    terc: str
    tmp_table_schema: str = "tmp"
    output_folder: Path = Path("output")
    input_folder: Path = Path("input")

    model_config = {"extra": "forbid"}
