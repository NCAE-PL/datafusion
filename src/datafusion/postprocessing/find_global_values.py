"""Calculation of variety population values for calibration procedure in estimation A and B module."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import ColumnsConfig, PostprocessingConfig
from datafusion.constants import (
    COLUMN_BUILDING_TYPE,
    COLUMN_GAS_CONNECTED,
    COLUMN_HEAT_CONNECTED,
    TABLE_OPERAT_LOSOWANIA,
    TABLE_PROCESSED_BDOT,
)
from datafusion.postprocessing.helpers.helpers_sampling_miasta import apply_filters
from datafusion.utils.crud import load_dataframe_from_db
from datafusion.utils.validation import require_columns

_logger = logging.getLogger(__name__)

# ---------------------------
# Inputs
# ---------------------------


def read_global_inputs(
    engine: Engine,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read inputs from database.

    Args:
        engine: SQLAlchemy engine for database connection.

    Returns:
        Tuple which contain two dataframes: bdot_frame and sampling_frame. Sampling frame contains additional
        information about usage of residential building for non-residential functionality.
    """
    bdot_frame = load_dataframe_from_db(engine, TABLE_PROCESSED_BDOT)
    sampling_frame = load_dataframe_from_db(engine, TABLE_OPERAT_LOSOWANIA)

    if bdot_frame.empty:
        raise ValueError("Delicious bdot is empty.")
    if sampling_frame.empty:
        _logger.warning("Heat source result is empty.")

    return bdot_frame, sampling_frame


# ---------------------------
# Helpers
# ---------------------------


def distinct_by_key(dataframe: pd.DataFrame, key: str) -> pd.DataFrame:
    """Return rows distinct by key keeping the first occurrence.

    Args:
        dataframe: Input dataframe.
        key: Column used for deduplication.

    Returns:
        Dataframe without duplicated key values.

    Raises:
        KeyError: If the key column is missing.
    """
    if dataframe.empty:
        _logger.warning("distinct_by_key: dataframe is empty – returning empty frame.")
        return dataframe.copy()
    if key not in dataframe.columns:
        raise KeyError(f"distinct_by_key: missing column '{key}'. Present: {list(dataframe.columns)}")
    return dataframe[~dataframe[key].duplicated(keep="first")].copy()


