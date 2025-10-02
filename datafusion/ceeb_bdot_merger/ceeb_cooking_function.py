from __future__ import annotations

import logging
from typing import Iterable, List

import pandas as pd

from datafusion.configs.merge_config import BdotParams, CeebParams

_logger = logging.getLogger(__name__)

# Constants
DEFAULT_BOOL_VALUE = "Tak"
DEFAULT_DEVICE_COUNT = 1
FILL_VALUE = 0


def standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names by replacing spaces with underscores.

    Args:
        df: DataFrame to standardize

    Returns:
        DataFrame with standardized column names
    """
    df = df.copy()
    df.columns = [str(col).replace(" ", "_") for col in df.columns]
    return df


def _ensure_columns(df: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    """Ensure that specified columns exist in the dataframe, adding them as NA if missing.

    Args:
        df: The dataframe to check
        columns: Column names that should exist

    Returns:
        DataFrame with all specified columns present
    """
    df = df.copy()
    missing_cols = [c for c in columns if c not in df.columns]
    if missing_cols:
        df[missing_cols] = pd.NA
    return df


class CeebCleaner:
    """CEEB cleaning function.

    Makes some basic cleaning in CEEB data by renaming address columns and filtering
    out rows with missing data in specified columns.

    New names for address should come from building data.
    """

    def __init__(
        self,
        numer_addr: str,
        street_addr: str,
        new_numer_addr: str,
        new_street_addr: str,
        na_filter_col: Iterable[str],
        log_file: bool = False,
    ):
        """Initialize the CEEB cleaner.

        Args:
            numer_addr: Column name that points to the number in address
            street_addr: Column name that points to the street name
            new_numer_addr: New name for the number in address
            new_street_addr: New name for street name
            na_filter_col: Names of the columns where missing data filter should be applied
            log_file: Whether to print more information in logs
        """
        self.numer_addr = numer_addr
        self.street_addr = street_addr
        self.new_numer_addr = new_numer_addr
        self.new_street_addr = new_street_addr
        self.na_filter_col = list(na_filter_col)
        self.log_file = log_file

    def clean(self, data: pd.DataFrame) -> pd.DataFrame:
        """Clean CEEB data by renaming columns and filtering missing data.

        Args:
            data: DataFrame, klasy or urzadzenia (CEEB reports)

        Returns:
            Cleaned DataFrame with renamed columns and filtered missing data
        """
        df = standardize_column_names(data)
        df.rename(
            columns={
                self.numer_addr: self.new_numer_addr,
                self.street_addr: self.new_street_addr,
            },
            inplace=True,
            errors="ignore",
        )
        initial_rows = len(df)
        if self.na_filter_col:
            df.dropna(subset=self.na_filter_col, inplace=True)
        if self.log_file:
            final_rows = len(df)
            _logger.info(
                f"Number of deleted rows due to missing data is: {initial_rows - final_rows}"
            )
        return df


class KlasyCreator:
    """Change klasy data frame from long to wide format.

    In terms of devices, urzadzenia table has wide data format. This class transforms
    the long format klasy data to wide format for merging with device data.

    Missing values, which appear after data transformation, are replaced by zero.
    """

    def __init__(self, summary_var: List[str], device_class: str):
        """Initialize the klasy creator.

        Args:
            summary_var: Names of columns which identify building, type of declaration and class of device
            device_class: Column name that points to device class
        """
        self.summary_var = summary_var
        self.device_class = device_class

    def create(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create wide format DataFrame from long format klasy data.

        Args:
            data: DataFrame, klasy - CEEB report

        Returns:
            DataFrame in wide format with device classes as columns
        """
        res_df = data[self.summary_var].copy().dropna()
        res_df = res_df.groupby(self.summary_var).size().reset_index(name="n")
        id_vars = [v for v in self.summary_var if v != self.device_class]
        if not id_vars:
            return res_df.pivot_table(
                columns=self.device_class, values="n", fill_value=0
            ).reset_index()
        pivoted = res_df.pivot_table(
            index=id_vars, columns=self.device_class, values="n", fill_value=0
        ).reset_index()
        pivoted.columns.name = None
        return pivoted


