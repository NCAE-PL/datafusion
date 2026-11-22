"""Merging and inventory-related utilities for BDOT processing.

Contains functions for splitting and merging building records, spatial
clustering and final dataset assembly.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

import pandas as pd

from .constants import (
    DEFAULT_COMPLEX_DISTANCE,
    INVENTORY_NO,
    INVENTORY_YES,
    STATUS_NON_JOIN,
    STATUS_TO_JOIN,
    STATUS_UNKNOWN,
)
from .geom_utils import _merge_building_geometries_and_attributes, _safe_wkt_parse
from .helpers import _create_address_key

logger = logging.getLogger(__name__)


def _split_non_living_complex_rows(
    group: pd.DataFrame,
    geom_col: str,
    addr_distance_col: str,
    threshold: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split non-living buildings into mergeable and non-mergeable subsets.

    Only buildings within ``threshold`` of the address building are eligible
    for merging. This intentionally does not allow chain-merging through
    intermediate buildings.
    """
    geoms = group[geom_col].map(_safe_wkt_parse)
    addr_idx = group[addr_distance_col].astype(float).idxmin()
    addr_geom = geoms.loc[addr_idx] if addr_idx in geoms.index else None

    if addr_geom is None:
        logger.warning(
            "Address building (idx=%s) has invalid geometry. Keeping only the address row in the merged complex.",
            addr_idx,
        )
        complex_rows = group.loc[[addr_idx]].copy()
    else:
        distances = pd.Series(
            [addr_geom.distance(current) if current is not None else float("inf") for current in geoms],
            index=geoms.index,
        )
        complex_rows = group.loc[distances[distances <= threshold].index].copy()

    non_complex_rows = group.loc[~group.index.isin(complex_rows.index)].copy()
    return complex_rows, non_complex_rows


