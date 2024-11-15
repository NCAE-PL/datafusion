import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from datafusion.data_analyzer.structures import (
    DataAnalyzerInputStructure,
    DataAnalyzerResult,
    RScriptsFunctionNames,
)


@pytest.mark.parametrize(
    "function_name, expected_name",
    [
        (RScriptsFunctionNames.config_yml_validation, "config_yml_validation"),
        (RScriptsFunctionNames.run_merging_data, "run_merging_data"),
    ],
)
def test_rscripts_function_names(
    function_name: RScriptsFunctionNames, expected_name: str
) -> None:
    assert function_name.value == expected_name


def test_input_structure_as_dict_returns_dict_with_dataframe_values() -> None:
    input_structure = DataAnalyzerInputStructure(
        ceeb_classes=pd.DataFrame(),
        ceeb_devices=pd.DataFrame(),
        buildings_report=pd.DataFrame(),
    )

    expected_dict = {
        "ceeb_classes": pd.DataFrame(),
        "ceeb_devices": pd.DataFrame(),
        "buildings_report": pd.DataFrame(),
    }

    assert isinstance(input_structure.as_dict, dict)
    for key, value in input_structure.as_dict.items():
        assert key in expected_dict
        assert_frame_equal(value, expected_dict[key])


def test_result_structure_as_dict_returns_dict_with_dataframe_values() -> None:
    input_structure = DataAnalyzerResult(
        merged_bdot_ceeb=pd.DataFrame(),
    )

    assert isinstance(input_structure.as_dict, dict)
    assert "merged_bdot_ceeb" in input_structure.as_dict
    assert_frame_equal(pd.DataFrame(), input_structure.as_dict["merged_bdot_ceeb"])
