"""Shared fixtures for estimation tests."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import pandas as pd

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.postprocessing.estimation_a import EstimationA
from datafusion.postprocessing.estimation_b import EstimationB
from tests.mock_configs import POSTPROCESSING_CONFIG


def build_estimation_config(tmp_path, **overrides: Any) -> PostprocessingConfig:
    """Build a PostprocessingConfig rooted in tmp_path, with optional nested overrides."""
    config_data: dict[str, Any] = {
        **POSTPROCESSING_CONFIG,
        "input_path": tmp_path / "input",
        "output_path": tmp_path / "output",
        "params": {"gus_factor": 0.8403},
    }
    nested = {key: overrides.pop(key) for key in ("columns", "params") if key in overrides}
    config_data.update(overrides)
    if nested:
        params = {**config_data.get("params", {}), **nested.get("params", {})}
        config_data["params"] = params
        columns = {**config_data.get("columns", {}), **nested.get("columns", {})}
        config_data["columns"] = columns
    return PostprocessingConfig(**config_data)


def build_operat_df() -> pd.DataFrame:
    """Build an operat fixture frame."""
    rows = [
        ("jednorodzinny", "Gas boiler", "Gas boiler", 1.0, 120.0, 150.0, "mieszkalny", True, True, "8a2a1000000001"),
        (
            "jednorodzinny",
            "Gas boiler",
            "Electric heating",
            1.2,
            100.0,
            130.0,
            "mieszkalny",
            False,
            True,
            "8a2a1000000002",
        ),
        (
            "jednorodzinny",
            "Electric heating",
            "Electric heating",
            1.0,
            90.0,
            110.0,
            "usługowy",
            True,
            False,
            "8a2a1000000003",
        ),
        ("jednorodzinny", None, "Gas boiler", 1.0, 80.0, 100.0, "mieszkalny", False, False, "8a2a1000000001"),
        (
            "wielorodzinny",
            "District heating",
            "District heating",
            1.5,
            500.0,
            600.0,
            "mieszkalny",
            True,
            False,
            "8a2a1000000004",
        ),
        ("wielorodzinny", "Gas boiler", "Gas boiler", 1.1, 450.0, 520.0, "mieszkalny", True, True, "8a2a1000000004"),
        ("wielorodzinny", "Heat pump", "Heat pump", 0.9, 300.0, 360.0, "usługowy", False, True, "8a2a1000000005"),
        (
            "wielorodzinny",
            None,
            "District heating",
            1.0,
            200.0,
            240.0,
            "mieszkalny",
            True,
            False,
            "8a2a1000000005",
        ),
        (
            "kamienica",
            "District heating",
            "District heating",
            1.0,
            260.0,
            300.0,
            "mieszkalny",
            True,
            False,
            "8a2a1000000006",
        ),
        ("kamienica", "Gas boiler", "Gas boiler", 1.0, 240.0, 280.0, "usługowy", False, True, "8a2a1000000006"),
        ("kamienica", None, "Gas boiler", 1.0, 150.0, 180.0, "mieszkalny", False, False, "8a2a1000000006"),
        ("inny", "Gas boiler", "Gas boiler", 1.0, 1000.0, 1100.0, "usługowy", True, True, "8a2a1000000007"),
    ]
    dataframe = pd.DataFrame(
        rows,
        columns=[
            "Rodzaj_budynku",
            "centralne",
            "cwu",
            "weight",
            "pow_uzytkowa_m2",
            "pow_obrysu_m2",
            "nazwa_funkcji_ogolnej",
            "heat_connected",
            "gas_connected",
            "h3_7",
        ],
    )
    dataframe["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"] = 1.1
    return dataframe


def build_termo_df() -> pd.DataFrame:
    """Build a termo fixture frame."""
    rows = [
        ("jednorodzinny", "Gas boiler", "Gas boiler", 1.0, 120.0, 150.0, "A", 120.0, 30.0, 25.0, 0.5),
        ("jednorodzinny", "Electric heating", "Electric heating", 1.1, 90.0, 110.0, "C", 140.0, 10.0, 20.0, 0.8),
        ("jednorodzinny", "Gas boiler", "Gas boiler", 1.0, 100.0, 130.0, "E", 180.0, 5.0, 22.0, 0.4),
        ("wielorodzinny", "District heating", "District heating", 1.4, 500.0, 600.0, "B", 90.0, 12.0, 18.0, 0.6),
        ("wielorodzinny", "Gas boiler", "Gas boiler", 1.2, 450.0, 520.0, "D", 110.0, 20.0, 19.0, 0.7),
        ("wielorodzinny", "Heat pump", "Heat pump", 0.9, 300.0, 360.0, "F", 70.0, 8.0, 15.0, 0.5),
        ("kamienica", "District heating", "District heating", 1.0, 260.0, 300.0, "C", 130.0, 9.0, 21.0, 0.6),
        ("kamienica", "Gas boiler", "Gas boiler", 1.0, 240.0, 280.0, "D", 150.0, 11.0, 23.0, 0.5),
    ]
    dataframe = pd.DataFrame(
        rows,
        columns=[
            "Rodzaj_budynku",
            "centralne",
            "cwu",
            "weight",
            "pow_uzytkowa_m2",
            "pow_obrysu_m2",
            "Klasa_termo",
            "heat",
            "cold",
            "heat_water",
            "prob",
        ],
    )
    dataframe["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"] = 1.1
    dataframe["funkcja_szczegolowa_budynku"] = [
        "budynek jednorodzinny",
        "budynek jednorodzinny",
        "budynek jednorodzinny",
        "budynek wielorodzinny",
        "budynek wielorodzinny",
        "budynek wielorodzinny",
        "budynek jednorodzinny",
        "budynek wielorodzinny",
    ]
    dataframe["h3_7"] = [
        "8a2a1000000001",
        "8a2a1000000002",
        "8a2a1000000003",
        "8a2a1000000004",
        "8a2a1000000004",
        "8a2a1000000005",
        "8a2a1000000006",
        "8a2a1000000006",
    ]
    dataframe["nazwa_funkcji_ogolnej"] = ["mieszkalny"] * len(dataframe)
    return dataframe


def build_nonliving_operat_df() -> pd.DataFrame:
    """Build a non-living operat fixture frame."""
    rows = [
        ("inny", "Gas boiler", "Gas boiler", 1.0, 1000.0, 1100.0, True, True, "8a2a1000000011"),
        ("inny", "District heating", "District heating", 1.0, 800.0, 900.0, True, False, "8a2a1000000011"),
        ("biuro", "Gas boiler", "Gas boiler", 1.0, 600.0, 700.0, True, True, "8a2a1000000012"),
        ("biuro", None, "Electric heating", 1.0, 500.0, 550.0, False, False, "8a2a1000000012"),
        ("handlowy", "Electric heating", "Electric heating", 1.0, 400.0, 500.0, True, False, "8a2a1000000013"),
        ("handlowy", "Gas boiler", "Gas boiler", 1.0, 350.0, 420.0, False, True, "8a2a1000000013"),
        ("jednorodzinny", "Gas boiler", "Gas boiler", 1.0, 120.0, 150.0, True, True, "8a2a1000000014"),
    ]
    dataframe = pd.DataFrame(
        rows,
        columns=[
            "Rodzaj_budynku",
            "centralne",
            "cwu",
            "weight",
            "pow_uzytkowa_m2",
            "pow_obrysu_m2",
            "heat_connected",
            "gas_connected",
            "h3_7",
        ],
    )
    dataframe["usable_area_to_built-up_area_ratio"] = 1.2
    return dataframe


def build_nonliving_termo_df() -> pd.DataFrame:
    """Build a non-living termo fixture frame."""
    rows = [
        ("inny", "Gas boiler", "Gas boiler", 1.0, 1000.0, 1100.0, "C", 90.0, 10.0, 15.0, 0.5),
        ("inny", "District heating", "District heating", 1.1, 800.0, 900.0, "D", 80.0, 8.0, 14.0, 0.6),
        ("biuro", "Gas boiler", "Gas boiler", 1.0, 600.0, 700.0, "B", 70.0, 6.0, 12.0, 0.7),
        ("biuro", "Electric heating", "Electric heating", 1.0, 500.0, 550.0, "E", 100.0, 5.0, 11.0, 0.5),
        ("handlowy", "Electric heating", "Electric heating", 1.0, 400.0, 500.0, "A", 60.0, 4.0, 10.0, 0.8),
        ("handlowy", "Gas boiler", "Gas boiler", 1.0, 350.0, 420.0, "F", 110.0, 7.0, 13.0, 0.5),
    ]
    dataframe = pd.DataFrame(
        rows,
        columns=[
            "Rodzaj_budynku",
            "centralne",
            "cwu",
            "weight",
            "pow_uzytkowa_m2",
            "pow_obrysu_m2",
            "Klasa_termo",
            "heat",
            "cold",
            "heat_water",
            "prob",
        ],
    )
    dataframe["usable_area_to_built-up_area_ratio"] = 1.2
    dataframe["h3_7"] = [
        "8a2a1000000011",
        "8a2a1000000011",
        "8a2a1000000012",
        "8a2a1000000012",
        "8a2a1000000013",
        "8a2a1000000013",
    ]
    return dataframe


def build_global_values_a() -> pd.DataFrame:
    """Build a global-values fixture frame for estimation A."""
    return pd.DataFrame(
        {
            "global_par": [
                "jednorodzinny_871_a",
                "jednorodzinny_871_b",
                "wielorodzinny_871_a",
                "wielorodzinny_871_b",
                "kamienica_871_a",
                "kamienica_871_b",
                "heat_jednorodzinny_area",
                "heat_wielorodzinny_area",
                "gas_jednorodzinny_area",
                "gas_wielorodzinny_area",
                "stary",
                "po 1950r.",
                "po 1990r.",
                "Nowy po 2010r",
                "nieznany",
            ],
            "global_value": [
                100.0,
                50.0,
                200.0,
                80.0,
                60.0,
                30.0,
                1000.0,
                2000.0,
                500.0,
                700.0,
                10.0,
                20.0,
                30.0,
                40.0,
                50.0,
            ],
        }
    )


def build_global_values_b() -> pd.DataFrame:
    """Build a global-values fixture frame for estimation B."""
    return pd.DataFrame(
        {
            "global_par": [
                "inny_871_a",
                "inny_871_b",
                "biuro_871_a",
                "biuro_871_b",
                "handlowy_871_a",
                "handlowy_871_b",
                "heat_inny_area",
                "heat_biuro_area",
                "heat_handlowy_area",
                "gas_inny_area",
                "gas_biuro_area",
                "gas_handlowy_area",
            ],
            "global_value": [
                10.0,
                5.0,
                20.0,
                15.0,
                30.0,
                25.0,
                100.0,
                200.0,
                300.0,
                50.0,
                60.0,
                70.0,
            ],
        }
    )


def make_estimation_a(
    config: PostprocessingConfig,
    operat: pd.DataFrame,
    termo: pd.DataFrame,
    global_values: pd.DataFrame,
) -> EstimationA:
    """Build an EstimationA instance for tests."""
    estimation = EstimationA(engine=Mock(), config=config, global_values=global_values)
    estimation.operat_raw = operat.copy()
    estimation.termo_raw = termo.copy()
    return estimation


def make_estimation_b(
    config: PostprocessingConfig,
    operat: pd.DataFrame,
    termo: pd.DataFrame,
    global_values: pd.DataFrame,
) -> EstimationB:
    """Build an EstimationB instance for tests."""
    estimation = EstimationB(engine=Mock(), config=config, global_values=global_values)
    estimation.operat_raw = operat.copy()
    estimation.termo_raw = termo.copy()
    return estimation
