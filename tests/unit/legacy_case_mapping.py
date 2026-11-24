"""Legacy CEEB case fixtures mapping old test labels to pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

import pandas as pd

CaseClassification = Literal["direct", "stage", "unsupported"]

SOURCE_RENAME_MAP = {
    "Ulica": "ulica",
    "Numer budynku": "numer_porzadkowy",
    "Numer lokalu": "Numer_lokalu",
    "Typ deklaracji": "Typ_deklaracji",
    "Źródło ciepła": "Źródło_ciepła",
    "C.O.": "C.O.",
    "C.W.U.": "C.W.U.",
    "Rodzaj budynku A": "Rodzaj_budynku_A",
    "Liczba zainstalowanych źródeł ciepła - suma": "Liczba_zainstalowanych_źródeł_ciepła",
    "Liczba eksploatowanych źródeł ciepła - suma": "Liczba_eksploatowanych_źródeł_ciepła",
}


@dataclass(frozen=True)
class LegacyCaseMapping:
    """Map a legacy test case to its classification and notes."""

    test_id: int
    legacy_label: str
    classification: CaseClassification
    notes: str = ""


LEGACY_CASE_MAPPINGS = (
    LegacyCaseMapping(1000, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(1001, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(1002, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(1003, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(1004, "address_clean", "stage"),
    LegacyCaseMapping(1005, "duplicated_by_comma", "direct"),
    LegacyCaseMapping(1006, "dzialka_remover", "direct"),
    LegacyCaseMapping(1007, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(
        1008, "dzialka_remover", "stage", "The broader cleaner drops the lot-number row during standardization."
    ),
    LegacyCaseMapping(1009, "address_clean", "stage"),
    LegacyCaseMapping(1010, "duplicated_by_and", "direct"),
    LegacyCaseMapping(1011, "oficyna_remover", "stage"),
    LegacyCaseMapping(1012, "oficyna_remover", "direct"),
    LegacyCaseMapping(1013, "duplicated_by_and", "direct"),
    LegacyCaseMapping(1014, "duplicated_by_comma", "direct"),
    LegacyCaseMapping(
        1015, "duplicated_by_dash", "direct", "Preserved because the dashed address exists in BDOT reference data."
    ),
    LegacyCaseMapping(1016, "address_clean", "stage"),
    LegacyCaseMapping(1017, "abb_mod", "stage", "Legacy abbreviation handling is absorbed into the broader cleaner."),
    LegacyCaseMapping(1018, "with_number", "direct"),
    LegacyCaseMapping(
        1019, "dzialka_remover", "stage", "Lot-number street text remains as an unmatched address-cleaning outcome."
    ),
    LegacyCaseMapping(
        1020, "dzialka_remover", "stage", "Lot-number street text remains as an unmatched address-cleaning outcome."
    ),
    LegacyCaseMapping(1021, "clean_street_name", "direct"),
    LegacyCaseMapping(
        1022,
        "clean_street_name",
        "stage",
        "Street suffix stays in the street-cleaning stage because a second number is already present.",
    ),
    LegacyCaseMapping(
        1023, "paranthesis_remover", "stage", "Parenthesized street text is removed inside the broader cleaner."
    ),
    LegacyCaseMapping(1024, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(1025, "remove_abb", "stage", "Legacy abbreviation removal is absorbed into the broader cleaner."),
    LegacyCaseMapping(
        1026, "pattern_mod_street", "stage", "Pattern-based street normalization is absorbed into the broader cleaner."
    ),
    LegacyCaseMapping(
        1027, "pattern_mod_street", "stage", "Pattern-based street normalization is absorbed into the broader cleaner."
    ),
    LegacyCaseMapping(1028, "similarity_join", "stage", "Fixture-backed typo correction against BDOT street values."),
    LegacyCaseMapping(
        1029,
        "similarity_join",
        "stage",
        "Fixture-backed legacy false-positive scenario joins under current similarity settings.",
    ),
    LegacyCaseMapping(
        1030, "similarity_join", "stage", "Legacy case now maps to aleja-prefix normalization via similarity matching."
    ),
    LegacyCaseMapping(1031, "similarity_join", "stage", "Negative control that should remain unmerged."),
    LegacyCaseMapping(1032, "similarity_join", "stage", "Negative control that should remain unmerged."),
    LegacyCaseMapping(1033, "similarity_join", "stage", "Negative control that should remain unmerged."),
    LegacyCaseMapping(
        1034, "address_clean", "stage", "Slash suffix is normalized inside the broader cleaner pipeline."
    ),
    LegacyCaseMapping(1035, "impute_nmb_divice", "direct"),
    LegacyCaseMapping(1036, "impute_nmb_divice", "direct"),
    LegacyCaseMapping(1037, "impute_nmb_divice", "direct"),
    LegacyCaseMapping(
        1038, "simple_equipment", "stage", "Building-level fallback enforces at least one CO/CWU source."
    ),
    LegacyCaseMapping(
        1039, "simple_equipment", "stage", "Partial fallback fills the missing CO or CWU source for a simple device."
    ),
    LegacyCaseMapping(
        1040, "simple_equipment", "stage", "Partial fallback fills the missing CO or CWU source for a simple device."
    ),
    LegacyCaseMapping(
        1041,
        "klasy_df_creatior/merge_ceebs_raports",
        "stage",
        "Legacy label spans class pivoting and attachment to CEEB report rows.",
    ),
    LegacyCaseMapping(
        1042,
        "klasy_df_creatior/merge_ceebs_raports",
        "stage",
        "Legacy label spans class pivoting and attachment to CEEB report rows.",
    ),
    LegacyCaseMapping(
        1043, "replace_klasowy_kociol", "stage", "Boiler class replacement is folded into heat-source analysis."
    ),
    LegacyCaseMapping(
        1044, "replace_klasowy_kociol", "stage", "Boiler class replacement is folded into heat-source analysis."
    ),
    LegacyCaseMapping(1045, "duplicated_by_dash", "direct"),
    LegacyCaseMapping(
        1045, "divice_dimension", "stage", "Device-dimension behavior is consolidated into heat-source analysis."
    ),
    LegacyCaseMapping(1046, "imperio", "direct"),
    LegacyCaseMapping(1047, "creating_operat_losowania", "direct"),
    LegacyCaseMapping(
        1048, "divice_dimension", "stage", "Device-dimension behavior is consolidated into heat-source analysis."
    ),
    LegacyCaseMapping(
        1049, "divice_dimension", "stage", "Device-dimension behavior is consolidated into heat-source analysis."
    ),
    LegacyCaseMapping(
        1050, "divice_dimension", "stage", "Device-dimension behavior is consolidated into heat-source analysis."
    ),
    LegacyCaseMapping(
        1051, "divice_dimension", "stage", "Device-dimension behavior is consolidated into heat-source analysis."
    ),
    LegacyCaseMapping(1052, "creating_operat_losowania", "direct"),
    LegacyCaseMapping(1054, "creating_operat_losowania", "direct"),
    LegacyCaseMapping(1055, "creating_operat_losowania", "direct"),
    LegacyCaseMapping(1056, "creating_operat_losowania", "direct"),
    LegacyCaseMapping(
        1057,
        "add_liczba_lokali",
        "unsupported",
        "Current shared fixtures do not deterministically encode the historic apartment-limit denominator.",
    ),
    LegacyCaseMapping(1058, "creating_operat_losowania", "direct"),
    LegacyCaseMapping(1100, "merge_building", "direct"),
)


_SINGLE_FAMILY = "Budynek jednorodzinny (w tym w zabudowie bliźniaczej i szeregowej)"
_MULTI_FAMILY = "Budynek wielorodzinny"
_GAS = "Kocioł gazowy / bojler gazowy / podgrzewacz gazowy przepływowy / kominek gazowy"
_HEAT = "Miejska sieć ciepłownicza / ciepło systemowe / lokalna sieć ciepłownicza"
_PUMP = "Pompa ciepła"
_ELECTRIC = "Ogrzewanie elektryczne / bojler elektryczny"
_SOLID_AUTO = (
    "Kocioł na paliwo stałe (węgiel, drewno, pellet lub inny rodzaj biomasy) "
    "z automatycznym podawaniem paliwa / z podajnikiem"
)
_SOLID_MANUAL = (
    "Kocioł na paliwo stałe (węgiel, drewno, pellet lub inny rodzaj biomasy) z ręcznym podawaniem paliwa / zasypowy"
)


def _source_row(
    test_id: int,
    street: str,
    number: str | int | None,
    *,
    source: str = _GAS,
    declaration: str = "A",
    cwu: str | None = "Tak",
    co: str | None = "Tak",
    building_type: str | None = _SINGLE_FAMILY,
    installed: float | None = 1.0,
    used: float | None = 1.0,
) -> dict[str, object]:
    return {
        "test_id": test_id,
        "ulica": street,
        "numer_porzadkowy": number,
        "Numer_lokalu": None,
        "Źródło_ciepła": source,
        "Typ_deklaracji": declaration,
        "C.W.U.": cwu,
        "C.O.": co,
        "Rodzaj_budynku_A": building_type,
        "Liczba_zainstalowanych_źródeł_ciepła": installed,
        "Liczba_eksploatowanych_źródeł_ciepła": used,
        "poza_podl_do_sieci_gaz_i_ciep_N": False,
    }


_ADDRESS_CASES = {
    1000: ("ul. Akacjowa", "29-33"),
    1001: ("Józefa Miedzińskiego", "2-2c"),
    1002: ("Józefa Scherwentkego", "2A-D"),
    1003: ("Zofii Ryblewskiej-Cichońskiej", "6a-6c"),
    1004: ("Żołędnica", "26-3"),
    1005: ("Dąbrówka", "1,1a,2,2a,2b"),
    1006: ("Szymanowo", "93, dz. 862"),
    1007: ("Wincentego Witosa", "63F,FA,G"),
    1008: ("Kamienista", "ROD"),
    1009: ("Gruntowa", "67K - 67KG"),
    1010: ("Mikołaja Reja", "1 i 3"),
    1011: ("Stanisława Konarskiego", "2 - kościół"),
    1012: ("Stanisława Konarskiego", "4-oficyna"),
    1013: ("Henryka Wieniawskiego", "3A oraz 3B"),
    1014: ("Barbary", "17A,B,C"),
    1015: ("Toruńska", "118-116"),
    1016: ("Lipowa", "12B-14"),
    1017: ("pl. Wolności", "1"),
    1018: ("Dębicka 2", None),
    1019: ("nr działki 5056/8", None),
    1020: ("dz. nr 452/9", None),
    1021: ("Dywizjonu 303", "12"),
    1022: ("Dębicka 3", "4"),
    1023: ("Dębicka (nie chcemy tego)", "5"),
    1024: ("Dębicka", "12ab-12ad"),
    1025: ("11-go listopada", "12"),
    1026: ("J. Nowaka", "14"),
    1027: ("Kowalskiego", "1"),
    1028: ("Mruwczana", "2"),
    1029: ("Abramowicza", "7"),
    1030: ("Armii Krajowej", "3"),
    1031: ("Moczarowa", "9"),
    1032: ("Laurowa", "1"),
    1033: ("Grochowa", "7"),
    1034: ("Grodowa", "8/3"),
    1063: ("Kpt..   Marchewa", "1"),
    1065: ("Kpt. Marchewa", "1ABC"),
}


def _make_source_rows() -> pd.DataFrame:
    rows = [_source_row(test_id, street, number) for test_id, (street, number) in _ADDRESS_CASES.items()]
    rows.extend(
        [
            _source_row(1035, "Grodowa", "10", installed=None),
            _source_row(1036, "Grodowa", "11", used=None),
            _source_row(1037, "Grodowa", "12", used=2.0),
            _source_row(1038, "Grodowa", "13", cwu="Nie", co="Nie"),
            _source_row(1039, "Grodowa", "14", co="Nie"),
            _source_row(1040, "Grodowa", "15", cwu="Nie"),
            _source_row(1041, "Grodowa", "16"),
            _source_row(1042, "Grodowa", "17", source=_SOLID_AUTO, installed=5.0, used=5.0),
            _source_row(1043, "Grodowa", "18", source=_SOLID_AUTO),
            _source_row(1044, "Grodowa", "19", source=_SOLID_MANUAL),
            _source_row(1045, "Grodowa", "21", building_type=_MULTI_FAMILY, installed=2.0, used=2.0),
            _source_row(1045, "Grodowa", 20, building_type=_MULTI_FAMILY, installed=2.0, used=2.0),
            _source_row(1045, "Grodowa", 21, building_type=_MULTI_FAMILY, installed=2.0, used=2.0),
            _source_row(1046, "Grodowa", "22", source=_PUMP, building_type=_MULTI_FAMILY),
            _source_row(1046, "Grodowa", "22", source=_GAS),
            _source_row(1046, "Grodowa", "22", source=_HEAT, declaration="B", building_type=None),
            _source_row(1047, "Grodowa", "23", source=_HEAT, declaration="B", building_type=None),
            _source_row(1047, "Grodowa", "23", source=_HEAT, building_type=_SINGLE_FAMILY),
            _source_row(1048, "Grodowa", "24", source=_PUMP, building_type=_MULTI_FAMILY, installed=5.0, used=5.0),
            _source_row(1048, "Grodowa", "24", source=_HEAT, building_type=_MULTI_FAMILY, installed=3.0, used=0.0),
            _source_row(1048, "Grodowa", "24", source=_GAS, building_type=_MULTI_FAMILY, installed=10.0, used=10.0),
            _source_row(
                1048, "Grodowa", "24", source=_SOLID_AUTO, building_type=_MULTI_FAMILY, installed=10.0, used=0.0
            ),
            _source_row(
                1048, "Grodowa", "24", source=_ELECTRIC, building_type=_MULTI_FAMILY, installed=20.0, used=20.0
            ),
            _source_row(
                1049, "Grodowa", "25", source=_ELECTRIC, building_type=_MULTI_FAMILY, installed=10.0, used=10.0
            ),
            _source_row(
                1049, "Grodowa", "25", source=_SOLID_AUTO, building_type=_MULTI_FAMILY, installed=10.0, used=10.0
            ),
            _source_row(1049, "Grodowa", "25", source=_HEAT, building_type=_MULTI_FAMILY, installed=10.0, used=10.0),
            _source_row(1050, "Grodowa", "26", source=_GAS, cwu="Nie"),
            _source_row(1050, "Grodowa", "26", source=_HEAT, co="Nie"),
            _source_row(1050, "Grodowa", "26", source=_PUMP, cwu="Nie"),
            _source_row(1051, "Grodowa", "27", source=_PUMP, declaration="B", cwu="Nie", building_type=None),
            _source_row(1051, "Grodowa", "27", source=_HEAT, declaration="B", co="Nie", building_type=None),
            _source_row(1051, "Grodowa", "27", source=_PUMP, declaration="B", cwu="Nie", building_type=None),
            _source_row(1052, "Grodowa", "28", source=_PUMP, building_type=None),
            _source_row(1054, "Grodowa", "29", source=_GAS, declaration="B", building_type=None),
            _source_row(1055, "Grodowa", "30", source=_HEAT, building_type=None),
            _source_row(1056, "Grodowa", "31", source=_HEAT, building_type=None),
            _source_row(1056, "Grodowa", "31", source=_GAS, declaration="B", building_type=None),
            _source_row(1058, "Grodowa", "33", source=_GAS, declaration="B", building_type=None),
            _source_row(1058, "Grodowa", "33", source=_HEAT, building_type=_MULTI_FAMILY),
            _source_row(1060, "Grodowa", "41", cwu=None),
            _source_row(1061, "Grodowa", "42", co=None),
            _source_row(1062, "Grodowa", "40"),
            _source_row(1064, "Kpt. Marchewa", "2", declaration="B", co=None, building_type=None),
            _source_row(1100, "Towarowa", "59", declaration="B", building_type=None),
        ]
    )
    return pd.DataFrame(rows)


def _make_building_rows() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for test_id, (street, number) in _ADDRESS_CASES.items():
        if test_id in {1028, 1029, 1030, 1031, 1032, 1033}:
            continue
        rows.append({"test_id": test_id, "id": test_id, "ulica": street, "numer_porzadkowy": number})
    rows.extend(
        [
            {"test_id": 1028, "id": 45, "ulica": "Mrówczana", "numer_porzadkowy": "2"},
            {"test_id": 1029, "id": 46, "ulica": "Abramowa", "numer_porzadkowy": "7"},
            {"test_id": 1030, "id": 47, "ulica": "Aleja Armii Krajowej", "numer_porzadkowy": "3"},
            {"test_id": 1031, "id": 48, "ulica": "Moczary", "numer_porzadkowy": "9"},
            {"test_id": 1032, "id": 49, "ulica": "Laskowa", "numer_porzadkowy": "1"},
            {"test_id": 1033, "id": 50, "ulica": "Grodowa", "numer_porzadkowy": "7"},
            {
                "test_id": 1064,
                "id": 96,
                "ulica": "Kpt. Marchewa",
                "numer_porzadkowy": "2",
                "funkcja_szczegolowa_budynku": "budynek gospodarczy",
            },
            {
                "test_id": 1064,
                "id": 97,
                "ulica": "Komisarz Vimes",
                "numer_porzadkowy": "1",
                "funkcja_szczegolowa_budynku": "pawilon handlowo-usługowy",
            },
        ]
    )
    rows.extend(
        {
            "test_id": test_id,
            "id": test_id,
            "ulica": "Grodowa",
            "numer_porzadkowy": str(number),
            "pow_uzytkowa_ogrzewana": area,
            "pow_uzytkowa_m2": area,
            "nazwa_funkcji_ogolnej": "Budynki handlowo-usługowe"
            if test_id == 1052
            else "Budynki mieszkalne jednorodzinne",
            "funkcja_szczegolowa_budynku": "hotel" if test_id == 1052 else "dom",
        }
        for test_id, number, area in [(1047, 23, 79.56), (1054, 29, 159.12), (1058, 33, 829.26), (1052, 28, 80.0)]
    )
    rows.extend(
        {"test_id": 1046, "id": id_, "ulica": "Grodowa", "numer_porzadkowy": "22", "nazwa_funkcji_ogolnej": function_}
        for id_, function_ in [
            (78, "Budynki handlowo -usługowe"),
            (79, "Budynki o trzech i więcej mieszkaniach"),
            (80, "Budynki mieszkalne jednorodzinne"),
        ]
    )
    return pd.DataFrame(rows)


@lru_cache(maxsize=1)
def _load_sources() -> pd.DataFrame:
    return _make_source_rows()


@lru_cache(maxsize=1)
def _load_buildings() -> pd.DataFrame:
    buildings = _make_building_rows()
    buildings["pow_uzytkowa_ogrzewana"] = buildings.get("pow_uzytkowa_ogrzewana", 80.0)
    buildings["pow_uzytkowa_m2"] = buildings.get("pow_uzytkowa_m2", 80.0)
    return buildings


def get_legacy_case_mapping() -> pd.DataFrame:
    """Return the legacy case mapping as a DataFrame."""
    mapping = pd.DataFrame([case.__dict__ for case in LEGACY_CASE_MAPPINGS])
    return mapping


def get_source_rows(*test_ids: int, normalize: bool = False) -> pd.DataFrame:
    """Return source rows for the given test ids, optionally normalized."""
    rows = _load_sources().loc[_load_sources()["test_id"].isin(test_ids)].copy()
    if normalize:
        rows = rows.rename(columns=SOURCE_RENAME_MAP)
    return rows.reset_index(drop=True)


def get_building_rows(*test_ids: int) -> pd.DataFrame:
    """Return building rows for the given test ids."""
    return _load_buildings().loc[_load_buildings()["test_id"].isin(test_ids)].copy().reset_index(drop=True)


def build_operat_fixture(*test_ids: int) -> pd.DataFrame:
    """Build a merged operat fixture for the given test ids."""
    source_rows = get_source_rows(*test_ids, normalize=True)
    building_rows = get_building_rows(*test_ids)
    merged = source_rows.merge(building_rows, on="test_id", how="left", suffixes=("", "_building"))
    merged["merged_id"] = merged["test_id"].astype(str)
    merged["typ_deklaracji"] = merged["Typ_deklaracji"]
    merged["co_source"] = merged["Źródło_ciepła"]
    merged["cwu_source"] = merged["Źródło_ciepła"]
    merged["pow_obrysu_m2"] = merged["pow_uzytkowa_m2"]
    merged["kategoria_funkcjonalna_top_down"] = merged["nazwa_funkcji_ogolnej"]
    merged["h3_connectivity"] = merged["poza_podl_do_sieci_gaz_i_ciep_N"].fillna(False)
    return merged