class CeebMerger:
    """CEEB merging data condition on value.

    Allows merging CEEB tables, depending on value in a given column. Merging tables
    can occur only when in urzadzenia table in target column is given value.
    This is because the classes are applied only to specific devices.

    After merging data, missing values in columns which refer to devices class are replaced by zero.
    """

    def __init__(
        self, by_cols: List[str], kociol_filter: Iterable[str], col_kociol: str
    ):
        """Initialize the CEEB merger.

        Args:
            by_cols: Names of columns that should be used in merging tables
            kociol_filter: Values that will be checked in col_kociol
            col_kociol: Name of the column in which the condition will be checked
        """
        self.by_cols = by_cols
        self.kociol_filter = set(kociol_filter)  # Use set for O(1) lookup
        self.col_kociol = col_kociol

    def merge(self, urzadzenia: pd.DataFrame, klasy: pd.DataFrame) -> pd.DataFrame:
        """Merge urzadzenia and klasy DataFrames based on device type conditions.

        Args:
            urzadzenia: DataFrame, urzadzenia - CEEB report
            klasy: DataFrame, klasy - CEEB report

        Returns:
            Merged DataFrame with device classes applied only to specific devices
        """
        devices_df = _ensure_columns(urzadzenia, self.by_cols)
        kl = _ensure_columns(klasy, self.by_cols)
        zero_cols = [c for c in kl.columns if c not in self.by_cols]

        # Create mask once for better performance
        kociol_mask = devices_df[self.col_kociol].isin(self.kociol_filter)
        with_k = devices_df[kociol_mask]
        without_k = devices_df[~kociol_mask]

        merged = with_k.merge(kl, on=self.by_cols, how="left")
        res = pd.concat([merged, without_k], ignore_index=True)
        res[zero_cols] = res[zero_cols].fillna(FILL_VALUE)
        return standardize_column_names(res)


class DeviceImputer:
    """Making imputation and correction in number of devices.

    CEEB report has two columns related to number of devices. They need some
    cleaning due to missing values or illogical values.

    CEEB report has two columns related to number of devices - installed and in use.
    It is possible that in one column will be missing value or in use has higher value than installed.
    If missing, then value from other variable is imputed. If in use has higher value than
    based on target_value argument, installed are increased to in use or in use is decreased to
    installed number of devices.
    """

    def __init__(
        self, device_count: str, using_device: str, cwu: str, co: str, target_value: str
    ):
        """Initialize the device imputer.

        Args:
            device_count: Column name that points to number of devices
            using_device: Column name that points to devices in use
            cwu: Column name that points to cwu status
            co: Column name that points to co status
            target_value: device_count or using_device, which value should be taken when
                         using_device is greater than device_count (increase device_count or decrease using_device)
        """
        self.device_count = device_count
        self.using_device = using_device
        self.cwu = cwu
        self.co = co
        self.target_value = target_value

    def impute(self, data: pd.DataFrame) -> pd.DataFrame:
        """Impute and correct number of devices in the merged CEEB reports.

        Args:
            data: DataFrame, merged ceeb's reports

        Returns:
            DataFrame with imputed and corrected device numbers
        """
        df = _ensure_columns(
            data, [self.device_count, self.using_device, self.cwu, self.co]
        )

        # Convert to numeric once
        df[self.device_count] = pd.to_numeric(df[self.device_count], errors="coerce")
        df[self.using_device] = pd.to_numeric(df[self.using_device], errors="coerce")

        # Handle different types of missing values
        self._handle_missing_device_counts(df)
        self._handle_missing_boolean_values(df)
        self._handle_inconsistent_counts(df)

        return df

    def _handle_missing_device_counts(self, df: pd.DataFrame) -> None:
        """Handle missing values in device count columns."""
        # Both missing - set to default
        mask_both_na = df[self.device_count].isna() & df[self.using_device].isna()
        df.loc[mask_both_na, self.device_count] = DEFAULT_DEVICE_COUNT

        # Cross-fill missing values
        df[self.using_device] = df[self.using_device].fillna(df[self.device_count])
        df[self.device_count] = df[self.device_count].fillna(df[self.using_device])

        # Both zero - set to default
        mask_both_zero = (df[self.device_count] == 0) & (df[self.using_device] == 0)
        df.loc[mask_both_zero, self.device_count] = DEFAULT_DEVICE_COUNT

    def _handle_missing_boolean_values(self, df: pd.DataFrame) -> None:
        """Handle missing values in boolean columns."""
        mask_cwu_co_na = df[self.co].isna() & df[self.cwu].isna()
        df.loc[mask_cwu_co_na, self.co] = DEFAULT_BOOL_VALUE

        # Cross-fill boolean columns
        df[self.cwu] = df[self.cwu].fillna(df[self.co])
        df[self.co] = df[self.co].fillna(df[self.cwu])

    def _handle_inconsistent_counts(self, df: pd.DataFrame) -> None:
        """Handle cases where using_device > device_count."""
        mask_using_gt_nmb = df[self.using_device] > df[self.device_count]

        if self.target_value == self.device_count:
            # Decrease using_device to match device_count
            df.loc[mask_using_gt_nmb, self.using_device] = df.loc[
                mask_using_gt_nmb, self.device_count
            ]
        else:
            # Increase device_count to match using_device
            df.loc[mask_using_gt_nmb, self.device_count] = df.loc[
                mask_using_gt_nmb, self.using_device
            ]


