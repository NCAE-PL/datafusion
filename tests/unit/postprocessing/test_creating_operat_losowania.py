"""Tests for creating operat losowania."""

from __future__ import annotations

import pandas as pd

from datafusion.constants import (
    COLUMN_CO_SOURCE,
    COLUMN_CWU_SOURCE,
    COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
    COLUMN_H3_CONNECTIVITY,
)
from datafusion.postprocessing.creating_operat_losowania import (
    apply_connectivity_flags,
    build_operat_a,
    build_operat_b,
    make_a_subset_with_optional_solar_swap,
    normalize_string,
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


def test_make_a_subset_with_optional_solar_swap_filters_a_and_replaces_solar_sources() -> None:
    """Test make a subset with optional solar swap filters a and replaces solar sources."""
    dataframe = pd.DataFrame(
        [
            {
                "typ_deklaracji": "A",
                COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN: "Budynki mieszkalne jednorodzinne",
                COLUMN_CO_SOURCE: "Solar collectors",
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
                COLUMN_CO_SOURCE: "Solar collectors",
                COLUMN_CWU_SOURCE: "Solar collectors",
            },
        ]
    )

    result = make_a_subset_with_optional_solar_swap(
        dataframe,
        solar_enabled=True,
        solar_centralne_value="Solar collectors",
        solar_cwu_value="Solar collectors",
        solar_replacement_value="Electric heating",
    )

    assert len(result) == 1
    assert result[[COLUMN_CO_SOURCE, COLUMN_CWU_SOURCE]].iloc[0].to_dict() == {
        COLUMN_CO_SOURCE: "Electric heating",
        COLUMN_CWU_SOURCE: "Electric heating",
    }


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
