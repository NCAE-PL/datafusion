"""Tests for legacy merge cases."""

from __future__ import annotations

import pandas as pd
import pytest

from datafusion.ceeb_bdot_merger.ceeb_cooking_function import CeebCleaner
from datafusion.ceeb_bdot_merger.clean_address_functions import (
    AddressCleaner,
    clean_house_number,
    clean_street_name,
    duplicated_by_and,
    duplicated_by_comma,
    duplicated_by_dash,
    dzialka_remover,
    filter_records_with_number,
    mieszkania_modification,
    normalize_slash_pattern,
    oficyna_remover,
    remove_records_with_excessive_letters,
    standardize_patron_streets,
    standardize_street_abbreviations,
)
from datafusion.ceeb_bdot_merger.constants import ColumnNames
from datafusion.ceeb_bdot_merger.joining_functions import prepare_data_to_join, similarity_join
from datafusion.ceeb_bdot_merger.regex_patterns import HouseNumberPatterns, StreetPatterns
from tests.unit.legacy_case_mapping import (
    get_building_rows,
    get_legacy_case_mapping,
    get_source_rows,
)


def test_legacy_case_mapping_tracks_direct_stage_and_unsupported_rows() -> None:
    """Test legacy case mapping tracks direct stage and unsupported rows."""
    mapping = get_legacy_case_mapping().set_index("test_id")

    assert mapping.loc[1000, "legacy_label"] == "duplicated_by_dash"
    assert mapping.loc[1022, "classification"] == "stage"
    assert mapping.loc[1057, "classification"] == "unsupported"
    assert "deterministically encode" in mapping.loc[1057, "notes"]


def test_street_standardization_uses_one_canonical_street_column() -> None:
    """Test street standardization uses one canonical street column."""
    source = pd.DataFrame({"ulica": ["os. Zielone", "J. Nowaka", "ul. Lipowa"]})

    result = standardize_street_abbreviations(source, "ulica")
    result = standardize_patron_streets(result, "ulica", ["Jana Nowaka", "Lipowa"])

    assert result["ulica"].tolist() == ["osiedle Zielone", "Jana Nowaka", "ul. Lipowa"]
    assert "ulica_mod" not in result.columns


def test_street_patterns_normalize_only_supported_prefixes_and_number_suffixes() -> None:
    """Test street patterns normalize only supported prefixes and number suffixes."""
    streets = pd.Series(["ul. Lipowa", "ulica Kwiatowa", "uliczna 1", "3-go Maja", "Park-go", "7 - tej"])

    normalized = streets.str.replace(StreetPatterns.ABBREVIATIONS, "", regex=True)
    normalized = normalized.str.replace(StreetPatterns.POLISH_NUMBER_SUFFIXES, "", regex=True)

    assert normalized.tolist() == ["Lipowa", "Kwiatowa", "uliczna 1", "3 Maja", "Park-go", "7"]


def test_legacy_case_mapping_contains_all_declared_cases() -> None:
    """Test legacy case mapping contains all declared cases."""
    mapping = get_legacy_case_mapping()[["test_id", "legacy_label"]]

    assert mapping["test_id"].notna().all()
    assert mapping["legacy_label"].notna().all()
    assert mapping["test_id"].nunique() == 59


@pytest.mark.parametrize(
    ("test_id", "bdot_dash", "expected"),
    [
        (1000, [], [29, 30, 31, 32, 33]),
        (1001, [], ["2", "2a", "2b", "2c"]),
        (1002, [], ["2A", "2B", "2C", "2D"]),
        (1003, [], ["6a", "6b", "6c"]),
        (1007, [], ["63F,FA,G"]),
        (1015, ["118-116"], ["118-116"]),
        (1024, [], ["12ab", "12ac", "12ad"]),
        (1045, [], ["21", 20, 21]),
    ],
)
def test_duplicated_by_dash_covers_fixture_backed_legacy_patterns(
    test_id: int, bdot_dash: list[str], expected: list[object]
) -> None:
    """Test duplicated by dash covers fixture backed legacy patterns."""
    source_rows = get_source_rows(test_id, normalize=True)

    result = duplicated_by_dash(
        source_rows.loc[source_rows["test_id"] == test_id, ["numer_porzadkowy"]],
        "numer_porzadkowy",
        bdot_dash=bdot_dash,
        duplication_id="duplication_id",
    )

    assert result["numer_porzadkowy"].tolist() == expected


