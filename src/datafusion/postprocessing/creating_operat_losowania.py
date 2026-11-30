"""Create sampling frame based on merged building and CEEB data.

Performs final cleaning procedure. Most of them aim to reduce data fragmentation, with a lower priority assigned
to domestic hot water sources. One the most important procedure in that module is mapping building function to
building_type.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import (
    COLUMN_CO_SOURCE,
    COLUMN_CWU_SOURCE,
    COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
    COLUMN_GAS_CONNECTED,
    COLUMN_H3_CONNECTIVITY,
    COLUMN_HEAT_CONNECTED,
    GROUPING_COLUMNS_OPERAT_A,
    GROUPING_COLUMNS_OPERAT_B,
    TABLE_HEAT_SOURCE_RESULT,
    TABLE_NON_MERGED_BDOT,
    TABLE_OPERAT_LOSOWANIA,
    VALUE_DISTRICT_HEATING,
    VALUE_GAS_BOILER,
)
from datafusion.postprocessing.helpers.helpers_creating_operat_losowania import (
    equal_or_nan_with_tolerance,
    print_summary_statistics,
)
from datafusion.utils.crud import load_dataframe_from_db, save_dataframe_to_db
from datafusion.utils.validation import require_columns

logger = logging.getLogger(__name__)

# ---------------------------
# Config & I/O
# ---------------------------


def read_inputs(engine: Engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read inputs for creating_operat_losowania from database.

    Args:
        engine: SQLAlchemy engine for database connection.

    Returns:
        Tuple with revised inventory and non-merged BDOT dataframes.

    Raises:
        ValueError: If revised inventory is empty.
    """
    revised_inventory = load_dataframe_from_db(engine, TABLE_HEAT_SOURCE_RESULT)
    non_merged_bdot = load_dataframe_from_db(engine, TABLE_NON_MERGED_BDOT)

    if revised_inventory.empty:
        raise ValueError("Read_to_operat is empty.")
    if non_merged_bdot.empty:
        logger.warning("Non merged bdot is empty.")

    return (
        revised_inventory,
        non_merged_bdot,
    )


def normalize_string(dataframe: pd.DataFrame, columns: Iterable[str], lowercase: bool = False) -> None:
    """Normalize text columns by stripping whitespace and optionally converting to lowercase.

    Args:
        dataframe: Dataframe with columns to normalize.
        columns: Columns to normalize.
        lowercase: Whether to convert values to lowercase.
    """
    for column in columns:
        if column in dataframe.columns:
            series = dataframe[column].astype(str).str.strip()
            dataframe[column] = series.str.lower() if lowercase else series
        else:
            logger.warning(
                "normalize_string: column %s not present – skipping normalization.",
                column,
            )


# ---------------------------
# Core of logic
# ---------------------------


def apply_connectivity_flags(dataframe: pd.DataFrame) -> None:
    """Perform correction of connectivity based on presence of district heat source (or gas source).

    Args:
        dataframe: Dataframe updated in place with connectivity flags.
    """
    if dataframe.empty:
        logger.warning("apply_connectivity_flags: dataframe is empty – nothing to do.")
        return

    require_columns(
        dataframe,
        [COLUMN_CO_SOURCE, COLUMN_CWU_SOURCE],
        context="apply_connectivity_flags",
    )

    dataframe[COLUMN_HEAT_CONNECTED] = False
    dataframe[COLUMN_GAS_CONNECTED] = False
    dataframe[COLUMN_H3_CONNECTIVITY] = False

    heat_mask = dataframe[COLUMN_CO_SOURCE].notna() & (
        (dataframe[COLUMN_CO_SOURCE] == VALUE_DISTRICT_HEATING)
        | (dataframe[COLUMN_CWU_SOURCE] == VALUE_DISTRICT_HEATING)
    )
    dataframe.loc[heat_mask, [COLUMN_HEAT_CONNECTED, COLUMN_H3_CONNECTIVITY]] = True

    gas_mask = dataframe[COLUMN_CO_SOURCE].notna() & (
        (dataframe[COLUMN_CO_SOURCE] == VALUE_GAS_BOILER) | (dataframe[COLUMN_CWU_SOURCE] == VALUE_GAS_BOILER)
    )
    dataframe.loc[gas_mask, COLUMN_GAS_CONNECTED] = True


