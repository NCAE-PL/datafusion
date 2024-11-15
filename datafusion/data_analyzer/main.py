import logging
import os
import warnings

import rpy2.robjects as ro
from rpy2.robjects import pandas2ri

from datafusion.data_analyzer.structures import (
    DataAnalyzerInputStructure,
    DataAnalyzerResult,
    RScriptsFunctionNames,
)

SCRIPT_SOURCES_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "sources"
)
MAIN_R_SCRIPT_NAME = "One_big_script.R"

_logger = logging.getLogger(__name__)


def prepare_r_environment() -> str:
    """Sets the working directory for R scripts and loads the specified R script.

    Returns:
        str: The contents of the R script loaded from the specified directory.

    Raises:
        FileNotFoundError: If the main R script does not exist.
    """
    ro.r(f'setwd("{SCRIPT_SOURCES_PATH}")')
    main_script_path = os.path.join(SCRIPT_SOURCES_PATH, MAIN_R_SCRIPT_NAME)
    with open(main_script_path, "r") as rfile:
        return rfile.read()


def execute_r_function(
    function_name: str, input_structure: DataAnalyzerInputStructure
) -> DataAnalyzerResult:
    """
    Executes an R function within the R environment and returns the result.

    This function takes the name of an R function and an input structure,
    executes the R function using the input structure, and processes the
    result into a `DataAnalyzerResult` object.

    Args:
        function_name (str): The name of the R function to execute.
        input_structure (DataAnalyzerInputStructure): The input data structure
                                                      to pass to the R function.

    Returns:
        DataAnalyzerResult: The result of the R function execution, wrapped in
                             a `DataAnalyzerResult` object.
    """
    _logger.debug(f" Execution R function named: {function_name}")
    calculation = ro.globalenv[function_name]
    result = calculation(**input_structure.as_dict)
    result = {
        name: pandas2ri.rpy2py(df) for name, df in zip(result.names, list(result))
    }
    _logger.debug(f" Function {function_name} has been executed")
    return DataAnalyzerResult(**result)


def execute_r_config_validation(function_name: str) -> None:
    """
    Executes an R function for configuration validation.

    This function takes the name of an R function, executes it within the R
    environment, and logs the execution for configuration validation purposes.

    Args:
        function_name (str): The name of the R function to execute.
    """
    _logger.debug(f" Execution R function named: {function_name}")
    ro.globalenv[function_name]()
    _logger.debug(f" Function {function_name} has been executed")


def execute_r_calculation(
    input_structure: DataAnalyzerInputStructure,
) -> DataAnalyzerResult:
    """
    Executes an R-based calculation using the provided input structure.

    This function sets up the R environment, runs configuration validation,
    and then executes an R function for data merging, returning the results.

    Args:
        input_structure (DataAnalyzerInputStructure): The input data structure to be used by the R function.

    Returns:
        DataAnalyzerResult: The result of the R function execution, wrapped in a DataAnalyzerResult object.
    """
    _logger.info(" Execution of R calculation has been started ...")
    warnings.filterwarnings("ignore", category=UserWarning)
    pandas2ri.activate()
    r_code = prepare_r_environment()
    ro.r(r_code)
    _logger.debug(" R environment has been setup.")
    execute_r_config_validation(RScriptsFunctionNames.config_yml_validation)
    output = execute_r_function(RScriptsFunctionNames.run_merging_data, input_structure)
    _logger.info(" Execution has been done. Returning the results ...")
    return output
