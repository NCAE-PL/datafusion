"""Tests for merge utils."""

from __future__ import annotations

import pandas as pd

from datafusion.ceeb_bdot_merger.constants import (
    INVENTORY_NO,
    INVENTORY_YES,
    STATUS_NON_JOIN,
    STATUS_TO_JOIN,
    STATUS_UNKNOWN,
)
from datafusion.ceeb_bdot_merger.merge_utils import (
    _find_addr_type,
    _split_non_living_complex_rows,
    conditional_split_building,
    create_pyszny_bdot,
    divide_inw_bdot,
    merge_building,
)
from tests.unit.legacy_case_mapping import get_building_rows


def test_merge_building_non_living_does_not_chain_join_through_intermediate_building() -> None:
    """Test merge building non living does not chain join through intermediate building."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "A", "functional": "office", "addr_distance": 4.0, "geom": "POINT (4 0)"},
            {"id": 3, "bdot_key": "A", "functional": "office", "addr_distance": 8.0, "geom": "POINT (8 0)"},
        ]
    )

    result = merge_building(
        data=data,
        merge_var="functional",
        id="id",
        geom="geom",
        bdot_key="bdot_key",
        addr_distance="addr_distance",
        aggr_var=[],
        addr_var=[],
        bin_var=[],
        living=False,
        complex_distance=5.0,
    )

    merged_rows = result.loc[result["status"] == STATUS_TO_JOIN]
    non_join_rows = result.loc[result["status"] == STATUS_NON_JOIN]

    assert len(result) == 2
    assert len(merged_rows) == 1
    assert len(non_join_rows) == 1
    assert merged_rows.iloc[0]["id"] == 1
    assert merged_rows.iloc[0]["merged_id"] == "1_2"
    assert non_join_rows.iloc[0]["id"] == 3
    assert non_join_rows.iloc[0]["merged_id"] == 3


def test_merge_building_non_living_merges_all_rows_within_address_distance_threshold() -> None:
    """Test merge building non living merges all rows within address distance threshold."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "A", "functional": "office", "addr_distance": 3.0, "geom": "POINT (3 0)"},
            {"id": 3, "bdot_key": "A", "functional": "office", "addr_distance": 4.0, "geom": "POINT (4 0)"},
        ]
    )

    result = merge_building(
        data=data,
        merge_var="functional",
        id="id",
        geom="geom",
        bdot_key="bdot_key",
        addr_distance="addr_distance",
        aggr_var=[],
        addr_var=[],
        bin_var=[],
        living=False,
        complex_distance=5.0,
    )

    assert len(result) == 1
    row = result.iloc[0]
    assert row["status"] == STATUS_TO_JOIN
    assert row["id"] == 1
    assert row["merged_id"] == "1_2_3"


def test_merge_building_does_not_merge_rows_from_different_functional_groups() -> None:
    """Test merge building does not merge rows from different functional groups."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "A", "functional": "office", "addr_distance": 3.0, "geom": "POINT (3 0)"},
            {"id": 3, "bdot_key": "A", "functional": "warehouse", "addr_distance": 1.0, "geom": "POINT (1 0)"},
        ]
    )

    result = merge_building(
        data=data,
        merge_var="functional",
        id="id",
        geom="geom",
        bdot_key="bdot_key",
        addr_distance="addr_distance",
        aggr_var=[],
        addr_var=[],
        bin_var=[],
        living=False,
        complex_distance=5.0,
    )

    assert len(result) == 2
    assert set(result["merged_id"]) == {"1_2", 3}
    assert set(result["status"]) == {STATUS_TO_JOIN}


def test_merge_building_does_not_merge_rows_from_different_addresses() -> None:
    """Test merge building does not merge rows from different addresses."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "akacjowa_10", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "akacjowa_10", "functional": "office", "addr_distance": 3.0, "geom": "POINT (3 0)"},
            {"id": 3, "bdot_key": "akacjowa_12", "functional": "office", "addr_distance": 0.0, "geom": "POINT (2 0)"},
        ]
    )

    result = merge_building(
        data=data,
        merge_var="functional",
        id="id",
        geom="geom",
        bdot_key="bdot_key",
        addr_distance="addr_distance",
        aggr_var=[],
        addr_var=[],
        bin_var=[],
        living=False,
        complex_distance=5.0,
    )

    assert len(result) == 2
    assert set(result["merged_id"]) == {"1_2", 3}
    assert set(result["status"]) == {STATUS_TO_JOIN}


