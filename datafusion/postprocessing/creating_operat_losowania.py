from __future__ import annotations

from pathlib import Path
from typing import Dict, Set, Iterable, Tuple

import numpy as np
import pandas as pd
import yaml
import logging

logger = logging.getLogger(__name__)

from datafusion.postprocessing.helpers.helpers_global import (
    _require_columns,
    load_config,
)

from datafusion.postprocessing.helpers.helpers_creating_operat_losowania import (
    equal_or_nan_with_tolerance,
    print_summary_statistics,
)


# ---------------------------
# Config & I/O
# ---------------------------


def read_inputs(
    base_city_directory: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, Path, Path, Path]:
    """
    Read inputs for creating_operat_losowania.

    Reads:
      - ready_to_operat:     base/postprocessing/ready_to_operat.xlsx
      - non_merged_bdot_path:       base/postprocessing/operat_losowania.xlsx

    Returns:
        revised_inventory,non_merged_bdot,input_operat_path,
        output_operat_path,non_merged_bdot_path

    """
    input_operat_path = (
        base_city_directory / "postprocessing" / "ready_to_operat.xlsx"
    ).resolve()
    output_operat_path = (
        base_city_directory / "postprocessing" / "operat_losowania.xlsx"
    ).resolve()
    non_merged_bdot_path = (
        base_city_directory / "merged" / "non_merged_bdot.xlsx"
    ).resolve()

    if not input_operat_path.exists():
        raise FileNotFoundError(
            f"Input 'ready_to_operat' does not exist: {input_operat_path}"
        )
    if not non_merged_bdot_path.exists():
        raise FileNotFoundError(
            f"Input 'non_merged_bdot' does not exist: {non_merged_bdot_path}"
        )
    output_operat_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(
        "Input: ready_to_operat=%s, non_merged_bdot=%s",
        input_operat_path,
        non_merged_bdot_path,
    )
    logger.info("Output: operat_losowania=%s", output_operat_path)

    revised_inventory = pd.read_excel(input_operat_path)
    non_merged_bdot = pd.read_excel(non_merged_bdot_path)

    if revised_inventory.empty:
        raise ValueError("read_inputs: 'ready_to_operat.xlsx' is empty.")
    if non_merged_bdot.empty:
        logger.warning("read_inputs: 'non_merged_bdot.xlsx' is empty.")

    return (
        revised_inventory,
        non_merged_bdot,
        input_operat_path,
        output_operat_path,
        non_merged_bdot_path,
    )


def normalize_string(
    dataframe: pd.DataFrame, columns: Iterable[str], lowercase: bool = False
) -> None:
    """Normalize text columns by stripping whitespace and optionally converting
    to lowercase."""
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
    """Setting heat_connected / h3_connectivity / gas_connected — globally."""
    if dataframe.empty:
        logger.warning("apply_connectivity_flags: dataframe is empty – nothing to do.")
        return

    _require_columns(
        dataframe,
        ["centralne", "cwu"],
        context="apply_connectivity_flags",
    )

    if "heat_connected" not in dataframe.columns:
        dataframe["heat_connected"] = False
    if "gas_connected" not in dataframe.columns:
        dataframe["gas_connected"] = False
    if "h3_connectivity" not in dataframe.columns:
        dataframe["h3_connectivity"] = False

    heat_mask = dataframe["centralne"].notna() & (
        (dataframe["centralne"] == "Miejska sieć ciepłownicza")
        | (dataframe["cwu"] == "Miejska sieć ciepłownicza")
    )
    dataframe.loc[heat_mask, ["heat_connected", "h3_connectivity"]] = True

    gas_mask = dataframe["centralne"].notna() & (
        (dataframe["centralne"] == "Kocioł gazowy")
        | (dataframe["cwu"] == "Kocioł gazowy")
    )
    dataframe.loc[gas_mask, "gas_connected"] = True


