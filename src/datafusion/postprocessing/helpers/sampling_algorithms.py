"""
A module that contains the core sampling functionality and the handling of an external sample.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from datafusion.configs.postprocessing_config import SamplingConfig
from datafusion.utils.validation import require_columns
from datafusion.vendor.lpm_sampling import lpm1, lpm2, pi_from_size, unit_sphere_xyz

logger = logging.getLogger(__name__)


# ---------------------------
# 3 erors for different part of samplinmg pipeline
# ---------------------------


class SamplingConfigError(ValueError):
    """Error in sampling configuration."""


class SamplingDataError(ValueError):
    """Error in sampling frame data in sampling procedure."""


class ExternalDataError(ValueError):
    """Error in external sampling data.."""


# ---------------------------
# validation
# ---------------------------


def validate_sampling_frame(
    frame: pd.DataFrame,
    sampling_config: SamplingConfig,
) -> None:
    """Validate the columns and values required for stratified LPM sampling.

    Args:
        frame: Sampling frame to validate.
        sampling_config: Column names and sampling settings used by the validation.

    Raises:
        KeyError: If a required coordinate, size, or stratification column is missing.
        SamplingDataError: If the frame is empty; coordinates, size measures, or strata contain missing or invalid
            values; coordinates are outside geographic ranges; or size measures are not positive.

    Side Effects:
        Writes a successful-validation message to the module logger.
    """
    strata_col = sampling_config.strata_col

    required_columns = [
        sampling_config.latitude_column,
        sampling_config.longitude_column,
        sampling_config.pps_column,
        *strata_col,
    ]

    require_columns(frame, required_columns, "There are missing columns in sampling frame.")

    if frame.empty:
        raise SamplingDataError("Operat losowania is empty.")

    for column in [
        sampling_config.latitude_column,
        sampling_config.longitude_column,
        sampling_config.pps_column,
    ]:
        if frame[column].isna().any():
            raise SamplingDataError(f"Column {column!r} has missing data.")

        if not pd.api.types.is_numeric_dtype(frame[column]):
            raise SamplingDataError(f"Column {column!r} must be numeric.")

    latitude = frame[sampling_config.latitude_column]
    longitude = frame[sampling_config.longitude_column]
    sizes = frame[sampling_config.pps_column]

    if not latitude.between(-90, 90).all():
        raise SamplingDataError("Latitude need to be in range [-90, 90].")

    if not longitude.between(-180, 180).all():
        raise SamplingDataError("Longitude need to be in range  [-180, 180].")

    if (sizes <= 0).any():
        raise SamplingDataError(f"Value in column {sampling_config.pps_column!r} need to be positive.")

    if frame[strata_col].isna().any().any():
        raise SamplingDataError("Stratification variables have missing data.")
    logger.info("Positive validation of sampling frame in terms of data quality.")


def validate_strata_representation(frame: pd.DataFrame, sample: pd.DataFrame, strata_columns: list[str]) -> None:
    """Ensure that an external sample represents every population stratum.

    External sample need at least one representation in each stratum for estimation procedure.

    Args:
        frame: Population sampling frame.
        sample: External sample selected from ``frame``.
        strata_columns: Columns whose value combinations define strata.

    Raises:
        KeyError: If a stratification column is missing from either DataFrame.
        ExternalDataError: If at least one stratum present in ``frame`` is absent from ``sample``.

    Side Effects:
        Writes a successful-validation message to the module logger.
    """
    population_strata = set(frame[strata_columns].itertuples(index=False, name=None))

    sample_strata = set(sample[strata_columns].itertuples(index=False, name=None))

    missing_strata = population_strata - sample_strata

    if missing_strata:
        formatted_strata = "\n".join(
            f" - {stratum}" for stratum in sorted(missing_strata, key=lambda item: tuple(map(str, item)))
        )

        raise ExternalDataError(
            "External sampling data do not provides representation in every stratum"
            " There are missing following stratum:\n"
            f"{formatted_strata}"
        )
    logger.info("Positve validation external sample in terms of stratum representation and data quality.")


# ---------------------------
# New sampling functions
# ---------------------------


def calculate_stratum_sample_sizes(
    frame: pd.DataFrame,
    strata_columns: list[str],
    size_by_stratum: dict[str, float],
    mssis: int = 20,
) -> pd.DataFrame:
    """Calculate sample size for each stratum (every combibation of strata_columns).

    Args:
        frame: Sampling frame containing the stratification columns.
        strata_columns: Columns whose value combinations define strata. The first column selects the configured sampling
            rate; remaining columns only subdivide the population.
        size_by_stratum: Sampling rates keyed by string values from the first stratification column.
        mssis: Minimum sample size. Strata with populations no greater than this value use full enumeration; larger
            strata receive at least this many sampled units.

    Returns:
        One row per stratum with ``population_size``, ``sampling_rate``, ``full_enumeration``, and ``sample_size``.

    Raises:
        IndexError: If ``strata_columns`` is empty.
        KeyError: If a stratification column is missing.
        SamplingConfigError: If configured rate keys do not exactly match values observed in the first stratification
            column.
        ValueError: If a configured rate cannot be converted to ``float``.

    Side Effects:
        Logs the calculated allocation, including columns named ``Rodzaj_budynku`` and ``co_source``.

    Note:
        The final logging statement assumes that ``Rodzaj_budynku`` and ``co_source`` exist in the allocation. Verify
        that these names are guaranteed by every supported configuration.
    """
    first_strata_column = strata_columns[0]

    grouped = (
        frame.groupby(
            strata_columns,
            dropna=False,
            sort=False,
        )
        .size()
        .to_frame(name="population_size")
        .reset_index()
    )

    normalized_rates = {str(key): float(value) for key, value in size_by_stratum.items()}

    grouped["_rate_key"] = grouped[first_strata_column].astype(str)

    configured_values = set(size_by_stratum)
    frame_values = set(grouped["_rate_key"].unique())

    missing_rates = frame_values - configured_values

    if missing_rates:
        raise SamplingConfigError(
            "In configuration 'size_by_stratum' there is no fraction of population "
            f"for given variable values "
            f"{first_strata_column!r}: "
            f"{sorted(missing_rates)}"
        )

    unused_rates = configured_values - frame_values

    if unused_rates:
        raise SamplingConfigError(
            "Configuration 'size_by_stratum' has values, "
            f"which are not present in {first_strata_column!r}: "
            f"{sorted(unused_rates)}"
        )

    grouped["sampling_rate"] = grouped["_rate_key"].map(normalized_rates).astype(float)

    grouped["full_enumeration"] = grouped["population_size"] <= mssis

    calculated_sample_size = np.ceil(grouped["population_size"] * grouped["sampling_rate"]).astype(int)

    # There are 3 situations:
    #   1) Calculated sample size < mssis in strata ->
    #       take all strata and based on full_enumeration and
    #       skip sampling phase in sampling function
    #   2) Calculated sample size < mssis and population size is > mssis ->
    #       sample size is mssis and no sampling skip
    # )  3) Calculated sample size > mssis ->
    #       keep sample size and no sampling skip
    grouped["sample_size"] = np.where(grouped["full_enumeration"], grouped["population_size"], calculated_sample_size)
    mask = ~grouped["full_enumeration"] & (grouped["sample_size"] < mssis)
    grouped["sample_size"] = np.where(mask, mssis, grouped["sample_size"])

    logger.info("Stratum sizes have been calculated.")
    logger.info("Final sample size for each stratum: ")
    logger.info(grouped[["Rodzaj_budynku", "co_source", "sample_size"]])
    return grouped.drop(columns=["_rate_key"])


def draw_stratified_lpm_sample(
    frame: pd.DataFrame,
    sampling_config: SamplingConfig,
) -> pd.DataFrame:
    """Draw an independent local pivotal method sample within each stratum.

    Args:
        frame: Population sampling frame.
        sampling_config: Sampling columns, allocation rates, method, minimum size, and random seed.

    Returns:
        Selected rows with inclusion probability ``prob``, inverse-probability ``sampling_weight``, and
        ``sampling_method``. Small strata returned by full enumeration receive probabilities and weights equal to 1.

    Raises:
        KeyError: If the configured method is not ``lpm1`` or ``lpm2``, a required column is missing, or an allocation
            cannot be found for a stratum.
        SamplingDataError: If validation fails or no stratum contributes records.
        SamplingConfigError: If stratum allocation rates do not match the sampling frame.
        ValueError: If delegated LPM or probability calculations reject the input values.

    Side Effects:
        Logs validation and stratum-allocation information through delegated functions.
    """

    validate_sampling_frame(frame, sampling_config)

    # not sure where should put allowed methods
    allowed_methods = {
        "lpm1": lpm1,
        "lpm2": lpm2,
    }

    method_name = sampling_config.method
    sampling_function = allowed_methods[method_name]

    latitude_column = sampling_config.latitude_column
    longitude_column = sampling_config.longitude_column
    pps_column = sampling_config.pps_column
    strata_columns = sampling_config.strata_col

    allocation = calculate_stratum_sample_sizes(
        frame=frame,
        strata_columns=strata_columns,
        size_by_stratum=sampling_config.size_by_stratum,
        mssis=sampling_config.MSSiS,
    )

    rng = np.random.default_rng(sampling_config.lpm_seed)

    sampled_parts: list[pd.DataFrame] = []

    allocation_lookup = allocation.set_index(strata_columns)

    grouped_frame = frame.groupby(
        strata_columns,
        dropna=False,
        sort=False,
    )

    for stratum_values, stratum_frame in grouped_frame:
        if not isinstance(stratum_values, tuple):
            stratum_values = (stratum_values,)

        stratum_details = allocation_lookup.loc[stratum_values]

        stratum_sample_size = int(stratum_details["sample_size"])

        full_enumeration = bool(stratum_details["full_enumeration"])

        stratum_frame = stratum_frame.copy()

        if full_enumeration:
            selected = stratum_frame.copy()
            selected["prob"] = 1.0
            selected["sampling_weight"] = 1.0
            selected["sampling_method"] = "full_enumeration"
            sampled_parts.append(selected)
            continue

        sizes = stratum_frame[pps_column].to_numpy(dtype=float)

        pi, _ = pi_from_size(sizes, n=stratum_sample_size)

        xyz = unit_sphere_xyz(
            stratum_frame[latitude_column],
            stratum_frame[longitude_column],
        )

        selected_positions = sampling_function(pi, xyz, rng=rng)

        selected = stratum_frame.iloc[selected_positions].copy()
        selected["prob"] = pi[selected_positions]
        selected["sampling_weight"] = 1.0 / selected["prob"]
        selected["sampling_method"] = method_name

        sampled_parts.append(selected)

    if not sampled_parts:
        raise SamplingDataError("Not one stratum has sampled records.")

    sample = pd.concat(sampled_parts, ignore_index=True)

    return sample


def load_external_sample(frame: pd.DataFrame, sampling_config: SamplingConfig, path: str) -> pd.DataFrame:
    """Load and validate externally supplied sample positions and inclusion probabilities.

    Args:
        frame: Population frame from which rows are selected by position.
        sampling_config: External file name, row-position column, probability column, and stratification columns.
        path: Directory containing the configured external sample file.

    Returns:
        Rows selected from ``frame`` with ``prob``, inverse-probability ``sampling_weight``, and an
        ``external_sample`` method label.

    Raises:
        FileNotFoundError: If the configured external sample file does not exist.
        ExternalDataError: If required columns are missing; the file is empty; row positions are missing, duplicated,
            non-integral, or outside the frame; probabilities are missing, non-numeric, or outside ``(0, 1]``; or a
            population stratum has no sampled row.
        Exception: Propagates CSV parsing errors raised by pandas.

    Note:
        Duplicate row positions are rejected even though a nearby code comment discusses sampling with replacement.
        Verify whether external samples are intended to support repeated selections.
    """

    sample_path = Path(path) / sampling_config.external_sample_file

    if not sample_path.is_file():
        raise FileNotFoundError(f"External test mode enabled, but there is no file in:{sample_path.resolve()}")

    external_sample = pd.read_csv(sample_path)
    external_id_column = sampling_config.row_ind
    external_pi_column = sampling_config.external_pi_column

    missing_columns = {external_id_column, external_pi_column} - set(external_sample.columns)

    if missing_columns:
        raise ExternalDataError(f"External sample is missing required columns: {sorted(missing_columns)}")

    if external_sample.empty:
        raise ExternalDataError(f"File {sample_path} is empty.")

    external_row_ids = pd.to_numeric(external_sample[external_id_column], errors="coerce")

    if external_row_ids.isna().any():
        raise ExternalDataError("External file has missing data.")

    # overall duplicated id should not be treated as mistake
    # due to sampling with replace
    # so it should be warning with option for continue
    # but due to gui i'm not sure all implication of use input function
    # another option is display warning about non unique value
    if external_row_ids.duplicated().any():
        duplicated_ids = (
            external_sample.loc[
                external_row_ids.duplicated(),
                external_id_column,
            ]
            .head(10)
            .tolist()
        )

        raise ExternalDataError(f"External sampling data has duplicated id valuesExamples: {duplicated_ids}")

    if (external_row_ids < 0).any() or (external_row_ids >= len(frame)).any():
        raise ExternalDataError(
            "External file has row index below zero or greater than number of rows in sampling frame."
        )

    if not np.equal(external_row_ids, np.floor(external_row_ids)).all():
        raise ExternalDataError(f"Column {external_id_column!r} must contain integer row position")
    pi = pd.to_numeric(
        external_sample[external_pi_column],
        errors="coerce",
    )

    if pi.isna().any():
        raise ExternalDataError(f"Column {external_pi_column!r} has non numeric value or missing data.")

    if not pi.between(0, 1, inclusive="right").all() or (pi <= 0).any():
        raise ExternalDataError(f"Value of {external_pi_column!r} must be beetwen (0,1]")

    sample = frame.iloc[external_row_ids.to_numpy()].copy()

    validate_strata_representation(frame=frame, sample=sample, strata_columns=sampling_config.strata_col)
    sample["prob"] = pi.to_numpy()

    sample["sampling_weight"] = 1.0 / sample["prob"]
    sample["sampling_method"] = "external_sample"

    return sample


def get_sample(frame: pd.DataFrame, config: SamplingConfig, path: str) -> pd.DataFrame:
    """Select a sample using an external file or stratified LPM sampling.

    Args:
        frame: Population sampling frame.
        config: Sampling configuration controlling the selected workflow.
        path: Directory used to locate an external sample file.

    Returns:
        Sample produced by ``load_external_sample`` when external sampling is enabled; otherwise, the stratified LPM
        sample produced by ``draw_stratified_lpm_sample``.

    Raises:
        Exception: Propagates validation, configuration, file-reading, and sampling errors from the selected workflow.
    """
    sampling_config = config

    if sampling_config.use_external_sample:
        return load_external_sample(frame=frame, sampling_config=sampling_config, path=path)

    return draw_stratified_lpm_sample(
        frame=frame,
        sampling_config=sampling_config,
    )