def validate_taxonomy(config: dict | None) -> None:
    """Validate taxonomy section in config.

    Check for duplicated or conflicting categorical mappings across taxonomy subsections.

    Args:
        config: Configuration dictionary possibly containing a taxonomy.

    Raises:
        ValueError: If conflicting mappings are detected.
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


def assign_building_kind_from_specific(dataframe: pd.DataFrame, config: dict | None = None) -> pd.Series:
    """Assign building kind from detailed building function.

    Map 'funkcja_szczegolowa_budynku' to 'Rodzaj_budynku' using taxonomy mappings from config (mieszkalne and
    by_specific sections). Priority: first residential, then by_specific, and by default "inny".

    Args:
        dataframe: Dataframe which contains column named funkcja_szczegolowa_budynku.
        config: Dictionary containing information about mapping rules.

    Returns:
        Series with assigned building kind per row.
    """
    if dataframe.empty:
        _logger.warning("assign_building_kind_from_specific: dataframe is empty – returning empty Series.")
        return pd.Series([], dtype="object")

    require_columns(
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
                "hala targowa -  do sprawdzenia",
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
    """Map boolean series values to labels.

    Args:
        series: Boolean series to map.
        label_true: Label assigned to True values.
        label_false: Label assigned to False values.

    Returns:
        Series with mapped labels.
    """
    series_copy = series.copy()
    result = pd.Series(pd.NA, index=series_copy.index, dtype="object")
    result[series_copy] = label_true
    result[~series_copy] = label_false
    return result


# ---------------------------
# Core steps (BDOT / OPERAT)
# ---------------------------


def prepare_bdot_frame(
    bdot_frame: pd.DataFrame, gus_factor: float, config: PostprocessingConfig, columns: ColumnsConfig
) -> pd.DataFrame:
    """Prepare the BDOT building frame for further postprocessing.

    Removes duplicate records based on 'merged_id', assigns building types
    based on the detailed building function, applies additional filters
    defined in the postprocessing configuration, and calculates the latent
    area.

    The 'latent_area' column is calculated as the product of:
        - 'pow_uzytkowa_m2' (usable floor area),
        - 'wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy'
          (usable floor area to building footprint area coefficient),
        - 'gus_factor' for residential buildings ('wielorodzinny' and
          'jednorodzinny'), or 1.0 for other building types.

    Args:
        bdot_frame: DataFrame containing BDOT building data, including
            building identifiers, detailed building functions, usable
            floor areas, and area conversion coefficients.
        gus_factor: Correction factor applied to the latent area of
            residential buildings.
        config: Postprocessing configuration defining additional filters.
        columns: Configuration specifying column names and filter-related
            settings used during postprocessing.

    Returns:
        pd.DataFrame: A prepared copy of the BDOT building frame containing
            unique records by 'merged_id', assigned building types, and
            calculated 'latent_area'.

        Returns an empty DataFrame if the input is empty or no records
        remain after filtering.
    """
    if bdot_frame.empty:
        _logger.warning("prepare_bdot_frame: input BDOT is empty – returning empty.")
        return bdot_frame.copy()

    require_columns(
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
    bdot_frame[COLUMN_BUILDING_TYPE] = assign_building_kind_from_specific(bdot_frame)

    # to keep same procedure fo samplig and calculate global values
    # same function is applied
    bdot_frame = apply_filters(bdot_frame, config, columns)

    if bdot_frame.empty:
        _logger.warning("prepare_bdot_frame: all rows filtered out after Rodzaj_budynku filter.")
        return bdot_frame

    residential_mask = bdot_frame[COLUMN_BUILDING_TYPE].isin(["wielorodzinny", "jednorodzinny"])
    bdot_frame["latent_area"] = (
        bdot_frame["pow_uzytkowa_m2"]
        * bdot_frame["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"]
        * np.where(residential_mask, gus_factor, 1.0)
    )
    return bdot_frame


def prepare_sampling_frame(
    sampling_frame: pd.DataFrame, config: PostprocessingConfig, columns: ColumnsConfig
) -> pd.DataFrame:
    """Prepare the sampling frame for further postprocessing.

    Filters records based on general building function and sampling type, applies additional filters defined in
    the postprocessing configuration, assigns the building type 'inny', and calculates the latent area.

    Only records satisfying both conditions are retained:
        - 'losowania' == 'B'
        - 'nazwa_funkcji_ogolnej' belongs to the allowed residential
          building categories:
            - 'Budynki mieszkalne jednorodzinne'
            - 'Budynki o trzech i więcej mieszkaniach'
            - 'Budynki o dwóch mieszkaniach i wielomieszkaniowe'

    The 'latent_area' column is calculated as the product of:
        'pow_uzytkowa_m2', 'weight', and
        'wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy'.

    Args:
        sampling_frame: DataFrame containing the sampling data, including
            building type, sampling category, general building function,
            usable floor area, and weighting coefficients.
        config: Postprocessing configuration defining additional filters.
        columns: Configuration specifying column names and filter-related
            settings used during postprocessing.

    Returns:
        pd.DataFrame: A copy of the filtered sampling frame with:
            - 'Rodzaj_budynku' set to 'inny'.
            - 'latent_area' calculated using the usable floor area,
              weight, and area conversion coefficient.

        Returns an empty DataFrame if the input is empty or no records
        remain after filtering.
    """
    if sampling_frame.empty:
        _logger.warning("prepare_sampling_frame: input sampling_frame is empty.")
        return sampling_frame.copy()

    require_columns(
        sampling_frame,
        [
            COLUMN_BUILDING_TYPE,
            "losowania",
            "nazwa_funkcji_ogolnej",
            "pow_uzytkowa_m2",
            "weight",
            "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy",
        ],
        context="prepare_sampling_frame",
    )

    frame = sampling_frame.copy()
    allowed_general = {
        "Budynki mieszkalne jednorodzinne",
        "Budynki o trzech i więcej mieszkaniach",
        "Budynki o dwóch mieszkaniach i wielomieszkaniowe",
    }
    to_other_mask = frame["nazwa_funkcji_ogolnej"].isin(allowed_general) & (frame["losowania"] == "B")
    frame = frame.loc[to_other_mask].copy()
    # same procedure as in case bdot frame
    frame = apply_filters(frame, config, columns)

    if frame.empty:
        _logger.warning(
            "prepare_sampling_frame: no rows left after filters on Rodzaj_budynku=='inny' "
            "and nazwa_funkcji_ogolnej ∈ allowed_general."
        )
        return frame

    frame[COLUMN_BUILDING_TYPE] = "inny"
    frame["latent_area"] = (
        frame["pow_uzytkowa_m2"] * frame["weight"] * frame["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"]
    )
    return frame


def aggregate_flag(dataframe: pd.DataFrame, flag_column: str) -> pd.DataFrame:
    """Aggregate building data by building type and the specified boolean flag.

    Groups the dataframe by building type (Rodzaj_budynku) and the given flag
    column, calculating the number of records and the total latent area for
    each group. Maps boolean flag values to corresponding connect/disconnect
    labels and combines them with the building type to create the 'type' column.

    Args:
        dataframe: DataFrame containing building data, including building type,
            the specified flag column, and 'latent_area'.
        flag_column: Name of the boolean column used to distinguish between
            connected and disconnected buildings.

    Returns:
        pd.DataFrame: Aggregated DataFrame with the following columns:
            - 'type': Combined building type and connection status
                (e.g. 'residential_connect').
            - 'count': Number of records in each group.
            - 'area': Sum of 'latent_area' for each group.

        Returns an empty DataFrame with columns ['type', 'count', 'area']
        if the input dataframe is empty.
    """
    if dataframe.empty:
        _logger.warning("aggregate_flag: dataframe is empty – returning empty summary.")
        return pd.DataFrame(columns=["type", "count", "area"])

    require_columns(
        dataframe,
        [COLUMN_BUILDING_TYPE, flag_column, "latent_area"],
        context=f"aggregate_flag({flag_column})",
    )

    aggregated = (
        dataframe.groupby([COLUMN_BUILDING_TYPE, flag_column], dropna=False)
        .agg(count=(COLUMN_BUILDING_TYPE, "size"), area=("latent_area", "sum"))
        .reset_index()
    )
    flag_label = boolean_to_label(
        aggregated[flag_column],
        f"{flag_column.split('_')[0]}_connect",
        f"{flag_column.split('_')[0]}_disconnect",
    )
    aggregated["type"] = aggregated[COLUMN_BUILDING_TYPE].astype("string").str.cat(flag_label.astype("string"), sep="_")
    return aggregated[["type", "count", "area"]]


def transform_to_long(dataframe) -> pd.DataFrame:
    """Transform aggregated frame to long format.

    Args:
        dataframe: Wide dataframe with 'type', 'count' and 'area' columns.

    Returns:
        Dataframe in long format with 'global_par' and 'global_value' columns.
    """
    key_column = dataframe.columns[0]

    dataframe = dataframe.melt(
        id_vars=key_column, value_vars=["count", "area"], var_name="temp_name", value_name="global_value"
    )
    dataframe["global_par"] = dataframe["type"] + "_" + dataframe["temp_name"]

    return dataframe[["global_par", "global_value"]]


def calculate_global_values(feature_columns: list[str], source_dataframes: list[pd.DataFrame]) -> pd.DataFrame:
    """Calculate population values based on given tables and features.

    Tables should be disjoint in terms of data - each subsequent table contains new information compared to the
    previous ones. Returns a dataframe in long format with aggregated information from tables based on features.

    Args:
        feature_columns: List of flag columns to aggregate.
        source_dataframes: List of disjoint source dataframes.

    Returns:
        Dataframe in long format with aggregated global values.
    """
    results = []

    for df in source_dataframes:
        for feature in feature_columns:
            aggregated = aggregate_flag(df, feature)
            transformed = transform_to_long(aggregated)
            results.append(transformed)

    output = pd.concat(results, ignore_index=True).groupby("global_par", as_index=False)["global_value"].sum()
    return output


# ---------------------------
# Orchestration
# ---------------------------


def run_find_global_values(
    engine: Engine,
    config: PostprocessingConfig,
) -> pd.DataFrame:
    """Compute global residential-area values using BDOT and sampling frames.

    Args:
        engine: SQLAlchemy engine for database connection.
        config: PostprocessingConfig instance.

    Returns:
        DataFrame with global values.
    """
    columns = config.columns
    params = config.params
    gus_factor = float(params.gus_factor)

    bdot_frame, sampling_frame = read_global_inputs(engine)

    bdot_prepared = prepare_bdot_frame(bdot_frame, gus_factor=gus_factor, config=config, columns=columns)
    sampling_prepared = prepare_sampling_frame(sampling_frame, config=config, columns=columns)

    source_dataframe = [bdot_prepared, sampling_prepared]

    feature_columns = [COLUMN_HEAT_CONNECTED, COLUMN_GAS_CONNECTED]

    output = calculate_global_values(feature_columns, source_dataframe)

    _logger.info("Computed find_global_values - returning DataFrame.")
    return output