def optional_solar_swap(
    revised_inventory: pd.DataFrame,
    solar_enabled: bool,
    solar_centralne_value: str,
    solar_cwu_value: str,
    solar_replacement_value: str,
) -> pd.DataFrame:
    """Optionally replace solar collector sources with electric heating.

    Applies to the whole inventory, so both operat A and operat B inputs
    see the replacement. No filtering is performed here; use
    `make_a_subset` to select declaration type 'A' records.

    If solar_enabled is True, solar collector values are replaced with
    solar_replacement_value:
        - Values matching solar_centralne_value in the central heating
          source column are replaced.
        - Values matching solar_cwu_value in the domestic hot water
          source column are replaced.

    The input DataFrame is not modified.

    Args:
        revised_inventory: DataFrame containing revised building inventory
            records, including central heating and domestic hot water
            energy sources.
        solar_enabled: Whether to replace solar collector sources with
            the specified replacement value.
        solar_centralne_value: Value identifying solar collectors in the
            central heating source column.
        solar_cwu_value: Value identifying solar collectors in the
            domestic hot water source column.
        solar_replacement_value: Replacement value assigned to matching
            solar collector entries when solar_enabled is True.

    Returns:
        pd.DataFrame: A copy of the inventory, optionally with replaced
            energy source values.

        Returns an empty DataFrame if the input is empty.
    """
    if revised_inventory.empty:
        logger.warning("optional_solar_swap: input is empty.")
        return revised_inventory.copy()

    require_columns(
        revised_inventory,
        [COLUMN_CO_SOURCE, COLUMN_CWU_SOURCE],
        context="optional_solar_swap",
    )

    result = revised_inventory.copy()
    if solar_enabled:
        result.loc[result[COLUMN_CO_SOURCE] == solar_centralne_value, COLUMN_CO_SOURCE] = solar_replacement_value
        result.loc[result[COLUMN_CWU_SOURCE] == solar_cwu_value, COLUMN_CWU_SOURCE] = solar_replacement_value

    return result


def make_a_subset(
    revised_inventory: pd.DataFrame,
) -> pd.DataFrame:
    """Create a subset of inventory records for declaration type 'A' (excluding public buildings).

    Args:
        revised_inventory: DataFrame containing revised building inventory
            records, including declaration types, functional categories,
            and central heating and domestic hot water energy sources.

    Returns:
        pd.DataFrame: A copy of the filtered inventory subset.

        Returns an empty DataFrame if the input is empty or no records
        satisfy the filtering conditions.
    """
    if revised_inventory.empty:
        logger.warning("make_a_subset: input is empty.")
        return revised_inventory.copy()

    require_columns(
        revised_inventory,
        ["typ_deklaracji", COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN],
        context="make_a_subset",
    )

    subset_a = revised_inventory[
        (revised_inventory["typ_deklaracji"] == "A")
        & (revised_inventory[COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN] != "Budynki publiczne")
    ].copy()

    if subset_a.empty:
        logger.warning("make_a_subset: subset A is empty after filters.")
        return subset_a

    return subset_a


