"""Tests for sampling miasta."""

from __future__ import annotations

from typing import cast

import pandas as pd
import pytest
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import TABLE_BUILDING_INVENTORY, TABLE_OPERAT_LOSOWANIA, TABLE_SAMPLED_BUILDINGS
from datafusion.postprocessing import sampling_miasta as sampling


@pytest.fixture
def config(tmp_path) -> PostprocessingConfig:
    """Provide a postprocessing config fixture."""
    return PostprocessingConfig(terc="1234567", input_path=tmp_path, output_path=tmp_path)


def test_make_inventory_df_deduplicates_by_largest_area_and_adds_output_columns(config) -> None:
    """Test make inventory df deduplicates by largest area and adds output columns."""
    frame = pd.DataFrame(
        {
            "merged_id": ["b", "a", "a", None],
            "pow_uzytkowa_m2": [20, 5, 15, 100],
            "ulica": ["Second", "First", "First", "Ignored"],
            "numer_porzadkowy": ["2", "1", "1", "x"],
            "geom_wkt": ["POINT(2 2)", "POINT(1 1)", "POINT(1 1)", "POINT(9 9)"],
            "nazwa_funkcji_ogolnej": ["shop", "house-small", "house-large", "ignored"],
        }
    )

    result = sampling.make_inventory_df(frame, config, config.columns)

    assert result["merged_id"].tolist() == ["a", "b"]
    assert "pow_uzytkowa_m2" not in result
    assert result.loc[result["merged_id"] == "a", "nazwa_funkcji_ogolnej"].item() == "house-large"
    assert result["ulica"].tolist() == ["First", "Second"]
    assert result["Dach"].isna().sum() == len(result)


def test_make_inventory_df_empty_and_missing_id_column(config) -> None:
    """Test make inventory df empty and missing id column."""
    assert list(sampling.make_inventory_df(pd.DataFrame(), config, config.columns).columns) == [
        "merged_id",
        "ulica",
        "numer_porzadkowy",
        "geom_wkt",
        "nazwa_funkcji_ogolnej",
    ]
    with pytest.raises(KeyError, match="merged_id"):
        sampling.make_inventory_df(pd.DataFrame({"ulica": ["Main"]}), config, config.columns)


def test_assign_surveyors_round_robins_independently_per_street(config) -> None:
    """Test assign surveyors round robins independently per street."""
    config.inventory_assignment.num_surveyors = 2
    config.inventory_assignment.label_prefix = "S"
    config.inventory_assignment.start_label = 3
    frame = pd.DataFrame({"ulica": ["A", "A", "A", "B", "B"], "id": range(5)})

    result = sampling.assign_surveyors_by_street(frame, config, config.columns)

    assert result["przydzial"].tolist() == ["S3", "S4", "S3", "S3", "S4"]
    assert "__row_index_within_street" not in result
    assert "przydzial" not in frame
    assert sampling.assign_surveyors_by_street(pd.DataFrame(), config, config.columns).empty
    with pytest.raises(KeyError, match="ulica"):
        sampling.assign_surveyors_by_street(pd.DataFrame({"id": [1]}), config, config.columns)


def test_summarize_sample_by_kind_aggregates_and_handles_empty_and_zero_weight() -> None:
    """Test summarize sample by kind aggregates and handles empty and zero weight."""
    frame = pd.DataFrame({"kind": ["a", "a", "b", None], "area": [2.0, 3.0, 5.0, 0.0]})
    result = sampling.summarize_sample_by_kind(frame, kind_col="kind", weight_col="area")

    assert result.loc[:1, ["kind", "n", "w_sum", "w_share"]].to_dict("records") == [
        {"kind": "a", "n": 2, "w_sum": 5.0, "w_share": 0.5},
        {"kind": "b", "n": 1, "w_sum": 5.0, "w_share": 0.5},
    ]
    assert pd.isna(result.loc[2, "kind"])
    assert result.loc[2, "w_share"] == 0.0
    assert list(sampling.summarize_sample_by_kind(pd.DataFrame(), "kind", "area").columns) == [
        "kind",
        "n",
        "w_sum",
        "w_share",
    ]
    with pytest.raises(KeyError, match="kind"):
        sampling.summarize_sample_by_kind(pd.DataFrame({"area": [1.0]}), "kind", "area")
    zero = sampling.summarize_sample_by_kind(pd.DataFrame({"kind": ["a"], "area": [0.0]}), "kind", "area")
    assert zero.loc[0, "w_share"] == 0.0


