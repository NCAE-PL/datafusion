"""Import CEEB heating-source data from CSV/Excel files.

This module provides the ``CEEBReader`` class, which reads the configured
CEEB class and device files, validates them against the expected schema,
and stores them in the database.
"""

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.database.db_settings import DBSettings
from datafusion.readers.base_reader import Reader
from datafusion.utils.utils import (
    BOOLEAN_COLUMNS,
    EXPECTED_CEEB_DATA_SCHEMA,
    FALSE_VALUES,
    POSSIBLE_STRING_COLUMNS,
    TRUE_VALUES,
    find_delimiter,
    validate_dataframe_by_schema,
)

_logger = logging.getLogger(__name__)


class CEEBReader(Reader):
    """Read, validate, normalize, and persist configured CEEB class and device files.

    Reads CEEB data from the configured file paths, validates the data
    schema, and saves the data to the database.
    """

    def __init__(
        self,
        config: CEEBConfig,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        """Initialize the CEEB reader.

        Args:
            config: Configuration for CEEB data processing.
            engine: SQLAlchemy engine for connecting to the database.
            db_settings: Database settings for the connection.
        """
        self.config = config
        self.db_settings = db_settings
        self.engine = engine

    def run(self) -> None:
        """Run the CEEB reading process.

        Reads the CEEB class and device files from the configured paths,
        processes them, and saves them to the database.
        """
        _logger.info("Running CEEB reader.")
        self._import_id = self._get_import_id()
        self._run_single_data(self.config.ceeb_class_file_path, "ceeb_classes")
        self._run_single_data(self.config.ceeb_devices_file_path, "ceeb_devices")
        _logger.info("CEEB reader done.")

    def _get_import_id(self) -> int:
        """Get the import id for the current CEEB import session.

        Returns:
            The import id for the current import session.
        """
        _logger.info("Getting meta obj")
        meta_obj = self.get_meta_obj(
            table_name="Ceeb_import_data",
            config=self.config,
            engine=self.engine,
            use_tmp_schema=True,
        )
        return meta_obj.id

    def _run_single_data(self, file_path: str, table_name: str) -> None:
        """Process a single data file and save it to the database.

        Reads a CSV file from the given path, validates its structure
        against the expected schema, adds metadata columns, and saves the
        DataFrame to the corresponding database table.

        Args:
            file_path: Path of the CSV data file to process.
            table_name: Name of the database table where data is saved.

        Raises:
            ValueError: If the DataFrame does not conform to the expected schema.
        """
        _logger.info(f"Running CEEB for {table_name=} ...")
        ceeb_df = self.read_from_file(Path(file_path))
        expected_schema: dict[str, list[str]] = EXPECTED_CEEB_DATA_SCHEMA[table_name]
        validate_dataframe_by_schema(ceeb_df, expected_schema)
        ceeb_df["import_id"] = self._import_id
        ceeb_df["terc"] = self.config.terc
        self._save_dataframe_to_db(ceeb_df, table_name)

    def _save_dataframe_to_db(self, df: pd.DataFrame, table_name: str) -> None:
        """Save a DataFrame to the given database table.

        Args:
            df: DataFrame to save.
            table_name: Name of the table to save data into.
        """
        _logger.info("Saving data to database")
        df.to_sql(
            name=table_name,
            con=self.engine,
            if_exists="replace",
            index=True,
            index_label="id",
        )

    @staticmethod
    def read_from_file(file_path: Path) -> pd.DataFrame:
        """Read a CSV or Excel file into a DataFrame.

        Excel files are read directly; other files are treated as CSV with
        an auto-detected delimiter. Boolean, string, and renamed variant
        columns are normalized to the expected representation.

        Args:
            file_path: Path to the CSV or Excel file to read.

        Returns:
            DataFrame containing the data from the file.
        """
        _logger.info("Reading from file %s", file_path)

        # Check file extension to determine the appropriate reader
        if file_path.suffix.lower() in [".xlsx", ".xls"]:
            data = pd.read_excel(
                file_path,
                true_values=TRUE_VALUES,
                false_values=FALSE_VALUES,
            )
        else:
            # Default to CSV for other file types
            delimiter = find_delimiter(file_path)

            data = pd.read_csv(
                file_path,
                delimiter=delimiter,
                true_values=TRUE_VALUES,
                false_values=FALSE_VALUES,
            )

        # Convert boolean columns explicitly (works for both Excel and CSV inputs)
        for col in BOOLEAN_COLUMNS:
            if col in data.columns:
                data[col] = data[col].astype("boolean")

        # Convert string columns to object type (handles int64 being inferred for numeric strings)
        for col in POSSIBLE_STRING_COLUMNS:
            if col in data.columns and data[col].dtype != "object":
                data[col] = data[col].astype("object")

        # Rename columns with variant names to expected names
        column_renames = {
            "Liczba eksploatowanych źródeł ciepła - suma": "Liczba eksploatowanych źródeł ciepła",
            "Liczba zainstalowanych źródeł ciepła - suma": "Liczba zainstalowanych źródeł ciepła",
        }
        data = data.rename(columns=column_renames)

        _logger.info("File has been read")
        return data