def build_operat_a(operat_a_with_trash_input: pd.DataFrame, ratio_threshold_a: float) -> pd.DataFrame:
    """Remove trash zones in A according to share threshold (ratio_threshold_a).

    It replace, if it is possibly, a domestic hot water source with a central heating source.
    No records is deleted. I will print in logs number of zones and hot water which was replaced.

    Args:
        operat_a_with_trash_input : input operat A with weights and grouping vars.
        ratio_threshold_a : maximum share threshold for marking groups to replacement.

    Returns:
        operat A with updated CWU assignments and 'losowania' flag.
    """
    if operat_a_with_trash_input.empty:
        logger.warning("build_operat_a: input is empty – returning empty operat_a.")
        return operat_a_with_trash_input.copy().assign(losowania="A")

    require_columns(
        operat_a_with_trash_input,
        [*GROUPING_COLUMNS_OPERAT_A, "weight"],
        context="build_operat_a",
    )

    operat_a = operat_a_with_trash_input.copy()

    trash_groups = (
        operat_a.groupby(
            GROUPING_COLUMNS_OPERAT_A,
            dropna=False,
        )["weight"]
        .sum()
        .reset_index(name="weight_sum")
    )

    for col in GROUPING_COLUMNS_OPERAT_A:
        if col in operat_a.columns and trash_groups[col].dtype != operat_a[col].dtype:
            trash_groups[col] = trash_groups[col].astype(operat_a[col].dtype)

    total_weight = trash_groups["weight_sum"].sum()
    if total_weight == 0 or pd.isna(total_weight):
        logger.warning("A: sum of weights in groups = 0/NaN – I am disregarding hot water exchanges.")
        selected_trash_groups = trash_groups.iloc[0:0].copy()
    else:
        selected_trash_groups = (
            trash_groups.assign(prop=lambda dataframe: dataframe["weight_sum"] / total_weight)
            .query("prop <= @ratio_threshold_a")
            .assign(new_cwu=lambda dataframe: dataframe[COLUMN_CO_SOURCE])
        )

    number_of_trash_groups = len(selected_trash_groups)

    affected_rows = (
        operat_a.merge(
            selected_trash_groups[GROUPING_COLUMNS_OPERAT_A],
            on=GROUPING_COLUMNS_OPERAT_A,
            how="inner",
        ).shape[0]
        if number_of_trash_groups > 0
        else 0
    )
    logger.info(
        "A: number of garbage zones with cwu→central replacement: %d (records affected: %d)",
        number_of_trash_groups,
        affected_rows,
    )

    if number_of_trash_groups > 0:
        operat_a = operat_a.merge(
            selected_trash_groups[[*GROUPING_COLUMNS_OPERAT_A, "new_cwu"]],
            on=GROUPING_COLUMNS_OPERAT_A,
            how="left",
        )
        operat_a[COLUMN_CWU_SOURCE] = np.where(
            operat_a["new_cwu"].notna(), operat_a["new_cwu"], operat_a[COLUMN_CWU_SOURCE]
        )
        operat_a = operat_a.drop(columns=["new_cwu"], errors="ignore")

    return operat_a.assign(losowania="A")


