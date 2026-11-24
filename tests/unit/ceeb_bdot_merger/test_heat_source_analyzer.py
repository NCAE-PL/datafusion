"""Tests for heat source analyzer."""

from __future__ import annotations

import pandas as pd
from pytest import approx

from datafusion.ceeb_bdot_merger.ceeb_cooking_function import CeebMerger, DeviceImputer, KlasyCreator
from datafusion.ceeb_bdot_merger.heat_source_analyzer import (
    CEEB_DEVICE_SPECIFIC_COLUMNS,
    HeatSourceAnalyzer,
)
from datafusion.configs.config import Config
from datafusion.configs.merge_config import HeatSourceAnalysisParams
from tests.unit.legacy_case_mapping import get_building_rows, get_source_rows

MULTIFAMILY = "Budynek wielorodzinny"
SINGLE_FAMILY = "Budynek jednorodzinny (w tym w zabudowie bliźniaczej i szeregowej)"


def _klasy_fixture() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Typ_deklaracji": "A", "ulica": "Grodowa", "numer_porzadkowy": "16", "Klasa_kotła": "Klasa 5"},
            {"Typ_deklaracji": "A", "ulica": "Grodowa", "numer_porzadkowy": "17", "Klasa_kotła": "Klasa 3"},
            {
                "Typ_deklaracji": "A",
                "ulica": "Grodowa",
                "numer_porzadkowy": "17",
                "Klasa_kotła": "Poniżej klasy 3 lub brak informacji",
            },
            {"Typ_deklaracji": "A", "ulica": "Grodowa", "numer_porzadkowy": "17", "Klasa_kotła": "Klasa 4"},
            {"Typ_deklaracji": "A", "ulica": "Grodowa", "numer_porzadkowy": "17", "Klasa_kotła": "Ekoprojekt"},
            {"Typ_deklaracji": "A", "ulica": "Grodowa", "numer_porzadkowy": "17", "Klasa_kotła": "Klasa 5"},
            {"Typ_deklaracji": "A", "ulica": "Grodowa", "numer_porzadkowy": "16", "Klasa_kotła": "Klasa 5"},
        ]
    )


def _row(**overrides: object) -> dict[str, object]:
    row = {
        "merged_id": 1,
        "Źródło_ciepła": "Miejska sieć ciepłownicza",
        "C.O.": True,
        "C.W.U.": True,
        "Rodzaj_budynku_A": MULTIFAMILY,
        "pow_uzytkowa_ogrzewana": 103.8,
        "pow_uzytkowa_m2": 10.0,
    }
    row.update(overrides)
    return row


def _fixture_source_rows(*test_ids: int) -> pd.DataFrame:
    return get_source_rows(*test_ids, normalize=True)


def _fixture_analyzer_input(*test_ids: int) -> pd.DataFrame:
    merged_df = _fixture_source_rows(*test_ids).rename(
        columns={
            "test_id": "merged_id",
            "Liczba_zainstalowanych_źródeł_ciepła": "liczba_mieszkan",
        }
    )
    building_rows = get_building_rows(*test_ids)[["test_id", "pow_uzytkowa_ogrzewana", "pow_uzytkowa_m2"]]
    merged_df = merged_df.merge(building_rows, left_on="merged_id", right_on="test_id", how="left").drop(
        columns=["test_id"], errors="ignore"
    )
    merged_df["pow_uzytkowa_ogrzewana"] = merged_df["pow_uzytkowa_ogrzewana"].fillna(80.0)
    merged_df["pow_uzytkowa_m2"] = merged_df["pow_uzytkowa_m2"].fillna(80.0)
    return merged_df[
        [
            "merged_id",
            "Źródło_ciepła",
            "C.O.",
            "C.W.U.",
            "Rodzaj_budynku_A",
            "pow_uzytkowa_ogrzewana",
            "pow_uzytkowa_m2",
            "liczba_mieszkan",
        ]
    ]


def test_estimate_apartment_count_uses_heated_area_column() -> None:
    """Test estimate apartment count uses heated area column."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    group_df = pd.DataFrame([_row()])

    assert analyzer._estimate_apartment_count(group_df) == 2


def test_extract_building_metadata_excludes_unused_ceeb_category_flags() -> None:
    """Test extract building metadata excludes unused ceeb category flags."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams())
    excluded_column = "Garaż"
    preserved_column = "Rodzaj_budynku_A"
    group_df = pd.DataFrame([_row(**{excluded_column: True, preserved_column: MULTIFAMILY})])

    metadata = analyzer._extract_building_metadata(group_df)

    assert excluded_column in CEEB_DEVICE_SPECIFIC_COLUMNS
    assert excluded_column not in metadata
    assert preserved_column in metadata