def test_direct_legacy_address_helpers_cover_comma_dzialka_and_cases() -> None:
    """Test direct legacy address helpers cover comma dzialka and cases."""
    source_rows = get_source_rows(1005, 1006, 1010, 1012, 1013, 1014, normalize=True)

    comma_result = duplicated_by_comma(
        source_rows.loc[source_rows["test_id"] == 1005, ["numer_porzadkowy"]],
        "numer_porzadkowy",
        duplication_id="duplication_id",
    )
    dzialka_result = dzialka_remover(
        source_rows.loc[source_rows["test_id"] == 1006, ["ulica", "numer_porzadkowy"]],
        "numer_porzadkowy",
        "ulica",
    )
    and_result = duplicated_by_and(
        source_rows.loc[source_rows["test_id"] == 1010, ["numer_porzadkowy"]],
        "numer_porzadkowy",
        duplication_id="duplication_id",
    )
    and_oraz_result = duplicated_by_and(
        source_rows.loc[source_rows["test_id"] == 1013, ["numer_porzadkowy"]],
        "numer_porzadkowy",
        duplication_id="duplication_id",
    )
    comma_letters_result = duplicated_by_comma(
        source_rows.loc[source_rows["test_id"] == 1014, ["numer_porzadkowy"]],
        "numer_porzadkowy",
        duplication_id="duplication_id",
    )
    oficyna_result = oficyna_remover(
        source_rows.loc[source_rows["test_id"] == 1012, ["numer_porzadkowy", "Typ_deklaracji"]],
        "numer_porzadkowy",
        "Typ_deklaracji",
    )

    assert comma_result["numer_porzadkowy"].tolist() == ["1", "1a", "2", "2a", "2b"]
    assert dzialka_result.empty
    assert and_result["numer_porzadkowy"].tolist() == ["1", "3"]
    assert and_oraz_result["numer_porzadkowy"].tolist() == ["3A", "3B"]
    assert comma_letters_result["numer_porzadkowy"].tolist() == ["17A", "17B", "17C"]
    assert oficyna_result.iloc[0].to_dict() == {"numer_porzadkowy": "4", "Typ_deklaracji": "B"}


def test_dzialka_remover_removes_records_matching_street_column() -> None:
    """Test dzialka remover removes records matching street column."""
    source = pd.DataFrame(
        {
            "ulica": ["Zwykła", "ROD Słoneczne", "Działka Leśna"],
            "numer_porzadkowy": ["1", "2", "3"],
        }
    )

    result = dzialka_remover(source, "numer_porzadkowy", "ulica")

    assert result["ulica"].tolist() == ["Zwykła"]


def test_dzialka_pattern_does_not_remove_the_broad_dz_abbreviation() -> None:
    """Test dzialka pattern does not remove the broad dz abbreviation."""
    source = pd.DataFrame(
        {
            "ulica": ["Zwykła", "Zwykła", "Zwykła"],
            "numer_porzadkowy": ["działka 4", "ROD 2", "dz 3"],
        }
    )

    result = dzialka_remover(source, "numer_porzadkowy", "ulica")

    assert result["numer_porzadkowy"].tolist() == ["dz 3"]
    assert not pd.Series(["dz 3"]).str.contains(HouseNumberPatterns.ROD_DZIALKA, case=False).iloc[0]