def build_operat_b(
    revised_inventory: pd.DataFrame,
    tourism_functions: set[str],
    threshold_b_ratio: float,
    float_tolerance: float,
) -> pd.DataFrame:
    """Build operat B from revised inventory.

    Uses special handling of declaration types, usable area adjustments, and removal of low-share ("trash") hot
    water groups. Removing trash zones work as same as in build_operat_a so it is based on replacemnet hot
    water devices not removing records.

    Args:
        revised_inventory : input CEEB-like inventory.
        tourism_functions : functions treated as tourism for A→B extraction.
        threshold_b_ratio : max share threshold for marking groups as trash.
        float_tolerance : tolerance for comparing areas.

    Returns:
        operat B with 'losowania' flag, replaced domestic hot warer source and area adjustment.
    """
    if revised_inventory.empty:
        logger.warning("build_operat_B: revised_inventory is empty – returning empty B.")
        return revised_inventory.copy()

    require_columns(
        revised_inventory,
        [
            "merged_id",
            "typ_deklaracji",
            "pow_obrysu_m2",
            "pow_uzytkowa_m2",
            COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
            "funkcja_szczegolowa_budynku",
            "id",
            COLUMN_CO_SOURCE,
            COLUMN_CWU_SOURCE,
            COLUMN_H3_CONNECTIVITY,
        ],
        context="build_operat_b",
    )

    ceeb = revised_inventory.copy()
    ceeb["typ_deklaracji"] = ceeb["typ_deklaracji"].astype(str).str.strip()

    residential_general_functions = {
        "Budynki o trzech i więcej mieszkaniach",
        "Budynki mieszkalne jednorodzinne",
        "Budynki o dwóch mieszkaniach i wielomieszkaniowe",
    }
    tourism_functions_normalized = {value.strip().lower() for value in tourism_functions}

    residential_mask = ceeb[COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN].isin(residential_general_functions)
    type_a_mask = ceeb["typ_deklaracji"].eq("A")
    type_b_mask = ceeb["typ_deklaracji"].eq("B")
    tourism_mask = (
        ceeb["funkcja_szczegolowa_budynku"].astype(str).str.strip().str.lower().isin(tourism_functions_normalized)
    )

    # Rules:
    # 1) residential functions -> keep B declarations (A stays in operat A)
    # 2) non-residential functions -> keep B declarations
    # 3) non-residential tourism + A declaration -> move to B (type set to B)
    include_mask = type_b_mask | ((~residential_mask) & type_a_mask & tourism_mask)
    operat_b = ceeb.loc[include_mask].copy()
    moved_a_to_b_mask = (~operat_b[COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN].isin(residential_general_functions)) & (
        operat_b["typ_deklaracji"].eq("A")
    )
    operat_b.loc[moved_a_to_b_mask, "typ_deklaracji"] = "B"

    # Area correction applies only for residential B declarations.
    residential_b_mask = operat_b[COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN].isin(residential_general_functions) & operat_b[
        "typ_deklaracji"
    ].eq("B")
    equal_mask = equal_or_nan_with_tolerance(operat_b["pow_obrysu_m2"], operat_b["pow_uzytkowa_m2"], float_tolerance)
    operat_b.loc[residential_b_mask & equal_mask, "pow_uzytkowa_m2"] = (
        operat_b.loc[residential_b_mask & equal_mask, "pow_obrysu_m2"] * 0.5
    )
    operat_b.loc[residential_b_mask & (~equal_mask), "pow_uzytkowa_m2"] = operat_b.loc[
        residential_b_mask & (~equal_mask), "pow_obrysu_m2"
    ]

    if operat_b.empty:
        logger.warning("build_operat_b: operat_b empty after combining parts.")
        return operat_b.assign(losowania="B")

    counts = (
        operat_b.groupby([COLUMN_CO_SOURCE, COLUMN_CWU_SOURCE, COLUMN_H3_CONNECTIVITY], dropna=False)
        .size()
        .reset_index(name="n")
    )
    total_count = counts["n"].sum()
    if total_count == 0 or pd.isna(total_count):
        logger.warning("B: sum of group sizes = 0/NaN – I ignore hot water exchanges.")
        trash_b = counts.iloc[0:0].copy()
    else:
        trash_b = (
            counts.assign(prop=lambda dataframe: dataframe["n"] / total_count)
            .query("prop <= @threshold_b_ratio")
            .assign(new_cwu=lambda dataframe: dataframe[COLUMN_CO_SOURCE])
        )

    number_of_trash_groups = len(trash_b)
    affected_rows = (
        operat_b.merge(
            trash_b[GROUPING_COLUMNS_OPERAT_B],
            on=GROUPING_COLUMNS_OPERAT_B,
            how="inner",
        ).shape[0]
        if number_of_trash_groups > 0
        else 0
    )
    logger.info(
        "B: number of garbage zones with hot water replacement → central: %d (records affected: %d)",
        number_of_trash_groups,
        affected_rows,
    )

    if number_of_trash_groups > 0:
        operat_b = operat_b.merge(
            trash_b[
                [
                    *GROUPING_COLUMNS_OPERAT_B,
                    "new_cwu",
                ]
            ],
            on=GROUPING_COLUMNS_OPERAT_B,
            how="left",
        )
        operat_b[COLUMN_CWU_SOURCE] = np.where(
            operat_b["new_cwu"].notna(), operat_b["new_cwu"], operat_b[COLUMN_CWU_SOURCE]
        )
        operat_b = operat_b.drop(columns=["new_cwu"], errors="ignore")

    return operat_b.assign(losowania="B")


