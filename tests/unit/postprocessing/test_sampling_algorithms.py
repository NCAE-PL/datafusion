"""Tests for sampling algorithms."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

from datafusion.configs.postprocessing_config import SamplingConfig
from datafusion.postprocessing.helpers import sampling_algorithms as algorithms


def make_config(**overrides: object) -> SamplingConfig:
    """Build a sampling config with test defaults."""
    values: dict[str, Any] = {
        "strata_col": ["Rodzaj_budynku", "co_source"],
        "size_by_stratum": {"small": 0.5, "large": 0.4},
        "latitude_column": "lat",
        "longitude_column": "lon",
        "pps_column": "size",
        "MSSiS": 2,
        "lpm_seed": 7,
    }
    values.update(overrides)
    return SamplingConfig(**values)


def frame() -> pd.DataFrame:
    """Build a sampling fixture frame."""
    return pd.DataFrame(
        {
            "Rodzaj_budynku": ["small", "small", "large", "large", "large", "large"],
            "co_source": ["gas", "gas", "gas", "gas", "gas", "gas"],
            "lat": [50.0, 51.0, 52.0, 53.0, 54.0, 55.0],
            "lon": [18.0, 19.0, 20.0, 21.0, 22.0, 23.0],
            "size": [1.0] * 6,
        }
    )


def test_validate_sampling_frame_accepts_valid_frame_and_rejects_bad_values() -> None:
    """Test validate sampling frame accepts valid frame and rejects bad values."""
    data = frame()
    algorithms.validate_sampling_frame(data, make_config())

    with pytest.raises(KeyError, match="lat"):
        algorithms.validate_sampling_frame(data.drop(columns="lat"), make_config())
    with pytest.raises(algorithms.SamplingDataError, match="empty"):
        algorithms.validate_sampling_frame(data.iloc[:0], make_config())
    for column, value, message in (
        ("lat", np.nan, "missing data"),
        ("lat", 91.0, "Latitude"),
        ("lon", 181.0, "Longitude"),
        ("size", 0.0, "positive"),
        ("Rodzaj_budynku", None, "Stratification"),
    ):
        invalid = data.copy()
        invalid.loc[0, column] = value
        with pytest.raises(algorithms.SamplingDataError, match=message):
            algorithms.validate_sampling_frame(invalid, make_config())
    invalid_type = data.copy()
    invalid_type["lat"] = "50"
    with pytest.raises(algorithms.SamplingDataError, match="must be numeric"):
        algorithms.validate_sampling_frame(invalid_type, make_config())


def test_calculate_stratum_sample_sizes_uses_ceiling_and_census_threshold() -> None:
    """Test calculate stratum sample sizes uses ceiling and census threshold."""
    allocation = algorithms.calculate_stratum_sample_sizes(
        frame(), ["Rodzaj_budynku", "co_source"], {"small": 0.5, "large": 0.4}, mssis=2
    ).set_index("Rodzaj_budynku")

    assert allocation.loc["small", "population_size"] == 2
    assert allocation.loc["small", "sample_size"] == 2
    assert allocation.loc["small", "full_enumeration"]
    assert allocation.loc["large", "sample_size"] == 2
    assert not allocation.loc["large", "full_enumeration"]
    with pytest.raises(algorithms.SamplingConfigError, match="no fraction"):
        algorithms.calculate_stratum_sample_sizes(frame(), ["Rodzaj_budynku", "co_source"], {"small": 0.5})
    with pytest.raises(algorithms.SamplingConfigError, match="not present"):
        algorithms.calculate_stratum_sample_sizes(
            frame(), ["Rodzaj_budynku", "co_source"], {"small": 0.5, "large": 0.4, "unused": 0.2}
        )


@pytest.mark.parametrize("method", ["lpm1", "lpm2"])
def test_draw_stratified_sample_includes_census_and_design_columns(method: str) -> None:
    """Test draw stratified sample includes census and design columns."""
    sample = algorithms.draw_stratified_lpm_sample(frame(), make_config(method=method))

    census = sample[sample["Rodzaj_budynku"] == "small"]
    selected = sample[sample["Rodzaj_budynku"] == "large"]
    assert len(census) == 2
    assert (census["prob"] == 1.0).all()
    assert (census["sampling_weight"] == 1.0).all()
    assert set(census["sampling_method"]) == {"full_enumeration"}
    assert len(selected) == 2
    assert (selected["sampling_weight"] == 1.0 / selected["prob"]).all()
    assert set(selected["sampling_method"]) == {method}
    assert algorithms.draw_stratified_lpm_sample(frame(), make_config(method=method)).index.equals(sample.index)
    pd.testing.assert_frame_equal(sample, algorithms.draw_stratified_lpm_sample(frame(), make_config(method=method)))


def write_external(tmp_path, contents: str, config: SamplingConfig | None = None) -> SamplingConfig:
    """Write an external sample CSV and return its config."""
    (tmp_path / "sample.csv").write_text(contents)
    return config or make_config(use_external_sample=True, external_sample_file="sample.csv")


def test_load_external_sample_assigns_probabilities_and_weights(tmp_path) -> None:
    """Test load external sample assigns probabilities and weights."""
    config = write_external(tmp_path, "sampling_id,prob\n0,0.5\n2,1.0\n")

    sample = algorithms.load_external_sample(frame(), config, str(tmp_path))

    assert sample["Rodzaj_budynku"].tolist() == ["small", "large"]
    assert sample["prob"].tolist() == [0.5, 1.0]
    assert sample["sampling_weight"].tolist() == [2.0, 1.0]
    assert set(sample["sampling_method"]) == {"external_sample"}


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        ("sampling_id\n0\n", "missing required columns"),
        ("sampling_id,prob\n", "empty"),
        ("sampling_id,prob\nnope,0.5\n", "missing data"),
        ("sampling_id,prob\n0,0.5\n0,0.5\n", "duplicated id"),
        ("sampling_id,prob\n-1,0.5\n", "row index"),
        ("sampling_id,prob\n0.5,0.5\n", "integer row position"),
        ("sampling_id,prob\n0,0\n", "must be beetwen"),
        ("sampling_id,prob\n0,invalid\n", "non numeric"),
    ],
)
def test_load_external_sample_rejects_invalid_files(tmp_path, contents: str, message: str) -> None:
    """Test load external sample rejects invalid files."""
    config = write_external(tmp_path, contents)
    with pytest.raises(algorithms.ExternalDataError, match=message):
        algorithms.load_external_sample(frame(), config, str(tmp_path))


def test_load_external_sample_requires_every_stratum_and_existing_file(tmp_path) -> None:
    """Test load external sample requires every stratum and existing file."""
    config = make_config(use_external_sample=True, external_sample_file="sample.csv")
    with pytest.raises(FileNotFoundError, match="there is no file"):
        algorithms.load_external_sample(frame(), config, str(tmp_path))

    config = write_external(tmp_path, "sampling_id,prob\n0,0.5\n", config)
    with pytest.raises(algorithms.ExternalDataError, match="missing following stratum"):
        algorithms.load_external_sample(frame(), config, str(tmp_path))


def test_get_sample_dispatches_to_external_or_lpm(tmp_path, monkeypatch) -> None:
    """Test get sample dispatches to external or lpm."""
    config = write_external(tmp_path, "sampling_id,prob\n0,0.5\n2,1.0\n")
    external = algorithms.get_sample(frame(), config, str(tmp_path))
    assert set(external["sampling_method"]) == {"external_sample"}

    lpm_config = make_config(use_external_sample=False)
    expected = pd.DataFrame({"sampled": [True]})
    monkeypatch.setattr(algorithms, "draw_stratified_lpm_sample", lambda frame, sampling_config: expected)
    assert algorithms.get_sample(frame(), lpm_config, str(tmp_path)) is expected