def test_balance_quality_calculates_marginal_and_auxiliary_ratios() -> None:
    """Test balance quality calculates marginal and auxiliary ratios."""
    population = pd.DataFrame({"latent_area": [2.0, 3.0, 5.0], "kind": ["a", "b", "zero"], "x": [1.0, 2.0, 4.0]})
    sample = pd.DataFrame({"latent_area": [1.0, 3.0], "kind": ["a", "b"], "x": [1.0, 2.0]})

    marginal, auxiliary = sampling.balance_quality(population, sample, ["kind"], ["x"])

    assert marginal.set_index("level").loc["a", "ratio"] == 0.5
    assert marginal.set_index("level").loc["zero", "ratio"] == 0.0
    assert auxiliary.loc[0, "pop_wx"] == 28.0
    assert auxiliary.loc[0, "sample_wx"] == 7.0
    assert auxiliary.loc[0, "ratio"] == 0.25
    empty_marginal, empty_aux = sampling.balance_quality(population, sample, [], [])
    assert list(empty_marginal.columns) == ["variable", "level", "pop_w", "sample_w", "ratio"]
    assert list(empty_aux.columns) == ["variable", "pop_wx", "sample_wx", "ratio"]


def test_run_sampling_miasta_saves_outputs_and_propagates_empty_filter_error(tmp_path, config, monkeypatch) -> None:
    """Test run sampling miasta saves outputs and propagates empty filter error."""
    input_frame = pd.DataFrame({"input": [1]})
    sampled = pd.DataFrame({"merged_id": ["a"], "ulica": ["Main"]})
    saved: list[tuple[object, str]] = []
    excel_paths: list[str] = []
    loaded_tables: list[str] = []

    monkeypatch.setattr(
        sampling,
        "load_dataframe_from_db",
        lambda engine, table: loaded_tables.append(table) or input_frame,
    )
    monkeypatch.setattr(
        sampling, "apply_filters", lambda frame, cfg, columns, context=sampling.FilterContext.SAMPLING: frame
    )
    monkeypatch.setattr(sampling, "fill_power_columns", lambda frame, columns: frame)
    monkeypatch.setattr(sampling, "add_latent_area", lambda frame, columns: frame)
    monkeypatch.setattr(sampling, "get_sample", lambda **kwargs: sampled)
    monkeypatch.setattr(sampling, "save_dataframe_to_db", lambda engine, frame, table: saved.append((frame, table)))
    monkeypatch.setattr(pd.DataFrame, "to_excel", lambda self, path, **kwargs: excel_paths.append(path.name))

    engine = cast(Engine, object())
    sampling.run_sampling_miasta(tmp_path / "results", engine, config, tmp_path)

    assert [table for _, table in saved] == [TABLE_BUILDING_INVENTORY, TABLE_SAMPLED_BUILDINGS]
    assert loaded_tables == [TABLE_OPERAT_LOSOWANIA]
    assert excel_paths == ["inwentaryzacja.xlsx", "wylosowane.xlsx"]

    monkeypatch.setattr(
        sampling, "apply_filters", lambda frame, cfg, columns, context=sampling.FilterContext.SAMPLING: frame.iloc[0:0]
    )
    with pytest.raises(RuntimeError, match="no rows left"):
        sampling.run_sampling_miasta(tmp_path, engine, config, tmp_path)