class CeebPipeline:
    """Complete pipeline for processing CEEB reports.

    Orchestrates the entire process of cleaning, transforming, merging, and imputing
    CEEB device and class data according to configuration parameters.
    """

    def __init__(
        self, ceeb_params: CeebParams, bdot_params: BdotParams, expanded_logs: bool
    ):
        """Initialize the CEEB pipeline with configuration parameters.

        Args:
            ceeb_params: Configuration parameters for CEEB data processing
            bdot_params: Configuration parameters for BDOT data (address column names)
            expanded_logs: Whether to enable expanded logging
        """
        # build device and class cleaners from config
        new_num = bdot_params.bdot_number_col
        new_str = bdot_params.bdot_street_col
        self.device_cleaner = CeebCleaner(
            numer_addr=ceeb_params.ceeb_number_param,
            street_addr=ceeb_params.ceeb_street_param,
            new_numer_addr=new_num,
            new_street_addr=new_str,
            na_filter_col=ceeb_params.ceeb_important_col,
            log_file=expanded_logs,
        )
        self.class_cleaner = CeebCleaner(
            numer_addr=ceeb_params.ceeb_diverge,
            street_addr=ceeb_params.ceeb_street_param,
            new_numer_addr=new_num,
            new_street_addr=new_str,
            na_filter_col=ceeb_params.ceeb_summary,
            log_file=expanded_logs,
        )
        self.creator = KlasyCreator(
            ceeb_params.ceeb_summary, ceeb_params.ceeb_class_col
        )
        self.merger = CeebMerger(
            ceeb_params.ceeb_merger,
            ceeb_params.ceeb_boiler,
            ceeb_params.ceeb_device_col,
        )
        self.imputer = DeviceImputer(
            device_count=ceeb_params.ceeb_nmb_col,
            using_device=ceeb_params.ceeb_eksp_col,
            cwu=ceeb_params.ceeb_cwu,
            co=ceeb_params.ceeb_co,
            target_value=ceeb_params.ceeb_eksp_col,
        )

    def run(self, devices: pd.DataFrame, classes: pd.DataFrame) -> pd.DataFrame:
        """Run the complete CEEB processing pipeline.

        Args:
            devices: DataFrame containing device data (urzadzenia)
            classes: DataFrame containing class data (klasy)

        Returns:
            Processed and merged DataFrame with imputed device numbers
        """
        d = self.device_cleaner.clean(devices)
        k = self.class_cleaner.clean(classes)
        k = self.creator.create(k)
        merged = self.merger.merge(d, k)
        return self.imputer.impute(merged)
