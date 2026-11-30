"""Regression tests for retaining H3-excluded buildings in the BDOT pipeline."""

import pandas as pd

from datafusion.ceeb_bdot_merger.bdot_modification_functions import BdotModificationPipeline
from datafusion.configs.config import Config


def _buildings() -> pd.DataFrame:
    """Create evaluated cells and excluded buildings in shared and isolated cells."""
    rows = []
    for building_id, x, detail, area in [
        (1, 500000, "biuro", 100.0),
        (2, 510000, "biuro", 500.0),
        (3, 500000, "hala sportowa", 100000.0),
        (4, 520000, "hala sportowa", 200000.0),
    ]:
        rows.append(
            {
                "id": building_id,
                "geom_wkt": f"POINT ({x} 500000)",
                "funkcja_szczegolowa_budynku": detail,
                "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe",
                "kategoria_funkcjonalna_top_down": "usługi",
                "ulica": "Testowa",
                "numer_porzadkowy": str(building_id),
                "pow_obrysu_m2": area,
                "liczba_kondygnacji": 1,
                "heat_connected": False,
                "gas_connected": False,
                "heat_distance": 100.0,
                "addr_distance": 0.0,
                "longitude_centroid": 19.0,
                "latitude_centroid": 52.0,
                "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy": 1.0,
            }
        )
    return pd.DataFrame(rows)


def test_excluded_buildings_do_not_affect_h3_evaluation(mock_config: Config) -> None:
    """Verify excluded buildings are retained without influencing H3 evaluation."""
    pipeline = BdotModificationPipeline(mock_config.merge_config)
    buildings = _buildings()
    baseline = pipeline.run(buildings.iloc[:2]).set_index("id")
    result = pipeline.run(buildings).set_index("id")

    assert set(result.index) == {1, 2, 3, 4}
    pd.testing.assert_series_equal(result.loc[[1, 2], "index"], baseline.loc[[1, 2], "index"])
    pd.testing.assert_series_equal(result.loc[[1, 2], "classification"], baseline.loc[[1, 2], "classification"])
    indexed = pipeline.add_h3(pipeline.simple_bdot_clean(buildings)).set_index("id")
    assert indexed.loc[3, mock_config.merge_config.h3_name] == indexed.loc[1, mock_config.merge_config.h3_name]
    assert result.loc[3, "index"] == result.loc[1, "index"]
    assert result.loc[3, "classification"] == result.loc[1, "classification"]
    assert pd.notna(indexed.loc[4, mock_config.merge_config.h3_name])
    assert indexed.loc[4, mock_config.merge_config.h3_name] != indexed.loc[1, mock_config.merge_config.h3_name]
    assert pd.isna(result.loc[4, "index"])
    assert pd.isna(result.loc[4, "classification"])
    assert not result.loc[4, "h3_connectivity"]


def test_all_excluded_buildings_are_retained(mock_config: Config) -> None:
    """Verify an entirely excluded input retains buildings and connectivity."""
    pipeline = BdotModificationPipeline(mock_config.merge_config)
    buildings = _buildings().iloc[2:].copy()
    buildings.loc[buildings["id"] == 3, "heat_connected"] = True

    result = pipeline.run(buildings).set_index("id")

    assert set(result.index) == {3, 4}
    assert result["classification"].isna().tolist() == [True, True]
    assert result["index"].isna().tolist() == [True, True]
    assert result.sort_index()["h3_connectivity"].tolist() == [True, False]
