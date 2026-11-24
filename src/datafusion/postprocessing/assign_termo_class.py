"""Evaluate heat demand class and join it to sampling dataframe.

Based on parameters obtained from visual inventory.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from datafusion import get_resource_path
from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import TABLE_BUILDING_INVENTORY, TABLE_SAMPLED_BUILDINGS
from datafusion.postprocessing.helpers.helpers_assign_termo import (
    apply_termo_scoring,
    attach_termo_flags,
    ensure_all_blank_ids_done,
    get_demand_data,
    join_evaluation_and_scores,
    left_join_sample_features,
    log_missing_patterns,
    log_termo_summary,
    normalize_col_names,
    normalize_merged_id,
    post_adjustments_and_join_demand,
    trim_whitespace,
)
from datafusion.postprocessing.helpers.vim_knn import vim_knn_impute
from datafusion.utils.crud import load_dataframe_from_db, save_dataframe_to_db
from datafusion.utils.validation import require_columns

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _InventoryFileReport:
    """Validation details for one field inventory workbook."""

    filename: str
    completed_rows: int = 0
    warning: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class _InventoryInspection:
    """Parsed field inventory files and their validation details.

    Attributes:
        inventory: merged inventory files.
        files: files from conducted visual inventory.
        ignored_files: files which will be ignored during procedure - those which not end with '.xlsx'.
        duplicate_rows: number of duplicated rows due to human errors in visual inventory.
    """

    inventory: pd.DataFrame
    files: tuple[_InventoryFileReport, ...]
    ignored_files: tuple[str, ...]
    duplicate_rows: int
    errors: tuple[str, ...]

    @property
    def usable_rows(self) -> int:
        """Return the number of unique inventory rows ready for processing."""
        return len(self.inventory)

    @property
    def usable_files(self) -> int:
        """Return the number of workbooks containing completed rows."""
        return sum(report.completed_rows > 0 for report in self.files)

    @property
    def ready(self) -> bool:
        """Return whether the inventory can be passed to Step 4."""
        return not self.errors and self.usable_rows > 0


_INVENTORY_KEY_COLUMNS = [
    "id",
    "merged_id",
    "Rodzaj_budynku",
    "Ocieplenie_ścian",
    "Okna",
    "Dach",
    "Wiek_budynku_p_modern",
]


def _discover_inventory_files(inventory_directory: Path) -> tuple[list[Path], tuple[str, ...]]:
    """Find supported inventory files and report unrelated regular files."""
    entries = sorted(inventory_directory.iterdir(), key=lambda path: (path.name.casefold(), path.name))
    inventory_files = [
        path for path in entries if path.is_file() and path.suffix.lower() == ".xlsx" and not path.name.startswith("~$")
    ]
    ignored_files = tuple(
        path.name
        for path in entries
        if path.is_file() and not path.name.startswith("~$") and path.suffix.lower() != ".xlsx"
    )
    return inventory_files, ignored_files


def _inspect_inventory_files(inventory_directory: Path) -> _InventoryInspection:
    """Parse inventory workbooks and collect user-facing validation details."""
    inventory_files, ignored_files = _discover_inventory_files(inventory_directory)
    file_reports: list[_InventoryFileReport] = []
    inventory_parts: list[pd.DataFrame] = []

    for file_path in inventory_files:
        try:
            part_dataframe = pd.read_excel(file_path, engine="openpyxl")
        except Exception:
            logger.debug("Unable to read inventory file %s", file_path, exc_info=True)
            file_reports.append(
                _InventoryFileReport(
                    filename=file_path.name,
                    error="could not be read as a valid Excel workbook",
                )
            )
            continue

        part_dataframe = trim_whitespace(
            part_dataframe,
            [column for column in _INVENTORY_KEY_COLUMNS if column in part_dataframe.columns],
        )
        if "Zrobione" not in part_dataframe.columns:
            file_reports.append(
                _InventoryFileReport(
                    filename=file_path.name,
                    warning="missing the required 'Zrobione' column",
                )
            )
            continue

        non_null_values = part_dataframe.loc[part_dataframe["Zrobione"].notna(), "Zrobione"]
        non_blank_values = non_null_values.map(lambda value: not (isinstance(value, str) and not value.strip())).astype(
            bool
        )
        completed_mask = pd.Series(False, index=part_dataframe.index)
        completed_mask.loc[non_blank_values.index] = non_blank_values
        part_dataframe = part_dataframe.loc[completed_mask].copy()
        completed_rows = len(part_dataframe)

        if part_dataframe.empty:
            file_reports.append(
                _InventoryFileReport(
                    filename=file_path.name,
                    warning="contains no completed rows in 'Zrobione'",
                )
            )
            continue

        file_reports.append(_InventoryFileReport(filename=file_path.name, completed_rows=completed_rows))
        inventory_parts.append(part_dataframe)

    errors = tuple(f"{report.filename}: {report.error}" for report in file_reports if report.error is not None)
    if not inventory_files:
        errors += (f"No inventory Excel files (*.xlsx) found in {inventory_directory}",)

    if inventory_parts:
        inventory = pd.concat(inventory_parts, ignore_index=True, copy=False)
        inventory = trim_whitespace(
            inventory,
            [column for column in _INVENTORY_KEY_COLUMNS if column in inventory.columns],
        )
    else:
        inventory = pd.DataFrame()

    duplicate_rows = 0
    if "id" in inventory.columns:
        unique_inventory = inventory.drop_duplicates(subset=["id"], keep="first").copy()
        duplicate_rows = len(inventory) - len(unique_inventory)
        inventory = unique_inventory

    if inventory.empty:
        errors += (f"No usable inventory rows found in {inventory_directory}",)

    return _InventoryInspection(
        inventory=inventory,
        files=tuple(file_reports),
        ignored_files=ignored_files,
        duplicate_rows=duplicate_rows,
        errors=errors,
    )


# ---------------------------
# I/O
# ---------------------------


def read_inputs_assign(
    base_directory: Path, engine: Engine
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    """Read, validate and normalize inputs needed in assign_termo part.

    Args:
        base_directory: Base directory with city-specific inventory files.
        engine: SQLAlchemy engine for database connection.

    Raises:
        ValueError: If dataframes are empty at the start or will transform into such in pipeline.

    Returns:
        Tuple with inventory, random sample, demand and blank inventory dataframes.
    """
    # Use hardcoded demand data instead of reading from Excel
    demand = get_demand_data()

    inventory_directory = (base_directory / "inventory_files").resolve()

    blank_inventory = load_dataframe_from_db(engine, TABLE_BUILDING_INVENTORY)
    random_sample = load_dataframe_from_db(engine, TABLE_SAMPLED_BUILDINGS)

    if blank_inventory.empty:
        raise ValueError("Inventory is empty")

    if random_sample.empty:
        raise ValueError("Wylosowane is empty")

    blank_inventory = trim_whitespace(
        blank_inventory,
        [column for column in _INVENTORY_KEY_COLUMNS if column in blank_inventory.columns],
    )
    random_sample = trim_whitespace(
        random_sample,
        [column for column in _INVENTORY_KEY_COLUMNS if column in random_sample.columns],
    )
    demand = trim_whitespace(
        demand,
        [column for column in _INVENTORY_KEY_COLUMNS if column in demand.columns],
    )

    inspection = _inspect_inventory_files(inventory_directory)
    if not inspection.ready:
        raise ValueError("; ".join(inspection.errors))
    inventory = inspection.inventory

    inventory = inventory.drop(columns=["street_view"], errors="ignore")

    if inventory.empty:
        raise ValueError(f"Merged inventory is empty after cleaning in folder: {inventory_directory}")

    rs = set(random_sample["merged_id"].dropna().astype(str))
    bi = (
        set(blank_inventory["merged_id"].dropna().astype(str))
        if "merged_id" in blank_inventory.columns
        else set(blank_inventory["id"].dropna().astype(str))
    )
    inv = (
        set(inventory["id"].dropna().astype(str))
        if "id" in inventory.columns
        else set(inventory["merged_id"].dropna().astype(str))
    )

    logger.warning(
        "Unique merged_id counts: blank_inventory=%d, random_sample=%d, inventory_folder=%d",
        len(bi),
        len(rs),
        len(inv),
    )
    logger.warning("Overlap: random_sample ∩ blank_inventory = %d", len(rs & bi))
    logger.warning("Overlap: random_sample ∩ inventory_folder = %d", len(rs & inv))
    logger.warning(
        "Done coverage (inventory_folder vs random_sample): %.2f%%",
        100.0 * len(rs & inv) / max(1, len(rs)),
    )

    if "rodzaj_budynku" in random_sample.columns:
        random_sample = random_sample.rename(columns={"rodzaj_budynku": "Rodzaj_budynku"})

    if "rodzaj_budynku" in inventory.columns:
        inventory = inventory.rename(columns={"rodzaj_budynku": "Rodzaj_budynku"})

    # Standardize building types to lowercase and stripped
    if "Rodzaj_budynku" in random_sample.columns:
        random_sample["Rodzaj_budynku"] = random_sample["Rodzaj_budynku"].astype(str).str.strip().str.lower()
    if "Rodzaj_budynku" in inventory.columns:
        inventory["Rodzaj_budynku"] = inventory["Rodzaj_budynku"].astype(str).str.strip().str.lower()

    # Normalize IDs to handle Excel numeric formatting (e.g. 123.0 -> "123")
    if "id" in inventory.columns:
        inventory["id"] = normalize_merged_id(inventory["id"])
    if "merged_id" in inventory.columns:
        inventory["merged_id"] = normalize_merged_id(inventory["merged_id"])

    if "id" in blank_inventory.columns:
        blank_inventory["id"] = normalize_merged_id(blank_inventory["id"])
    if "merged_id" in blank_inventory.columns:
        blank_inventory["merged_id"] = normalize_merged_id(blank_inventory["merged_id"])

    if "merged_id" in random_sample.columns:
        random_sample["merged_id"] = normalize_merged_id(random_sample["merged_id"])

    blank_inventory = normalize_col_names(blank_inventory)
    random_sample = normalize_col_names(random_sample)
    inventory = normalize_col_names(inventory)
    demand = normalize_col_names(demand)

    return (inventory, random_sample, demand, blank_inventory)


# ---------------------------
# Evaluation (termo_eval + rate)
# ---------------------------


def load_evaluation_tables(
    inventory_type: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load evaluation tables from the scoring workbook.

    Loads 4 Excel sheets from 'punktacja_termo.xlsx': thermal_evaluation (sheet = inventory_type, e.g.
    'Stara_inwentaryzacja'), scoring (sheet = 'punktacja'), roof_scoring_table (filtered + first column
    renamed to 'Dach') and age_scoring_table (filtered + first column renamed to 'Wiek_budynku_p_modern').

    Args:
        inventory_type: Name of the thermal evaluation sheet to load.

    Returns:
        Tuple with thermal evaluation, scoring, roof scoring and age scoring tables.

    Raises:
        FileNotFoundError: If the evaluation workbook is missing.
        ValueError: If a sheet is empty or a required column is missing.
    """
    evaluation_workbook_path = get_resource_path("punktacja_termo.xlsx")
    if not evaluation_workbook_path.exists():
        raise FileNotFoundError(f"Evaluation workbook not found: {evaluation_workbook_path}")

    logger.info("Reading evaluation workbook: %s", evaluation_workbook_path)

    thermal_evaluation = pd.read_excel(evaluation_workbook_path, sheet_name=inventory_type, engine="openpyxl")
    scoring = pd.read_excel(evaluation_workbook_path, sheet_name="punktacja", engine="openpyxl")

    if thermal_evaluation.empty:
        raise ValueError(f"Thermal evaluation sheet '{inventory_type}' is empty in: {evaluation_workbook_path}")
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
        [column for column in evaluation_columns if column in thermal_evaluation.columns],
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
        raise ValueError("Table 'roof_scoring_table' is empty (no rows with Parameter == 'Dach').")
    first_column = roof_scoring_table.columns[0]
    roof_scoring_table = roof_scoring_table.rename(columns={first_column: "Dach"})

    age_scoring_table = scoring.loc[scoring["Parameter"] == "Wiek_budynku_p_modern"].copy()
    age_scoring_table = age_scoring_table.drop(columns=["Parameter"], errors="ignore")
    if age_scoring_table.empty:
        raise ValueError("Table 'age_scoring_table' is empty (no rows with Parameter == 'Wiek_budynku_p_modern').")
    first_column = age_scoring_table.columns[0]
    age_scoring_table = age_scoring_table.rename(columns={first_column: "Wiek_budynku_p_modern"})

    roof_scoring_table = trim_whitespace(
        roof_scoring_table,
        (["Rodzaj_budynku", "Dach"] if {"Rodzaj_budynku", "Dach"}.issubset(roof_scoring_table.columns) else None),
    )
    age_scoring_table = trim_whitespace(
        age_scoring_table,
        (
            ["Rodzaj_budynku", "Wiek_budynku_p_modern"]
            if {"Rodzaj_budynku", "Wiek_budynku_p_modern"}.issubset(age_scoring_table.columns)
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
    base_directory: Path,
    engine: Engine,
    config: PostprocessingConfig,
) -> None:
    """Runner of assign_termo_class. Saves estimation to database and logs summaries.

    Args:
        base_directory : Path, Base directory with city-specific inputs/outputs.
        engine: SQLAlchemy engine for database connection.
        config : PostprocessingConfig instance.
    """
    logger.info("Starting assign termo for city.")
    inventory_type = str(config.params.inventory_type)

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
    ) = read_inputs_assign(base_directory, engine)

    ensure_all_blank_ids_done(blank_inventory, inventory)
    require_columns(
        random_sample,
        ["merged_id", "Rodzaj_budynku"],
        context="run_assign_termo_class: random_sample merge",
    )

    inventory = left_join_sample_features(inventory, random_sample, distinct_variables)

    # Diagnostic check after join
    nan_counts = inventory[distinct_variables].isna().sum()
    logger.info("NaN counts after left_join_sample_features:\n%s", nan_counts)

    require_columns(
        inventory,
        imputation_variables,
        context="run_assign_termo_class: imputation_variables",
    )

    imputation_seed = int(config.params.seed_imputation)
    logger.info("Starting vim_knn_impute for variables: %s", imputation_variables)
    inventory[imputation_variables] = vim_knn_impute(
        inventory[imputation_variables],
        variables=imputation_variables,
        k=10,
        distance_variables=imputation_variables,
        weight_mode="one_minus_distance",
        seed=imputation_seed,
        tie_break="deterministic",
    )
    logger.info("Finished vim_knn_impute. NaN counts:\n%s", inventory[imputation_variables].isna().sum())

    inventory = attach_termo_flags(inventory)

    (
        thermal_evaluation,
        _,
        roof_scoring_table,
        age_scoring_table,
    ) = load_evaluation_tables(inventory_type)

    inventory = join_evaluation_and_scores(inventory, thermal_evaluation, roof_scoring_table, age_scoring_table)

    if "Punktacja_termo" in inventory.columns:
        missing_score_mask = inventory["Punktacja_termo"].isna()
        missing_score_count = int(missing_score_mask.sum())
        if missing_score_count > 0:
            total_rows = len(inventory)
            missing_share = 100.0 * missing_score_count / max(1, total_rows)
            unmatched_preview = (
                inventory.loc[missing_score_mask, ["Rodzaj_budynku", "Ocieplenie_ścian", "Okna"]]
                .value_counts()
                .reset_index(name="count")
                .head(10)
                .to_dict("records")
            )
            raise ValueError(
                "Thermal scoring coverage is incomplete: "
                f"{missing_score_count}/{total_rows} rows ({missing_share:.2f}%) have null Punktacja_termo "
                f"for inventory_type='{inventory_type}'. "
                "This usually means inventory_type does not match inventory categories "
                "(e.g. Stara_inwentaryzacja vs Nowa_inwentaryzacja). "
                f"Top unmatched combinations: {unmatched_preview}"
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
    demand_columns = ["heat", "cold", "heat_water"]
    present_demand_columns = [column for column in demand_columns if column in inventory.columns]
    if present_demand_columns:
        logger.info(
            "Finished post_adjustments_and_join_demand. NaN counts for demand columns (%s):\n%s",
            ", ".join(present_demand_columns),
            inventory[present_demand_columns].isna().sum(),
        )
    else:
        logger.warning(
            "Finished post_adjustments_and_join_demand, but no demand columns (%s) are present in inventory.",
            ", ".join(demand_columns),
        )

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
    columns_to_join = [column for column in selected_columns if column in inventory.columns]
    missing_inventory_columns = [column for column in selected_columns if column not in inventory.columns]
    if missing_inventory_columns:
        logger.warning(
            "Some columns for estimation are missing in inventory: %s",
            missing_inventory_columns,
        )

    sample_for_estimation = random_sample.merge(
        inventory[columns_to_join],
        on=["merged_id", "Rodzaj_budynku"],
        how="left",
    )

    # Diagnostic: check overlap with inventory
    matched_estimation = sample_for_estimation["Klasa_termo"].notna().sum()
    logger.info(
        "Final sample_for_estimation (data_to_estimation) size: %d. Matches with inventory: %d (%.2f%%)",
        len(sample_for_estimation),
        matched_estimation,
        100.0 * matched_estimation / max(1, len(sample_for_estimation)),
    )

    save_dataframe_to_db(engine, sample_for_estimation, "data_to_estimation")
    save_dataframe_to_db(engine, inventory, "termo_inwentaryzacja")
    logger.info("Saved estimation and termo_inwentaryzacja to database")

    log_termo_summary(inventory)
    log_missing_patterns(inventory)

    logger.info("Finished assign termo for city.")