def assign_building_kind(
    operat: pd.DataFrame,
    operat_a: pd.DataFrame,
    operat_b: pd.DataFrame,
    by_general: dict[str, set[str]],
    by_specific: dict[str, set[str]],
) -> pd.DataFrame:
    """Assign building kind from general and specific mappings.

    Like 'rodzaj_row': first the general mapping sets the type, then the specific mapping only where it is still
    "inny", then the x_diff rule for B. Additional rule (x_diff) is needed, because building with residential
    and non-residential function can be only inference based on occurrence of records in both data sets.

    Args:
        operat: Dataframe after replacement of low frequently cwu source and usable area correction, which
            contain residential and non-residential building (merged build operat a and b).
        operat_a: Dataframe after build_operat_a.
        operat_b: Dataframe after build_operat_b.
        by_general: Mapping of general function names to building kinds.
        by_specific: Mapping of detailed function names to building kinds.

    Returns:
        Dataframe with assigned building_type.
    """
    if operat.empty:
        logger.warning("assign_building_kind: operat is empty – nothing to assign.")
        return operat

    require_columns(
        operat,
        [
            "nazwa_funkcji_ogolnej",
            "funkcja_szczegolowa_budynku",
            "losowania",
            "merged_id",
            COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
        ],
        context="assign_building_kind – operat",
    )
    require_columns(
        operat_a,
        ["merged_id", COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN],
        context="assign_building_kind – operat_a",
    )
    require_columns(
        operat_b,
        ["merged_id", COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN],
        context="assign_building_kind – operat_b",
    )

    building_kind_series = pd.Series("inny", index=operat.index)
    general_function = operat["nazwa_funkcji_ogolnej"]
    specific_function = operat["funkcja_szczegolowa_budynku"]

    for label, values in by_general.items():
        building_kind_series = building_kind_series.mask(general_function.isin(values), label)

    for label, values in by_specific.items():
        mask_new = (building_kind_series == "inny") & specific_function.isin(values)
        building_kind_series = building_kind_series.mask(mask_new, label)

    operat = operat.copy()
    operat["Rodzaj_budynku"] = building_kind_series

    non_public_id_list_b = operat_b.loc[
        operat_b[COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN] != "Budynki publiczne", "merged_id"
    ]
    non_public_id_list_a = operat_a.loc[
        operat_a[COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN] != "Budynki publiczne", "merged_id"
    ]
    x_diff = set(pd.unique(non_public_id_list_b)) - set(pd.unique(non_public_id_list_a))

    mask_b_in_diff = (operat["losowania"] == "B") & (operat["merged_id"].isin(x_diff))
    operat.loc[mask_b_in_diff, "Rodzaj_budynku"] = "inny"

    return operat


