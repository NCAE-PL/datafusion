from unittest.mock import MagicMock, mock_open, patch

import pandas as pd
import pytest
import rpy2.robjects as ro

from datafusion.data_analyzer.main import (
    execute_r_calculation,
    execute_r_config_validation,
    execute_r_function,
    prepare_r_environment,
)
from datafusion.data_analyzer.structures import (
    DataAnalyzerInputStructure,
    DataAnalyzerResult,
    RScriptsFunctionNames,
)


def test_prepare_r_environment() -> None:
    mock_script_sources_path = "/mock/path/to/sources"
    mock_file_content = "mock R script content"
    with (
        patch("os.path.join", side_effect=lambda *args: "/".join(args)) as mock_os_path,
        patch("os.path.abspath", return_value="/mock/path/to"),
        patch(
            "builtins.open", mock_open(read_data=mock_file_content)
        ) as mock_open_file,
        patch("rpy2.robjects.r") as mock_r,
        patch(
            "datafusion.data_analyzer.main.SCRIPT_SOURCES_PATH",
            mock_script_sources_path,
        ),
    ):

        result = prepare_r_environment()

        mock_r.assert_called_once_with(f'setwd("{mock_script_sources_path}")')
        mock_open_file.assert_called_once_with(
            f"{mock_script_sources_path}/One_big_script.R", "r"
        )
        assert result == mock_file_content
        mock_os_path.assert_called_once_with(
            mock_script_sources_path, "One_big_script.R"
        )


@pytest.mark.parametrize("function_name", ["", "name_of_func", "validation", "config"])
def test_execute_r_config_validation_empty_function_name(function_name: str) -> None:
    with (
        patch("datafusion.data_analyzer.main._logger") as mock_logger,
        patch("rpy2.robjects.globalenv") as mock_globalenv,
    ):
        execute_r_config_validation(function_name)

        mock_logger.debug.assert_any_call(
            f" Execution R function named: {function_name}"
        )
        mock_logger.debug.assert_any_call(
            f" Function {function_name} has been executed"
        )
        mock_globalenv.__getitem__.assert_called_once_with(function_name)
        mock_globalenv.__getitem__().assert_called_once()


def test_execute_r_config_validation_happy_path() -> None:
    r_code = prepare_r_environment()
    ro.r(r_code)
    execute_r_config_validation(RScriptsFunctionNames.config_yml_validation)


def test_execute_r_function_empty_input_structure() -> None:
    function_name = "test_function"
    input_structure = DataAnalyzerInputStructure(
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(),
    )
    with (
        patch("rpy2.robjects.globalenv") as mock_globalenv,
        patch("rpy2.robjects.pandas2ri.rpy2py") as mock_rpy2py,
        patch("datafusion.data_analyzer.main._logger") as mock_logger,
    ):

        mock_calculation = MagicMock()
        mock_globalenv.__getitem__.return_value = mock_calculation
        mock_result = MagicMock(names=["merged_bdot_ceeb"])
        mock_result.__iter__.return_value = [pd.DataFrame()]
        mock_calculation.return_value = mock_result
        mock_rpy2py.side_effect = lambda x: x

        result = execute_r_function(function_name, input_structure)

        mock_logger.debug.assert_any_call(
            f" Execution R function named: {function_name}"
        )
        mock_logger.debug.assert_any_call(
            f" Function {function_name} has been executed"
        )
        mock_globalenv.__getitem__.assert_called_once_with(function_name)
        assert isinstance(result, DataAnalyzerResult)


def test_execute_r_calculation_with_non_empty_dataframes() -> None:
    mock_input_structure = DataAnalyzerInputStructure(
        pd.DataFrame({"A": [1, 2, 3]}),
        pd.DataFrame({"B": [4, 5, 6]}),
        pd.DataFrame({"C": [7, 8, 9]}),
    )
    mock_output = DataAnalyzerResult(merged_bdot_ceeb=pd.DataFrame({"D": [10, 11, 12]}))

    with (
        patch(
            "datafusion.data_analyzer.main.warnings.filterwarnings"
        ) as mock_filterwarnings,
        patch("datafusion.data_analyzer.main.pandas2ri.activate") as mock_activate,
        patch(
            "datafusion.data_analyzer.main.prepare_r_environment"
        ) as mock_prepare_env,
        patch("datafusion.data_analyzer.main.ro.r") as mock_r,
        patch(
            "datafusion.data_analyzer.main.execute_r_config_validation"
        ) as mock_execute_config,
        patch(
            "datafusion.data_analyzer.main.execute_r_function", return_value=mock_output
        ) as mock_execute_function,
        patch("datafusion.data_analyzer.main._logger") as mock_logger,
    ):

        result = execute_r_calculation(mock_input_structure)

        mock_filterwarnings.assert_called_once_with("ignore", category=UserWarning)
        mock_activate.assert_called_once()
        mock_prepare_env.assert_called_once()
        mock_r.assert_called_once_with(mock_prepare_env.return_value)
        mock_execute_config.assert_called_once_with(
            RScriptsFunctionNames.config_yml_validation
        )
        mock_execute_function.assert_called_once_with(
            RScriptsFunctionNames.run_merging_data, mock_input_structure
        )
        mock_logger.info.assert_any_call(
            " Execution of R calculation has been started ..."
        )
        mock_logger.info.assert_any_call(
            " Execution has been done. Returning the results ..."
        )
        mock_logger.debug.assert_called_once_with(" R environment has been setup.")

        assert result == mock_output
