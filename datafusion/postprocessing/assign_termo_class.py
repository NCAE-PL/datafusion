from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Tuple, List, Sequence

import numpy as np
import pandas as pd

from datafusion.postprocessing.helpers.helpers_global import (
    _require_columns,
    load_config,
)

from datafusion.postprocessing.helpers.vim_knn import vim_knn_impute

from datafusion.postprocessing.helpers.helpers_assign_termo import (
    trim_whitespace,
    ensure_all_blank_ids_done,
    distinct_keep_first,
    log_termo_summary,
    left_join_sample_features,
    join_evaluation_and_scores,
    apply_termo_scoring,
    post_adjustments_and_join_demand,
    attach_termo_flags,
    log_missing_patterns,
)


logger = logging.getLogger(__name__)


# ---------------------------
# I/O
# ---------------------------


def read_inputs_assign(
    base_directory: Path,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, Path, Path]:
    """
    Reads input needed in assign_termo part.
    Reads:
      - blank inventory:     base/sampling/inwentaryzacja.xlsx
      - random sample:       base/sampling/wylosowane.xlsx
      - demand:              base/nowe_zapotrzebowanie.xlsx
      - inventory folder:    base/inwentaryzacja/*.xlsx (merged)
    Returns:
      inventory_df, random_sample_df, demand_df, blank_inventory_df,
      estimation_output_path, inventory_output_path
    """
    blank_inventory_path = (
        base_directory / "sampling" / "inwentaryzacja.xlsx"
    ).resolve()
    random_sample_path = (base_directory / "sampling" / "wylosowane.xlsx").resolve()
    demand_path = (base_directory / "nowe_zapotrzebowanie.xlsx").resolve()
    inventory_directory = (base_directory / "inwentaryzacja").resolve()

    if not blank_inventory_path.exists():
        raise FileNotFoundError(
            f"Blank inventory file not found: {blank_inventory_path}"
        )
    if not random_sample_path.exists():
        raise FileNotFoundError(f"Sample file not found: {random_sample_path}")
    if not demand_path.exists():
        raise FileNotFoundError(f"Demand file not found: {demand_path}")
    if not inventory_directory.exists() or not inventory_directory.is_dir():
        raise FileNotFoundError(f"Inventory folder not found: {inventory_directory}")

    logger.info(
        "Inputs: blank=%s, randomly selected=%s, demand=%s, inventory_folder=%s",
        blank_inventory_path,
        random_sample_path,
        demand_path,
        inventory_directory,
    )

    blank_inventory = pd.read_excel(blank_inventory_path, engine="openpyxl")
    random_sample = pd.read_excel(random_sample_path, engine="openpyxl")
    demand = pd.read_excel(demand_path, engine="openpyxl")

    if blank_inventory.empty:
        raise ValueError(f"Blank inventory file is empty: {blank_inventory_path}")
    if random_sample.empty:
        raise ValueError(f"Random sample file is empty: {random_sample_path}")
    if demand.empty:
        logger.warning("Demand file is empty: %s", demand_path)

    key_columns = [
        "id",
        "merged_id",
        "Rodzaj_budynku",
        "Ocieplenie_ścian",
        "Okna",
        "Dach",
        "Wiek_budynku_p_modern",
    ]
    blank_inventory = trim_whitespace(
        blank_inventory,
        [column for column in key_columns if column in blank_inventory.columns],
    )
    random_sample = trim_whitespace(
        random_sample,
        [column for column in key_columns if column in random_sample.columns],
    )
    demand = trim_whitespace(
        demand,
        [column for column in key_columns if column in demand.columns],
    )

    inventory_files: List[Path] = sorted(
        (path for path in inventory_directory.glob("*.xlsx") if path.is_file()),
        key=lambda path: path.name.lower(),
    )
    if not inventory_files:
        raise FileNotFoundError(
            f"No personal inventory files (*.xlsx) in: {inventory_directory}"
        )

    inventory_parts: List[pd.DataFrame] = []
    for file_path in inventory_files:
        part_dataframe = pd.read_excel(file_path, engine="openpyxl")
        part_dataframe = trim_whitespace(
            part_dataframe,
            [column for column in key_columns if column in part_dataframe.columns],
        )
        if "Zrobione" in part_dataframe.columns:
            part_dataframe = part_dataframe[~part_dataframe["Zrobione"].isna()].copy()
        if not part_dataframe.empty:
            inventory_parts.append(part_dataframe)

    if inventory_parts:
        inventory = pd.concat(inventory_parts, ignore_index=True, copy=False)
    else:
        raise ValueError(
            f"All personal inventory files in {inventory_directory} are empty or have no 'Zrobione' rows."
        )

    inventory = trim_whitespace(
        inventory, [column for column in key_columns if column in inventory.columns]
    )

    if "id" in inventory.columns:
        inventory = inventory.drop_duplicates(subset=["id"], keep="first").copy()

    inventory = inventory.drop(columns=["street_view"], errors="ignore")

    if inventory.empty:
        raise ValueError(
            f"Merged inventory is empty after cleaning in folder: {inventory_directory}"
        )

    estimation_output_path = (
        base_directory / "estimation" / "data_to_estimation.xlsx"
    ).resolve()
    inventory_output_path = (
        base_directory / "estimation" / "termo_inwentaryzacja.xlsx"
    ).resolve()
    estimation_output_path.parent.mkdir(parents=True, exist_ok=True)
    inventory_output_path.parent.mkdir(parents=True, exist_ok=True)

    return (
        inventory,
        random_sample,
        demand,
        blank_inventory,
        estimation_output_path,
        inventory_output_path,
    )


