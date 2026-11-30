"""Tests for creating operat losowania."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pandas as pd
import pytest
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import (
    COLUMN_CO_SOURCE,
    COLUMN_CWU_SOURCE,
    COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
    COLUMN_GAS_CONNECTED,
    COLUMN_H3_CONNECTIVITY,
    COLUMN_HEAT_CONNECTED,
    TABLE_HEAT_SOURCE_RESULT,
    TABLE_NON_MERGED_BDOT,
    TABLE_OPERAT_LOSOWANIA,
    VALUE_DISTRICT_HEATING,
    VALUE_GAS_BOILER,
)
from datafusion.postprocessing import creating_operat_losowania as operat_module
from datafusion.postprocessing.creating_operat_losowania import (
    apply_connectivity_flags,
    build_operat_a,
    build_operat_b,
    make_a_subset,
    normalize_string,
    optional_solar_swap,
    run_creating_operat_losowania,
)
from tests.unit.legacy_case_mapping import build_operat_fixture


def _row(
    row_id: int,
    merged_id: str,
    declaration_type: str,
    general_function: str,
    specific_function: str,
    footprint: float,
    usable_area: float,
) -> dict[str, object]:
    return {
        "id": row_id,
        "merged_id": merged_id,
        "typ_deklaracji": declaration_type,
        "pow_obrysu_m2": footprint,
        "pow_uzytkowa_m2": usable_area,
        COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: general_function,
        "funkcja_szczegolowa_budynku": specific_function,
        COLUMN_CO_SOURCE: "x",
        COLUMN_CWU_SOURCE: "y",
        COLUMN_H3_CONNECTIVITY: False,
    }


def test_normalize_string_strips_and_optionally_lowercases_columns() -> None:
    """Test normalize string strips and optionally lowercases columns."""
    dataframe = pd.DataFrame({"name": ["  Abc  "], "missing_ok": [" X "]})

    normalize_string(dataframe, ["name", "not_present"], lowercase=True)

    assert dataframe["name"].tolist() == ["abc"]


def test_apply_connectivity_flags_sets_heat_gas_and_h3_booleans() -> None:
    """Test apply connectivity flags sets heat gas and h3 booleans."""
    dataframe = pd.DataFrame(
        [
            {COLUMN_CO_SOURCE: "Miejska sieć ciepłownicza", COLUMN_CWU_SOURCE: "x"},
            {COLUMN_CO_SOURCE: "x", COLUMN_CWU_SOURCE: "Kocioł gazowy"},
        ]
    )

    apply_connectivity_flags(dataframe)

    assert dataframe[["heat_connected", "gas_connected", COLUMN_H3_CONNECTIVITY]].to_dict("records") == [
        {"heat_connected": True, "gas_connected": False, COLUMN_H3_CONNECTIVITY: True},
        {"heat_connected": False, "gas_connected": True, COLUMN_H3_CONNECTIVITY: False},
    ]


def test_optional_solar_swap_replaces_solar_sources_across_all_declarations() -> None:
    """Test optional solar swap replaces solar sources across all declarations."""
    dataframe = pd.DataFrame(
        [
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "oil_boiler",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki publiczne",
                COLUMN_CO_SOURCE: "Solar collectors",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
            {
                "typ_deklaracji": "B",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "gas_boiler",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
        ]
    )

    result = optional_solar_swap(
        dataframe,
        solar_enabled=True,
        solar_centralne_value="Solar collectors",
        solar_cwu_value="Solar collectors",
        solar_replacement_value="Electric heating",
    )

    assert len(result) == 3
    assert (result[COLUMN_CO_SOURCE] == "Electric heating").sum() == 1
    assert (result[COLUMN_CWU_SOURCE] == "Electric heating").sum() == 3


def test_optional_solar_swap_does_not_modify_input() -> None:
    """Test optional solar swap does not modify input."""
    dataframe = pd.DataFrame(
        [
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "Solar collectors",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
        ]
    )
    original_co = dataframe[COLUMN_CO_SOURCE].tolist()
    original_cwu = dataframe[COLUMN_CWU_SOURCE].tolist()

    result = optional_solar_swap(
        dataframe,
        solar_enabled=True,
        solar_centralne_value="Solar collectors",
        solar_cwu_value="Solar collectors",
        solar_replacement_value="Electric heating",
    )

    assert result is not dataframe
    assert dataframe[COLUMN_CO_SOURCE].tolist() == original_co
    assert dataframe[COLUMN_CWU_SOURCE].tolist() == original_cwu
    assert result[COLUMN_CO_SOURCE].tolist() == ["Electric heating"]
    assert result[COLUMN_CWU_SOURCE].tolist() == ["Electric heating"]


def test_optional_solar_swap_disabled_returns_copy_unchanged() -> None:
    """Test optional solar swap disabled returns copy unchanged."""
    dataframe = pd.DataFrame(
        [
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "Solar collectors",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
        ]
    )

    result = optional_solar_swap(
        dataframe,
        solar_enabled=False,
        solar_centralne_value="Solar collectors",
        solar_cwu_value="Solar collectors",
        solar_replacement_value="Electric heating",
    )

    assert result is not dataframe
    assert result[COLUMN_CO_SOURCE].tolist() == ["Solar collectors"]
    assert result[COLUMN_CWU_SOURCE].tolist() == ["Solar collectors"]
    assert dataframe[COLUMN_CO_SOURCE].tolist() == ["Solar collectors"]


def test_optional_solar_swap_empty_returns_empty() -> None:
    """Test optional solar swap empty returns empty."""
    dataframe = pd.DataFrame(columns=[COLUMN_CO_SOURCE, COLUMN_CWU_SOURCE])

    result = optional_solar_swap(
        dataframe,
        solar_enabled=True,
        solar_centralne_value="Solar collectors",
        solar_cwu_value="Solar collectors",
        solar_replacement_value="Electric heating",
    )

    assert result.empty


def test_make_a_subset_filters_a_excluding_public_buildings() -> None:
    """Test make a subset filters a excluding public buildings."""
    dataframe = pd.DataFrame(
        [
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "oil_boiler",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki publiczne",
                COLUMN_CO_SOURCE: "Solar collectors",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
            {
                "typ_deklaracji": "B",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "gas_boiler",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
        ]
    )

    result = make_a_subset(dataframe)

    assert len(result) == 1
    assert result.iloc[0]["typ_deklaracji"] == "A"
    assert result.iloc[0][COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN] == "Budynki mieszkalne jednorodzinne"


def test_make_a_subset_empty_returns_empty() -> None:
    """Test make a subset empty returns empty."""
    result = make_a_subset(pd.DataFrame())

    assert result.empty


def test_build_operat_a_replaces_low_share_cwu_groups_and_marks_losowania() -> None:
    """Test build operat a replaces low share cwu groups and marks losowania."""
    dataframe = pd.DataFrame(
        [
            {
                COLUMN_CO_SOURCE: "Gas boiler",
                COLUMN_CWU_SOURCE: "Electric heating",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "single",
                COLUMN_H3_CONNECTIVITY: False,
                "weight": 0.1,
            },
            {
                COLUMN_CO_SOURCE: "District heating",
                COLUMN_CWU_SOURCE: "District heating",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "single",
                COLUMN_H3_CONNECTIVITY: False,
                "weight": 0.9,
            },
        ]
    )

    result = build_operat_a(dataframe, ratio_threshold_a=0.2)

    assert result.loc[0, COLUMN_CWU_SOURCE] == "Gas boiler"
    assert result.loc[1, COLUMN_CWU_SOURCE] == "District heating"
    assert set(result["losowania"]) == {"A"}


def test_build_operat_b_applies_declaration_rules_and_tourism_transition() -> None:
    """Test build operat b applies declaration rules and tourism transition."""
    dataframe = pd.DataFrame(
        [
            # residential + A only -> excluded from B
            _row(
                row_id=1,
                merged_id="m1",
                declaration_type="A",
                general_function="Budynki mieszkalne jednorodzinne",
                specific_function="dom",
                footprint=120.0,
                usable_area=90.0,
            ),
            # non-residential + A + tourism -> moved to B
            _row(
                row_id=2,
                merged_id="m2",
                declaration_type="A",
                general_function="Budynki handlowo-usługowe",
                specific_function="hotel",
                footprint=300.0,
                usable_area=220.0,
            ),
            # non-residential + A + non-tourism -> excluded from B
            _row(
                row_id=3,
                merged_id="m3",
                declaration_type="A",
                general_function="Budynki handlowo-usługowe",
                specific_function="magazyn",
                footprint=250.0,
                usable_area=210.0,
            ),
            # non-residential + B -> kept in B
            _row(
                row_id=4,
                merged_id="m4",
                declaration_type="B",
                general_function="Budynki handlowo-usługowe",
                specific_function="biuro",
                footprint=180.0,
                usable_area=160.0,
            ),
        ]
    )

    result = build_operat_b(
        revised_inventory=dataframe,
        tourism_functions={"hotel", "pensjonat", "dom wypoczynkowy", "sanatorium"},
        threshold_b_ratio=0.0,
        float_tolerance=1e-6,
    )

    assert set(result["id"].tolist()) == {2, 4}
    transitioned_row = result.loc[result["id"] == 2].iloc[0]
    assert transitioned_row["typ_deklaracji"] == "B"


def test_build_operat_b_keeps_only_b_for_mixed_ab_non_residential() -> None:
    """Test build operat b keeps only b for mixed ab non residential."""
    dataframe = pd.DataFrame(
        [
            # same merged_id, non-residential, A+B -> A excluded, B kept
            _row(
                row_id=10,
                merged_id="m10",
                declaration_type="A",
                general_function="Budynki handlowo-usługowe",
                specific_function="biuro",
                footprint=100.0,
                usable_area=80.0,
            ),
            _row(
                row_id=11,
                merged_id="m10",
                declaration_type="B",
                general_function="Budynki handlowo-usługowe",
                specific_function="biuro",
                footprint=100.0,
                usable_area=80.0,
            ),
        ]
    )

    result = build_operat_b(
        revised_inventory=dataframe,
        tourism_functions={"hotel"},
        threshold_b_ratio=0.0,
        float_tolerance=1e-6,
    )

    assert result["id"].tolist() == [11]
    assert result.iloc[0]["typ_deklaracji"] == "B"


def test_build_operat_b_area_correction_applies_only_to_residential_b() -> None:
    """Test build operat b area correction applies only to residential b."""
    dataframe = pd.DataFrame(
        [
            # residential B with equal areas -> 50% footprint
            _row(
                row_id=20,
                merged_id="m20",
                declaration_type="B",
                general_function="Budynki o dwóch mieszkaniach i wielomieszkaniowe",
                specific_function="blok",
                footprint=200.0,
                usable_area=200.0,
            ),
            # residential B with non-equal areas -> footprint
            _row(
                row_id=21,
                merged_id="m21",
                declaration_type="B",
                general_function="Budynki mieszkalne jednorodzinne",
                specific_function="dom",
                footprint=150.0,
                usable_area=120.0,
            ),
            # non-residential B -> no area correction
            _row(
                row_id=22,
                merged_id="m22",
                declaration_type="B",
                general_function="Budynki handlowo-usługowe",
                specific_function="biuro",
                footprint=400.0,
                usable_area=350.0,
            ),
        ]
    )

    result = build_operat_b(
        revised_inventory=dataframe,
        tourism_functions={"hotel"},
        threshold_b_ratio=0.0,
        float_tolerance=1e-6,
    )

    row_20 = result.loc[result["id"] == 20].iloc[0]
    row_21 = result.loc[result["id"] == 21].iloc[0]
    row_22 = result.loc[result["id"] == 22].iloc[0]

    assert row_20["pow_uzytkowa_m2"] == 100.0
    assert row_21["pow_uzytkowa_m2"] == 150.0
    assert row_22["pow_uzytkowa_m2"] == 350.0


def test_build_operat_b_legacy_fixture_cases_cover_tourism_and_non_residential_filters() -> None:
    """Test build operat b legacy fixture cases cover tourism and non residential filters."""
    fixture = build_operat_fixture(1052, 1055, 1056)

    result = build_operat_b(
        revised_inventory=fixture,
        tourism_functions={"hotel", "pensjonat", "dom wypoczynkowy", "sanatorium"},
        threshold_b_ratio=0.0,
        float_tolerance=1e-6,
    )

    kept = result[["test_id", "typ_deklaracji"]].sort_values(["test_id", "typ_deklaracji"]).reset_index(drop=True)

    assert kept.to_dict("records") == [
        {"test_id": 1052, "typ_deklaracji": "B"},
        {"test_id": 1056, "typ_deklaracji": "B"},
    ]


def test_build_operat_b_legacy_fixture_cases_cover_residential_area_correction() -> None:
    """Test build operat b legacy fixture cases cover residential area correction."""
    fixture = build_operat_fixture(1047, 1054, 1058)

    result = build_operat_b(
        revised_inventory=fixture,
        tourism_functions={"hotel", "pensjonat", "dom wypoczynkowy", "sanatorium"},
        threshold_b_ratio=0.0,
        float_tolerance=1e-6,
    )

    corrected = result.set_index("test_id")

    assert corrected.loc[1047, "typ_deklaracji"] == "B"
    assert corrected.loc[1047, "pow_uzytkowa_m2"] == 39.78
    assert corrected.loc[1054, "pow_uzytkowa_m2"] == 79.56
    assert corrected.loc[1058, "pow_uzytkowa_m2"] == 414.63


def _run_config(tmp_path: Path, **overrides: Any) -> PostprocessingConfig:
    """Build a minimal PostprocessingConfig for run_creating_operat_losowania tests."""
    data: dict[str, Any] = {
        "terc": "1234567",
        "input_path": tmp_path,
        "output_path": tmp_path,
        "thresholds": {"threshold_a_ratio": 0.0, "threshold_b_ratio": 0.0, "float_tol": 1e-6},
        "normalize": {"columns": [], "lowercase": False},
        "tourism_functions": ["hotel"],
        "building_kind": {
            "by_general": {
                "wielorodzinny": ["Budynki o trzech i więcej mieszkaniach"],
                "jednorodzinny": ["Budynki mieszkalne jednorodzinne"],
            },
            "by_specific": {"biuro": ["biuro"]},
        },
        "kamienica_rules": {"enabled": False},
        "solar_to_electric": {"enabled": False},
        "print_summaries": {"enabled": False},
    }
    data.update(overrides)
    return PostprocessingConfig(**data)


def _inventory_frame() -> pd.DataFrame:
    """Build a minimal inventory satisfying build_operat_a/b and assign_building_kind."""
    return pd.DataFrame(
        [
            {
                "id": 1,
                "merged_id": "m1",
                "typ_deklaracji": "A",
                "nazwa_funkcji_ogolnej": "Budynki mieszkalne jednorodzinne",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                "funkcja_szczegolowa_budynku": "dom",
                "pow_obrysu_m2": 120.0,
                "pow_uzytkowa_m2": 90.0,
                COLUMN_CO_SOURCE: VALUE_DISTRICT_HEATING,
                COLUMN_CWU_SOURCE: "x",
                "weight": 1.0,
            },
            {
                "id": 2,
                "merged_id": "m2",
                "typ_deklaracji": "B",
                "nazwa_funkcji_ogolnej": "Budynki o trzech i więcej mieszkaniach",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki o trzech i więcej mieszkaniach",
                "funkcja_szczegolowa_budynku": "blok",
                "pow_obrysu_m2": 200.0,
                "pow_uzytkowa_m2": 200.0,
                COLUMN_CO_SOURCE: VALUE_GAS_BOILER,
                COLUMN_CWU_SOURCE: "y",
                "weight": 1.0,
            },
            {
                "id": 3,
                "merged_id": "m3",
                "typ_deklaracji": "B",
                "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki handlowo-usługowe",
                "funkcja_szczegolowa_budynku": "biuro",
                "pow_obrysu_m2": 400.0,
                "pow_uzytkowa_m2": 350.0,
                COLUMN_CO_SOURCE: "oil_boiler",
                COLUMN_CWU_SOURCE: "z",
                "weight": 1.0,
            },
            # A counterparts for m2/m3 so the x_diff rule in assign_building_kind
            # does not force B-only merged_ids to "inny".
            {
                "id": 4,
                "merged_id": "m2",
                "typ_deklaracji": "A",
                "nazwa_funkcji_ogolnej": "Budynki o trzech i więcej mieszkaniach",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki o trzech i więcej mieszkaniach",
                "funkcja_szczegolowa_budynku": "blok",
                "pow_obrysu_m2": 200.0,
                "pow_uzytkowa_m2": 180.0,
                COLUMN_CO_SOURCE: VALUE_GAS_BOILER,
                COLUMN_CWU_SOURCE: "y",
                "weight": 1.0,
            },
            {
                "id": 5,
                "merged_id": "m3",
                "typ_deklaracji": "A",
                "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki handlowo-usługowe",
                "funkcja_szczegolowa_budynku": "biuro",
                "pow_obrysu_m2": 400.0,
                "pow_uzytkowa_m2": 340.0,
                COLUMN_CO_SOURCE: "oil_boiler",
                COLUMN_CWU_SOURCE: "z",
                "weight": 1.0,
            },
        ]
    )


def _patch_db(
    monkeypatch: pytest.MonkeyPatch,
    inventory: pd.DataFrame,
    non_merged: pd.DataFrame,
) -> tuple[list[str], list[tuple[str, pd.DataFrame]]]:
    """Patch load/save in the operat module and return capture lists."""
    loaded: list[str] = []
    saved: list[tuple[str, pd.DataFrame]] = []

    def _loader(engine: Engine, table: str) -> pd.DataFrame:
        loaded.append(table)
        if table == TABLE_HEAT_SOURCE_RESULT:
            return inventory.copy()
        if table == TABLE_NON_MERGED_BDOT:
            return non_merged.copy()
        raise AssertionError(f"unexpected table {table!r}")

    def _saver(engine: Engine, frame: pd.DataFrame, table: str) -> None:
        saved.append((table, frame.copy()))

    monkeypatch.setattr(operat_module, "load_dataframe_from_db", _loader)
    monkeypatch.setattr(operat_module, "save_dataframe_to_db", _saver)
    return loaded, saved


def test_run_creating_operat_losowania_saves_a_b_and_brak(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test run saves A, B and non-merged BDOT with losowania flags."""
    inventory = _inventory_frame()
    non_merged = pd.DataFrame([{"merged_id": "n1", "pow_obrysu_m2": 10.0}])
    loaded, saved = _patch_db(monkeypatch, inventory, non_merged)
    engine = cast(Engine, object())

    run_creating_operat_losowania(engine, _run_config(tmp_path))

    assert loaded == [TABLE_HEAT_SOURCE_RESULT, TABLE_NON_MERGED_BDOT]
    assert [table for table, _ in saved] == [TABLE_OPERAT_LOSOWANIA]
    result = saved[0][1]
    assert set(result["losowania"].tolist()) == {"A", "B", "brak"}
    assert (result["losowania"] == "A").sum() == 3
    assert (result["losowania"] == "B").sum() == 2
    assert (result["losowania"] == "brak").sum() == 1

    by_id = result.set_index("id")
    # Connectivity flags derived from CO/CWU sources.
    assert bool(by_id.loc[1, COLUMN_HEAT_CONNECTED]) is True
    assert bool(by_id.loc[1, COLUMN_H3_CONNECTIVITY]) is True
    assert bool(by_id.loc[2, COLUMN_GAS_CONNECTED]) is True
    # Residential B with equal footprint/usable area is halved.
    assert by_id.loc[2, "pow_uzytkowa_m2"] == 100.0
    # Non-residential B keeps its usable area.
    assert by_id.loc[3, "pow_uzytkowa_m2"] == 350.0
    # Building kind from general/specific mappings.
    assert by_id.loc[1, "Rodzaj_budynku"] == "jednorodzinny"
    assert by_id.loc[2, "Rodzaj_budynku"] == "wielorodzinny"
    assert by_id.loc[3, "Rodzaj_budynku"] == "biuro"


