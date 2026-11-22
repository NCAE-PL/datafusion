"""
A module containing helper functions for sample creation, as well as currently unused implementations of
sampling-related algorithms
"""

import logging
from enum import Enum

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from datafusion.configs.postprocessing_config import ColumnsConfig, PostprocessingConfig
from datafusion.utils.validation import require_columns

logger = logging.getLogger(__name__)

# I moved all (worthed) function from r_sampling here
# r_sampling i have changed name to sampling_algorithms
# and it has all new function
# here are some functions, which can be removed
# mostly related to wrong implemention of cube method

# ---------------------------
# Preprocessing helpers
# ---------------------------


class FilterContext(Enum):
    """Identify whether filters are applied to population or sampling data."""

    POPULATION = "population"
    SAMPLING = "sampling"


def apply_filters(
    dataframe: pd.DataFrame,
    config: PostprocessingConfig,
    columns: ColumnsConfig,
    context: FilterContext = FilterContext.POPULATION,
) -> pd.DataFrame:
    """Apply configured status, inventory, and required-value filters.

    Args:
        dataframe: Records to filter.
        config: Postprocessing configuration containing filter rules.
        columns: Configured status and inventory-flag column names.
        context: Filtering stage. Required non-null fields are enforced only for ``FilterContext.SAMPLING``.

    Returns:
        A filtered copy. Missing optional filter columns are ignored, and an empty input produces an empty copy.

    Side Effects:
        Logs warnings when the input is empty or all rows are removed.
    """
    if dataframe.empty:
        logger.warning("apply_filters: input dataframe is empty – nothing to filter.")
        return dataframe.copy()

    status_column = columns.status
    inventory_flag_column = columns.inwentaryzacja_flag

    mask = pd.Series(True, index=dataframe.index)

    filters_config = config.filters
    drop_status = set(filters_config.drop_if_status_in)
    if status_column in dataframe.columns and drop_status:
        mask &= ~dataframe[status_column].isin(drop_status)

    drop_inventory = set(filters_config.drop_if_inwentaryzacja_in)
    if inventory_flag_column in dataframe.columns and drop_inventory:
        mask &= ~dataframe[inventory_flag_column].isin(drop_inventory)

    if context == FilterContext.SAMPLING:
        for column_name in filters_config.require_non_null:
            if column_name in dataframe.columns:
                mask &= dataframe[column_name].notna() & (dataframe[column_name].astype(str).str.strip().str.len() > 0)

    filtered = dataframe.loc[mask].copy()
    if filtered.empty:
        logger.warning("apply_filters: all rows were filtered out – resulting dataframe is empty.")
    return filtered


def fill_power_columns(dataframe: pd.DataFrame, columns: ColumnsConfig) -> pd.DataFrame:
    """Fill missing or zero usable area values from footprint area.

    Args:
        dataframe: Building records to update.
        columns: Configuration identifying usable-area and footprint-area columns.

    Returns:
        A copy in which missing or zero usable area is replaced with footprint area.

    Raises:
        KeyError: If either configured area column is missing.

    Side Effects:
        Logs a warning for an empty input.
    """
    if dataframe.empty:
        logger.warning("fill_power_columns: input dataframe is empty.")
        return dataframe.copy()

    usable_area_column = columns.pow_uzytkowa
    footprint_area_column = columns.pow_obrysu

    require_columns(
        dataframe,
        [usable_area_column, footprint_area_column],
        context="fill_power_columns",
    )

    output = dataframe.copy()
    output[usable_area_column] = np.where(
        output[usable_area_column].isna(),
        output[footprint_area_column],
        output[usable_area_column],
    )
    output[usable_area_column] = np.where(
        output[usable_area_column].eq(0),
        output[footprint_area_column],
        output[usable_area_column],
    )
    return output