def test_direct_clean_address_helpers_cover_filter_slash_house_number_and_weight_adjustments() -> None:
    """Test direct clean address helpers cover filter slash house number and weight adjustments."""
    mixed_numbers = pd.DataFrame({"numer_porzadkowy": ["1", "abc", "2A"]})
    filtered = filter_records_with_number(mixed_numbers, "numer_porzadkowy")
    assert filtered["numer_porzadkowy"].tolist() == ["1", "2A"]

    slash_result = normalize_slash_pattern(
        pd.DataFrame({"numer_porzadkowy": ["8/3", "9/4", "10/5"], "Numer_lokalu": [pd.NA, "A", pd.NA]}),
        "numer_porzadkowy",
        "Numer_lokalu",
        bdot_slash_patterns=["10/5"],
    )
    assert slash_result["numer_porzadkowy"].tolist() == ["8", "9", "10/5"]
    assert slash_result["Numer_lokalu"].iloc[:2].tolist() == ["3", "A"]
    assert pd.isna(slash_result["Numer_lokalu"].iloc[2])

    house_result = clean_house_number(
        pd.DataFrame({"numer_porzadkowy": ["12 (opis)", "4 - oficyna"]}), "numer_porzadkowy"
    )
    assert house_result["numer_porzadkowy"].tolist() == ["12", "4"]

    adjusted = mieszkania_modification(
        pd.DataFrame(
            {
                "duplication_id": ["dash_1", "dash_1", pd.NA],
                "Typ_deklaracji": ["A", "A", "B"],
                "installed": [5.0, 5.0, 2.0],
                "used": [5.0, 5.0, 2.0],
            }
        ),
        duplication_id="duplication_id",
        living_indicator=["A"],
        declaration_type="Typ_deklaracji",
        var_div2="installed",
        var_div1="used",
    )
    assert adjusted.sort_values("duplication_id", na_position="first")["installed"].tolist() == [2.0, 2.0, 2.0]


def test_clean_street_name_handles_unprotected_and_protected_number_suffixes() -> None:
    """Test clean street name handles unprotected and protected number suffixes."""
    source_rows = get_source_rows(1018, 1021, normalize=True)

    result = clean_street_name(
        source_rows[["test_id", "ulica", "numer_porzadkowy"]],
        street_column="ulica",
        house_number_column="numer_porzadkowy",
        bdot_var=["Dywizjonu 303"],
    )

    unprotected = result.loc[result["test_id"] == 1018].iloc[0]
    protected = result.loc[result["test_id"] == 1021].iloc[0]

    assert (unprotected["ulica"], unprotected["numer_porzadkowy"]) == ("Dębicka", "2")
    assert (protected["ulica"], protected["numer_porzadkowy"]) == ("Dywizjonu 303", "12")


def test_ceeb_cleaner_keeps_missing_standardized_address_number() -> None:
    """Test ceeb cleaner keeps missing standardized address number."""
    cleaner = CeebCleaner(
        original_address_number_column="Numer_budynku",
        original_street_column="Ulica",
        standardized_address_number_column="numer_porzadkowy",
        standardized_street_column="ulica",
        na_filter_columns=["Typ_deklaracji", "numer_porzadkowy", "Źródło_ciepła"],
    )
    source = pd.DataFrame(
        {
            "test_id": [1, 2],
            "Numer_budynku": [pd.NA, "2"],
            "Ulica": ["Lipowa", "Długa"],
            "Typ_deklaracji": ["A", "A"],
            "Źródło_ciepła": ["Kocioł", pd.NA],
        }
    )

    result = cleaner.clean(source)

    assert result["test_id"].tolist() == [1]
    assert pd.isna(result.iloc[0]["numer_porzadkowy"])


def test_clean_street_name_falls_back_to_flat_number_and_removes_remaining_na() -> None:
    """Test clean street name falls back to flat number and removes remaining na."""
    source = pd.DataFrame(
        {
            "test_id": [1, 2, 3],
            "ulica": ["Lipowa", "Długa", "Krótka"],
            "numer_porzadkowy": [pd.NA, "12", pd.NA],
            "Numer_lokalu": ["7", "8", pd.NA],
        }
    )

    result = clean_street_name(
        source,
        street_column="ulica",
        house_number_column="numer_porzadkowy",
        flat_number_column="Numer_lokalu",
    )

    assert result["test_id"].tolist() == [1, 2]
    assert result["numer_porzadkowy"].tolist() == ["7", "12"]


def test_address_cleaner_stage_cases_cover_number_suffix_and_slash_normalization(mock_config) -> None:
    """Test address cleaner stage cases cover number suffix and slash normalization."""
    source_rows = get_source_rows(1022, 1034, normalize=True)
    cleaner_input = source_rows[
        [
            "test_id",
            "ulica",
            "numer_porzadkowy",
            "Numer_lokalu",
            "Typ_deklaracji",
        ]
    ].copy()

    cleaner = AddressCleaner(
        cleaner_input,
        bdot_params=mock_config.merge_config.bdot_params,
        ceeb_params=mock_config.merge_config.ceeb_params,
        flags_list={"street_with_number": ["Dywizjonu 303"], "slash_patterns": [], "numer_with_dash": []},
    )
    result = cleaner.clean().sort_values(["test_id", "numer_porzadkowy"]).reset_index(drop=True)

    row_1022 = result.loc[result["test_id"] == 1022].iloc[0]
    row_1034 = result.loc[result["test_id"] == 1034].iloc[0]

    assert (row_1022["ulica"], row_1022["numer_porzadkowy"]) == ("Dębicka", "3")
    assert (row_1034["numer_porzadkowy"], row_1034["Numer_lokalu"]) == ("8", "3")