def apply_kamienica_rules(
    dataframe: pd.DataFrame,
    enabled: bool,
    monument_column: str,
    kamienica_column: str,
    apply_over: set[str],
) -> None:
    """Apply tenement house rules if enabled in config.

    This is remainder of presence building year in data, which is not open source data.

    Args:
        dataframe: Dataframe updated in place with tenement house assignments.
        enabled: Whether to apply the rules.
        monument_column: Column marking monuments.
        kamienica_column: Column marking tenement houses.
        apply_over: Building kinds the rules apply to.
    """
    if not enabled:
        return
    if dataframe.empty:
        logger.warning("apply_kamienica_rules: dataframe is empty – nothing to do.")
        return
    require_columns(
        dataframe,
        ["Rodzaj_budynku"],
        context="apply_kamienica_rules",
    )

    if monument_column in dataframe.columns:
        monument_mask = dataframe["Rodzaj_budynku"].isin(apply_over) & (dataframe[monument_column] == 1)
        dataframe.loc[monument_mask, "Rodzaj_budynku"] = "kamienica"
    if kamienica_column in dataframe.columns:
        kamienica_normalized = dataframe[kamienica_column].astype(str).str.strip().str.lower()
        kamienica_mask = dataframe["Rodzaj_budynku"].isin(apply_over) & (kamienica_normalized == "tak")
        dataframe.loc[kamienica_mask, "Rodzaj_budynku"] = "kamienica"


# ---------------------------
# Orchestration
# ---------------------------


def run_creating_operat_losowania(
    engine: Engine,
    config: PostprocessingConfig,
) -> None:
    """Build sampling operat (A + B + non-merged BDOT), apply rules, and save to database.

    Args:
        engine: SQLAlchemy engine for database connection.
        config: PostprocessingConfig instance.
    """
    thresholds = config.thresholds

    revised_inventory, non_merged_bdot = read_inputs(engine)

    normalization_config = config.normalize
    normalize_string(
        revised_inventory,
        normalization_config.columns,
        lowercase=normalization_config.lowercase,
    )

    apply_connectivity_flags(revised_inventory)

    if config.print_summaries.enabled:
        print_summary_statistics(revised_inventory)

    solar_config = config.solar_to_electric
    revised_inventory = optional_solar_swap(
        revised_inventory=revised_inventory,
        solar_enabled=solar_config.enabled,
        solar_centralne_value=solar_config.centralne_value,
        solar_cwu_value=solar_config.cwu_value,
        solar_replacement_value=solar_config.replacement,
    )

    subset_a = make_a_subset(revised_inventory)

    operat_losowania_a = build_operat_a(
        subset_a,
        ratio_threshold_a=thresholds.threshold_a_ratio,
    )

    operat_losowania_b = build_operat_b(
        revised_inventory=revised_inventory,
        tourism_functions=set(config.tourism_functions),
        threshold_b_ratio=thresholds.threshold_b_ratio,
        float_tolerance=thresholds.float_tol,
    )

    operat_losowania = pd.concat(
        [operat_losowania_a, operat_losowania_b],
        ignore_index=True,
    )

    non_merged_bdot = non_merged_bdot.copy()
    if not non_merged_bdot.empty:
        non_merged_bdot["losowania"] = "brak"
        operat_losowania = pd.concat([operat_losowania, non_merged_bdot], ignore_index=True)
    else:
        logger.warning("run_creating_operat_losowania: non_merged_bdot is empty.")

    building_kind_config = config.building_kind
    by_general = {key: set(value) for key, value in building_kind_config.by_general.model_dump().items()}
    by_specific = {key: set(value) for key, value in building_kind_config.by_specific.model_dump().items()}
    operat_losowania = assign_building_kind(
        operat=operat_losowania,
        operat_a=operat_losowania_a,
        operat_b=operat_losowania_b,
        by_general=by_general,
        by_specific=by_specific,
    )

    kamienica_config = config.kamienica_rules
    apply_kamienica_rules(
        operat_losowania,
        enabled=kamienica_config.enabled,
        monument_column=kamienica_config.monument_col,
        kamienica_column=kamienica_config.kamienica_col,
        apply_over=set(kamienica_config.apply_over),
    )

    save_dataframe_to_db(engine, operat_losowania, TABLE_OPERAT_LOSOWANIA)
    logger.info("Saved operat_losowania to database.")
    logger.info("Ended part Creating_operat_losowania.")
