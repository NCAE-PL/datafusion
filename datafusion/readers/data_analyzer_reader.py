import logging

import pandas as pd
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from datafusion.configs.data_analyzer_config import DataAnalyzerConfig
from datafusion.configs.report_config import ReportConfig
from datafusion.data_analyzer.structures import (
    DataAnalyzerInputStructure,
    DataAnalyzerResult,
)
from datafusion.database.db_settings import DBSettings
from datafusion.reporting.reporting import Reporting

_logger = logging.getLogger(__name__)


class DataAnalyzerReaderError(Exception):
    pass


class DataAnalyzerReader:
    """
    A class for reading and processing data from a database for analysis,
    and saving results back to the database.

    This class is responsible for loading data from a database, assembling
    the necessary input structure for analysis, and saving the results back
    to the database. It connects to the database using SQLAlchemy's
    `Session` and `Engine` objects, and uses configuration and settings
    provided during initialization.
    """

    def __init__(
        self,
        config: DataAnalyzerConfig,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        """
        Initializes the DataAnalyzerReader with configuration, database session,
        engine, and settings.

        Args:
            config (DataAnalyzerConfig): The configuration object containing the analysis settings.
            engine (Engine): The SQLAlchemy engine used to connect to the database.
            db_settings (DBSettings): The database settings used to configure connections.
        """
        self.config = config
        self.db_settings = db_settings
        self.engine = engine

    def _load_ceeb_dataframe_from_db(self, table_name: str) -> pd.DataFrame:
        """
        Loads a DataFrame from the database for a given table name, filtered by the 'terc' value
        from the configuration.

        Args:
            table_name (str): The name of the table to load data from.

        Returns:
            pd.DataFrame: A pandas DataFrame containing the data from the specified table.

        Raises:
            DataAnalyzerReaderError: If the table does not exist or if the table is empty.
        """
        inspector = inspect(self.engine)
        if table_name not in inspector.get_table_names():
            raise DataAnalyzerReaderError(
                f"Table '{table_name}' does not exist in the database."
            )

        query = f"SELECT * FROM {table_name} WHERE terc = '{self.config.terc}'"
        df = pd.read_sql(query, self.engine)

        if df.empty:
            raise DataAnalyzerReaderError(
                f"Table '{table_name}' is empty or no matching records found for 'terc' = '{self.config.terc}'."
            )
        return df

    def _load_buildings_report(self) -> pd.DataFrame:
        """
        Loads the buildings report from the database using a `Report` handler.

        Returns:
            pd.DataFrame: A pandas DataFrame containing the buildings report.
        """
        report_config = ReportConfig(terc=self.config.terc)
        report_handler = Reporting(config=report_config, db_engine=self.engine)
        return report_handler.run()

    def load_input_structure_from_df(self) -> DataAnalyzerInputStructure:
        """
        Loads the input data structure for analysis by fetching relevant data
        from the database and assembling it into a `DataAnalyzerInputStructure`.

        Returns:
            DataAnalyzerInputStructure: The input structure containing the data
            required for analysis, including `ceeb_devices`, `ceeb_classes`,
            and `buildings_report` DataFrames.
        """
        ceeb_devices = self._load_ceeb_dataframe_from_db("ceeb_devices")
        ceeb_classes = self._load_ceeb_dataframe_from_db("ceeb_classes")
        buildings_report = self._load_buildings_report()
        return DataAnalyzerInputStructure(
            ceeb_devices=ceeb_devices,
            ceeb_classes=ceeb_classes,
            buildings_report=buildings_report,
        )

    def save_result_to_database(self, output_structure: DataAnalyzerResult) -> None:
        """
        Saves the results of the data analysis to the database.

        Iterates through the DataFrames in the output structure and saves them
        to the corresponding tables in the database, replacing the existing
        tables. Commits the changes to the database after saving the results.

        Args:
            output_structure (DataAnalyzerResult): The results of the data analysis,
            which are to be saved back to the database.

        Raises:
            Exception: If there is an issue with the database connection or saving data.
        """
        _logger.info("Saving results of DataAnalysis to database")
        for table_name, df in output_structure.as_dict.items():
            _logger.info(f"Saving results for {table_name}")
            df["terc"] = self.config.terc
            df.to_sql(
                name=table_name,
                con=self.engine,
                if_exists="replace",
                index=False,
                index_label="id",
            )
        _logger.info("Commiting changes to database")

    def save_result_to_excel(self, output_structure: DataAnalyzerResult) -> None:
        """
        Saves the results of data analysis to an Excel file.

        If an output path is configured, this method saves the 'merged_bdot_ceeb'
        DataFrame from the output structure to an Excel file. It checks if the
        specified output directory exists, and creates it if it does not.

        Args:
            output_structure (DataAnalyzerResult): The structure containing the
                DataFrame 'merged_bdot_ceeb' with the analysis results.
        """
        if self.config.output_path is None:
            return
        _logger.info("Saving results of DataAnalysis to Excel file")
        self.config.output_path.mkdir(parents=True, exist_ok=True)
        output_structure.merged_bdot_ceeb.to_excel(
            self.config.output_path / "merged_bdot_ceeb.xlsx",
            index=False,
            merge_cells=False,
        )
        _logger.info("Results has been saved to given path")