def test_merge_building_non_living_keeps_only_address_row_when_address_geometry_is_invalid() -> None:
    """Test merge building non living keeps only address row when address geometry is invalid."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": None},
            {"id": 2, "bdot_key": "A", "functional": "office", "addr_distance": 2.0, "geom": "POINT (2 0)"},
            {"id": 3, "bdot_key": "A", "functional": "office", "addr_distance": 3.0, "geom": "POINT (3 0)"},
        ]
    )

    result = merge_building(
        data=data,
        merge_var="functional",
        id="id",
        geom="geom",
        bdot_key="bdot_key",
        addr_distance="addr_distance",
        aggr_var=[],
        addr_var=[],
        bin_var=[],
        living=False,
        complex_distance=5.0,
    )

    merged_rows = result.loc[result["status"] == STATUS_TO_JOIN]
    non_join_rows = result.loc[result["status"] == STATUS_NON_JOIN]

    assert len(result) == 3
    assert len(merged_rows) == 1
    assert len(non_join_rows) == 2
    assert merged_rows.iloc[0]["merged_id"] == "1"
    assert set(non_join_rows["merged_id"]) == {2, 3}


# ---------------------------------------------------------------------------
# _split_non_living_complex_rows
# ---------------------------------------------------------------------------


def test_split_non_living_complex_rows_merges_within_threshold() -> None:
    """Test split non living complex rows merges within threshold."""
    group = pd.DataFrame(
        [
            {"id": 1, "geom": "POINT (0 0)", "addr_distance": 0.0},
            {"id": 2, "geom": "POINT (3 0)", "addr_distance": 3.0},
            {"id": 3, "geom": "POINT (10 0)", "addr_distance": 10.0},
        ]
    )

    complex_rows, non_complex_rows = _split_non_living_complex_rows(
        group, geom_col="geom", addr_distance_col="addr_distance", threshold=5.0
    )

    assert list(complex_rows["id"]) == [1, 2]
    assert list(non_complex_rows["id"]) == [3]


def test_split_non_living_complex_rows_keeps_only_address_row_when_geometry_is_invalid() -> None:
    """Test split non living complex rows keeps only address row when geometry is invalid."""
    group = pd.DataFrame(
        [
            {"id": 1, "geom": None, "addr_distance": 0.0},
            {"id": 2, "geom": "POINT (2 0)", "addr_distance": 2.0},
        ]
    )

    complex_rows, non_complex_rows = _split_non_living_complex_rows(
        group, geom_col="geom", addr_distance_col="addr_distance", threshold=5.0
    )

    assert len(complex_rows) == 1
    assert complex_rows.iloc[0]["id"] == 1
    assert len(non_complex_rows) == 1
    assert non_complex_rows.iloc[0]["id"] == 2


def test_split_non_living_complex_rows_none_beyond_threshold_are_not_merged() -> None:
    """Test split non living complex rows none beyond threshold are not merged."""
    group = pd.DataFrame(
        [
            {"id": 1, "geom": "POINT (0 0)", "addr_distance": 0.0},
            {"id": 2, "geom": "POINT (100 0)", "addr_distance": 100.0},
            {"id": 3, "geom": "POINT (200 0)", "addr_distance": 200.0},
        ]
    )

    complex_rows, non_complex_rows = _split_non_living_complex_rows(
        group, geom_col="geom", addr_distance_col="addr_distance", threshold=5.0
    )

    assert len(complex_rows) == 1
    assert complex_rows.iloc[0]["id"] == 1
    assert list(non_complex_rows["id"]) == [2, 3]


def test_split_non_living_complex_rows_none_geometry_treated_as_infinite_distance() -> None:
    """Test split non living complex rows none geometry treated as infinite distance."""
    group = pd.DataFrame(
        [
            {"id": 1, "geom": "POINT (0 0)", "addr_distance": 0.0},
            {"id": 2, "geom": None, "addr_distance": 3.0},
        ]
    )

    complex_rows, non_complex_rows = _split_non_living_complex_rows(
        group, geom_col="geom", addr_distance_col="addr_distance", threshold=5.0
    )

    assert len(complex_rows) == 1
    assert complex_rows.iloc[0]["id"] == 1
    assert len(non_complex_rows) == 1
    assert non_complex_rows.iloc[0]["id"] == 2


# ---------------------------------------------------------------------------
# _find_addr_type
# ---------------------------------------------------------------------------


def test_find_addr_type_splits_by_address_building_type() -> None:
    """Test find addr type splits by address building type."""
    group = pd.DataFrame(
        [
            {"id": 1, "functional": "office", "addr_distance": 0.0},
            {"id": 2, "functional": "office", "addr_distance": 3.0},
            {"id": 3, "functional": "warehouse", "addr_distance": 5.0},
        ]
    )

    same, diff = _find_addr_type(group, cond1="functional", addr_distance="addr_distance")

    assert list(same["id"]) == [1, 2]
    assert list(diff["id"]) == [3]


def test_find_addr_type_uses_min_addr_distance_as_address_building() -> None:
    """Test find addr type uses min addr distance as address building."""
    group = pd.DataFrame(
        [
            {"id": 1, "functional": "warehouse", "addr_distance": 5.0},
            {"id": 2, "functional": "office", "addr_distance": 0.0},
            {"id": 3, "functional": "office", "addr_distance": 3.0},
        ]
    )

    same, diff = _find_addr_type(group, cond1="functional", addr_distance="addr_distance")

    assert list(same["id"]) == [2, 3]
    assert list(diff["id"]) == [1]


# ---------------------------------------------------------------------------
# divide_inw_bdot
# ---------------------------------------------------------------------------


def test_divide_inw_bdot_excluded_rows_get_inventory_no_and_unknown_status() -> None:
    """Test divide inw bdot excluded rows get inventory no and unknown status."""
    data = pd.DataFrame(
        [
            {"id": 1, "detail": "excluded_type", "ulica": "Dluga", "numer": "1"},
            {"id": 2, "detail": "normal", "ulica": "Dluga", "numer": "2"},
        ]
    )

    result = divide_inw_bdot(
        data=data,
        divide_var="detail",
        divide_values=["excluded_type"],
        col_to_keep=["id", "ulica", "numer"],
        ulica="ulica",
        numer="numer",
    )

    excluded = result["bdot_excluded"]
    assert excluded.iloc[0]["inwentaryzacja"] == INVENTORY_NO
    assert excluded.iloc[0]["status"] == STATUS_UNKNOWN
    assert excluded.iloc[0]["merged_id"] == 1


def test_divide_inw_bdot_fixture_backed_case_1064_excludes_non_inventory_building() -> None:
    """Test divide inw bdot fixture backed case 1064 excludes non inventory building."""
    data = get_building_rows(1064)

    result = divide_inw_bdot(
        data=data,
        divide_var="funkcja_szczegolowa_budynku",
        divide_values=["budynek gospodarczy"],
        col_to_keep=["id", "ulica", "numer_porzadkowy", "funkcja_szczegolowa_budynku"],
        ulica="ulica",
        numer="numer_porzadkowy",
    )

    excluded = result["bdot_excluded"]
    included = result["bdot_included"]

    assert excluded[["test_id", "inwentaryzacja", "status"]].to_dict("records") == [
        {"test_id": 1064, "inwentaryzacja": INVENTORY_NO, "status": STATUS_UNKNOWN}
    ]
    assert included["funkcja_szczegolowa_budynku"].tolist() == ["pawilon handlowo-usługowy"]


def test_divide_inw_bdot_included_rows_get_address_key() -> None:
    """Test divide inw bdot included rows get address key."""
    data = pd.DataFrame(
        [
            {"id": 1, "detail": "normal", "ulica": "Dluga", "numer": "1"},
            {"id": 2, "detail": "normal", "ulica": "Krotka", "numer": "5"},
        ]
    )

    result = divide_inw_bdot(
        data=data,
        divide_var="detail",
        divide_values=["excluded_type"],
        col_to_keep=["id", "ulica", "numer"],
        ulica="ulica",
        numer="numer",
    )

    included = result["bdot_included"]
    assert list(included["bdot_key"]) == ["Dluga_1", "Krotka_5"]


# ---------------------------------------------------------------------------
# conditional_split_building
# ---------------------------------------------------------------------------


def test_conditional_split_building_single_key_goes_to_ready() -> None:
    """Test conditional split building single key goes to ready."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
        ]
    )

    result = conditional_split_building(
        data=data,
        cond1="functional",
        living=["apartment"],
        geom="geom",
        id="id",
        addr_distance="addr_distance",
    )

    assert len(result["ready_data"]) == 1
    assert result["ready_data"].iloc[0]["status"] == STATUS_TO_JOIN
    assert result["living"].empty
    assert result["non_living"].empty


