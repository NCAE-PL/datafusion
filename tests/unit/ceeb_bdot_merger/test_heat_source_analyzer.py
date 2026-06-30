from __future__ import annotations

import pandas as pd
from pytest import approx

from datafusion.ceeb_bdot_merger.heat_source_analyzer import HeatSourceAnalyzer
from datafusion.configs.merge_config import HeatSourceAnalysisParams

MULTIFAMILY = "Budynek wielorodzinny"
SINGLE_FAMILY = "Budynek jednorodzinny (w tym w zabudowie bliźniaczej i szeregowej)"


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


def test_estimate_apartment_count_uses_heated_area_column() -> None:
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    group_df = pd.DataFrame([_row()])

    assert analyzer._estimate_apartment_count(group_df) == 2


def test_estimate_apartment_count_prefers_reported_value() -> None:
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    group_df = pd.DataFrame([_row(liczba_mieszkan=7)])

    assert analyzer._estimate_apartment_count(group_df) == 7


def test_estimate_apartment_count_for_non_multifamily_is_one() -> None:
    analyzer = HeatSourceAnalyzer(HeatSourceAnalysisParams(avg_apartment_area=51.9))
    group_df = pd.DataFrame([_row(Rodzaj_budynku_A=SINGLE_FAMILY, pow_uzytkowa_ogrzewana=519.0)])

    assert analyzer._estimate_apartment_count(group_df) == 1


def test_run_limits_multifamily_devices_to_estimated_apartment_count() -> None:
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
        "cwu_source": "Gas boiler",
        "proportion": 1.0,
        "max_heat_sources": 1,
    }


def test_remove_trash_pairs_removes_one_minimum_pair_per_iteration() -> None:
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