# ---------------------------
# Evaluation (termo_eval + rate)
# ---------------------------


def load_evaluation_tables(
    base_directory: Path,
    inventory_type: str,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Load Excel sheets from (base_directory.parent)/'termo_data/punktacja_termo.xlsx'

    - thermal_evaluation: sheet = inventory_type (e.g. 'Stara_inwentaryzacja')
    - scoring           : sheet = 'punktacja'
    - roof_scoring_table: filtered + first column renamed to 'Dach'
    - age_scoring_table : filtered + first column renamed to 'Wiek_budynku_p_modern'
    """
    evaluation_workbook_path = (
        base_directory.parent / "termo_data" / "punktacja_termo.xlsx"
    ).resolve()
    if not evaluation_workbook_path.exists():
        raise FileNotFoundError(
            f"Evaluation workbook not found: {evaluation_workbook_path}"
        )

    logger.info("Reading evaluation workbook: %s", evaluation_workbook_path)

    thermal_evaluation = pd.read_excel(
        evaluation_workbook_path, sheet_name=inventory_type, engine="openpyxl"
    )
    scoring = pd.read_excel(
        evaluation_workbook_path, sheet_name="punktacja", engine="openpyxl"
    )

    if thermal_evaluation.empty:
        raise ValueError(
            f"Thermal evaluation sheet '{inventory_type}' is empty in: {evaluation_workbook_path}"
        )
    if scoring.empty:
        raise ValueError(f"Sheet 'punktacja' is empty in: {evaluation_workbook_path}")

    evaluation_columns = [
        "Rodzaj_budynku",
        "Ocieplenie_ścian",
        "Okna",
        "Dach",
        "Wiek_budynku_p_modern",
        "Parameter",
    ]
    thermal_evaluation = trim_whitespace(
        thermal_evaluation,
        [
            column
            for column in evaluation_columns
            if column in thermal_evaluation.columns
        ],
    )
    scoring = trim_whitespace(
        scoring,
        [column for column in evaluation_columns if column in scoring.columns],
    )

    thermal_evaluation = thermal_evaluation.drop(columns=["Klasa"], errors="ignore")

    if "Parameter" not in scoring.columns:
        raise ValueError("Sheet 'punktacja' must contain a 'Parameter' column.")

    roof_scoring_table = scoring.loc[scoring["Parameter"] == "Dach"].copy()
    roof_scoring_table = roof_scoring_table.drop(columns=["Parameter"], errors="ignore")
    if roof_scoring_table.empty:
        raise ValueError(
            "Table 'roof_scoring_table' is empty (no rows with Parameter == 'Dach')."
        )
    first_column = roof_scoring_table.columns[0]
    roof_scoring_table = roof_scoring_table.rename(columns={first_column: "Dach"})

    age_scoring_table = scoring.loc[
        scoring["Parameter"] == "Wiek_budynku_p_modern"
    ].copy()
    age_scoring_table = age_scoring_table.drop(columns=["Parameter"], errors="ignore")
    if age_scoring_table.empty:
        raise ValueError(
            "Table 'age_scoring_table' is empty (no rows with Parameter == 'Wiek_budynku_p_modern')."
        )
    first_column = age_scoring_table.columns[0]
    age_scoring_table = age_scoring_table.rename(
        columns={first_column: "Wiek_budynku_p_modern"}
    )

    roof_scoring_table = trim_whitespace(
        roof_scoring_table,
        (
            ["Rodzaj_budynku", "Dach"]
            if {"Rodzaj_budynku", "Dach"}.issubset(roof_scoring_table.columns)
            else None
        ),
    )
    age_scoring_table = trim_whitespace(
        age_scoring_table,
        (
            ["Rodzaj_budynku", "Wiek_budynku_p_modern"]
            if {"Rodzaj_budynku", "Wiek_budynku_p_modern"}.issubset(
                age_scoring_table.columns
            )
            else None
        ),
    )

    logger.info(
        "Loaded tables: thermal_evaluation=%d, scoring=%d, roof_scoring=%d, age_scoring=%d",
        len(thermal_evaluation),
        len(scoring),
        len(roof_scoring_table),
        len(age_scoring_table),
    )

    return thermal_evaluation, scoring, roof_scoring_table, age_scoring_table


# =============================================================================
# Orchestration
# =============================================================================


def run_assign_termo_class(
    base_city_directory: Path,
    config_path: str | Path = "config_postprocessing.yaml",
) -> None:
    """
    Runner of assign_termo_class.

    Returns:
        None, saves estimation and updated inventory to Excel files and logs summaries.

    """
    logger.info("Starting assign termo for city.")
    config = load_config(config_path)
    params = dict(config.get("params", {}))
    inventory_type = str(params.get("type_inw", "Stara_inwentaryzacja"))

    distinct_variables = [
        "pow_uzytkowa_m2",
        "longitude_centroid",
        "latitude_centroid",
        "Rodzaj_budynku",
    ]
    imputation_variables = distinct_variables + [
        "Dach",
        "Okna",
        "Wiek_budynku_p_modern",
        "Ocieplenie_ścian",
    ]

    (
        inventory,
        random_sample,
        demand,
        blank_inventory,
        estimation_output_path,
        inventory_output_path,
    ) = read_inputs_assign(base_city_directory)

    ensure_all_blank_ids_done(blank_inventory, inventory)

    inventory = left_join_sample_features(inventory, random_sample, distinct_variables)

    _require_columns(
        inventory,
        imputation_variables,
        context="run_assign_termo_class: imputation_variables",
    )

    imputation_seed = int(params.get("seed_impl", 359))
    inventory[imputation_variables] = vim_knn_impute(
        inventory[imputation_variables],
        variables=imputation_variables,
        k=10,
        distance_variables=imputation_variables,
        weight_mode="one_minus_distance",
        seed=imputation_seed,
        tie_break="deterministic",
    )

    inventory = attach_termo_flags(inventory)

    (
        thermal_evaluation,
        _,
        roof_scoring_table,
        age_scoring_table,
    ) = load_evaluation_tables(base_city_directory, inventory_type)

    inventory = join_evaluation_and_scores(
        inventory, thermal_evaluation, roof_scoring_table, age_scoring_table
    )

    inventory = apply_termo_scoring(
        inventory,
        thermal_evaluation,
        roof_scoring_table,
        age_scoring_table,
        building_type_column="Rodzaj_budynku",
        roof_column="Dach",
        age_column="Wiek_budynku_p_modern",
        promotion_column="Awans",
        score_column="Punktacja_termo",
    )

    inventory = post_adjustments_and_join_demand(inventory, demand)

    selected_columns = [
        "merged_id",
        "Rodzaj_budynku",
        "Klasa_termo",
        "Wiek_budynku_p_modern",
        "heat",
        "cold",
        "heat_water",
        "klima",
    ]
    columns_to_join = [
        column for column in selected_columns if column in inventory.columns
    ]
    missing_inventory_columns = [
        column for column in selected_columns if column not in inventory.columns
    ]
    if missing_inventory_columns:
        logger.warning(
            "Some columns for estimation are missing in inventory: %s",
            missing_inventory_columns,
        )

    _require_columns(
        random_sample,
        ["merged_id", "Rodzaj_budynku"],
        context="run_assign_termo_class: random_sample merge",
    )

    sample_for_estimation = random_sample.merge(
        inventory[columns_to_join],
        on=["merged_id", "Rodzaj_budynku"],
        how="left",
    )

    sample_for_estimation.to_excel(estimation_output_path, index=False)
    inventory.to_excel(inventory_output_path, index=False)
    logger.info("Saved estimation: %s", estimation_output_path)
    logger.info("Saved termo_inwentaryzacja: %s", inventory_output_path)

    log_termo_summary(inventory)
    log_missing_patterns(inventory)

    logger.info("Finished assign termo for city.")