def test_conditional_split_building_living_groups_stay_in_living() -> None:
    """Test conditional split building living groups stay in living."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "apartment", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "A", "functional": "apartment", "addr_distance": 3.0, "geom": "POINT (3 0)"},
        ]
    )

    result = conditional_split_building(
        data=data,
        cond1="functional",
        living=["apartment"],
        geom="geom",
        id="id",
        addr_distance="addr_distance",
    )

    assert result["ready_data"].empty
    assert len(result["living"]) == 2
    assert result["non_living"].empty


def test_conditional_split_building_non_living_groups_stay_in_non_living() -> None:
    """Test conditional split building non living groups stay in non living."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "A", "functional": "office", "addr_distance": 3.0, "geom": "POINT (3 0)"},
        ]
    )

    result = conditional_split_building(
        data=data,
        cond1="functional",
        living=["apartment"],
        geom="geom",
        id="id",
        addr_distance="addr_distance",
    )

    assert result["ready_data"].empty
    assert result["living"].empty
    assert len(result["non_living"]) == 2


def test_conditional_split_building_mixed_functional_types_get_non_join_status() -> None:
    """Test conditional split building mixed functional types get non join status."""
    data = pd.DataFrame(
        [
            {"id": 1, "bdot_key": "A", "functional": "office", "addr_distance": 0.0, "geom": "POINT (0 0)"},
            {"id": 2, "bdot_key": "A", "functional": "warehouse", "addr_distance": 3.0, "geom": "POINT (3 0)"},
        ]
    )

    result = conditional_split_building(
        data=data,
        cond1="functional",
        living=["apartment"],
        geom="geom",
        id="id",
        addr_distance="addr_distance",
    )

    ready = result["ready_data"]
    non_join = ready[ready["status"] == STATUS_NON_JOIN]
    assert len(non_join) == 1
    assert non_join.iloc[0]["id"] == 2


