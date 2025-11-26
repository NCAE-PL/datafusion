from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, Iterable
import numpy as np
import pandas as pd
import yaml
import logging

_logger = logging.getLogger(__name__)

from datafusion.postprocessing.helpers.helpers_global import (
    _require_columns,
    load_config,
)


# ---------------------------
# Inputs
# ---------------------------


def read_global_inputs(
    base_directory: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, Path, Path, Path]:
    """
    Read inputs.
    Reads:
      - delicous_bdot:       base/bdot/delicous_bdot.xlsx
      - random sample:       base/postprocessing/operat_losowania.xlsx
    Returns: bdot_frame, sampling_frame, bdot_path, sampling_path, csv_path.
    Based solely on base_directory.
    """
    bdot_path = (base_directory / "bdot" / "delicious_bdot.xlsx").resolve()
    sampling_path = (
        base_directory / "postprocessing" / "operat_losowania.xlsx"
    ).resolve()
    csv_path = (base_directory / "global_values.csv").resolve()

    if not bdot_path.exists():
        raise FileNotFoundError(f"Input ‘delicious_bdot’ does not exist: {bdot_path}")
    if not sampling_path.exists():
        raise FileNotFoundError(
            f"Input ‘operat_losowania’ does not exist: {sampling_path}"
        )
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    _logger.info("Entrances: bdot=%s, operat=%s", bdot_path, sampling_path)
    _logger.info("Exit CSV: %s", csv_path)

    bdot_frame = pd.read_excel(bdot_path)
    sampling_frame = pd.read_excel(sampling_path)

    if bdot_frame.empty:
        raise ValueError("read_global_inputs: 'delicious_bdot.xlsx' is empty.")
    if sampling_frame.empty:
        _logger.warning("read_global_inputs: 'operat_losowania.xlsx' is empty.")

    return bdot_frame, sampling_frame, bdot_path, sampling_path, csv_path


# ---------------------------
# Helpers
# ---------------------------


def distinct_by_key(dataframe: pd.DataFrame, key: str) -> pd.DataFrame:
    if dataframe.empty:
        _logger.warning("distinct_by_key: dataframe is empty – returning empty frame.")
        return dataframe.copy()
    if key not in dataframe.columns:
        raise KeyError(
            f"distinct_by_key: missing column '{key}'. Present: {list(dataframe.columns)}"
        )
    return dataframe[~dataframe[key].duplicated(keep="first")].copy()


def validate_taxonomy(config: dict | None) -> None:
    """
    Validate taxonomy section in config, checking for duplicated or conflicting
    categorical mappings across taxonomy subsections.

    Args:
        config : configuration dictionary possibly containing a taxonomy.

    Returns:
        valueerror if conflicting mappings are detected.
    """
    if not isinstance(config, dict):
        return
    taxonomy = config.get("taxonomy", config)
    if not isinstance(taxonomy, dict):
        return

    seen: dict[str, tuple[str, str]] = {}
    conflicts: list[tuple[Any, tuple[str, str], tuple[str, str]]] = []
    for section in ("mieszkalne", "by_specific"):
        section_dict = taxonomy.get(section, {})
        if not isinstance(section_dict, dict):
            continue
        for kind, values in section_dict.items():
            for value in values or []:
                key = str(value).strip().lower()
                if key in seen and seen[key] != (section, kind):
                    conflicts.append((value, seen[key], (section, kind)))
                else:
                    seen[key] = (section, kind)
    if conflicts:
        raise ValueError(f"Conflicting mapping in taxonomy: {conflicts[:5]} ...")


