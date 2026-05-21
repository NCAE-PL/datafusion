from __future__ import annotations

import pandas as pd

from datafusion.constants import (
    COLUMN_CO_SOURCE,
    COLUMN_CWU_SOURCE,
    COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
    COLUMN_H3_CONNECTIVITY,
)
from datafusion.postprocessing.creating_operat_losowania import build_operat_b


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


def test_build_operat_b_applies_declaration_rules_and_tourism_transition() -> None:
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
