from dataclasses import asdict, dataclass
from enum import StrEnum, auto

import pandas as pd


class RScriptsFunctionNames(StrEnum):
    """
    Enum class for storing the names of R scripts functions.

    This class provides named constants for R script functions that will
    be used in the execution of R calculations.

    Attributes:
        config_yml_validation (str): Function name for the YAML validation process in R.
        run_merging_data (str): Function name for the data merging process in R.
    """

    config_yml_validation = auto()
    run_merging_data = auto()


@dataclass
class DataAnalyzerResult:
    """
    Data structure to hold the result of the data analysis.

    This class holds the results of an R-based data analysis, specifically
    the merged data. It provides a property to access the result as a dictionary.

    Attributes:
        merged_bdot_ceeb (pd.DataFrame): The merged DataFrame containing the processed data.
    """

    merged_bdot_ceeb: pd.DataFrame

    @property
    def as_dict(self) -> dict[str, pd.DataFrame]:
        """
        Converts the DataAnalyzerResult instance into a dictionary.

        Returns:
            dict: A dictionary representation of the DataAnalyzerResult with the
                DataFrame stored in the merged_bdot_ceeb attribute.
        """
        return asdict(self)


@dataclass
class DataAnalyzerInputStructure:
    """
    Data structure to hold the input data for the analysis.

    This class holds the input data necessary for the R-based calculations,
    including data about CEEB classes, devices, and building reports. It provides
    a property to access the input data as a dictionary.

    Attributes:
        ceeb_classes (pd.DataFrame): DataFrame containing information about CEEB classes.
        ceeb_devices (pd.DataFrame): DataFrame containing information about CEEB devices.
        buildings_report (pd.DataFrame): DataFrame containing the buildings report.
    """

    ceeb_classes: pd.DataFrame
    ceeb_devices: pd.DataFrame
    buildings_report: pd.DataFrame

    @property
    def as_dict(self) -> dict[str, pd.DataFrame]:
        """
        Converts the DataAnalyzerInputStructure instance into a dictionary.

        Returns:
            dict: A dictionary representation of the DataAnalyzerInputStructure
                  with DataFrames for each of the input attributes (ceeb_classes,
                  ceeb_devices, buildings_report).
        """
        return asdict(self)
