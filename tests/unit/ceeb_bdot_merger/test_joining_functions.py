from __future__ import annotations

import pandas as pd

from datafusion.ceeb_bdot_merger.constants import ColumnNames
from datafusion.ceeb_bdot_merger.joining_functions import (
    _filter_by_building_type,
    alahomora,
    deterministic_join,
    magic_join,
    number_remover_join,
)


def test_deterministic_join_returns_merged_and_unmerged_sides() -> None:
    building = pd.DataFrame({"id": [1, 2], "bdot_key": ["a_1", "b_2"], "ulica": ["A", "B"], "numer": ["1", "2"]})
    ceeb = pd.DataFrame({"id": [10, 11], "bdot_key": ["a_1", "c_3"], "ulica": ["A", "C"], "numer": ["1", "3"]})

    result = deterministic_join(building, ceeb, join_key="bdot_key", number_var="numer", street_var="ulica")

    assert result["merged_data"][["id", "id_ceeb", "bdot_key"]].to_dict("records") == [
        {"id": 1, "id_ceeb": 10, "bdot_key": "a_1"}
    ]
    assert result["unmerged_building_data"]["id"].tolist() == [2]
    assert result["unmerged_ceeb_data"]["id"].tolist() == [11]


def test_number_remover_join_matches_normalized_house_numbers() -> None:
    building = pd.DataFrame(
        {
            "id": [1, 2],
            ColumnNames.ULICA_MOD: ["main", "side"],
            "numer": ["1/2", "7"],
            "bdot_key": ["main_1/2", "side_7"],
        }
    )
    ceeb = pd.DataFrame({"ceeb_id": [10], "bdot_key": ["main12"], "payload": ["matched"]})

    result = number_remover_join(building, ceeb, "ulica_mod", "numer", "ulica", "bdot_key")

    assert result["merged_data"][["id", "ceeb_id", "bdot_key", "payload"]].to_dict("records") == [
        {"id": 1, "ceeb_id": 10, "bdot_key": "main12", "payload": "matched"}
    ]
    assert result["unmerged_data"]["id"].tolist() == [2]


def test_alahomora_matches_when_either_side_needs_number_normalization() -> None:
    building = pd.DataFrame(
        {
            "id": [1, 2],
            "ulica": ["Main", "Side"],
            "numer": ["1/2", "7/8"],
            ColumnNames.ULICA_MOD: ["main", "side"],
            "bdot_key": ["main12", "side78"],
        }
    )
    ceeb = pd.DataFrame(
        {
            "ceeb_id": [10, 11],
            "ulica": ["Main", "Side"],
            "numer": ["12", "78"],
            ColumnNames.ULICA_MOD: ["main", "side"],
            "bdot_key": ["main_12", "side_78"],
        }
    )

    result = alahomora(building, ceeb, "ulica_mod", "numer", "ulica", "bdot_key")

    assert set(result["merged_data"]["bdot_key"]) == {"main12", "side78"}
    assert result["unmerged_building_data"].empty
    assert result["unmerged_ceeb_data"].empty


def test_magic_join_combines_deterministic_similarity_and_numeric_steps() -> None:
    building = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "ulica": ["Main", "Mrówczana", "Side", "Other"],
            "numer": ["1", "2", "3/4", "9"],
        }
    )
    ceeb = pd.DataFrame(
        {
            "ceeb_id": [10, 11, 12, 13],
            "ulica": ["Main", "Mruwczana", "Side", "Missing"],
            "numer": ["1", "2", "34", "9"],
        }
    )

    result = magic_join(
        building,
        ceeb,
        address_key="bdot_key",
        street_mod_var="ulica_mod",
        number_var="numer",
        street_var="ulica",
        similarity_method="cosine",
        max_similarity_distance=0.25,
        similarity_threshold=1.0,
    )

    assert set(result["merged_data"]["ceeb_id"]) == {10, 11}
    assert result["unmerged_building_data"]["id"].tolist() == [3, 4]
    assert result["unmerged_ceeb_data"]["ceeb_id"].tolist() == [12, 13]


def test_filter_by_building_type_inclusive_and_exclusive_modes() -> None:
    data = pd.DataFrame(
        {
            "key": ["x", "x", "x", "y"],
            "bdot_type": ["single", "multi", "other", "multi"],
            "ceeb_type": ["house", "house", "office", "house"],
            "row_id": [1, 2, 3, 4],
        }
    )

    inclusive = _filter_by_building_type(
        data,
        building_type_order=["multi", "single"],
        building_type_var="bdot_type",
        unique_key_var="key",
        inclusive=True,
        ceeb_building_type_var="ceeb_type",
        filter_value="house",
    )
    exclusive = _filter_by_building_type(
        data,
        building_type_order=["other", "single", "multi"],
        building_type_var="bdot_type",
        unique_key_var="key",
        inclusive=False,
    )

    assert inclusive["row_id"].tolist() == [2, 4]
    assert exclusive["row_id"].tolist() == [3, 4]
