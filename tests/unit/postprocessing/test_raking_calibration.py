"""Tests for raking calibration."""

import warnings

import pandas as pd
import pytest

from datafusion.postprocessing.helpers.helpers_estimations import raking_calibration


def test_zero_base_weight_infinite_bounds_no_nan() -> None:
    """Test zero base weight infinite bounds no nan."""
    df = pd.DataFrame({"w0": [0.0, 1.0, 2.0], "f": [1.0, 1.0, 1.0]})
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        result = raking_calibration(df, "w0", ["f"], {"f": 6.0}, bounds=(-float("inf"), float("inf")))

    assert not result.isna().any()
    assert result.iloc[0] == 0.0
    assert float((result * df["f"]).sum()) == pytest.approx(6.0)


def test_zero_base_weight_finite_bounds_no_nan() -> None:
    """Test zero base weight finite bounds no nan."""
    df = pd.DataFrame({"w0": [0.0, 1.0, 2.0], "f": [1.0, 1.0, 1.0]})
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        result = raking_calibration(df, "w0", ["f"], {"f": 6.0}, bounds=(0.5, 2.0))

    assert not result.isna().any()
    assert result.iloc[0] == 0.0


def test_infinite_bounds_equals_unbounded() -> None:
    """Test infinite bounds equals unbounded."""
    df = pd.DataFrame({"w0": [0.0, 1.0, 2.0], "f": [1.0, 1.0, 1.0]})
    bounded = raking_calibration(df, "w0", ["f"], {"f": 6.0}, bounds=(-float("inf"), float("inf")))
    unbounded = raking_calibration(df, "w0", ["f"], {"f": 6.0}, bounds=None)

    pd.testing.assert_series_equal(bounded, unbounded)


def test_finite_bounds_clip_g_ratio() -> None:
    """Test finite bounds clip g ratio."""
    df = pd.DataFrame({"w0": [1.0, 1.0], "f": [1.0, 1.0]})
    result = raking_calibration(df, "w0", ["f"], {"f": 4.0}, bounds=(0.5, 1.5))

    g_ratio = result.to_numpy() / df["w0"].to_numpy()
    assert (g_ratio >= 0.5).all()
    assert (g_ratio <= 1.5).all()


def test_normal_calibration_converges() -> None:
    """Test normal calibration converges."""
    df = pd.DataFrame({"w0": [1.0, 1.0], "f": [1.0, 1.0]})
    result = raking_calibration(df, "w0", ["f"], {"f": 4.0}, bounds=(0.5, 3.0))

    assert result.tolist() == pytest.approx([2.0, 2.0])
    assert float((result * df["f"]).sum()) == pytest.approx(4.0)


def test_nonpositive_base_weights_ignored() -> None:
    """Test nonpositive base weights ignored."""
    df = pd.DataFrame({"w0": [0.0, -1.0, 0.0, 1.0], "f": [1.0, 1.0, 1.0, 1.0]})
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        result = raking_calibration(df, "w0", ["f"], {"f": 2.0}, bounds=(0.5, 3.0))

    assert not result.isna().any()
    assert all(float(v) != float("inf") and float(v) != float("-inf") for v in result.tolist())
    assert result.iloc[0] == 0.0
    assert result.iloc[1] == -1.0
    assert result.iloc[2] == 0.0


def test_nan_base_weight_does_not_corrupt_valid_rows() -> None:
    """Test nan base weight does not corrupt valid rows."""
    df = pd.DataFrame({"w0": [1.0, float("nan"), 2.0], "f": [1.0, 1.0, 1.0]})
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        result = raking_calibration(df, "w0", ["f"], {"f": 6.0}, bounds=(0.5, 3.0))

    # NaN base weight is treated as zero weight: excluded, stays 0, valid rows stay finite.
    assert not result.isna().any()
    assert result.iloc[1] == 0.0
    assert not result.iloc[[0, 2]].isna().any()
    assert float((result * df["f"].fillna(0.0)).sum()) == pytest.approx(6.0)