# latent area and strata label are defined and used again in
# estimation_a (and b) script
# add_strata_label is curently not used in sampling
# because i created own stratification function
# so add_strata_label can be removed if is not used somewhere else
# add_latent_area i left, but it is highly probable
# # that it can be removed
def add_strata_label(dataframe: pd.DataFrame, columns: ColumnsConfig) -> pd.DataFrame:
    """Create a composite building-type and central-heating stratum label.

    Args:
        dataframe: Building records to label.
        columns: Configuration identifying building-type and central-heating columns.

    Returns:
        A copy with a ``strata`` column formed by joining string representations of the two configured values with a
        space.

    Raises:
        KeyError: If either source column is missing.

    Side Effects:
        Logs a warning for an empty input.
    """
    if dataframe.empty:
        logger.warning("add_strata_label: input dataframe is empty.")
        return dataframe.copy()

    building_type_column = columns.rodzaj_budynku
    central_heating_column = columns.centralne

    require_columns(
        dataframe,
        [building_type_column, central_heating_column],
        context="add_strata_label",
    )

    output = dataframe.copy()
    output["strata"] = output[building_type_column].astype(str) + " " + output[central_heating_column].astype(str)
    return output


def add_latent_area(dataframe: pd.DataFrame, columns: ColumnsConfig) -> pd.DataFrame:
    """
    Calculate latent area from usable area and an optional weight as
    pow_uzytkowa_m2 * weight (or pow_uzytkowa_m2 if weight NA).

    Args:
        dataframe: Building records to enrich.
        columns: Configuration identifying usable-area and weight columns.

    Returns:
        A copy with ``latent_area`` equal to usable area when weight is missing, and usable area multiplied by weight
        otherwise.

    Raises:
        KeyError: If a required source column is missing.

    Side Effects:
        Logs a warning for an empty input.
    """
    if dataframe.empty:
        logger.warning("add_latent_area: input dataframe is empty.")
        return dataframe.copy()

    usable_area_column = columns.pow_uzytkowa
    weight_column = columns.weight

    require_columns(
        dataframe,
        [usable_area_column, weight_column],
        context="add_latent_area",
    )

    output = dataframe.copy()
    output["latent_area"] = np.where(
        output[weight_column].isna(),
        output[usable_area_column],
        output[usable_area_column] * output[weight_column],
    )
    return output


# ---------------------------
# PPS
# ---------------------------


# pps is uncluded in lpm_sampling library
# function below is not used anywhere
# and no sure where was used
# can remain
# actually all not used function could go to special script "unused" or "future_features"
def inclusion_probabilities_certainty(size_measure, sample_size, eps: float = 1e-12):
    """
    Compute inclusion probabilities for probability-proportional-to-size (PPS) sampling
    with automatic detection of certainty units.

    Args:
        size_measure: Population size measures converted to a floating NumPy array.
        sample_size: Target sample size, rounded to the nearest integer.
        eps: Tolerance used to classify preliminary probabilities as certainty selections.

    Returns:
        Inclusion probabilities. Non-positive sample size or total size produces an all-zero array.

    Note:
        Negative size measures are not rejected. Verify whether callers guarantee non-negative values before using this
        helper.

    """
    size_measure = np.asarray(size_measure, float)
    sample_size = int(round(sample_size))
    if sample_size <= 0 or size_measure.sum() <= 0:
        return np.zeros_like(size_measure)
    inclusion_probs = np.zeros_like(size_measure, float)
    indices = np.arange(len(size_measure))
    working_weights = size_measure.copy()
    remaining_sample_size = sample_size
    remaining_indices = indices
    while remaining_sample_size > 0 and working_weights.sum() > 0 and len(remaining_indices) > 0:
        probabilities = remaining_sample_size * working_weights / working_weights.sum()
        certainty_mask = probabilities >= 1 - eps
        if certainty_mask.any():
            inclusion_probs[remaining_indices[certainty_mask]] = 1.0
            remaining_sample_size -= certainty_mask.sum()
            keep_mask = ~certainty_mask
            remaining_indices = remaining_indices[keep_mask]
            working_weights = working_weights[keep_mask]
        else:
            inclusion_probs[remaining_indices] = probabilities
            remaining_sample_size = 0
    return inclusion_probs