def test_run_creating_operat_losowania_raises_on_empty_inventory_and_does_not_save(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test run propagates ValueError for empty inventory."""
    _, saved = _patch_db(monkeypatch, pd.DataFrame(), pd.DataFrame([{"merged_id": "n1"}]))
    engine = cast(Engine, object())

    with pytest.raises(ValueError, match="Read_to_operat is empty"):
        run_creating_operat_losowania(engine, _run_config(tmp_path))

    assert saved == []


def test_run_creating_operat_losowania_skips_brak_when_non_merged_empty(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test run saves only A and B when non-merged BDOT is empty."""
    _, saved = _patch_db(monkeypatch, _inventory_frame(), pd.DataFrame())
    engine = cast(Engine, object())

    run_creating_operat_losowania(engine, _run_config(tmp_path))

    assert [table for table, _ in saved] == [TABLE_OPERAT_LOSOWANIA]
    result = saved[0][1]
    assert set(result["losowania"].tolist()) == {"A", "B"}
    assert len(result) == 5


def test_run_creating_operat_losowania_applies_normalization_and_solar_swap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test run normalizes text columns before A/B split and swaps solar sources."""
    inventory = pd.DataFrame(
        [
            {
                "id": 1,
                "merged_id": "m1",
                "typ_deklaracji": "  A  ",
                "nazwa_funkcji_ogolnej": "Budynki mieszkalne jednorodzinne",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                "funkcja_szczegolowa_budynku": "  dom  ",
                "pow_obrysu_m2": 120.0,
                "pow_uzytkowa_m2": 90.0,
                COLUMN_CO_SOURCE: "Solar collectors",
                COLUMN_CWU_SOURCE: "Solar collectors",
                "weight": 1.0,
            },
        ]
    )
    _, saved = _patch_db(monkeypatch, inventory, pd.DataFrame())
    engine = cast(Engine, object())
    config = _run_config(
        tmp_path,
        normalize={"columns": ["typ_deklaracji", "funkcja_szczegolowa_budynku"], "lowercase": False},
        solar_to_electric={
            "enabled": True,
            "centralne_value": "Solar collectors",
            "cwu_value": "Solar collectors",
            "replacement": "Electric heating",
        },
    )

    run_creating_operat_losowania(engine, config)

    result = saved[0][1]
    assert len(result) == 1
    row = result.iloc[0]
    assert row["typ_deklaracji"] == "A"
    assert row["funkcja_szczegolowa_budynku"] == "dom"
    assert row[COLUMN_CO_SOURCE] == "Electric heating"
    assert row[COLUMN_CWU_SOURCE] == "Electric heating"
    assert row["losowania"] == "A"
