"""
Final step of creation aggregates. The following operations are performed: electric energy usage calculation in
aggregates, translation column names and finally combining data on residential and non-residential zones.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.postprocessing.helpers.helpers_estimations import _ensure_directory
from datafusion.postprocessing.helpers.save_to_konfigurator import save_to_konfigurator
from datafusion.utils.crud import load_dataframe_from_db, save_dataframe_to_db
from datafusion.utils.validation import require_columns

logger = logging.getLogger(__name__)


# ---------------------------
# Constants
# ---------------------------

REQUIRED_COLUMNS = [
    "Rodzaj_budynku",
    "powierzchnia",
    "yearly_heat_demand",
    "yearly_heat_water_demand",
    "Ogrzewanie_elektryczne",
    "cwu_Ogrzewanie_elektryczne",
    "Pompa_ciepła",
    "cwu_Pompa_ciepła",
]

SHARE_COLUMNS = [
    "Ogrzewanie_elektryczne",
    "cwu_Ogrzewanie_elektryczne",
    "Pompa_ciepła",
    "cwu_Pompa_ciepła",
]

NUMERIC_COLUMNS = SHARE_COLUMNS + [
    "yearly_heat_demand",
    "yearly_heat_water_demand",
    "powierzchnia",
]

BUILDING_TYPES_RESIDENTIAL = ["jednorodzinny", "wielorodzinny"]
BUILDING_TYPES_NON_RESIDENTIAL = ["biuro", "handlowy", "inny"]

PROTOSTREFY_STATIC_PREFIX_COLUMNS = [
    "zefir_termo",
    "Rodzaj_budynku",
    "powierzchnia",
    "yearly_heat_demand",
    "yearly_cooling_demand",
    "yearly_heat_water_demand",
    "max_nominal_power_pv",
    "base_nominal_power_pv",
]
PROTOSTREFY_HEAT_CONNECTION_COLUMNS = ["heat_connect", "heat_disconnect"]
PROTOSTREFY_STATIC_SUFFIX_COLUMNS = ["ee_heat_demand", "ee_demand"]
PROTOSTREFY_INTERNAL_COLUMNS = {"strata"}

# ---------------------------
# Logic of EE division for residential buildings
# ---------------------------


def divide_living_energy(
    total_electricity: float,
    multi_family_area: float,
    single_family_area: float,
    multi_family_factor: float,
) -> dict[str, float]:
    """
    Divide total electricity consumption between multi-family and single-family buildings.

    Args:
        total_electricity: Total electricity consumption in kWh.
        multi_family_area: Total area of multi-family buildings in m².
        single_family_area: Total area of single-family buildings in m².
        multi_family_factor: Factor for multi-family electricity intensity.

    Returns:
        Dictionary with keys:
        - ee_multi: kWh/m² for multi-family buildings,
        - ee_single: kWh/m² for single-family buildings.

    Raises:
        ValueError: If areas are invalid or sum to zero.
    """
    if total_electricity < 0:
        logger.warning(
            "divide_living_energy: total_electricity < 0 (%.3f) – to wygląda podejrzanie.",
            total_electricity,
        )

    total_area = multi_family_area + single_family_area
    if total_area <= 0:
        raise ValueError(
            f"Sum of areas must be > 0. Got multi_family_area={multi_family_area}, "
            f"single_family_area={single_family_area}."
        )

    electricity_per_square_meter = total_electricity / total_area

    if multi_family_factor < 0:
        logger.warning(
            "divide_living_energy: multi_family_factor < 0 (%.3f) – używam, ale to jest nielogiczne.",
            multi_family_factor,
        )

    electricity_multi_family = electricity_per_square_meter * multi_family_factor
    # Total electricity for multi-family buildings
    electricity_multi_family_total = electricity_multi_family * multi_family_area
    # Remaining electricity for single-family buildings
    electricity_single_family_total = total_electricity - electricity_multi_family_total
    # Per m² for single-family buildings
    electricity_single_family = electricity_single_family_total / single_family_area if single_family_area > 0 else 0.0

    # value correction - very specific and rare edge case
    # only occurs if more than 90% of living are are multifamily
    # if present than calculation are made without multi_family_factor
    if electricity_multi_family_total + electricity_single_family_total > total_electricity:
        electricity_single_family = electricity_per_square_meter
        electricity_multi_family = electricity_per_square_meter

    # Validate outputs are non-negative
    if electricity_multi_family < 0:
        logger.warning(
            "divide_living_energy: calculated ee_multi (%.3f) is negative - setting to 0.0",
            electricity_multi_family,
        )
        electricity_multi_family = 0.0
    if electricity_single_family < 0:
        logger.warning(
            "divide_living_energy: calculated ee_single (%.3f) is negative - setting to 0.0",
            electricity_single_family,
        )
        electricity_single_family = 0.0

    return {
        "ee_multi": electricity_multi_family,
        "ee_single": electricity_single_family,
    }


def _is_fraction_column(column: str) -> bool:
    """
    Determine whether a column should be treated as a fraction column.
    Columns belonging to predefined static or internal groups
    as well as columns ending with ``_jk`` or ``_jk_se`` are also excluded.

    Args:
        column: Name of the column to check.

    Returns:
        True if the column is a fraction column, False otherwise.
    """
    static_columns = set(
        PROTOSTREFY_STATIC_PREFIX_COLUMNS + PROTOSTREFY_HEAT_CONNECTION_COLUMNS + PROTOSTREFY_STATIC_SUFFIX_COLUMNS
    )
    return (
        column not in static_columns
        and column not in PROTOSTREFY_INTERNAL_COLUMNS
        and not column.endswith("_jk")
        and not column.endswith("_jk_se")
    )


def _build_protostrefy_columns(dataframe: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Mapping of protozones column names to its names.

    Args:
        dataframe: dataframe, which containing information about co and cwu fraction and required column groups.

    Returns:
        A tuple containing two lists: the old column names and the new column names.

    """
    co_columns = sorted(
        column for column in dataframe.columns if _is_fraction_column(column) and not column.startswith("cwu_")
    )
    cwu_columns = sorted(
        column for column in dataframe.columns if _is_fraction_column(column) and column.startswith("cwu_")
    )
    expected_columns = (
        PROTOSTREFY_STATIC_PREFIX_COLUMNS
        + co_columns
        + PROTOSTREFY_HEAT_CONNECTION_COLUMNS
        + cwu_columns
        + PROTOSTREFY_STATIC_SUFFIX_COLUMNS
    )
    new_columns = (
        [
            "zefir_termo",
            "building_type",
            "usable_area_[m2]",
            "yearly_heat_demand_[kwh]",
            "yearly_cooling_demand_[kwh]",
            "yearly_heat_water_demand_[kwh]",
            "max_nominal_power_pv_[kw]",
            "base_nominal_power_pv_[kw]",
        ]
        + [f"co_{column}_[%]" for column in co_columns]
        + PROTOSTREFY_HEAT_CONNECTION_COLUMNS
        + [f"{column}_[%]" for column in cwu_columns]
        + ["ee_heat_demand_[kwh]", "ee_demand_[kwh]"]
    )
    return expected_columns, new_columns


