import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

# Helper modules used to reproduce r_to_py/main.py logic
from datafusion.ceeb_bdot_merger.ceeb_cooking_function import CeebPipeline
from datafusion.ceeb_bdot_merger.clean_address_functions import (
    AddressCleaner,
    address_flag_list,
    remove_abb,
)
from datafusion.configs.merge_config import MergeConfig
from datafusion.configs.report_config import ReportConfig
from datafusion.database.db_settings import DBSettings
from datafusion.reporting.reporting import Reporting

_logger = logging.getLogger(__name__)


EXCEL_MAX_ROWS = 1_048_576


class MergeReader:
    def __init__(
        self,
        config: MergeConfig,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        self.config = config
        self.engine = engine
        self.db_settings = db_settings

    def _safe_write_table(self, df: pd.DataFrame, xlsx_path: Path) -> Path:
        if len(df) <= EXCEL_MAX_ROWS:
            df.to_excel(xlsx_path, index=False)
            return xlsx_path
        csv_path = xlsx_path.with_suffix(".csv")
        df.to_csv(csv_path, index=False)
        return csv_path

    def _load_ceeb_dataframe(self, table_name: str) -> pd.DataFrame:
        inspector = inspect(self.engine)
        if table_name not in inspector.get_table_names():
            raise RuntimeError(f"Table '{table_name}' does not exist in the database.")
        query = f"SELECT * FROM {table_name} WHERE terc = '{self.config.terc}'"
        df = pd.read_sql(query, self.engine)
        if df.empty:
            raise RuntimeError(
                f"Table '{table_name}' is empty or no rows for terc='{self.config.terc}'."
            )
        return df

    def _load_buildings_report(self) -> pd.DataFrame:
        report_handler = Reporting(
            config=ReportConfig(terc=self.config.terc, output_path=None),
            db_engine=self.engine,
        )  # lightweight config
        return report_handler.run()

    def _save_result_to_database(self, df: pd.DataFrame, table_name: str) -> None:
        _logger.info("Saving '%s' to database", table_name)
        df = df.copy()
        df["terc"] = self.config.terc
        df.to_sql(
            name=table_name,
            con=self.engine,
            if_exists="replace",
            index=False,
            index_label="id",
        )

    def _save_result_to_excel(self, df: pd.DataFrame, filename: str) -> None:
        if self.config.output_path is None:
            return
        out_path = self.config.output_path / filename
        saved = self._safe_write_table(df, out_path)
        _logger.info("Result saved to %s", saved)

    def run(self) -> None:
        _logger.info("Running MergeReader...")

        # Load inputs from DB
        ceeb_devices = self._load_ceeb_dataframe("ceeb_devices")
        ceeb_classes = self._load_ceeb_dataframe("ceeb_classes")
        buildings_report = self._load_buildings_report()

        # Pull config shortcuts
        ceeb_params = self.config.ceeb_params
        bdot_params = self.config.bdot_params

        expanded_logs = self.config.expanded_logs
        bdot_street_col = bdot_params.bdot_street_col
        bdot_number_col = bdot_params.bdot_number_col

        ceeb_living = ceeb_params.ceeb_living
        ceeb_declare_col = ceeb_params.ceeb_declare_col
        ceeb_eksp_col = ceeb_params.ceeb_eksp_col
        ceeb_nmb_col = ceeb_params.ceeb_nmb_col
        ceeb_lokal_col = ceeb_params.ceeb_lokal_col

        # CEEB pipeline (devices + classes merge and imputation)
        pipeline = CeebPipeline(ceeb_params, bdot_params, expanded_logs)
        ceeb_all = pipeline.run(ceeb_devices, ceeb_classes)

        # Address cleaning
        bdot = buildings_report.copy()
        bdot = remove_abb(data=bdot, street_var=bdot_street_col)
        ceeb_all = remove_abb(data=ceeb_all, street_var=bdot_street_col)
        if "duplication_id" not in ceeb_all.columns:
            ceeb_all["duplication_id"] = pd.NA
            ceeb_all["duplication_id"] = ceeb_all["duplication_id"].astype("Int64")
        flags_list = address_flag_list(
            data=bdot, street_name=bdot_street_col, numer_var=bdot_number_col
        )

        address_cleaner = AddressCleaner(
            data=ceeb_all,
            street_var=bdot_street_col,
            numer_var=bdot_number_col,
            lokal_var=ceeb_lokal_col,
            deklaracja=ceeb_declare_col,
            flags_list=flags_list,
            duplication_id="duplication_id",
            living_indicator=ceeb_living,
            BorA=ceeb_declare_col,
            var_div2=ceeb_nmb_col,
            var_div1=ceeb_eksp_col,
            log_file=expanded_logs,
        )
        clean_ceeb = address_cleaner.clean()

        # TODO: BDOT modification
        # TODO: joining
        # TODO: divice dimension

        # Persist results
        self._save_result_to_database(clean_ceeb, "merged_bdot_ceeb")
        self._save_result_to_excel(clean_ceeb, "merged_bdot_ceeb.xlsx")

        _logger.info("MergeReader done.")
