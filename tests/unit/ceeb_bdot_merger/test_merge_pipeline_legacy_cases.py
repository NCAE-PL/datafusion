"""Tests for merge pipeline legacy cases."""

from __future__ import annotations

import pandas as pd

from datafusion.ceeb_bdot_merger.constants import STATUS_NON_JOIN, STATUS_TO_JOIN
from datafusion.ceeb_bdot_merger.joining_functions import ImperioConfig, imperio, prepare_data_to_join
from datafusion.ceeb_bdot_merger.merge_utils import merge_building
from datafusion.configs.config import Config
from tests.unit.legacy_case_mapping import get_building_rows, get_source_rows


def test_imperio_fixture_backed_legacy_case_1046(mock_config: Config) -> None:
    """Test imperio fixture backed legacy case 1046."""
    cfg = mock_config.merge_config.joining_params
    ceeb_cfg = mock_config.merge_config.ceeb_params
    source_rows = get_source_rows(1046, normalize=True)
    building_rows = get_building_rows(1046)

    building_prepared = prepare_data_to_join(
        building_rows[["test_id", "id", "ulica", "numer_porzadkowy", "nazwa_funkcji_ogolnej"]],
        street_var="ulica",
        number_var="numer_porzadkowy",
    ).rename(columns={"id": "bdot_id"})

    source_prepared = prepare_data_to_join(
        source_rows[["test_id", "ulica", "numer_porzadkowy", "Typ_deklaracji", "Rodzaj_budynku_A"]],
        street_var="ulica",
        number_var="numer_porzadkowy",
    )

    building_cols = list(building_prepared.columns)
    merged_input_data = building_prepared.merge(
        source_prepared,
        on="bdot_key",
        how="inner",
        suffixes=("", "_ceeb"),
    )
    merged_input_data["merged_id"] = merged_input_data["bdot_id"].astype(str)

    result = imperio(
        merged_input_data=merged_input_data,
        config=ImperioConfig(
            building_columns=building_cols,
            declaration_type_var="Typ_deklaracji",
            residential_indicators=ceeb_cfg.ceeb_living,
            non_residential_indicators=ceeb_cfg.ceeb_non_living,
            address_key="bdot_key",
            merged_id_var="merged_id",
            building_building_type_var="nazwa_funkcji_ogolnej",
            ceeb_building_type_var=cfg.var_ceeb,
            ceeb_single_family_value=cfg.ceeb_single,
            ceeb_collective_residence_value=cfg.ceeb_other,
            ceeb_multi_family_value=cfg.ceeb_multi,
            ceeb_multi_family_order=cfg.multi_order,
            ceeb_single_family_order=cfg.single_order,
            ceeb_collective_residence_order=cfg.other_order,
            ceeb_non_residential_order=cfg.nonliving_order,
        ),
    )

    merged = result["merged_data"].sort_values("merged_id").reset_index(drop=True)

    assert len(merged) == 3
    assert set(merged["merged_id"].tolist()) == {"78", "79", "80"}

    row_80 = merged.loc[merged["merged_id"] == "80"].iloc[0]
    assert row_80["nazwa_funkcji_ogolnej"] == "Budynki mieszkalne jednorodzinne"
    assert row_80["Rodzaj_budynku_A"] == "Budynek jednorodzinny (w tym w zabudowie bliźniaczej i szeregowej)"

    row_79 = merged.loc[merged["merged_id"] == "79"].iloc[0]
    assert row_79["nazwa_funkcji_ogolnej"] == "Budynki o trzech i więcej mieszkaniach"
    assert row_79["Rodzaj_budynku_A"] == "Budynek wielorodzinny"

    row_78 = merged.loc[merged["merged_id"] == "78"].iloc[0]
    assert row_78["nazwa_funkcji_ogolnej"] == "Budynki handlowo -usługowe"
    assert pd.isna(row_78["Rodzaj_budynku_A"])

    assert result["non_merged_data"].empty


def test_merge_building_fixture_backed_legacy_case_1100(mock_config: Config) -> None:
    """Test merge building fixture backed legacy case 1100."""
    cfg = mock_config.merge_config.bdot_params
    building_rows = pd.DataFrame(
        [
            {
                "test_id": 1100,
                "id": 1,
                "ulica": "Towarowa",
                "numer_porzadkowy": "59",
                "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe",
                "funkcja_szczegolowa_budynku": "pawilon",
                "geom_wkt": "POINT (0 0)",
                "addr_distance": 0.0,
                "pow_obrysu_m2": 10.0,
                "pow_uzytkowa_m2": 8.0,
                "longitude_centroid": 1.0,
                "latitude_centroid": 1.0,
                "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy": 0.8,
                "heat_connected": False,
                "gas_connected": False,
                "h3_connectivity": False,
            },
            {
                "test_id": 1100,
                "id": 2,
                "ulica": "Towarowa",
                "numer_porzadkowy": "59",
                "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe",
                "funkcja_szczegolowa_budynku": "pawilon",
                "geom_wkt": "POINT (0 0)",
                "addr_distance": 1.0,
                "pow_obrysu_m2": 20.0,
                "pow_uzytkowa_m2": 16.0,
                "longitude_centroid": 2.0,
                "latitude_centroid": 2.0,
                "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy": 0.8,
                "heat_connected": True,
                "gas_connected": False,
                "h3_connectivity": False,
            },
            {
                "test_id": 1100,
                "id": 3,
                "ulica": "Towarowa",
                "numer_porzadkowy": "59",
                "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe",
                "funkcja_szczegolowa_budynku": "biuro",
                "geom_wkt": "POINT (100 100)",
                "addr_distance": 100.0,
                "pow_obrysu_m2": 5.0,
                "pow_uzytkowa_m2": 4.0,
                "longitude_centroid": 3.0,
                "latitude_centroid": 3.0,
                "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy": 0.8,
                "heat_connected": False,
                "gas_connected": True,
                "h3_connectivity": False,
            },
        ]
    )
    building_rows = prepare_data_to_join(
        building_rows,
        street_var="ulica",
        number_var="numer_porzadkowy",
    )
    for col in ("classification", "index", "h3_connectivity"):
        if col not in building_rows.columns:
            building_rows[col] = ""
    if "n" not in building_rows.columns:
        building_rows["n"] = 1

    result = merge_building(
        data=building_rows,
        merge_var="nazwa_funkcji_ogolnej",
        id="id",
        geom="geom_wkt",
        bdot_key="bdot_key",
        addr_distance="addr_distance",
        aggr_var=cfg.bdot_sum_var,
        addr_var=cfg.bdot_addr_var,
        bin_var=cfg.bdot_binary_var,
        living=False,
        complex_distance=mock_config.merge_config.complex_distance,
    )

    assert len(result) == 2

    result["merged_id"] = result["merged_id"].astype(str)
    to_join = result.loc[result["status"] == STATUS_TO_JOIN].sort_values("merged_id").reset_index(drop=True)
    non_join = result.loc[result["status"] == STATUS_NON_JOIN]

    assert len(to_join) == 1
    assert len(non_join) == 1

    merged_row = to_join.loc[to_join["merged_id"] == "1_2"]
    assert len(merged_row) == 1
    assert set(non_join["merged_id"].tolist()) == {"3"}
