"""Merge CEEB heating data with BDOT buildings for one territorial unit."""

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from datafusion.ceeb_bdot_merger.address_flag_list import address_flag_list
from datafusion.ceeb_bdot_merger.bdot_modification_functions import (
    BdotModificationPipeline,
)

# Helper modules used to reproduce r_to_py/main.py logic
from datafusion.ceeb_bdot_merger.ceeb_cooking_function import CeebPipeline
from datafusion.ceeb_bdot_merger.clean_address_functions import (
    AddressCleaner,
    clean_street_name,
)
from datafusion.ceeb_bdot_merger.heat_source_analyzer import HeatSourceAnalyzer
from datafusion.ceeb_bdot_merger.joining_functions import magic_join
from datafusion.configs.global_config import GlobalConfig
from datafusion.configs.merge_config import MergeConfig
from datafusion.constants import (
    TABLE_CEEB_CLASSES,
    TABLE_CEEB_DEVICES,
    TABLE_HEAT_SOURCE_RESULT,
    TABLE_NON_MERGED_BDOT,
    TABLE_PROCESSED_BDOT,
)
from datafusion.database.db_settings import DBSettings
from datafusion.readers.base_reader import Reader
from datafusion.reporting.reporting import Reporting
from datafusion.utils.crud import save_dataframe_to_db

_logger = logging.getLogger(__name__)


EXCEL_MAX_ROWS = 1_048_576


