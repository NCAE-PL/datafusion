"""Sample from sampling frame and assign surveyors to inventory.

Sampling is based on stratum (co_source and building_type), pps, and local pivotal method. There is also
possibility to skip sampling procedure and load external sample, which requires the fulfillment of certain
assumptions about strata representation.
"""

from __future__ import annotations

import logging
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import ColumnsConfig, PostprocessingConfig
from datafusion.constants import TABLE_BUILDING_INVENTORY, TABLE_OPERAT_LOSOWANIA, TABLE_SAMPLED_BUILDINGS
from datafusion.postprocessing.helpers.helpers_sampling_miasta import (
    FilterContext,
    add_latent_area,
    apply_filters,
    fill_power_columns,
)
from datafusion.postprocessing.helpers.sampling_algorithms import get_sample
from datafusion.utils.crud import load_dataframe_from_db, save_dataframe_to_db
from datafusion.utils.validation import require_columns

_logger = logging.getLogger(__name__)


# ---------------------------
# Inventory + reports
# ---------------------------


def make_inventory_df(sample_frame: pd.DataFrame, config: PostprocessingConfig, columns: ColumnsConfig) -> pd.DataFrame:
    """Create inventory dataframe.

    The main difference is the absence of duplicates compared to sampled data, because one building need be
    evaluated only once in current procedure.

    Args:
        sample_frame: dataframe with sampled building.
        config: PostprocessingConfig instance which control new column names for specific inventory dataframe.
        columns: ColumnsConfig instance, which is responsible for variety general purpose column names.

    Returns:
        Dataframe with buildings that will be subject to an visual inventory.
    """
    if sample_frame.empty:
        _logger.warning("make_inventory_df: sample_frame is empty.")
        keep_columns = [
            columns.merged_id,
            columns.street,
            columns.house_no,
            columns.geom_wkt,
            columns.funk_ogolna,
        ]
        keep_columns = [c for c in keep_columns if c]
        return pd.DataFrame(columns=keep_columns)

    keep_columns = [
        columns.merged_id,
        columns.street,
        columns.house_no,
        columns.geom_wkt,
        columns.funk_ogolna,
    ]

    require_columns(
        sample_frame,
        [columns.merged_id],
        context="make_inventory_df(merged_id)",
    )

    dataframe = sample_frame.copy().dropna(subset=[columns.merged_id])

    area_column = columns.pow_uzytkowa
    if area_column and area_column in dataframe.columns:
        dataframe = dataframe.sort_values([columns.merged_id, area_column], ascending=[True, False])
    else:
        dataframe = dataframe.sort_values([columns.merged_id])

    dataframe = dataframe.drop_duplicates(subset=[columns.merged_id], keep="first")
    dataframe = dataframe.loc[:, [c for c in keep_columns if c in dataframe.columns]].copy()

    for new_column in config.output.add_empty_inventory_cols:
        if new_column not in dataframe.columns:
            dataframe[new_column] = pd.NA
    return dataframe


def assign_surveyors_by_street(
    inventory_frame: pd.DataFrame, config: PostprocessingConfig, columns: ColumnsConfig
) -> pd.DataFrame:
    """Assign surveyors round-robin within each street.

    It is easier to take inventory of building on the same street than jumping all over the city. Round-robin
    ensures even distribution of tasks between surveyors.

    Args:
        inventory_frame: Template inventory dataframe.
        config: PostprocessingConfig instance which control number of surveyors.
        columns: ColumnsConfig instance, which is responsible for variety general purpose column names.

    Returns:
        Dataframe with buildings that will be subject to an visual inventory and assignment of tasks.
    """
    if inventory_frame.empty:
        _logger.warning("assign_surveyors_by_street: inventory_frame is empty.")
        return inventory_frame.copy()

    street_column = columns.street
    require_columns(inventory_frame, [street_column], context="assign_surveyors_by_street")

    inventory_assignment = config.inventory_assignment
    num_surveyors = int(inventory_assignment.num_surveyors)
    label_prefix = str(inventory_assignment.label_prefix)
    start_label = int(inventory_assignment.start_label)
    labels = [f"{label_prefix}{i}" for i in range(start_label, start_label + num_surveyors)]
    output = inventory_frame.copy()
    output["__row_index_within_street"] = output.groupby(street_column).cumcount()
    output["przydzial"] = output["__row_index_within_street"].map(lambda k: labels[k % num_surveyors])
    output = output.drop(columns="__row_index_within_street")
    return output


# Not used in current pipeline
def summarize_sample_by_kind(
    sample_frame: pd.DataFrame,
    kind_col: str = "Rodzaj_budynku",
    weight_col: str = "latent_area",
) -> pd.DataFrame:
    """Summary by building kind in the sample.

    Args:
        sample_frame: sample dataframe.
        kind_col: column name which contain information about building_type.
        weight_col: variable which will by summarized.

    Returns:
        Dataframe with summary statistics.

    """
    if sample_frame.empty:
        return pd.DataFrame(columns=[kind_col, "n", "w_sum", "w_share"])

    require_columns(
        sample_frame,
        [kind_col, weight_col],
        context="summarize_sample_by_kind",
    )

    grouped = (
        sample_frame.groupby(kind_col, dropna=False).agg(n=(kind_col, "size"), w_sum=(weight_col, "sum")).reset_index()
    )
    total_weight = grouped["w_sum"].sum()
    grouped["w_share"] = (grouped["w_sum"] / total_weight) if total_weight else 0.0
    return grouped.sort_values(["w_share", "w_sum", "n"], ascending=False, ignore_index=True)