def assign_building_kind_from_specific(
    dataframe: pd.DataFrame, config: dict | None = None
) -> pd.Series:
    """
    Assign 'Rodzaj_budynku' from 'funkcja_szczegolowa_budynku' as in config.yaml:
      taxonomy.mieszkalne:
         wielorodzinny: [ ... ]
         jednorodzinny: [ ... ]
      taxonomy.by_specific:
         handlowy: [ ... ]
         biuro: [ ... ]
         przemysł: [ ... ]
         ...
    Priority: first residential, then by_specific, and by default "inny".
    """
    if dataframe.empty:
        _logger.warning(
            "assign_building_kind_from_specific: dataframe is empty – returning empty Series."
        )
        return pd.Series([], dtype="object")

    _require_columns(
        dataframe,
        ["funkcja_szczegolowa_budynku"],
        context="assign_building_kind_from_specific",
    )

    config = config or {}
    validate_taxonomy(config)

    specific_function = dataframe["funkcja_szczegolowa_budynku"].astype(str)

    default_config = {
        "mieszkalne": {
            "wielorodzinny": ["budynek wielorodzinny", "budynek o dwóch mieszkaniach"],
            "jednorodzinny": ["budynek jednorodzinny"],
        },
        "by_specific": {
            "handlowy": [
                "centrum handlowe",
                "pawilon handlowo-usługowy",
                "apteka",
                "hala targowa -  do spawdzenia",
                "hipermarket lub supermarket",
                "dom towarowy lub handlowy",
            ],
            "biuro": [
                "siedziba firmy lub firm",
                "inny urząd administracji publicznej",
                "bank",
                "sąd",
                "prokuratura",
            ],
            "przemysł": ["produkcyjny"],
            "nie_ujęte": [
                "szklarnia lub cieplarnia",
                "garaż",
                "budynek gospodarczy",
                "toaleta publiczna",
                "stacja transformatorowa",
                "hala wystawowa",
                "budynek produkcyjny zwierząt hodowlanych",
                "korty tenisowe",
                "halowy tor gokartowy",
                "ujeżdżalnia",
                "pływalnia",
                "hala sportowa",
                "hala widowiskowa",
                "stacja transformatorowa",
                "elewator",
            ],
        },
    }

    taxonomy = (config or {}).get("taxonomy", {})
    residential_config = taxonomy.get("mieszkalne", default_config["mieszkalne"])
    by_specific_config = taxonomy.get("by_specific", default_config["by_specific"])

    building_type = pd.Series("inny", index=dataframe.index, dtype="object")

    for kind, values in residential_config.items():
        building_type[specific_function.isin(set(values))] = kind

    for kind, values in by_specific_config.items():
        building_type[specific_function.isin(set(values))] = kind

    return building_type


def boolean_to_label(series: pd.Series, label_true: str, label_false: str) -> pd.Series:
    series_copy = series.copy()
    result = pd.Series(pd.NA, index=series_copy.index, dtype="object")
    result[series_copy == True] = label_true
    result[series_copy == False] = label_false
    return result


# ---------------------------
# Core steps (BDOT / OPERAT)
# ---------------------------


def prepare_bdot_frame(bdot_frame: pd.DataFrame, gus_factor: float) -> pd.DataFrame:
    """
    - distinct by merged_id
    - assign Rodzaj_budynku from szczegółowa funkcja
    - drop ['nie_ujęte', 'przemysł']
    - compute latent_area:
        pow_uzytkowa_m2 * wsp... * (gus_factor for mieszkalne)
    """
    if bdot_frame.empty:
        _logger.warning("prepare_bdot_frame: input BDOT is empty – returning empty.")
        return bdot_frame.copy()

    _require_columns(
        bdot_frame,
        [
            "merged_id",
            "funkcja_szczegolowa_budynku",
            "pow_uzytkowa_m2",
            "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy",
        ],
        context="prepare_bdot_frame",
    )

    bdot_frame = distinct_by_key(bdot_frame, "merged_id")
    bdot_frame["Rodzaj_budynku"] = assign_building_kind_from_specific(bdot_frame)
    bdot_frame = bdot_frame[
        ~bdot_frame["Rodzaj_budynku"].isin(["nie_ujęte", "przemysł"])
    ].copy()

    if bdot_frame.empty:
        _logger.warning(
            "prepare_bdot_frame: all rows filtered out after Rodzaj_budynku filter."
        )
        return bdot_frame

    residential_mask = bdot_frame["Rodzaj_budynku"].isin(
        ["wielorodzinny", "jednorodzinny"]
    )
    bdot_frame["latent_area"] = (
        bdot_frame["pow_uzytkowa_m2"]
        * bdot_frame["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"]
        * np.where(residential_mask, gus_factor, 1.0)
    )
    return bdot_frame


def prepare_sampling_frame(sampling_frame: pd.DataFrame) -> pd.DataFrame:
    """
    - If (Rodzaj_budynku in J/W) & losowania == 'B' → set to 'inny'
    - Keep only 'inny' with general residential names (3 kategorie)
    - latent_area = pow_uzytkowa_m2 * weight * wsp...
    """
    if sampling_frame.empty:
        _logger.warning("prepare_sampling_frame: input sampling_frame is empty.")
        return sampling_frame.copy()

    _require_columns(
        sampling_frame,
        [
            "Rodzaj_budynku",
            "losowania",
            "nazwa_funkcji_ogolnej",
            "pow_uzytkowa_m2",
            "weight",
            "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy",
        ],
        context="prepare_sampling_frame",
    )

    frame = sampling_frame.copy()
    to_other_mask = frame["Rodzaj_budynku"].isin(["jednorodzinny", "wielorodzinny"]) & (
        frame["losowania"] == "B"
    )
    frame.loc[to_other_mask, "Rodzaj_budynku"] = "inny"

    allowed_general = {
        "Budynki mieszkalne jednorodzinne",
        "Budynki o trzech i więcej mieszkaniach",
        "Budynki o dwóch mieszkaniach i wielomieszkaniowe",
    }
    frame = frame[
        (frame["Rodzaj_budynku"] == "inny")
        & (frame["nazwa_funkcji_ogolnej"].isin(allowed_general))
    ].copy()

    if frame.empty:
        _logger.warning(
            "prepare_sampling_frame: no rows left after filters on Rodzaj_budynku=='inny' "
            "and nazwa_funkcji_ogolnej ∈ allowed_general."
        )
        return frame

    frame["latent_area"] = (
        frame["pow_uzytkowa_m2"]
        * frame["weight"]
        * frame["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"]
    )
    return frame


