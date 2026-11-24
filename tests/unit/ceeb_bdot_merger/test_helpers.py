"""Tests for helpers."""

from __future__ import annotations

import pandas as pd
import pytest

from datafusion.ceeb_bdot_merger.exceptions import ValidationError
from datafusion.ceeb_bdot_merger.helpers import (
    _create_address_key,
    _optimize_string_columns_to_categorical,
    _to_bool_series,
    _validate_columns_exist,
    _validate_coordinate_system,
    _validate_dataframe_not_empty,
)


def test_to_bool_series_handles_bool_numeric_and_text_values() -> None:
    """Test to bool series handles bool numeric and text values."""
    assert _to_bool_series(pd.Series([True, False])).tolist() == [True, False]
    assert _to_bool_series(pd.Series([1, 0, 2])).tolist() == [True, False, False]
    assert _to_bool_series(pd.Series(["true", "yes", "1", "false", "no"])).tolist() == [
        True,
        True,
        True,
        False,
        False,
    ]


def test_validation_helpers_raise_domain_validation_error() -> None:
    """Test validation helpers raise domain validation error."""
    with pytest.raises(ValidationError, match="empty"):
        _validate_dataframe_not_empty(pd.DataFrame(), "input")

    with pytest.raises(ValidationError, match="missing"):
        _validate_columns_exist(pd.DataFrame({"present": [1]}), ["missing"], context="ctx")

    with pytest.raises(ValidationError, match="Invalid coordinate system"):
        _validate_coordinate_system("")


def test_create_address_key_combines_values_as_strings() -> None:
    """Test create address key combines values as strings."""
    result = _create_address_key(pd.Series(["Main", "Long"]), pd.Series([1, "2A"]))

    assert result.tolist() == ["Main_1", "Long_2A"]


def test_optimize_string_columns_to_categorical_only_converts_low_cardinality_columns() -> None:
    """Test optimize string columns to categorical only converts low cardinality columns."""
    dataframe = pd.DataFrame(
        {
            "low": ["a", "a", "b", "b"],
            "high": ["a", "b", "c", "d"],
            "numeric": [1, 2, 3, 4],
        }
    )

    result = _optimize_string_columns_to_categorical(dataframe, cardinality_threshold=0.75)

    assert str(result["low"].dtype) == "category"
    assert result["high"].dtype == object
    assert result["numeric"].dtype == "int64"
