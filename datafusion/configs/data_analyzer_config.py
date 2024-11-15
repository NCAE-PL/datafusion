from pathlib import Path

from pydantic import BaseModel


class DataAnalyzerConfig(BaseModel):
    """
    Configuration class for the DataAnalyzer.

    This class stores configuration parameters needed for data analysis.
    It inherits from BaseModel and contains the following attribute:

    Attributes:
        terc (str): A string representing a specific configuration parameter for the DataAnalyzer.
        output_path (Path | None): The path to the output directory in which file will be saved. If not provided,
        file not will be saved locally, just store in the database.
    """

    terc: str
    output_path: Path | None = None