def _validate_fraction_sums(dataframe: pd.DataFrame, prefix: str, *, tolerance: float = 1e-6) -> None:
    """
    Mapping of protozones column names to its names.

    Args:
        dataframe: dataframe, which containing information about co and cwu fraction and required column groups.

    Returns:
        A tuple containing two lists: the old column names and the new column names.

    Raises:
        KeyError: If column names of data frame are missing.
        ValueError: If areas are invalid or sum to zero.
    """
    columns = [column for column in dataframe.columns if column.startswith(prefix) and column.endswith("_[%]")]
    if not columns:
        raise KeyError(f"No {prefix.rstrip('_')} fraction columns found in protostrefy output.")
    sums = dataframe[columns].sum(axis=1)
    invalid = (sums - 1.0).abs() > tolerance
    if invalid.any():
        bad_sums = sums[invalid]
        raise ValueError(
            f"{prefix.rstrip('_').upper()} fractions do not sum to 1.0 for {int(invalid.sum())} rows. "
            f"Min={bad_sums.min():.12f}, max={bad_sums.max():.12f}."
        )


# ---------------------------
# Protostrefy
# ---------------------------


def run_protostrefy(
    base_directory: Path,
    engine: Engine,
    config: PostprocessingConfig,
) -> pd.DataFrame:
    """
    Process protostrefy zones and generate electricity demand calculations.

    Args:
        base_directory: Base directory for output files (strefy/protostrefy.xlsx).
        engine: SQLAlchemy database engine for loading protostrefy_a and protostrefy_b tables.
        config: PostprocessingConfig instance containing electricity parameters and column mappings.

    Returns:
        DataFrame with combined zones A and B, renamed columns, and calculated electricity demand.

    Raises:
        RuntimeError: If required configuration parameters are missing.
        ValueError: If the configuration parameters or dataframe is empty or invalid.
        KeyError: If the configuration parameters or required columns of dataframe are missing.
    """

    base_path = Path(base_directory).expanduser().resolve()

    params_config = config.params
    protozones_config = config.protostrefy

    zones_a = load_dataframe_from_db(engine, "protostrefy_a")
    zones_b = load_dataframe_from_db(engine, "protostrefy_b")

    logger.debug("Loaded columns: %s", zones_a.columns.to_list())

    require_columns(zones_a, REQUIRED_COLUMNS, context="zones_a")
    require_columns(zones_b, REQUIRED_COLUMNS, context="zones_b")

    # unfortunately it is need to use non-final names of protozones
    agg_zones_a = zones_a.groupby("Rodzaj_budynku")["powierzchnia"].sum()
    missing_ind = {"wielorodzinny", "jednorodzinny"} - set(agg_zones_a.index)

    if missing_ind:
        raise KeyError(f"Brak kategorii: {', '.join(missing_ind)}")

    try:
        logger.info(
            "Total area A by building type:\n%s",
            agg_zones_a.to_string(),
        )
        logger.info(
            "Total area B by building type:\n%s",
            zones_b.groupby("Rodzaj_budynku", dropna=False)["powierzchnia"].sum().to_string(),
        )
    except Exception as e:
        logger.warning("Could not calculate area sums: %s", e)

    try:
        heat_pump_efficiency = float(params_config.heat_pump)
        electric_heater_efficiency = float(params_config.electric_heater)
    except (KeyError, AttributeError) as exc:
        raise RuntimeError(
            f"Parameter missing {exc.args[0] if exc.args else 'unknown'} in the 'params' section of the config."
        ) from exc

    if heat_pump_efficiency <= 0 or electric_heater_efficiency <= 0:
        raise ValueError(
            f"Efficiencies must be > 0. Got heat_pump={heat_pump_efficiency}, "
            f"electric_heater={electric_heater_efficiency}."
        )

    output_path = base_path / "strefy" / "protostrefy.xlsx"

    living_electricity_config = protozones_config.ee_living
    try:
        total_living_electricity = float(living_electricity_config.ee_total)
        multi_family_factor = float(living_electricity_config.ee_factor or 1.0)
    except (KeyError, AttributeError) as exc:
        raise RuntimeError(
            f"Parameter missing {exc.args[0] if exc.args else 'unknown'} in protostrefy.ee_living in config"
        ) from exc

    living_electricity = divide_living_energy(
        total_electricity=total_living_electricity,
        multi_family_area=agg_zones_a["wielorodzinny"],
        single_family_area=agg_zones_a["jednorodzinny"],
        multi_family_factor=multi_family_factor,
    )
    ee_single_family = living_electricity["ee_single"]
    ee_multi_family = living_electricity["ee_multi"]

    electricity_intensity_config = protozones_config.ee_intensity
    electricity_other = electricity_intensity_config.inny
    electricity_office = electricity_intensity_config.biuro
    electricity_commercial = electricity_intensity_config.handlowy
    electricity_monument = electricity_intensity_config.zabytek
    electricity_tenement = electricity_intensity_config.kamienica

    # Convert numeric columns efficiently
    for col in NUMERIC_COLUMNS:
        zones_a[col] = pd.to_numeric(zones_a[col], errors="coerce").fillna(0.0)

    zones_a["ee_heat_demand"] = (
        zones_a["yearly_heat_demand"] * zones_a["Ogrzewanie_elektryczne"] / electric_heater_efficiency
        + zones_a["yearly_heat_water_demand"] * zones_a["cwu_Ogrzewanie_elektryczne"] / electric_heater_efficiency
        + zones_a["yearly_heat_demand"] * zones_a["Pompa_ciepła"] / heat_pump_efficiency
        + zones_a["yearly_heat_water_demand"] * zones_a["cwu_Pompa_ciepła"] / heat_pump_efficiency
    )

    # Vectorized electricity demand calculation for residential buildings
    building_type_factors = {
        "jednorodzinny": ee_single_family,
        "wielorodzinny": ee_multi_family,
    }
    zones_a["ee_demand"] = (
        zones_a["Rodzaj_budynku"].map(building_type_factors).fillna(electricity_tenement) * zones_a["powierzchnia"]
    )

    # Convert numeric columns efficiently
    for col in NUMERIC_COLUMNS:
        zones_b[col] = pd.to_numeric(zones_b[col], errors="coerce").fillna(0.0)

    zones_b["ee_heat_demand"] = (
        zones_b["yearly_heat_demand"] * zones_b["Ogrzewanie_elektryczne"] / electric_heater_efficiency
        + zones_b["yearly_heat_water_demand"] * zones_b["cwu_Ogrzewanie_elektryczne"] / electric_heater_efficiency
        + zones_b["yearly_heat_demand"] * zones_b["Pompa_ciepła"] / heat_pump_efficiency
        + zones_b["yearly_heat_water_demand"] * zones_b["cwu_Pompa_ciepła"] / heat_pump_efficiency
    )

    # Vectorized electricity demand calculation for non-residential buildings
    building_type_factors_b = {
        "biuro": electricity_office,
        "handlowy": electricity_commercial,
        "inny": electricity_other,
    }
    zones_b["ee_demand"] = (
        zones_b["Rodzaj_budynku"].map(building_type_factors_b).fillna(electricity_monument) * zones_b["powierzchnia"]
    )

    combined_zones = pd.concat([zones_b, zones_a], ignore_index=True)

    if combined_zones.empty:
        raise ValueError("Combined protozones (A+B) are empty after concatenation.")

    if "strata" in combined_zones.columns:
        combined_zones = combined_zones.drop(columns=["strata"])

    expected_columns, new_columns = _build_protostrefy_columns(combined_zones)

    fraction_columns = [column for column in expected_columns if _is_fraction_column(column)]
    combined_zones[fraction_columns] = combined_zones[fraction_columns].fillna(0.0)

    # Use set operations for efficient column checking
    missing_columns = set(expected_columns) - set(combined_zones.columns)
    if missing_columns:
        raise KeyError(
            "Missing columns in protozones before rename: "
            f"{missing_columns}. Present columns: {list(combined_zones.columns)}"
        )

    combined_zones = combined_zones[list(expected_columns)]

    if len(expected_columns) != len(new_columns):
        raise ValueError(
            f"Number of expected_cols ({len(expected_columns)}) != number of new_cols ({len(new_columns)})."
        )

    combined_zones.columns = list(new_columns)
    _validate_fraction_sums(combined_zones, "co_")
    _validate_fraction_sums(combined_zones, "cwu_")
    save_dataframe_to_db(engine, combined_zones, "protostrefy")

    _ensure_directory(output_path)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        combined_zones.to_excel(writer, index=False, sheet_name="protostrefy")

    logger.info("protostrefy: saved in %s", output_path)

    # Save to konfigurator Excel file
    save_to_konfigurator(combined_zones, output_path=base_path)

    return combined_zones