def test_estimate_apartment_count_prefers_reported_value() -> None:
    """Test estimate apartment count prefers reported value."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    group_df = pd.DataFrame([_row(liczba_mieszkan=7)])

    assert analyzer._estimate_apartment_count(group_df) == 7


def test_estimate_apartment_count_for_non_multifamily_is_one() -> None:
    """Test estimate apartment count for non multifamily is one."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    group_df = pd.DataFrame([_row(Rodzaj_budynku_A=SINGLE_FAMILY, pow_uzytkowa_ogrzewana=519.0)])

    assert analyzer._estimate_apartment_count(group_df) == 1


def test_run_limits_multifamily_devices_to_estimated_apartment_count() -> None:
    """Test run limits multifamily devices to estimated apartment count."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    merged_df = pd.DataFrame([_row(), _row(), _row()])

    result = analyzer.run(merged_df)

    assert len(result) == 1
    assert set(result["co_source"]) == {"District heating"}
    assert set(result["cwu_source"]) == {"District heating"}
    assert set(result["n_apartments"]) == {2}
    assert set(result["max_heat_sources"]) == {2}
    assert set(result["proportion"]) == {1.0}
    assert set(result["weight"]) == {1.0}


def test_run_aggregates_selected_sources_after_limiting_to_apartments() -> None:
    """Test run aggregates selected sources after limiting to apartments."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    merged_df = pd.DataFrame(
        [
            _row(Źródło_ciepła="Miejska sieć ciepłownicza"),
            _row(Źródło_ciepła="Kocioł gazowy"),
            _row(Źródło_ciepła="Kocioł gazowy"),
        ]
    )

    result = analyzer.run(merged_df).sort_values(["co_source", "cwu_source"]).reset_index(drop=True)

    assert len(result) == 4
    assert set(result["co_source"]) == {"District heating", "Gas boiler"}
    assert set(result["cwu_source"]) == {"District heating", "Gas boiler"}
    assert set(result["proportion"]) == {0.25}
    assert sorted(result["weight"].tolist()) == [0.5, 0.5, 0.5, 0.5]


def test_run_applies_separate_limits_for_co_and_cwu() -> None:
    """Test run applies separate limits for co and cwu."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    merged_df = pd.DataFrame(
        [
            _row(Źródło_ciepła="Miejska sieć ciepłownicza", **{"C.O.": True, "C.W.U.": False}),
            _row(Źródło_ciepła="Kocioł gazowy", **{"C.O.": True, "C.W.U.": False}),
            _row(Źródło_ciepła="Kocioł olejowy", **{"C.O.": True, "C.W.U.": False}),
            _row(Źródło_ciepła="Pompa ciepła", **{"C.O.": False, "C.W.U.": True}),
            _row(Źródło_ciepła="Ogrzewanie elektryczne", **{"C.O.": False, "C.W.U.": True}),
            _row(Źródło_ciepła="Kocioł gazowy", **{"C.O.": False, "C.W.U.": True}),
        ]
    )

    result = analyzer.run(merged_df)

    assert set(result["n_apartments"]) == {2}
    assert set(result["max_heat_sources"]) == {2}
    assert set(result["co_source"]) == {"District heating", "Gas boiler"}
    assert set(result["cwu_source"]) == {"Gas boiler", "Heat pump"}
    assert set(result["proportion"]) == {0.25}


def test_run_non_multifamily_uses_one_best_physical_device() -> None:
    """Test run non multifamily uses one best physical device."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams())
    merged_df = pd.DataFrame(
        [
            _row(
                Rodzaj_budynku_A=SINGLE_FAMILY,
                Źródło_ciepła="Kocioł gazowy",
                **{"C.O.": True, "C.W.U.": False},
            ),
            _row(
                Rodzaj_budynku_A=SINGLE_FAMILY,
                Źródło_ciepła="Ogrzewanie elektryczne",
                **{"C.O.": False, "C.W.U.": True},
            ),
        ]
    )

    result = analyzer.run(merged_df)

    assert len(result) == 1
    assert result[["co_source", "cwu_source", "proportion", "max_heat_sources"]].iloc[0].to_dict() == {
        "co_source": "Gas boiler",
        "cwu_source": "Electric heating",
        "proportion": 1.0,
        "max_heat_sources": 1,
    }