def _find_addr_type(group: pd.DataFrame, cond1: str, addr_distance: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Find address building type and divide buildings into categories.

    Returns tuple (same_type, diff_type).
    """
    row_addr = group[addr_distance].astype(float).idxmin()
    inclusion_value = group.loc[row_addr, cond1]
    same_type = group.loc[group[cond1] == inclusion_value].copy()
    diff_type = group.loc[group[cond1] != inclusion_value].copy()
    return same_type, diff_type


def divide_inw_bdot(
    data: pd.DataFrame,
    divide_var: str,
    divide_values: Iterable[str],
    col_to_keep: Iterable[str],
    ulica: str,
    numer: str,
) -> dict[str, pd.DataFrame]:
    """
    Split BDOT records into inventory-included and inventory-excluded datasets.

    Args:
        data: Building records to split.
        divide_var: Column whose values determine exclusion from inventory processing.
        divide_values: Values in ``divide_var`` that identify excluded records.
        col_to_keep: Columns retained in the included subset.
        ulica: Street-name column used to construct the address key.
        numer: House-number column used to construct the address key.

    Returns:
        A dictionary containing ``bdot_excluded`` and ``bdot_included`` DataFrames with inventory metadata and
        generated address keys.

    Raises:
        KeyError: If a required input or retained column is missing.
    """
    bdot_excluded = data.loc[data[divide_var].isin(list(divide_values))].copy()
    bdot_excluded["inwentaryzacja"] = INVENTORY_NO
    bdot_excluded["status"] = STATUS_UNKNOWN
    bdot_excluded["n"] = 1
    bdot_excluded["merged_id"] = bdot_excluded["id"]

    bdot_included = data.loc[~data[divide_var].isin(list(divide_values))].copy()
    bdot_included = bdot_included[list(col_to_keep)].copy()
    bdot_included["n"] = 1

    bdot_included["bdot_key"] = _create_address_key(bdot_included[ulica], bdot_included[numer])
    bdot_excluded["bdot_key"] = _create_address_key(bdot_excluded[ulica], bdot_excluded[numer])

    return {"bdot_excluded": bdot_excluded, "bdot_included": bdot_included}


def conditional_split_building(
    data: pd.DataFrame,
    cond1: str,
    living: Iterable[str],
    geom: str,
    id: str,
    addr_distance: str,
) -> dict[str, pd.DataFrame]:
    """
    Partition buildings into ready, residential, and non-residential groups.

    Args:
        data: BDOT records containing address keys and building classifications.
        cond1: Column containing the building classification.
        living: Classification values treated as residential.
        geom: Geometry column name.
        id: Identifier column copied to ``merged_id`` for ready records.
        addr_distance: Column used to identify the address building within non-residential groups.

    Returns:
        A dictionary containing ``ready_data``, ``non_living``, and ``living`` DataFrames.

    Raises:
        KeyError: If a required column is missing.
        ValueError: If values in ``addr_distance`` cannot be converted to floating-point numbers.

    Note:
        The ``geom`` parameter is accepted but is not used by the current implementation. Verify whether geometry
        was
        intended to influence this partitioning step.
    """
    df = data.copy()
    df["n"] = 1
    counts = df.groupby("bdot_key", as_index=False).agg(n=("bdot_key", "size"))
    single_keys = set(counts.loc[counts["n"] == 1, "bdot_key"])
    ready_data = df.loc[df["bdot_key"].isin(single_keys)].copy()
    data_modify = df.loc[~df["bdot_key"].isin(single_keys)].copy()

    living_data = data_modify.loc[data_modify[cond1].isin(list(living))].copy()
    non_living = data_modify.loc[~data_modify[cond1].isin(list(living))].copy()

    for sub in [living_data, non_living]:
        c = sub.groupby("bdot_key").size().reset_index(name="n")
        sk = set(c.loc[c["n"] == 1, "bdot_key"])
        ready_data = pd.concat([ready_data, sub.loc[sub["bdot_key"].isin(sk)]], ignore_index=True)
        if sub is living_data:
            living_data = sub.loc[~sub["bdot_key"].isin(sk)].copy()
        else:
            non_living = sub.loc[~sub["bdot_key"].isin(sk)].copy()

    ready_non_living_parts: list[pd.DataFrame] = []
    same_type_parts: list[pd.DataFrame] = []
    for _key, grp in non_living.groupby("bdot_key"):
        same, diff = _find_addr_type(grp, cond1=cond1, addr_distance=addr_distance)
        if not diff.empty:
            diff = diff.copy()
            diff["status"] = STATUS_NON_JOIN
            ready_non_living_parts.append(diff)
        if not same.empty:
            same_type_parts.append(same)

    ready_non_living = (
        pd.concat(ready_non_living_parts, ignore_index=True)
        if ready_non_living_parts
        else pd.DataFrame(columns=non_living.columns)
    )
    non_living_same = (
        pd.concat(same_type_parts, ignore_index=True) if same_type_parts else pd.DataFrame(columns=non_living.columns)
    )

    living_data["status"] = STATUS_TO_JOIN
    ready_data["status"] = STATUS_TO_JOIN
    ready_data = pd.concat([ready_data, ready_non_living], ignore_index=True)
    ready_data["merged_id"] = ready_data[id]
    return {
        "ready_data": ready_data,
        "non_living": non_living_same,
        "living": living_data,
    }


def merge_building(
    data: pd.DataFrame,
    merge_var: str,
    id: str,
    geom: str,
    bdot_key: str,
    addr_distance: str,
    aggr_var: Iterable[str],
    addr_var: Iterable[str],
    bin_var: Iterable[str],
    living: bool,
    complex_distance: float | None = None,
) -> pd.DataFrame:
    """
    Merge building groups and preserve rows that are not eligible for merging.

    Args:
        data: Building records grouped by address and functional classification.
        merge_var: Column combined with the address key to define merge groups.
        id: Building identifier column used to create ``merged_id`` values.
        geom: Geometry column passed to the geometry-merging helper.
        bdot_key: Address-key column.
        addr_distance: Column used to select the address building.
        aggr_var: Columns aggregated while records are merged.
        addr_var: Address columns retained from the address building.
        bin_var: Binary columns aggregated while records are merged.
        living: Whether groups should use residential merging behavior.
        complex_distance: Maximum distance from the address building for non-residential merging. The configured
            default is used when this value is ``None``.

        Returns:
            Merged building records combined with singleton and non-mergeable records.

        Raises:
            KeyError: If a required column is missing.
            ValueError: If the distance threshold or address-distance values cannot be converted to floats.

        Side Effects:
            May write warnings through the module logger when an address building has invalid geometry.
    """
    df = data.copy()
    df["functional_split"] = df[bdot_key].astype(str) + "_" + df[merge_var].astype(str)
    groups = {k: v.copy() for k, v in df.groupby("functional_split")}
    ready_parts = []
    to_merge_parts = []
    for _k, g in groups.items():
        if len(g) == 1:
            part = g.copy()
            part["merged_id"] = part[id]
            part.drop(columns=["functional_split"], inplace=True)
            if not living:
                part["status"] = STATUS_TO_JOIN
            ready_parts.append(part)
        else:
            to_merge_parts.append(g)

    merged_rows = []
    if living:
        for g in to_merge_parts:
            merged_rows.append(
                _merge_building_geometries_and_attributes(
                    g, id, geom, addr_distance, list(addr_var), list(aggr_var), list(bin_var)
                )
            )
    else:
        threshold = float(complex_distance if complex_distance is not None else DEFAULT_COMPLEX_DISTANCE)
        for g in to_merge_parts:
            complex_rows, non_complex_rows = _split_non_living_complex_rows(
                group=g,
                geom_col=geom,
                addr_distance_col=addr_distance,
                threshold=threshold,
            )
            if not complex_rows.empty:
                merged_rows.append(
                    _merge_building_geometries_and_attributes(
                        complex_rows,
                        id,
                        geom,
                        addr_distance,
                        list(addr_var),
                        list(aggr_var),
                        list(bin_var),
                    )
                )
            if not non_complex_rows.empty:
                non_complex_rows = non_complex_rows.copy()
                non_complex_rows = non_complex_rows.drop(columns=["functional_split"])
                non_complex_rows["status"] = STATUS_NON_JOIN
                non_complex_rows["merged_id"] = non_complex_rows[id]
                ready_parts.append(non_complex_rows)

    temp_df = pd.concat(merged_rows, ignore_index=True) if merged_rows else pd.DataFrame()
    ready_df = pd.concat(ready_parts, ignore_index=True) if ready_parts else pd.DataFrame(columns=df.columns)
    out = pd.concat([temp_df, ready_df], ignore_index=True, sort=False)
    return out


def create_pyszny_bdot(
    data_ready: pd.DataFrame,
    data_living: pd.DataFrame,
    data_nonliving: pd.DataFrame,
    data_excluded: pd.DataFrame,
) -> pd.DataFrame:
    """Assemble the final BDOT dataset from processed and excluded subsets.

    Args:
        data_ready: Records that required no group merge.
        data_living: Merged residential records.
        data_nonliving: Merged or retained non-residential records.
        data_excluded: Records excluded from inventory processing.

    Returns:
        Concatenated records with inventory status assigned to processed rows and excluded rows aligned to the
        output schema.
    """
    final_merged = pd.concat([data_ready, data_living, data_nonliving], axis=0, ignore_index=True)
    final_merged["inwentaryzacja"] = INVENTORY_YES
    excluded = data_excluded.reindex(columns=final_merged.columns)
    return pd.concat([final_merged, excluded], axis=0, ignore_index=True)


__all__ = [
    "_find_addr_type",
    "_split_non_living_complex_rows",
    "divide_inw_bdot",
    "conditional_split_building",
    "merge_building",
    "create_pyszny_bdot",
]