def make_A_subset_with_optional_solar_swap(
    revised_inventory: pd.DataFrame,
    solar_enabled: bool,
    solar_centralne_value: str,
    solar_cwu_value: str,
    solar_replacement_value: str,
) -> pd.DataFrame:
    """
    First, filter for A & != Public buildings.
    Only then replace “Solar collectors” → “Electric heating” WITHIN THIS SUBSET.
    """
    if revised_inventory.empty:
        logger.warning("make_A_subset_with_optional_solar_swap: input is empty.")
        return revised_inventory.copy()

    _require_columns(
        revised_inventory,
        ["Typ_deklaracji", "kategoria_funkcjonalna_top_down", "centralne", "cwu"],
        context="make_A_subset_with_optional_solar_swap",
    )

    subset_A = revised_inventory[
        (revised_inventory["Typ_deklaracji"] == "A")
        & (revised_inventory["kategoria_funkcjonalna_top_down"] != "Budynki publiczne")
    ].copy()

    if subset_A.empty:
        logger.warning(
            "make_A_subset_with_optional_solar_swap: subset A is empty after filters."
        )
        return subset_A

    if solar_enabled:
        subset_A.loc[subset_A["centralne"] == solar_centralne_value, "centralne"] = (
            solar_replacement_value
        )
        subset_A.loc[subset_A["cwu"] == solar_cwu_value, "cwu"] = (
            solar_replacement_value
        )

    return subset_A