def test_address_cleaner_covers_remaining_fixture_backed_legacy_normalization_cases(mock_config) -> None:
    """Test address cleaner covers remaining fixture backed legacy normalization cases."""
    source_rows = get_source_rows(
        1004,
        1008,
        1009,
        1011,
        1016,
        1017,
        1019,
        1020,
        1023,
        1025,
        1026,
        1027,
        1063,
        normalize=True,
    )
    cleaner_input = source_rows[
        [
            "test_id",
            "ulica",
            "numer_porzadkowy",
            "Numer_lokalu",
            "Typ_deklaracji",
            "Liczba_zainstalowanych_źródeł_ciepła",
            "Liczba_eksploatowanych_źródeł_ciepła",
        ]
    ].copy()

    cleaner = AddressCleaner(
        cleaner_input,
        bdot_params=mock_config.merge_config.bdot_params,
        ceeb_params=mock_config.merge_config.ceeb_params,
        flags_list={"street_with_number": ["Dywizjonu 303"], "slash_patterns": [], "numer_with_dash": ["118-116"]},
    )
    result = cleaner.clean().sort_values(["test_id", "numer_porzadkowy"]).reset_index(drop=True)

    expected_by_test_id = {
        1004: ("Żołędnica", "26"),
        1009: ("Gruntowa", "67K"),
        1011: ("Stanisława Konarskiego", "2"),
        1016: ("Lipowa", "12B"),
        1017: ("plac Wolności", "1"),
        1023: ("Dębicka", "5"),
        1025: ("11 listopada", "12"),
        1026: ("J. Nowaka", "14"),
        1027: ("Kowalskiego", "1"),
        1063: ("Kpt. Marchewa", "1"),
    }

    assert 1008 not in result["test_id"].tolist()
    assert set(result["test_id"].tolist()) == set(expected_by_test_id)
    assert {
        test_id: (row["ulica"], row["numer_porzadkowy"])
        for test_id, row in result.set_index("test_id")[["ulica", "numer_porzadkowy"]].iterrows()
    } == expected_by_test_id


def test_remove_records_with_excessive_letters_discards_fixture_backed_case_1065() -> None:
    """Test remove records with excessive letters discards fixture backed case 1065."""
    source_rows = get_source_rows(1065, normalize=True)

    result = remove_records_with_excessive_letters(source_rows[["test_id", "numer_porzadkowy"]], "numer_porzadkowy")

    assert result.empty


def test_similarity_join_covers_fixture_backed_positive_and_negative_legacy_rows() -> None:
    """Test similarity join covers fixture backed positive and negative legacy rows."""
    test_ids = (1028, 1029, 1030, 1031, 1032, 1033)
    building_data = prepare_data_to_join(
        get_building_rows(*test_ids)[["test_id", "id", "ulica", "numer_porzadkowy"]],
        street_var="ulica",
        number_var="numer_porzadkowy",
    )
    ceeb_data = prepare_data_to_join(
        get_source_rows(*test_ids, normalize=True)[["test_id", "ulica", "numer_porzadkowy"]],
        street_var="ulica",
        number_var="numer_porzadkowy",
    )

    result = similarity_join(
        building_target_data=building_data,
        ceeb_source_data=ceeb_data,
        number_var="numer_porzadkowy",
        street_var="ulica",
        address_key=ColumnNames.BDOT_KEY,
        threshold1=0.1,
        threshold2=0.2,
    )

    merged = result["merged_data"].sort_values("test_id_x").reset_index(drop=True)

    assert merged["test_id_x"].tolist() == [1028, 1029, 1030]
    assert merged["ulica"].tolist() == ["Mrówczana", "Abramowa", "Aleja Armii Krajowej"]
    assert set(result["unmerged_ceeb_data"]["test_id"].tolist()) == {1031, 1032, 1033}
