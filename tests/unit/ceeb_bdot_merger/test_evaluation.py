"""Tests for evaluation."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from datafusion.ceeb_bdot_merger.evaluation import (
    _calculate_synthetic_index_average,
    _calculate_synthetic_index_distance,
    _calculate_synthetic_index_topsis,
    _calculate_synthetic_index_volatility,
    _compute_gini_placeholder,
    miernik_syntetyczny,
    prep_to_evaluation,
)
from datafusion.ceeb_bdot_merger.exceptions import ValidationError


def test_synthetic_index_methods_return_one_score_per_row() -> None:
    """Test synthetic index methods return one score per row."""
    data = np.array([[1.0, 10.0], [2.0, 20.0], [3.0, 30.0]])

    for method in (
        _calculate_synthetic_index_average,
        _calculate_synthetic_index_volatility,
        _calculate_synthetic_index_distance,
        _calculate_synthetic_index_topsis,
    ):
        result = method(data)
        assert result.shape == (3,)
        assert np.isfinite(result).all()


def test_compute_gini_placeholder_handles_equal_and_unequal_values() -> None:
    """Test compute gini placeholder handles equal and unequal values."""
    assert _compute_gini_placeholder(pd.Series([5, 5, 5])) == pytest.approx(0.0)
    assert _compute_gini_placeholder(pd.Series([0, 0, 10])) > 0.5


def test_miernik_syntetyczny_adds_index_and_classification() -> None:
    """Test miernik syntetyczny adds index and classification."""
    data = pd.DataFrame({"hex": ["a", "b", "c", "d"], "stim": [1.0, 2.0, 3.0, 4.0], "dest": [0.4, 0.3, 0.2, 0.1]})

    result = miernik_syntetyczny(
        data=data,
        var_stymulanta=["stim"],
        var_destymulanta=["dest"],
        classification=True,
        method="average",
    )

    assert "index" in result.columns
    assert "classification" in result.columns
    assert result["index"].is_monotonic_increasing
    assert result["classification"].notna().all()


def test_miernik_syntetyczny_validates_input_and_method() -> None:
    """Test miernik syntetyczny validates input and method."""
    with pytest.raises(ValidationError, match="empty"):
        miernik_syntetyczny(pd.DataFrame(), var_stymulanta=["x"])

    with pytest.raises(ValidationError, match="Missing stimulant"):
        miernik_syntetyczny(pd.DataFrame({"x": [1]}), var_stymulanta=["missing"])

    with pytest.raises(ValidationError, match="Invalid method"):
        miernik_syntetyczny(pd.DataFrame({"x": [1]}), var_stymulanta=["x"], method="bad")


def test_prep_to_evaluation_aggregates_h3_metrics() -> None:
    """Test prep to evaluation aggregates h3 metrics."""
    data = pd.DataFrame(
        {
            "h3": ["8928308280fffff", "8928308280fffff", "8928308281bffff"],
            "heated": [1, 0, 1],
            "area": [100.0, 50.0, 40.0],
            "heat_dist": [0.0, 10.0, 20.0],
        }
    )

    result = prep_to_evaluation(
        data=data,
        heat_ind="heated",
        area="area",
        h3_col="h3",
        heat_dist="heat_dist",
        gini_indicator=True,
    )

    assert set(result.columns) == {"h3", "gini", "heat_connectivity", "neighbor", "alternative_connectivity"}
    assert set(result.iloc[:, 0]) == {"8928308280fffff", "8928308281bffff"}
    assert result[["heat_connectivity", "alternative_connectivity"]].notna().all().all()


def test_prep_to_evaluation_validates_required_columns() -> None:
    """Test prep to evaluation validates required columns."""
    with pytest.raises(ValidationError, match="empty"):
        prep_to_evaluation(
            data=pd.DataFrame(),
            heat_ind="heated",
            area="area",
            h3_col="h3",
            heat_dist="heat_dist",
            gini_indicator=False,
        )

    with pytest.raises(ValidationError, match="Missing required"):
        prep_to_evaluation(
            data=pd.DataFrame({"h3": ["x"]}),
            heat_ind="heated",
            area="area",
            h3_col="h3",
            heat_dist="heat_dist",
            gini_indicator=False,
        )