# use only with cube method
# can be removed
def pps_multiway(
    data: pd.DataFrame,
    strata_col: str,
    multiway_cols: list[str],
    size_variable: str,
    size_by_stratum: dict[str, float] | None = None,
    size_vector: list[float] | None = None,
) -> pd.DataFrame:
    """
    Compute PPS inclusion probabilities within strata and multiway sub-strata.
    Each stratum is allocated a sampling fraction, and each multiway subgroup
    receives a ceiling-based sample size, similar to R’s PPS multiway allocation.

    Args:
        data : Input dataset.
        strata_col : column defining strata.
        multiway_cols : columns defining multiway sub-strata.
        size_variable : size measure variable used for PPS.
        size_by_stratum : optional mapping of stratum → sampling fraction.
        size_vector : optional fractions aligned with sorted strata.

    Returns:
        Population rows with a ``multiway`` subgroup label and ``prob`` inclusion probability. Empty input is returned
        as a copy.

    Raises:
        KeyError: If a required column is missing or a stratum has no entry in ``size_by_stratum``.
        ValueError: If neither valid ``size_by_stratum`` nor a correctly sized ``size_vector`` is supplied.

    Side Effects:
        Logs warnings for empty input or when no strata are processed.

    Note:
        ``size_by_stratum.get`` assigns an unconfigured stratum a fraction of zero instead of raising an error. Verify
        whether silently excluding such strata is intended.
    """
    if data.empty:
        logger.warning("pps_multiway: input data is empty – returning empty dataframe.")
        return data.copy()

    require_columns(
        data,
        [strata_col, size_variable] + list(multiway_cols),
        context="pps_multiway",
    )

    parts: list[pd.DataFrame] = []

    strata_values = data[strata_col].astype(str).fillna("").unique().tolist()
    if size_by_stratum:

        def get_size(s):
            return float(size_by_stratum.get(str(s), 0.0))
    else:
        strata_values_sorted = sorted(strata_values)
        if size_vector is None or len(size_vector) != len(strata_values_sorted):
            raise ValueError("Provide size_by_stratum or size_vector matching alphabetical strata.")
        size_map = {level: float(size_vector[i]) for i, level in enumerate(strata_values_sorted)}

        def get_size(s):
            return size_map[str(s)]

    for level, group in data.groupby(strata_col, dropna=False):
        fraction = get_size(level)
        temp = group.copy()
        temp["multiway"] = temp[multiway_cols].astype(str).agg("_".join, axis=1)

        if fraction <= 0:
            temp["prob"] = 0.0
            parts.append(temp)
            continue

        subgroups = [(multiway_value, sub.copy()) for multiway_value, sub in temp.groupby("multiway", dropna=False)]
        subgroup_sizes = np.array([len(subgroup[1]) for subgroup in subgroups], dtype=float)

        base_sample_sizes = np.ceil(subgroup_sizes * fraction).astype(int)

        for (_, sub), sample_size in zip(subgroups, base_sample_sizes.tolist()):
            inclusion_probs = inclusion_probabilities(sub[size_variable].to_numpy(), int(sample_size))
            sub["prob"] = inclusion_probs
            parts.append(sub)

    if not parts:
        logger.warning("pps_multiway: no strata processed – returning empty dataframe with original columns.")
        return data.copy()

    return pd.concat(parts, ignore_index=True)