def aggregate_flag(dataframe: pd.DataFrame, flag_column: str) -> pd.DataFrame:
    """
    Group by (Rodzaj_budynku, flag), compute count & area (sum of latent_area),
    map flag to *_connect/*_disconnect, and build 'type'. Returns ['type','count','area'].
    """
    if dataframe.empty:
        _logger.warning("aggregate_flag: dataframe is empty – returning empty summary.")
        return pd.DataFrame(columns=["type", "count", "area"])

    _require_columns(
        dataframe,
        ["Rodzaj_budynku", flag_column, "latent_area"],
        context=f"aggregate_flag({flag_column})",
    )

    aggregated = (
        dataframe.groupby(["Rodzaj_budynku", flag_column], dropna=False)
        .agg(count=("Rodzaj_budynku", "size"), area=("latent_area", "sum"))
        .reset_index()
    )
    flag_label = boolean_to_label(
        aggregated[flag_column],
        f"{flag_column.split('_')[0]}_connect",
        f"{flag_column.split('_')[0]}_disconnect",
    )
    aggregated["type"] = (
        aggregated["Rodzaj_budynku"].astype(str) + "_" + flag_label.astype("string")
    )
    return aggregated[["type", "count", "area"]]


def build_residential_area(
    bdot_prepared: pd.DataFrame,
    sampling_prepared: pd.DataFrame,
    key_name: str = "powierzchnia_mieszkalna",
) -> pd.DataFrame:
    """
    Returns a single row with the total residential floor area (sum of latent_area):
    - From BDOT: rows where Rodzaj_budynku in {wielorodzinny, jednorodzinny}.
    - From OPERAT: the entire sampling_prepared dataset (already filtered to general residential).
    """
    if bdot_prepared.empty and sampling_prepared.empty:
        _logger.warning(
            "build_residential_area: both bdot_prepared and sampling_prepared are empty."
        )

    if not bdot_prepared.empty:
        _require_columns(
            bdot_prepared,
            ["Rodzaj_budynku", "latent_area"],
            context="build_residential_area – bdot_prepared",
        )
    if not sampling_prepared.empty:
        _require_columns(
            sampling_prepared,
            ["latent_area"],
            context="build_residential_area – sampling_prepared",
        )

    residential_mask_bdot = (
        bdot_prepared["Rodzaj_budynku"].isin(["wielorodzinny", "jednorodzinny"])
        if not bdot_prepared.empty
        else pd.Series([], dtype=bool)
    )
    area_bdot = (
        float(bdot_prepared.loc[residential_mask_bdot, "latent_area"].sum())
        if not bdot_prepared.empty
        else 0.0
    )
    area_sampling = (
        float(sampling_prepared["latent_area"].sum())
        if not sampling_prepared.empty
        else 0.0
    )

    total_area = area_bdot + area_sampling
    output = pd.DataFrame(
        {"global_par": [key_name], "global_value": [total_area]},
        dtype="object",
    )
    return output


# ---------------------------
# Orchestration
# ---------------------------


def run_find_global_values(
    base_directory: Path, cfg_path: str | Path = "config_postprocessing.yaml"
) -> Path:
    """
    Compute global residential-area values using BDOT and sampling frames,
    then save the results to a CSV file.
    """
    config = load_config(cfg_path)
    params: Dict[str, Any] = dict(config.get("params", {}))
    gus_factor = float(params.get("gus_factor", 1.0))

    bdot_frame, sampling_frame, _, _, csv_path = read_global_inputs(base_directory)

    bdot_prepared = prepare_bdot_frame(bdot_frame, gus_factor=gus_factor)
    sampling_prepared = prepare_sampling_frame(sampling_frame)

    key_name = str(
        load_config(cfg_path)
        .get("output", {})
        .get(
            "residential_key",
            "powierzchnia_mieszkalna",
        )
    )
    output = build_residential_area(
        bdot_prepared,
        sampling_prepared,
        key_name=key_name,
    )

    output.to_csv(csv_path, index=False)
    _logger.info("Ending find global values")
    _logger.info("Saved: %s", csv_path)
    return csv_path