def test_remove_trash_pairs_removes_one_minimum_pair_per_iteration() -> None:
    """Test remove trash pairs removes one minimum pair per iteration."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(trash_threshold=0.25))
    pairs = pd.DataFrame(
        {
            "co_source": ["a", "b", "c", "d"],
            "cwu_source": ["w", "x", "y", "z"],
            "pair_weight": [0.05, 0.10, 0.40, 0.45],
        }
    )

    result = analyzer._remove_trash_pairs(pairs)

    assert result[["co_source", "cwu_source"]].to_dict("records") == [
        {"co_source": "c", "cwu_source": "y"},
        {"co_source": "d", "cwu_source": "z"},
    ]
    assert result["pair_weight"].tolist() == approx([0.475, 0.525])


def test_run_fixture_backed_simple_equipment_case_restores_missing_co_and_cwu() -> None:
    """Test run fixture backed simple equipment case restores missing co and cwu."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    result = analyzer.run(_fixture_analyzer_input(1038))

    assert len(result) == 1
    assert result[["co_source", "cwu_source"]].iloc[0].to_dict() == {
        "co_source": "Gas boiler",
        "cwu_source": "Gas boiler",
    }


def test_run_fixture_backed_simple_equipment_partial_fallback_fills_missing_co_or_cwu() -> None:
    """Test run fixture backed simple equipment partial fallback fills missing co or cwu."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))

    for tid in (1039, 1040):
        result = analyzer.run(_fixture_analyzer_input(tid))
        assert len(result) == 1
        assert result[["co_source", "cwu_source", "proportion", "n_apartments"]].iloc[0].to_dict() == {
            "co_source": "Gas boiler",
            "cwu_source": "Gas boiler",
            "proportion": 1.0,
            "n_apartments": 1,
        }


def test_device_imputer_fixture_backed_cases_restore_missing_and_inconsistent_counts() -> None:
    """Test device imputer fixture backed cases restore missing and inconsistent counts."""
    source_rows = _fixture_source_rows(1035, 1036, 1037, 1060, 1061)
    imputer = DeviceImputer(
        installed_devices_count_column="Liczba_zainstalowanych_źródeł_ciepła",
        devices_in_use_count_column="Liczba_eksploatowanych_źródeł_ciepła",
        hot_water_status_column="C.W.U.",
        central_heating_status_column="C.O.",
        preferred_count_source="Liczba_eksploatowanych_źródeł_ciepła",
    )

    result = imputer.impute(
        source_rows[
            [
                "test_id",
                "Liczba_zainstalowanych_źródeł_ciepła",
                "Liczba_eksploatowanych_źródeł_ciepła",
                "C.W.U.",
                "C.O.",
            ]
        ].copy()
    )

    assert result.to_dict("records") == [
        {
            "test_id": 1035,
            "Liczba_zainstalowanych_źródeł_ciepła": 1.0,
            "Liczba_eksploatowanych_źródeł_ciepła": 1.0,
            "C.W.U.": "Tak",
            "C.O.": "Tak",
        },
        {
            "test_id": 1036,
            "Liczba_zainstalowanych_źródeł_ciepła": 1.0,
            "Liczba_eksploatowanych_źródeł_ciepła": 1.0,
            "C.W.U.": "Tak",
            "C.O.": "Tak",
        },
        {
            "test_id": 1037,
            "Liczba_zainstalowanych_źródeł_ciepła": 2.0,
            "Liczba_eksploatowanych_źródeł_ciepła": 2.0,
            "C.W.U.": "Tak",
            "C.O.": "Tak",
        },
        {
            "test_id": 1060,
            "Liczba_zainstalowanych_źródeł_ciepła": 1.0,
            "Liczba_eksploatowanych_źródeł_ciepła": 1.0,
            "C.W.U.": "Tak",
            "C.O.": "Tak",
        },
        {
            "test_id": 1061,
            "Liczba_zainstalowanych_źródeł_ciepła": 1.0,
            "Liczba_eksploatowanych_źródeł_ciepła": 1.0,
            "C.W.U.": "Tak",
            "C.O.": "Tak",
        },
    ]


def test_klasy_creator_fixture_backed_cases_pivot_class_counts_by_address(mock_config: Config) -> None:
    """Test klasy creator fixture backed cases pivot class counts by address."""
    klasy = _klasy_fixture()

    result = KlasyCreator(
        grouping_columns=mock_config.merge_config.ceeb_params.ceeb_summary,
        device_class_column=mock_config.merge_config.ceeb_params.ceeb_class_col,
    ).create(klasy)

    assert result.sort_values("numer_porzadkowy").reset_index(drop=True).to_dict("records") == [
        {
            "Typ_deklaracji": "A",
            "ulica": "Grodowa",
            "numer_porzadkowy": "16",
            "Ekoprojekt": 0.0,
            "Klasa 3": 0.0,
            "Klasa 4": 0.0,
            "Klasa 5": 2.0,
            "Poniżej klasy 3 lub brak informacji": 0.0,
        },
        {
            "Typ_deklaracji": "A",
            "ulica": "Grodowa",
            "numer_porzadkowy": "17",
            "Ekoprojekt": 1.0,
            "Klasa 3": 1.0,
            "Klasa 4": 1.0,
            "Klasa 5": 1.0,
            "Poniżej klasy 3 lub brak informacji": 1.0,
        },
    ]


def test_ceeb_merger_fixture_backed_cases_only_attach_class_counts_to_boilers(mock_config: Config) -> None:
    """Test ceeb merger fixture backed cases only attach class counts to boilers."""
    klasy = _klasy_fixture()
    class_counts = KlasyCreator(
        grouping_columns=mock_config.merge_config.ceeb_params.ceeb_summary,
        device_class_column=mock_config.merge_config.ceeb_params.ceeb_class_col,
    ).create(klasy)

    result = CeebMerger(
        merge_columns=mock_config.merge_config.ceeb_params.ceeb_merger,
        boiler_filter_values=mock_config.merge_config.ceeb_params.ceeb_boiler,
        boiler_type_column=mock_config.merge_config.ceeb_params.ceeb_device_col,
    ).merge(_fixture_source_rows(1041, 1042, 1062).copy(), class_counts)

    assert result[
        [
            "test_id",
            "numer_porzadkowy",
            "Poniżej_klasy_3_lub_brak_informacji",
            "Klasa_3",
            "Klasa_4",
            "Klasa_5",
            "Ekoprojekt",
        ]
    ].sort_values("test_id").to_dict("records") == [
        {
            "test_id": 1041,
            "numer_porzadkowy": "16",
            "Poniżej_klasy_3_lub_brak_informacji": 0.0,
            "Klasa_3": 0.0,
            "Klasa_4": 0.0,
            "Klasa_5": 0.0,
            "Ekoprojekt": 0.0,
        },
        {
            "test_id": 1042,
            "numer_porzadkowy": "17",
            "Poniżej_klasy_3_lub_brak_informacji": 1.0,
            "Klasa_3": 1.0,
            "Klasa_4": 1.0,
            "Klasa_5": 1.0,
            "Ekoprojekt": 1.0,
        },
        {
            "test_id": 1062,
            "numer_porzadkowy": "40",
            "Poniżej_klasy_3_lub_brak_informacji": 0.0,
            "Klasa_3": 0.0,
            "Klasa_4": 0.0,
            "Klasa_5": 0.0,
            "Ekoprojekt": 0.0,
        },
    ]


def test_run_fixture_backed_class_replacement_cases_collapse_old_boilers() -> None:
    """Test run fixture backed class replacement cases collapse old boilers."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))

    result_1043 = analyzer.run(_fixture_analyzer_input(1043))
    result_1044 = analyzer.run(_fixture_analyzer_input(1044))

    assert result_1043[["co_source", "cwu_source", "proportion"]].iloc[0].to_dict() == {
        "co_source": "Old solid fuel boiler (Class 4 or below)",
        "cwu_source": "Old solid fuel boiler (Class 4 or below)",
        "proportion": 1.0,
    }
    assert result_1044[["co_source", "cwu_source", "proportion"]].iloc[0].to_dict() == {
        "co_source": "Old solid fuel boiler (Class 4 or below)",
        "cwu_source": "Old solid fuel boiler (Class 4 or below)",
        "proportion": 1.0,
    }


