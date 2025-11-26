from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, List

import logging
import pandas as pd

from datafusion.postprocessing.helpers.helpers_estimations import (
    _ensure_directory,
    load_config,
)

from datafusion.postprocessing.helpers.helpers_global import (
    _require_columns,
    load_config,
)

logger = logging.getLogger(__name__)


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
    Returns:
      - ee_multi  – kWh/m2 for multi-family buildings
      - ee_single – kWh/m2 for single-family buildings
    """
    if total_electricity < 0:
        logger.warning(
            "divide_living_energy: total_electricity < 0 (%.3f) – to wygląda podejrzanie.",
            total_electricity,
        )

    if multi_family_area < 0 or single_family_area < 0:
        raise ValueError(
            f"Areas must be non-negative. Got multi_family_area={multi_family_area}, "
            f"single_family_area={single_family_area}."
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

    if single_family_area <= 0:
        raise ValueError(
            f"single_family_area must be > 0 for division. Got {single_family_area}."
        )

    electricity_single_family = (
        total_electricity - electricity_multi_family * multi_family_area
    ) / single_family_area

    return {
        "ee_multi": electricity_multi_family,
        "ee_single": electricity_single_family,
    }


# ---------------------------
# Protostrefy
# ---------------------------


def run_protostrefy(
    base_city_directory: Path,
    config_path: str | Path = "config_postprocessing.yaml",
) -> pd.DataFrame:
    """
    Returns:
      final DataFrame protostrefy.
    """

    base = Path(base_city_directory).expanduser().resolve()

    config = load_config(config_path)
    params_config = config.get("params", {}) or {}
    protozones_config = config.get("protostrefy", {}) or {}

    try:
        heat_pump_efficiency = float(params_config["heat_pump"])
        electric_heater_efficiency = float(params_config["electric_heater"])
    except KeyError as exc:
        raise RuntimeError(
            f"Parameter missing {exc.args[0]} in the ‘params’ section of the YAML file ({config_path}). "
        ) from exc

    if heat_pump_efficiency <= 0 or electric_heater_efficiency <= 0:
        raise ValueError(
            f"Efficiencies must be > 0. Got heat_pump={heat_pump_efficiency}, "
            f"electric_heater={electric_heater_efficiency}."
        )

    expected_columns = protozones_config.get("expected_cols")
    new_columns = protozones_config.get("new_cols")

    if not expected_columns or not new_columns:
        raise RuntimeError(
            "The protostrefy.expected_cols or protostrefy.new_cols section is missing in the YAML config. "
            f"({config_path})."
        )
    if not isinstance(expected_columns, (list, tuple)) or not isinstance(
        new_columns, (list, tuple)
    ):
        raise TypeError(
            "protostrefy.expected_cols and protostrefy.new_cols must be lists in YAML."
        )

    zones_a_path = base / "strefy" / "proto_strefyA.xlsx"
    zones_b_path = base / "strefy" / "proto_strefyB.xlsx"
    output_path = base / "strefy" / "protostrefy.xlsx"

    living_electricity_config = protozones_config.get("ee_living", {}) or {}
    try:
        total_living_electricity = float(living_electricity_config["ee_total"])
        multi_family_living_area = float(living_electricity_config["multi_area"])
        single_family_living_area = float(living_electricity_config["single_area"])
        multi_family_factor = float(living_electricity_config.get("ee_factor", 1.0))
    except KeyError as exc:
        raise RuntimeError(
            f"Parameter missing {exc.args[0]} in protostrefy.ee_living in {config_path}"
        ) from exc

    living_electricity = divide_living_energy(
        total_electricity=total_living_electricity,
        multi_family_area=multi_family_living_area,
        single_family_area=single_family_living_area,
        multi_family_factor=multi_family_factor,
    )
    ee_single_family = living_electricity["ee_single"]
    ee_multi_family = living_electricity["ee_multi"]

    electricity_intensity_config = protozones_config.get("ee_intensity", {}) or {}
    electricity_other = float(electricity_intensity_config.get("inny", 0.0))
    electricity_office = float(electricity_intensity_config.get("biuro", 0.0))
    electricity_commercial = float(electricity_intensity_config.get("handlowy", 0.0))
    electricity_monument = float(electricity_intensity_config.get("zabytek", 0.0))
    electricity_tenement = float(electricity_intensity_config.get("kamienica", 0.0))

    if not zones_a_path.exists():
        raise FileNotFoundError(f"Missing proto_strefyA.xlsx: {zones_a_path}")
    if not zones_b_path.exists():
        raise FileNotFoundError(f"Missing proto_strefyB.xlsx: {zones_b_path}")

    zones_a = pd.read_excel(zones_a_path)
    zones_b = pd.read_excel(zones_b_path)

    if zones_a.empty:
        raise ValueError(f"proto_strefyA.xlsx is empty: {zones_a_path}")
    if zones_b.empty:
        raise ValueError(f"proto_strefyB.xlsx is empty: {zones_b_path}")

    required_cols_common = [
        "Rodzaj_budynku",
        "powierzchnia",
        "yearly_heat_demand",
        "yearly_heat_water_demand",
        "Ogrzewanie_elektryczne",
        "cwu_Ogrzewanie_elektryczne",
        "Pompa_ciepła",
        "cwu_Pompa_ciepła",
    ]
    _require_columns(zones_a, required_cols_common, context="zones_a")
    _require_columns(zones_b, required_cols_common, context="zones_b")

    try:
        logging.info(
            "Total area A by building type:\n%s",
            zones_a.groupby("Rodzaj_budynku", dropna=False)["powierzchnia"]
            .sum()
            .to_string(),
        )
        logging.info(
            "Total area B by building type:\n%s",
            zones_b.groupby("Rodzaj_budynku", dropna=False)["powierzchnia"]
            .sum()
            .to_string(),
        )
    except Exception:
        logging.warning("The sum of areas A/B could not be calculated.")

    # ───────── A: houses ─────────

    zones_a = zones_a.copy()

    share_cols = [
        "Ogrzewanie_elektryczne",
        "cwu_Ogrzewanie_elektryczne",
        "Pompa_ciepła",
        "cwu_Pompa_ciepła",
    ]
    for col in share_cols:
        zones_a[col] = pd.to_numeric(zones_a[col], errors="coerce").fillna(0.0)

    zones_a["yearly_heat_demand"] = pd.to_numeric(
        zones_a["yearly_heat_demand"], errors="coerce"
    ).fillna(0.0)
    zones_a["yearly_heat_water_demand"] = pd.to_numeric(
        zones_a["yearly_heat_water_demand"], errors="coerce"
    ).fillna(0.0)
    zones_a["powierzchnia"] = pd.to_numeric(
        zones_a["powierzchnia"], errors="coerce"
    ).fillna(0.0)

    zones_a["ee_heat_demand"] = (
        zones_a["yearly_heat_demand"]
        * zones_a["Ogrzewanie_elektryczne"]
        / electric_heater_efficiency
        + zones_a["yearly_heat_water_demand"]
        * zones_a["cwu_Ogrzewanie_elektryczne"]
        / electric_heater_efficiency
        + zones_a["yearly_heat_demand"] * zones_a["Pompa_ciepła"] / heat_pump_efficiency
        + zones_a["yearly_heat_demand"]
        * zones_a["cwu_Pompa_ciepła"]
        / heat_pump_efficiency
    )

    def _electricity_demand_residential(row) -> float:
        building_type = row["Rodzaj_budynku"]
        area = float(row["powierzchnia"]) if pd.notna(row["powierzchnia"]) else 0.0
        if building_type == "jednorodzinny":
            factor = ee_single_family
        elif building_type == "wielorodzinny":
            factor = ee_multi_family
        else:
            factor = electricity_tenement
        return factor * area

    zones_a["ee_demand"] = zones_a.apply(_electricity_demand_residential, axis=1)

    # ───────── B: office, shops etc. ─────────

    zones_b = zones_b.copy()

    for col in share_cols:
        zones_b[col] = pd.to_numeric(zones_b[col], errors="coerce").fillna(0.0)

    zones_b["yearly_heat_demand"] = pd.to_numeric(
        zones_b["yearly_heat_demand"], errors="coerce"
    ).fillna(0.0)
    zones_b["yearly_heat_water_demand"] = pd.to_numeric(
        zones_b["yearly_heat_water_demand"], errors="coerce"
    ).fillna(0.0)
    zones_b["powierzchnia"] = pd.to_numeric(
        zones_b["powierzchnia"], errors="coerce"
    ).fillna(0.0)

    zones_b["ee_heat_demand"] = (
        zones_b["yearly_heat_demand"]
        * zones_b["Ogrzewanie_elektryczne"]
        / electric_heater_efficiency
        + zones_b["yearly_heat_water_demand"]
        * zones_b["cwu_Ogrzewanie_elektryczne"]
        / electric_heater_efficiency
        + zones_b["yearly_heat_demand"] * zones_b["Pompa_ciepła"] / heat_pump_efficiency
        + zones_b["yearly_heat_demand"]
        * zones_b["cwu_Pompa_ciepła"]
        / heat_pump_efficiency
    )

    def _electricity_demand_non_residential(row) -> float:
        building_type = row["Rodzaj_budynku"]
        area = float(row["powierzchnia"]) if pd.notna(row["powierzchnia"]) else 0.0
        if building_type == "biuro":
            factor = electricity_office
        elif building_type == "handlowy":
            factor = electricity_commercial
        elif building_type == "inny":
            factor = electricity_other
        else:
            factor = electricity_monument
        return factor * area

    zones_b["ee_demand"] = zones_b.apply(_electricity_demand_non_residential, axis=1)

    # ───────── Connecting A + B ─────────

    combined_zones = pd.concat([zones_b, zones_a], ignore_index=True)

    if combined_zones.empty:
        raise ValueError("Combined protozones (A+B) are empty after concatenation.")

    if "strata" in combined_zones.columns:
        combined_zones = combined_zones.drop(columns=["strata"])

    missing_columns = [c for c in expected_columns if c not in combined_zones.columns]
    if missing_columns:
        raise KeyError(
            "Missing columns in protozones before rename (from YAML protostrefy.expected_cols): "
            f"{missing_columns}. Present columns: {list(combined_zones.columns)}"
        )

    combined_zones = combined_zones[list(expected_columns)].copy()

    if len(expected_columns) != len(new_columns):
        raise ValueError(
            f"Number of expected_cols ({len(expected_columns)}) != number of new_cols ({len(new_columns)})."
        )

    combined_zones.columns = list(new_columns)

    _ensure_directory(output_path)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        combined_zones.to_excel(writer, index=False, sheet_name="protostrefy")

    logging.info("protostrefy: saved in %s", output_path)

    return combined_zones