class MergeReader(Reader):
    """Merge CEEB heating data with BDOT buildings for one territorial unit.

    The reader loads CEEB devices and classes plus the BDOT building report,
    validates the address data, and runs the CEEB/BDOT cleaning, merging and
    heat-source analysis pipelines. Processed results are written to the
    database and, when configured, to CSV or Excel outputs.
    """

    def __init__(
        self,
        config: MergeConfig,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        """Initialize the reader.

        Args:
            config: Merge configuration with TERC, pipeline parameters, and output path.
            engine: SQLAlchemy engine used to load inputs and persist results.
            db_settings: Database settings used by downstream pipeline stages.
        """
        self.config = config
        self.engine = engine
        self.db_settings = db_settings

    def _safe_write_table(self, df: pd.DataFrame, xlsx_path: Path) -> Path:
        """Write a result table to Excel, falling back to CSV when too large.

        Args:
            df: Result table to persist.
            xlsx_path: Requested Excel output path.

        Returns:
            Path actually written: the Excel path, or a CSV sibling when
                the table exceeds the Excel row limit.
        """
        xlsx_path.parent.mkdir(parents=True, exist_ok=True)
        if len(df) <= EXCEL_MAX_ROWS:
            df.to_excel(xlsx_path, index=False)
            return xlsx_path
        csv_path = xlsx_path.with_suffix(".csv")
        df.to_csv(csv_path, index=False)
        return csv_path

    def _load_ceeb_dataframe(self, table_name: str) -> pd.DataFrame:
        """Load CEEB rows for the configured TERC from the given table.

        Args:
            table_name: Source table to read.

        Returns:
            DataFrame with rows matching the configured TERC.

        Raises:
            RuntimeError: If the table does not exist or has no rows for the TERC.
        """
        inspector = inspect(self.engine)
        if table_name not in inspector.get_table_names():
            raise RuntimeError(f"Table '{table_name}' does not exist in the database.")
        query = f"SELECT * FROM {table_name} WHERE terc = '{self.config.terc}'"
        df = pd.read_sql(query, self.engine)
        if df.empty:
            raise RuntimeError(f"Table '{table_name}' is empty or no rows for terc='{self.config.terc}'.")
        return df

    def _load_buildings_report(self) -> pd.DataFrame:
        """Build the BDOT buildings report for the configured TERC.

        Returns:
            DataFrame with one row per building from the reporting stage.
        """
        report_handler = Reporting(
            config=GlobalConfig(terc=self.config.terc),
            db_engine=self.engine,
        )  # lightweight config
        return report_handler.run()

    def _save_result_to_database(self, df: pd.DataFrame, table_name: str) -> None:
        """Stamp a result table with the TERC and persist it to the database.

        Args:
            df: Result table to persist.
            table_name: Destination table name.
        """
        _logger.info("Saving '%s' to database", table_name)
        df = df.copy()
        df["terc"] = self.config.terc
        save_dataframe_to_db(self.engine, df, table_name)

    def _save_result_to_excel(self, df: pd.DataFrame, filename: str) -> None:
        """Write a result table to the configured output directory, if any.

        Args:
            df: Result table to persist.
            filename: File name within the configured output directory.
        """
        if self.config.output_path is None:
            return
        out_path = self.config.output_path / filename
        saved = self._safe_write_table(df, out_path)
        _logger.info("Result saved to %s", saved)

    def run(self) -> None:
        """Run the merge pipeline for the configured territorial unit.

        Loads the CEEB and BDOT inputs, aborts when address data is unusable,
        then persists the processed buildings, merged records, unmerged
        buildings and heat-source results.

        Raises:
            RuntimeError: If the buildings report has no usable street data,
                or a CEEB input table is missing or empty for the TERC.
        """
        _logger.info("Running MergeReader...")

        # Load inputs from DB
        ceeb_devices = self._load_ceeb_dataframe(TABLE_CEEB_DEVICES)
        ceeb_classes = self._load_ceeb_dataframe(TABLE_CEEB_CLASSES)
        buildings_report = self._load_buildings_report()

        # quality data check for merge process.
        # If prg is empty or downloaded from different area
        # then building_report in ulica (and numer_porzadkowy) will also be empty and
        # merge will be impossible to perform (errors)
        if (
            buildings_report.empty
            or "ulica" not in buildings_report.columns
            or not buildings_report["ulica"].notna().any()
        ):
            _logger.error(
                "\n\nQuality data check failed. There is no data in ulica variable. "
                "Merge procedure cant be performed. Procedure is aborted.\n"
            )
            raise RuntimeError(
                "Quality data check failed. There is no data in ulica variable. "
                "Merge procedure cant be performed. Procedure is aborted."
            )

        # Pull config shortcuts
        ceeb_params = self.config.ceeb_params
        bdot_params = self.config.bdot_params

        expanded_logs = self.config.expanded_logs
        bdot_street_col = bdot_params.bdot_street_col
        bdot_number_col = bdot_params.bdot_number_col

        # CEEB pipeline (devices + classes merge and imputation)
        ceeb_pipeline = CeebPipeline(ceeb_params, bdot_params, expanded_logs)
        ceeb_all = ceeb_pipeline.run(ceeb_devices, ceeb_classes)

        # Address cleaning
        clean_buildings_report = clean_street_name(data=buildings_report, street_column=bdot_street_col)
        if "duplication_id" not in ceeb_all.columns:
            ceeb_all["duplication_id"] = pd.NA
            ceeb_all["duplication_id"] = ceeb_all["duplication_id"].astype("Int64")

        flags_list = address_flag_list(
            data=clean_buildings_report,
            street_name=bdot_street_col,
            house_number_column=bdot_number_col,
        )

        address_cleaner = AddressCleaner(
            data=ceeb_all,
            bdot_params=bdot_params,
            ceeb_params=ceeb_params,
            flags_list=flags_list,
            duplication_id="duplication_id",
            log_file=expanded_logs,
            reference_streets=clean_buildings_report[bdot_street_col].dropna().unique(),
        )
        clean_ceeb = address_cleaner.clean()

        # BDOT modification
        bdot_pipeline = BdotModificationPipeline(
            config=self.config,
        )
        pyszny_bdot = bdot_pipeline.run(clean_buildings_report)
        self._save_result_to_database(pyszny_bdot, TABLE_PROCESSED_BDOT)

        """ Join CEEB data with BDOT """
        merged_ceeb_bdot = magic_join(
            building_data=pyszny_bdot,
            ceeb_data=clean_ceeb,
            address_key="bdot_key",
            number_var=bdot_number_col,
            street_var=bdot_street_col,
            string_param1=self.config.string_param1,
            string_param2=self.config.string_param2,
            threshold1=self.config.threshold1,
            threshold2=self.config.threshold2,
        )

        # Heat source analysis
        heat_analyzer = HeatSourceAnalyzer(self.config.heat_source_analysis_params)
        heat_source_result = heat_analyzer.run(merged_ceeb_bdot["merged_data"])

        # Persist results
        self._save_result_to_database(heat_source_result, TABLE_HEAT_SOURCE_RESULT)
        self._save_result_to_database(merged_ceeb_bdot["unmerged_building_data"], TABLE_NON_MERGED_BDOT)
        # self._save_result_to_excel(pyszny_bdot, f"pyszny_bdot_{self.config.terc}.xlsx")

        _logger.info("MergeReader done.")