def test_run_fixture_backed_divice_dimension_cases_match_expected_source_pairs() -> None:
    """Test run fixture backed divice dimension cases match expected source pairs."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))

    result_1045 = analyzer.run(_fixture_analyzer_input(1045))
    result_1048 = analyzer.run(_fixture_analyzer_input(1048))
    result_1049 = analyzer.run(_fixture_analyzer_input(1049))
    result_1050 = analyzer.run(_fixture_analyzer_input(1050))
    result_1051 = analyzer.run(_fixture_analyzer_input(1051))

    assert result_1045[["co_source", "cwu_source", "proportion", "weight"]].to_dict("records") == [
        {
            "co_source": "Gas boiler",
            "cwu_source": "Gas boiler",
            "proportion": 1.0,
            "weight": 1.0,
        }
    ]
    assert result_1048[["co_source", "cwu_source", "proportion", "weight"]].sort_values(
        ["co_source", "cwu_source"]
    ).to_dict("records") == [
        {"co_source": "Heat pump", "cwu_source": "District heating", "proportion": 0.25, "weight": 0.2},
        {"co_source": "Heat pump", "cwu_source": "Electric heating", "proportion": 0.25, "weight": 0.2},
        {"co_source": "Heat pump", "cwu_source": "Gas boiler", "proportion": 0.25, "weight": 0.2},
        {"co_source": "Heat pump", "cwu_source": "Heat pump", "proportion": 0.25, "weight": 0.2},
    ]
    assert result_1049[["co_source", "cwu_source", "proportion", "weight"]].sort_values(
        ["co_source", "cwu_source"]
    ).to_dict("records") == [
        {
            "co_source": "Electric heating",
            "cwu_source": "District heating",
            "proportion": 1 / 3,
            "weight": 1 / 3,
        },
        {
            "co_source": "Electric heating",
            "cwu_source": "Electric heating",
            "proportion": 1 / 3,
            "weight": 1 / 3,
        },
        {
            "co_source": "Electric heating",
            "cwu_source": "Old solid fuel boiler (Class 4 or below)",
            "proportion": 1 / 3,
            "weight": 1 / 3,
        },
    ]
    assert result_1050[["co_source", "cwu_source", "proportion", "weight"]].to_dict("records") == [
        {
            "co_source": "District heating",
            "cwu_source": "District heating",
            "proportion": 1.0,
            "weight": 1.0,
        }
    ]
    assert result_1051[["co_source", "cwu_source", "proportion", "weight"]].to_dict("records") == [
        {
            "co_source": "District heating",
            "cwu_source": "District heating",
            "proportion": 1.0,
            "weight": 1.0,
        }
    ]


def test_collapse_secondary_sources_remaps_mapped_sources() -> None:
    """Test collapse secondary sources remaps mapped sources."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams())
    df = pd.DataFrame(
        {
            "heat_source_classified": ["fireplace", "oil_boiler", "kitchen_stove", "tile_stove", "gas_boiler"],
        }
    )

    result = analyzer._collapse_secondary_sources(df)

    assert result["heat_source_classified"].tolist() == [
        "boiler_old",
        "boiler_old",
        "boiler_old",
        "boiler_old",
        "gas_boiler",
    ]


def test_collapse_secondary_sources_empty_mapping_is_noop() -> None:
    """Test collapse secondary sources empty mapping is noop."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(source_collapse_mapping={}))
    df = pd.DataFrame({"heat_source_classified": ["fireplace", "oil_boiler"]})

    result = analyzer._collapse_secondary_sources(df)

    assert result["heat_source_classified"].tolist() == ["fireplace", "oil_boiler"]


def test_run_fireplace_collapses_to_old_boiler_in_output() -> None:
    """Test run fireplace collapses to old boiler in output."""
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams())
    merged_df = pd.DataFrame(
        [
            _row(
                Rodzaj_budynku_A=SINGLE_FAMILY,
                Źródło_ciepła="Kominek",
                **{"C.O.": True, "C.W.U.": True},
            ),
        ]
    )

    result = analyzer.run(merged_df)

    assert len(result) == 1
    assert result["co_source"].iloc[0] == "Old solid fuel boiler (Class 4 or below)"
    assert result["cwu_source"].iloc[0] == "Old solid fuel boiler (Class 4 or below)"