# in lpm sampling there is no sense to check balance quality
# not sure we should keep that for future, if (probably not) cube method will be implemented
# for simplicity library should be removed
def balance_quality(
    pop_df: pd.DataFrame,
    sample_df: pd.DataFrame,
    marginal_strata: list[str],
    aux_vars: list[str],
    weight_col: str = "latent_area",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute balance quality of the sample.

    For each categorical marginal (each level): ratio = sum_w(sample, level) / sum_w(pop, level). For each
    numeric aux var: ratio = sum(sample w*x) / sum(pop w*x).

    Args:
        pop_df: Population dataframe.
        sample_df: Sample dataframe.
        marginal_strata: Categorical columns for marginal balance.
        aux_vars: Numeric auxiliary columns for balance.
        weight_col: Name of the weight column.

    Returns:
        Tuple with marginal balance dataframe and auxiliary balance dataframe.
    """
    if pop_df.empty or sample_df.empty:
        _logger.warning(
            "balance_quality: pop_df or sample_df is empty (pop=%d, sample=%d).",
            len(pop_df),
            len(sample_df),
        )

    if not pop_df.empty:
        require_columns(
            pop_df,
            [weight_col] + list(marginal_strata) + list(aux_vars),
            context="balance_quality(pop_df)",
        )
    if not sample_df.empty:
        require_columns(
            sample_df,
            [weight_col] + list(marginal_strata) + list(aux_vars),
            context="balance_quality(sample_df)",
        )

    marginal_rows = []
    for variable in marginal_strata or []:
        pop = pop_df.groupby(variable, dropna=False)[weight_col].sum().rename("pop_w")
        smp = sample_df.groupby(variable, dropna=False)[weight_col].sum().rename("sample_w")
        both = pd.concat([pop, smp], axis=1).fillna(0.0).reset_index()
        both["variable"] = variable
        both["ratio"] = both.apply(
            lambda r: (r["sample_w"] / r["pop_w"]) if r["pop_w"] else np.nan,
            axis=1,
        )
        both = both.rename(columns={variable: "level"})
        marginal_rows.append(both[["variable", "level", "pop_w", "sample_w", "ratio"]])
    df_marginal = (
        pd.concat(marginal_rows, ignore_index=True)
        if marginal_rows
        else pd.DataFrame(columns=["variable", "level", "pop_w", "sample_w", "ratio"])
    )

    aux_rows = []
    for variable in aux_vars or []:
        pop_wx = float((pop_df.get(variable, pd.Series(0.0)) * pop_df[weight_col]).sum(skipna=True))
        smp_wx = float((sample_df.get(variable, pd.Series(0.0)) * sample_df[weight_col]).sum(skipna=True))
        ratio = (smp_wx / pop_wx) if pop_wx not in (0.0, None) and pd.notna(pop_wx) else np.nan
        aux_rows.append(
            {
                "variable": variable,
                "pop_wx": pop_wx,
                "sample_wx": smp_wx,
                "ratio": ratio,
            }
        )
    df_aux = pd.DataFrame(aux_rows, columns=["variable", "pop_wx", "sample_wx", "ratio"])
    return df_marginal, df_aux


# ---------------------------
# Orchestration
# ---------------------------


def run_sampling_miasta(
    base_directory: Path,
    engine: Engine,
    config: PostprocessingConfig,
    input_dir: Path,
) -> None:
    """Run sampling from sampling frame.

    Data are saved to dataframe and as xlsx file for visual inventory procedure.

    Args:
        base_directory: Path, Base directory with city-specific inputs/outputs.
        engine: SQLAlchemy engine for database connection.
        config: PostprocessingConfig instance, which control column names and specific sampling parameters.
        input_dir: Used if use_external_sample is set to True in sampling pipeline.

    Raises:
        ValueError: If the input parameters are invalid.
        RuntimeError: If the sampling pipeline cannot be executed.
    """
    _logger.info("Starting sampling_miasta part.")
    try:
        columns = config.columns
        sampling_config = config.sampling

        sampling_frame = load_dataframe_from_db(engine, TABLE_OPERAT_LOSOWANIA)
        _logger.info("Number of lines in the input file: %d", len(sampling_frame))

        sampling_frame = apply_filters(
            sampling_frame,
            config,
            columns,
            context=FilterContext.SAMPLING,
        )
        _logger.info("Number of rows after filters: %d", len(sampling_frame))

        if sampling_frame.empty:
            raise RuntimeError("run_sampling_miasta: no rows left after applying filters – aborting.")

        sampling_frame = fill_power_columns(sampling_frame, columns)
        sampling_frame = add_latent_area(sampling_frame, columns)

        sampled_frame = get_sample(frame=sampling_frame, config=sampling_config, path=input_dir)

        inventory_frame = make_inventory_df(sampled_frame.copy(), config, columns)
        inventory_frame = assign_surveyors_by_street(inventory_frame, config, columns)
        save_dataframe_to_db(engine, inventory_frame, TABLE_BUILDING_INVENTORY)
        save_dataframe_to_db(engine, sampled_frame, TABLE_SAMPLED_BUILDINGS)
        base_directory.mkdir(parents=True, exist_ok=True)
        inventory_frame.to_excel(base_directory / "inwentaryzacja.xlsx", index=False, engine="openpyxl")
        sampled_frame.to_excel(base_directory / "wylosowane.xlsx", index=False, engine="openpyxl")

        _logger.info("Saved inwentaryzacja")
        _logger.info("Saved wylosowane")
        _logger.info("Ended part of sampling_miasta.")

    except (ValueError, RuntimeError) as e:
        _logger.error(f"Expected error in sampling pipeline: {e}")
        raise
    except Exception:
        _logger.exception("Unexpected pipeline failure")
        traceback.print_exc()
        raise