def build_operat_A(
    operat_A_with_trash_input: pd.DataFrame, ratio_threshold_A: float
) -> pd.DataFrame:
    """
    Remove trash zones in A according to share threshold (ratio_threshold_A). Logs number of zones and hot water replacements.
    
    Args:
        operat_A_with_trash_input : input operat A with weights and grouping vars.
        ratio_threshold_A : maximum share threshold for marking groups as trash.

    Returns:
        cleaned operat A with updated CWU assignments and 'losowania' flag.

    """
    if operat_A_with_trash_input.empty:
        logger.warning("build_operat_A: input is empty – returning empty operat_A.")
        return operat_A_with_trash_input.copy().assign(losowania="A")

    _require_columns(
        operat_A_with_trash_input,
        [
            "centralne",
            "cwu",
            "kategoria_funkcjonalna_top_down",
            "h3_connectivity",
            "weight",
        ],
        context="build_operat_A",
    )

    operat_A = operat_A_with_trash_input.copy()

    trash_groups = (
        operat_A.groupby(
            ["centralne", "cwu", "kategoria_funkcjonalna_top_down", "h3_connectivity"],
            dropna=False,
        )["weight"]
        .sum()
        .reset_index(name="suma_wag")
    )

    total_weight = trash_groups["suma_wag"].sum()
    if total_weight == 0 or pd.isna(total_weight):
        logger.warning(
            "A: sum of weights in groups = 0/NaN – I am disregarding hot water exchanges."
        )
        selected_trash_groups = trash_groups.iloc[0:0].copy()
    else:
        selected_trash_groups = (
            trash_groups.assign(
                prop=lambda dataframe: dataframe["suma_wag"] / total_weight
            )
            .query("prop <= @ratio_threshold_A")
            .assign(new_cwu=lambda dataframe: dataframe["centralne"])
        )

    number_of_trash_groups = len(selected_trash_groups)

    affected_rows = (
        operat_A.merge(
            selected_trash_groups[
                [
                    "centralne",
                    "cwu",
                    "kategoria_funkcjonalna_top_down",
                    "h3_connectivity",
                ]
            ],
            on=[
                "centralne",
                "cwu",
                "kategoria_funkcjonalna_top_down",
                "h3_connectivity",
            ],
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
        operat_A = operat_A.merge(
            selected_trash_groups[
                [
                    "centralne",
                    "cwu",
                    "kategoria_funkcjonalna_top_down",
                    "h3_connectivity",
                    "new_cwu",
                ]
            ],
            on=[
                "centralne",
                "cwu",
                "kategoria_funkcjonalna_top_down",
                "h3_connectivity",
            ],
            how="left",
        )
        operat_A["cwu"] = np.where(
            operat_A["new_cwu"].notna(), operat_A["new_cwu"], operat_A["cwu"]
        )
        operat_A = operat_A.drop(columns=["new_cwu"], errors="ignore")

    return operat_A.assign(losowania="A")


def build_operat_B(
    revised_inventory: pd.DataFrame,
    tourism_functions: Set[str],
    ratio_trash_B: float,
    float_tolerance: float,
) -> pd.DataFrame:
    """
    Build operat B from revised inventory, with special handling of declaration types,
    usable area adjustments, and removal of low-share (“trash”) hot water groups.

    Args:
        revised_inventory : input CEEB-like inventory.
        tourism_functions : functions treated as tourism for A→B extraction.
        ratio_trash_B : max share threshold for marking groups as trash.
        float_tolerance : tolerance for comparing areas.

    Returns:
        constructed operat B with 'losowania' flag.
    """
    if revised_inventory.empty:
        logger.warning(
            "build_operat_B: revised_inventory is empty – returning empty B."
        )
        return revised_inventory.copy()

    _require_columns(
        revised_inventory,
        [
            "merged_id",
            "Typ_deklaracji",
            "pow_obrysu_m2",
            "pow_uzytkowa_m2",
            "kategoria_funkcjonalna_top_down",
            "funkcja_szczegolowa_budynku",
            "id",
            "centralne",
            "cwu",
            "h3_connectivity",
        ],
        context="build_operat_B",
    )

    ceeb = revised_inventory.copy()

    declaration_type_sets = ceeb.groupby("merged_id")["Typ_deklaracji"].agg(
        lambda series: set(series)
    )
    only_B_ids = [
        merged_id
        for merged_id, declaration_set in declaration_type_sets.items()
        if declaration_set == {"B"}
    ]
    first_part = ceeb[ceeb["merged_id"].isin(only_B_ids)].copy()

    residential_mask = first_part["kategoria_funkcjonalna_top_down"].eq(
        "Budynki o dwóch mieszkaniach i wielomieszkaniowe"
    )
    equal_mask = equal_or_nan_with_tolerance(
        first_part["pow_obrysu_m2"], first_part["pow_uzytkowa_m2"], float_tolerance
    )
    first_part.loc[residential_mask & equal_mask, "pow_uzytkowa_m2"] = (
        first_part.loc[residential_mask & equal_mask, "pow_obrysu_m2"] * 0.5
    )
    first_part.loc[residential_mask & (~equal_mask), "pow_uzytkowa_m2"] = (
        first_part.loc[residential_mask & (~equal_mask), "pow_obrysu_m2"]
    )

    second_part = ceeb[
        (ceeb["funkcja_szczegolowa_budynku"].isin(tourism_functions))
        & (ceeb["Typ_deklaracji"] == "A")
    ].copy()

    group_types = (
        ceeb.groupby("merged_id")
        .agg(
            number_of_declaration_types=(
                "Typ_deklaracji",
                lambda series: len(set(series)),
            ),
            category=(
                "kategoria_funkcjonalna_top_down",
                lambda series: series.iloc[0],
            ),
        )
        .reset_index()
    )

    third_ids = group_types[
        (group_types["number_of_declaration_types"] == 2)
        & (group_types["category"] != "Budynki publiczne")
    ]["merged_id"].tolist()
    third_part = ceeb[
        (ceeb["merged_id"].isin(third_ids)) & (ceeb["Typ_deklaracji"] == "B")
    ].copy()
    equal_mask_third = equal_or_nan_with_tolerance(
        third_part["pow_obrysu_m2"], third_part["pow_uzytkowa_m2"], float_tolerance
    )
    third_part.loc[equal_mask_third, "pow_uzytkowa_m2"] = (
        third_part.loc[equal_mask_third, "pow_obrysu_m2"] * 0.5
    )
    third_part.loc[~equal_mask_third, "pow_uzytkowa_m2"] = third_part.loc[
        ~equal_mask_third, "pow_obrysu_m2"
    ]

    fourth_ids = group_types[
        (group_types["number_of_declaration_types"] == 2)
        & (group_types["category"] == "Budynki publiczne")
    ]["merged_id"].tolist()
    fourth_part = ceeb[
        (ceeb["merged_id"].isin(fourth_ids)) & (ceeb["Typ_deklaracji"] == "B")
    ].copy()

    excluded_ids = set(fourth_part["id"].tolist())
    operat_B = pd.concat(
        [
            first_part[~first_part["id"].isin(excluded_ids)],
            second_part[~second_part["id"].isin(excluded_ids)],
            third_part,
            fourth_part,
        ],
        ignore_index=True,
    )

    if operat_B.empty:
        logger.warning("build_operat_B: operat_B empty after combining parts.")
        return operat_B.assign(losowania="B")

    counts = (
        operat_B.groupby(["centralne", "cwu", "h3_connectivity"], dropna=False)
        .size()
        .reset_index(name="n")
    )
    total_count = counts["n"].sum()
    if total_count == 0 or pd.isna(total_count):
        logger.warning("B: sum of group sizes = 0/NaN – I ignore hot water exchanges.")
        trash_B = counts.iloc[0:0].copy()
    else:
        trash_B = (
            counts.assign(prop=lambda dataframe: dataframe["n"] / total_count)
            .query("prop <= @ratio_trash_B")
            .assign(new_cwu=lambda dataframe: dataframe["centralne"])
        )

    number_of_trash_groups = len(trash_B)
    affected_rows = (
        operat_B.merge(
            trash_B[["centralne", "cwu", "h3_connectivity"]],
            on=["centralne", "cwu", "h3_connectivity"],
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
        operat_B = operat_B.merge(
            trash_B[["centralne", "cwu", "h3_connectivity", "new_cwu"]],
            on=["centralne", "cwu", "h3_connectivity"],
            how="left",
        )
        operat_B["cwu"] = np.where(
            operat_B["new_cwu"].notna(), operat_B["new_cwu"], operat_B["cwu"]
        )
        operat_B = operat_B.drop(columns=["new_cwu"], errors="ignore")

    return operat_B.assign(losowania="B")


def assign_building_kind(
    operat: pd.DataFrame,
    operat_A: pd.DataFrame,
    operat_B: pd.DataFrame,
    by_general: Dict[str, Set[str]],
    by_specific: Dict[str, Set[str]],
) -> pd.DataFrame:
    """
    Like 'rodzaj_row':
        first, the general mapping → sets the type
        then, the specific mapping only where it’s still “inny”
        then, the x_diff rule for B
    """
    if operat.empty:
        logger.warning("assign_building_kind: operat is empty – nothing to assign.")
        return operat

    _require_columns(
        operat,
        [
            "nazwa_funkcji_ogolnej",
            "funkcja_szczegolowa_budynku",
            "losowania",
            "merged_id",
            "kategoria_funkcjonalna_top_down",
        ],
        context="assign_building_kind – operat",
    )
    _require_columns(
        operat_A,
        ["merged_id", "kategoria_funkcjonalna_top_down"],
        context="assign_building_kind – operat_A",
    )
    _require_columns(
        operat_B,
        ["merged_id", "kategoria_funkcjonalna_top_down"],
        context="assign_building_kind – operat_B",
    )

    building_kind_series = pd.Series("inny", index=operat.index)
    general_function = operat["nazwa_funkcji_ogolnej"]
    specific_function = operat["funkcja_szczegolowa_budynku"]

    for label, values in by_general.items():
        building_kind_series = building_kind_series.mask(
            general_function.isin(values), label
        )

    for label, values in by_specific.items():
        mask_new = (building_kind_series == "inny") & specific_function.isin(values)
        building_kind_series = building_kind_series.mask(mask_new, label)

    operat = operat.copy()
    operat["Rodzaj_budynku"] = building_kind_series

    B_ids_non_public = operat_B.loc[
        operat_B["kategoria_funkcjonalna_top_down"] != "Budynki publiczne", "merged_id"
    ]
    A_ids_non_public = operat_A.loc[
        operat_A["kategoria_funkcjonalna_top_down"] != "Budynki publiczne", "merged_id"
    ]
    x_diff = set(pd.unique(B_ids_non_public)) - set(pd.unique(A_ids_non_public))

    mask_B_in_diff = (operat["losowania"] == "B") & (operat["merged_id"].isin(x_diff))
    operat.loc[mask_B_in_diff, "Rodzaj_budynku"] = "inny"

    return operat


def apply_kamienica_rules(
    dataframe: pd.DataFrame,
    enabled: bool,
    monument_column: str,
    kamienica_column: str,
    apply_over: Set[str],
) -> None:
    """Apply tenement house rules if enabled in config."""
    if not enabled:
        return
    if dataframe.empty:
        logger.warning("apply_kamienica_rules: dataframe is empty – nothing to do.")
        return
    _require_columns(
        dataframe,
        ["Rodzaj_budynku"],
        context="apply_kamienica_rules",
    )

    if monument_column in dataframe.columns:
        monument_mask = dataframe["Rodzaj_budynku"].isin(apply_over) & (
            dataframe[monument_column] == 1
        )
        dataframe.loc[monument_mask, "Rodzaj_budynku"] = "kamienica"
    if kamienica_column in dataframe.columns:
        kamienica_normalized = (
            dataframe[kamienica_column].astype(str).str.strip().str.lower()
        )
        kamienica_mask = dataframe["Rodzaj_budynku"].isin(apply_over) & (
            kamienica_normalized == "tak"
        )
        dataframe.loc[kamienica_mask, "Rodzaj_budynku"] = "kamienica"


# ---------------------------
# Orchestration
# ---------------------------


def run_creating_operat_losowania(
    base_city_dir: Path,
    cfg_path: str = "config_postprocessing.yaml",
) -> None:
    """
    Build sampling operat (A + B + non-merged BDOT), apply rules, and save to Excel.

    Args:
        base_city_dir : Path, Base directory with city-specific inputs/outputs.
        cfg_path : Path to YAML config controlling thresholds and rules.
    """
    config = load_config(cfg_path)

    thresholds = config.get("thresholds")
    if not isinstance(thresholds, dict):
        raise RuntimeError(
            f"Missing or invalid 'thresholds' section in YAML config ({cfg_path})."
        )
    for key in ("ratio_thesh_A", "ratio_trash_B", "float_tol"):
        if key not in thresholds:
            raise RuntimeError(
                f"Missing '{key}' in 'thresholds' section of YAML config ({cfg_path})."
            )

    revised_inventory, non_merged_bdot, _, output_operat_path, _ = read_inputs(
        base_city_dir
    )

    normalization_config = config.get("normalize", {})
    normalize_string(
        revised_inventory,
        normalization_config.get("columns", []),
        lowercase=bool(normalization_config.get("lowercase", False)),
    )

    apply_connectivity_flags(revised_inventory)

    if bool(config.get("print_summaries", {}).get("enabled", True)):
        print_summary_statistics(revised_inventory)

    solar_config = config.get("solar_to_electric", {})
    subset_A = make_A_subset_with_optional_solar_swap(
        revised_inventory=revised_inventory,
        solar_enabled=bool(solar_config.get("enabled", True)),
        solar_centralne_value=solar_config.get(
            "centralne_value", "Kolektory słoneczne"
        ),
        solar_cwu_value=solar_config.get("cwu_value", "Kolektory słoneczne"),
        solar_replacement_value=solar_config.get(
            "replacement", "Ogrzewanie elektryczne"
        ),
    )

    operat_losowania_A = build_operat_A(
        subset_A,
        ratio_threshold_A=float(thresholds["ratio_thesh_A"]),
    )

    operat_losowania_B = build_operat_B(
        revised_inventory=revised_inventory,
        tourism_functions=set(config.get("tourism_functions", [])),
        ratio_trash_B=float(thresholds["ratio_trash_B"]),
        float_tolerance=float(thresholds["float_tol"]),
    )

    operat_losowania = pd.concat(
        [operat_losowania_A, operat_losowania_B],
        ignore_index=True,
    )

    non_merged_bdot = non_merged_bdot.copy()
    if not non_merged_bdot.empty:
        non_merged_bdot["losowania"] = "brak"
        operat_losowania = pd.concat(
            [operat_losowania, non_merged_bdot], ignore_index=True
        )
    else:
        logger.warning("run_creating_operat_losowania: non_merged_bdot is empty.")

    building_kind_config = config.get("building_kind", {})
    by_general = {
        key: set(value)
        for key, value in building_kind_config.get("by_general", {}).items()
    }
    by_specific = {
        key: set(value)
        for key, value in building_kind_config.get("by_specific", {}).items()
    }
    operat_losowania = assign_building_kind(
        operat=operat_losowania,
        operat_A=operat_losowania_A,
        operat_B=operat_losowania_B,
        by_general=by_general,
        by_specific=by_specific,
    )

    kamienica_config = config.get("kamienica_rules", {})
    apply_kamienica_rules(
        operat_losowania,
        enabled=bool(kamienica_config.get("enabled", False)),
        monument_column=kamienica_config.get("monument_col", "zabytek"),
        kamienica_column=kamienica_config.get("kamienica_col", "kamienica"),
        apply_over=set(
            kamienica_config.get("apply_over", ["jednorodzinny", "wielorodzinny"])
        ),
    )

    Path(output_operat_path).parent.mkdir(parents=True, exist_ok=True)
    operat_losowania.to_excel(output_operat_path, index=False)
    logger.info("Saved: %s", output_operat_path)
    logger.info("Ended part Creating_operat_losowania.")