# used only in _local_pivotal, if _local_pivotal will be removed than
# _nearest_neighbor_pairs and _standardize_cols can be also removed
def _standardize_cols(feature_matrix: np.ndarray, eps: float = 1e-12) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Standarize column values."""
    mean_vector = feature_matrix.mean(axis=0, keepdims=True)
    centered = feature_matrix - mean_vector
    norm_vector = np.linalg.norm(centered, axis=0, keepdims=True)
    norm_vector = np.where(norm_vector < eps, 1.0, norm_vector)
    return centered / norm_vector, mean_vector, norm_vector


# probably still in angle distance
# need additional function which translate lon and lat into meters
def _nearest_neighbor_pairs(feature_matrix_standardized: np.ndarray, rng: np.random.Generator) -> list[tuple[int, int]]:
    """
    Form nearest-neighbor index pairs based on Euclidean distance, using a
    randomized order to initiate pairing.

    Args:
        feature_matrix_standardized : matrix of feature vectors.
        rng : random generator for shuffling.

    Returns:
        pairs of indices
    """
    n = feature_matrix_standardized.shape[0]
    remaining = list(range(n))
    rng.shuffle(remaining)
    pairs: list[tuple[int, int]] = []
    while len(remaining) > 1:
        i = remaining.pop()
        xi = feature_matrix_standardized[i]
        rest = np.array(remaining)
        d2 = ((feature_matrix_standardized[rest] - xi) ** 2).sum(axis=1)
        j_idx = int(rest[np.argmin(d2)])
        remaining.remove(j_idx)
        pairs.append((i, j_idx))
    if remaining:
        pairs.append((remaining[0], remaining[0]))
    return pairs


# wrong implementation of lpm - should stay if in future we make own implementation of lpm
def _local_pivotal(feature_matrix: np.ndarray, pik: np.ndarray, seed: int, max_passes: int = 1) -> np.ndarray:
    """
    Apply the local pivotal method to convert inclusion probabilities into a
    balanced zero–one sample, using nearest-neighbor pairing and randomized
    resolution of fractional probabilities.

    Args:
        feature_matrix : feature matrix used to guide local pairing.
        pik : initial inclusion probabilities.
        seed : seed for randomization.
        max_passes : number of full pairing passes over the data.

    Returns:
        final 0/1 selection vector produced by the pivotal algorithm.
    """
    rng = np.random.default_rng(seed)
    feature_matrix_standardized, _, _ = _standardize_cols(feature_matrix)
    p = pik.astype(float).copy()
    for _ in range(max_passes):
        for i, j in _nearest_neighbor_pairs(feature_matrix_standardized, rng):
            if i == j:
                p[i] = 1.0 if rng.random() < p[i] else 0.0
                continue
            s = p[i] + p[j]
            u = rng.random()
            if u < p[i] / s:
                p[i] = 1.0
                p[j] = s - 1.0
            else:
                p[i] = s - 1.0
                p[j] = 1.0
            p[i] = 1.0 if p[i] >= 1.0 else (0.0 if p[i] <= 0.0 else p[i])
            p[j] = 1.0 if p[j] >= 1.0 else (0.0 if p[j] <= 0.0 else p[j])
    fractional_mask = (p > 0) & (p < 1)
    p[fractional_mask] = (np.random.default_rng(seed + 1).random(fractional_mask.sum()) < p[fractional_mask]).astype(
        float
    )
    return p


EPS = 1e-11


# not used in current pipeline but should stay for 100%
def inclusion_probabilities(size_measures: NDArray[np.floating], sample_size: int) -> NDArray[np.floating]:
    """
    Compute first-order inclusion probabilities for PPS sampling.

    This is a Python port of R's sampling::inclusion_probabilities function.
    Uses Chao (1982) algorithm for probability proportional to size sampling.

    Args:
        size_measures: Vector of positive numbers (size measures).
        sample_size: Sample size.

    Returns:
        Vector of inclusion probabilities where sum equals sample_size.

    Side Effects:
        Logs warnings when zero or negative size measures are present; negative values are replaced with zero.

    Note:
        The function does not validate ``sample_size`` against the number of units or reject a negative value. Verify
        whether callers guarantee a feasible non-negative sample size.
    """
    size_measures = np.asarray(size_measures, dtype=float)
    if size_measures.size == 0:
        return np.array([])

    n_zero = np.sum(size_measures == 0)
    if n_zero > 0:
        logger.warning("There are %d zero values in the initial vector a", n_zero)

    n_negative = np.sum(size_measures < 0)
    if n_negative > 0:
        logger.warning("There are %d negative value(s) shifted to zero", n_negative)
        size_measures = np.where(size_measures < 0, 0.0, size_measures)

    if np.all(size_measures == 0):
        return np.zeros_like(size_measures)

    pik_initial = sample_size * size_measures / np.sum(size_measures)

    if np.all(pik_initial == 0):
        return pik_initial

    positive_mask = pik_initial > 0
    pik = pik_initial[positive_mask].copy()

    certainty_mask = pik >= 1
    n_certainty = np.sum(certainty_mask)

    if n_certainty > 0:
        while True:
            non_certainty_mask = ~certainty_mask
            if np.sum(non_certainty_mask) == 0:
                break

            normalized = pik[non_certainty_mask]
            normalized = normalized / np.sum(normalized)
            pik[non_certainty_mask] = (sample_size - n_certainty) * normalized
            pik[certainty_mask] = 1.0

            certainty_mask = pik >= (1 - EPS)
            new_n_certainty = np.sum(certainty_mask)

            if new_n_certainty == n_certainty:
                break
            n_certainty = new_n_certainty

        pik_initial[positive_mask] = pik

    return pik_initial