# ---------------------------------------------------------------------------
# create_pyszny_bdot
# ---------------------------------------------------------------------------


def test_create_pyszny_bdot_combines_all_parts() -> None:
    """Test create pyszny bdot combines all parts."""
    ready = pd.DataFrame([{"id": 1, "status": STATUS_TO_JOIN}])
    living = pd.DataFrame([{"id": 2, "status": STATUS_TO_JOIN}])
    nonliving = pd.DataFrame([{"id": 3, "status": STATUS_TO_JOIN}])
    excluded = pd.DataFrame([{"id": 4}])

    result = create_pyszny_bdot(ready, living, nonliving, excluded)

    assert len(result) == 4
    assert set(result["id"]) == {1, 2, 3, 4}
    merged = result[result["id"].isin([1, 2, 3])]
    assert (merged["inwentaryzacja"] == INVENTORY_YES).all()


def test_create_pyszny_bdot_excluded_rows_keep_inventory_no() -> None:
    """Test create pyszny bdot excluded rows keep inventory no."""
    ready = pd.DataFrame(columns=["id", "status"])
    living = pd.DataFrame(columns=["id", "status"])
    nonliving = pd.DataFrame(columns=["id", "status"])
    excluded = pd.DataFrame([{"id": 4, "inwentaryzacja": INVENTORY_NO, "status": STATUS_UNKNOWN}])

    result = create_pyszny_bdot(ready, living, nonliving, excluded)

    assert result.iloc[0]["inwentaryzacja"] == INVENTORY_NO


def test_create_pyszny_bdot_empty_parts() -> None:
    """Test create pyszny bdot empty parts."""
    empty = pd.DataFrame(columns=["id", "status"])
    excluded = pd.DataFrame(columns=["id"])

    result = create_pyszny_bdot(empty, empty, empty, excluded)

    assert len(result) == 0
