import os

from pydantic import BaseModel, field_validator


class CEEBConfig(BaseModel):
    """
    Configuration model for CEEB application file paths and schema.

    Attributes:
        terc (str): Terc code used in import statements
        ceeb_devices_file_path (str): Path to the CSV file containing CEEB device data.
            This file path is validated to ensure it exists and has a .csv extension.
        ceeb_class_file_path (str): Path to the CSV file containing CEEB class data.
            This file path is also validated to ensure it exists and has a .csv extension.
        tmp_table_schema (str): Temporary table schema name used in the application.

    Methods:
        check_file_exists_and_is_csv (classmethod): Validates that specified file paths
            for CEEB device and class files exist on disk and have a .csv extension.
    """

    terc: str
    ceeb_devices_file_path: str
    ceeb_class_file_path: str
    tmp_table_schema: str

    @classmethod
    @field_validator("ceeb_devices_file_path", "ceeb_class_file_path")
    def check_file_exists_and_is_csv(cls, path: str) -> str:
        """
        Validates that the file exists at the given path and has a .csv extension.

        Args:
            path (str): The file path to validate.

        Returns:
            str: The validated file path.

        Raises:
            ValueError: If the file does not exist or does not have a .csv extension.
        """
        if not os.path.isfile(path):
            raise ValueError(f"File '{path}' does not exist.")
        if not path.endswith(".csv"):
            raise ValueError(f"File '{path}' must have a .csv extension.")
        return path
