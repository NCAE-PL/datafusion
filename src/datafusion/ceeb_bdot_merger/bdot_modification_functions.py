"""Pipeline orchestration for BDOT modification.

This module composes lower-level helpers into the `BdotModificationPipeline`
class used by `MergeReader`. It processes and merges building data from BDOT
(Baza Danych Obiektów Topograficznych - Database of Topographic Objects).
It includes functionality for:

- Geometry processing and coordinate transformations
- H3 spatial indexing for buildings
- Multi-criteria evaluation using synthetic indices
- Building merging based on address and proximity
- Heat network connectivity analysis

Coordinate System Assumptions:
    - Input geometries are expected in EPSG:2180 (Polish national grid)
    - H3 indexing requires transformation to EPSG:4326 (WGS84 lat/lon)
    - Distance calculations assume EPSG:2180 units (meters)

Key Pipeline:
    1. Data cleaning (simple_bdot_clean)
    2. H3 spatial indexing (add_h3)
    3. Evaluation metrics calculation (prep_to_evaluation)
    4. Synthetic index calculation (miernik_syntetyczny)
    5. Building categorization and merging
    6. Final dataset assembly (BdotModificationPipeline)
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from datafusion.configs.merge_config import MergeConfig
from datafusion.constants import COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN

from .constants import POSITIVE_CLASSIFICATION_LABELS
from .evaluation import miernik_syntetyczny, prep_to_evaluation
from .h3_utils import _compute_h3_from_geometries, _validate_h3_resolution
from .helpers import (
    _optimize_string_columns_to_categorical,
    _to_bool_series,
    _validate_coordinate_system,
    _validate_dataframe_not_empty,
)
from .merge_utils import (
    conditional_split_building,
    create_pyszny_bdot,
    divide_inw_bdot,
    merge_building,
)

logger = logging.getLogger(__name__)


class BdotModificationPipeline:
    """Pipeline for cleaning, evaluating, and merging BDOT building data.

    The pipeline uses column names, spatial settings, classification options, and merge thresholds from the supplied
    configuration. Processing includes H3 assignment, synthetic-index classification, and consolidation of building
    records.

    Attributes:
        config: Complete merge configuration used by the pipeline.
        bdot_params: BDOT-specific parameters obtained from ``config``.
    """

    def __init__(self, config: MergeConfig) -> None:  # type: ignore[name-defined]
        """Initialize the pipeline with merge configuration.

        Args:
            config: Merge configuration that provides BDOT parameters.
        """
        self.config = config
        self.bdot_params = config.bdot_params

    def run(self, data: pd.DataFrame) -> pd.DataFrame:
        """Run the complete BDOT modification pipeline.

        Args:
            data: Input building records to clean, classify, and merge.

        Returns:
            Processed building records assembled from ready, merged residential, merged non-residential, and excluded
            subsets. For outputs exceeding 10,000 rows, selected string columns are converted to categorical dtype.

        Raises:
            ValueError: If the input DataFrame is empty, the H3 resolution is invalid, or the configured
                coordinate system is unsupported by the delegated validators.

        Side Effects:
            Writes informational messages through the module logger during H3 processing.
        """
        _validate_dataframe_not_empty(data, "Input data for BDOT pipeline")

        cfg = self.config
        bp = self.bdot_params
        col_keep = list(bp.bdot_col_output)

        # Step 1: cleaning
        bdot = self.simple_bdot_clean(data=data)

        # Step 2: H3 assignment (delegates to helper)
        bdot_h3 = self.add_h3(data=bdot)

        # Step 2.5 (Added in fix splitting original step 2 into two steps)
        bdot_prep = self.filter_exlude_type(data=bdot_h3)

        # An empty evaluation subset still needs to be joined back to the original buildings.
        if bdot_prep.empty:
            final_results = pd.DataFrame(
                {
                    cfg.h3_name: pd.Series(dtype=bdot_h3[cfg.h3_name].dtype),
                    "index": pd.Series(dtype=float),
                    "classification": pd.Series(dtype=object),
                }
            )
        else:
            bdot_clss = prep_to_evaluation(
                data=bdot_prep,
                heat_ind=bp.bdot_heat,
                area=bp.bdot_pow_uzytkow,
                h3_col=cfg.h3_name,
                heat_dist=bp.heat_distance,
                gini_indicator=cfg.gini_in_topsis,
            )

            final_results = miernik_syntetyczny(
                data=bdot_clss,
                var_stymulanta=["heat_connectivity", "neighbor"],
                classification=True,
                method=cfg.classification_method,
            )

        razem = self.prep_final_h3(
            data_h3=bdot_h3,
            data_res=final_results,
            bdot_data=bdot,
        )

        # Steps 6 & 7 delegated to merge_utils
        extra_cols = [
            bp.bdot_id,
            bp.bdot_pow_uzytkow,
            bp.bdot_obrys,
            bp.bdot_addr_distance,
            bp.bdot_street_col,
            bp.bdot_number_col,
            *bp.bdot_binary_var,
            bp.bdot_geom_var,
            bp.bdot_merge_var,
            COLUMN_FUNCTIONAL_CATEGORY_TOP_DOWN,
        ]
        for col in extra_cols + bp.bdot_col_output:
            if col not in col_keep:
                col_keep.append(col)

        bdot_divided = divide_inw_bdot(
            data=razem,
            divide_var=bp.bdot_detail,
            divide_values=bp.non_inventory_build,
            col_to_keep=col_keep,
            ulica=bp.bdot_street_col,
            numer=bp.bdot_number_col,
        )

        list_bdot = conditional_split_building(
            data=bdot_divided["bdot_included"],
            cond1=bp.bdot_merge_var,
            living=bp.living_bdot,
            geom=bp.bdot_geom_var,
            id=bp.bdot_id,
            addr_distance=bp.bdot_addr_distance,
        )

        final_living = merge_building(
            data=list_bdot["living"],
            merge_var=bp.bdot_merge_var,
            id=bp.bdot_id,
            geom=bp.bdot_geom_var,
            bdot_key="bdot_key",
            addr_distance=bp.bdot_addr_distance,
            aggr_var=bp.bdot_sum_var,
            addr_var=bp.bdot_addr_var,
            bin_var=bp.bdot_binary_var,
            living=True,
        )

        final_non_living = merge_building(
            data=list_bdot["non_living"],
            merge_var=bp.bdot_merge_var,
            id=bp.bdot_id,
            geom=bp.bdot_geom_var,
            bdot_key="bdot_key",
            addr_distance=bp.bdot_addr_distance,
            aggr_var=bp.bdot_sum_var,
            addr_var=bp.bdot_addr_var,
            bin_var=bp.bdot_binary_var,
            living=False,
            complex_distance=cfg.complex_distance,
        )

        pyszny_bdot = create_pyszny_bdot(
            data_ready=list_bdot["ready_data"],
            data_living=final_living,
            data_nonliving=final_non_living,
            data_excluded=bdot_divided["bdot_excluded"],
        )

        if len(pyszny_bdot) > 10000:
            pyszny_bdot = _optimize_string_columns_to_categorical(
                pyszny_bdot,
                columns=[
                    "status",
                    "inwentaryzacja",
                    "classification",
                    "h3_connectivity",
                ],
            )  # pragma: no cover

        return pyszny_bdot

    # Small helpers kept as methods to avoid circular imports
    def simple_bdot_clean(
        self,
        data: pd.DataFrame,
    ) -> pd.DataFrame:
        """Clean core BDOT columns using the configured column names.

        Args:
            data: Input building records.

        Returns:
            A copy of ``data`` in which street names beginning with ``al.`` are expanded to ``aleja``, missing
            floor counts are replaced with 1, and usable area is calculated from footprint area and floor
            count when the footprint column is present.

        Raises:
            ValueError: If existing footprint or floor values cannot be converted to floating-point numbers.
        """
        bp = self.bdot_params
        street = bp.bdot_street_col
        floor = bp.bdot_floors
        pow_uzytk = bp.bdot_pow_uzytkow
        pow_area = bp.bdot_obrys

        df = data.copy()
        if street in df.columns:
            df[street] = df[street].astype(str).str.replace(r"^al\\.", "aleja", regex=True)
        if floor in df.columns:
            df[floor] = df[floor].fillna(1)
        else:
            df[floor] = 1
        if pow_area in df.columns:
            df[pow_uzytk] = df.get(pow_area, pd.Series([pd.NA] * len(df))).astype(float) * df[floor].astype(float)
        return df

    def add_h3(
        self,
        data: pd.DataFrame,
    ) -> pd.DataFrame:
        """Assign H3 indexes.

        Args:
            data: Building records containing the configured geometry.

        Returns:
            A copy of records with the configured H3 column populated from building geometries.

        Raises:
            ValueError: If the input DataFrame is empty, the H3 resolution is invalid, or the coordinate system
                is unsupported by the delegated validators.

        Side Effects:
            Writes H3-computation summaries through the module logger.
        """
        _validate_dataframe_not_empty(data, "Input data for H3 indexing")

        bp = self.bdot_params
        cfg = self.config
        geom_var = bp.bdot_geom_var
        coord_name = cfg.coord_system
        h3_col = cfg.h3_name
        resolution = cfg.h3_resolution

        _validate_h3_resolution(resolution)
        _validate_coordinate_system(coord_name)

        df = data.copy()

        geom_series = df.get(geom_var, pd.Series(index=df.index, dtype=str))
        h3_series = _compute_h3_from_geometries(geom_series, coord_name, resolution)
        df[h3_col] = h3_series
        logger.info(f"Successfully computed H3 index for {h3_series.notna().sum()}/{len(h3_series)} buildings")
        return df

    def filter_exlude_type(
        self,
        data: pd.DataFrame,
    ) -> pd.DataFrame:
        """Filter excluded building types.

        Args:
            data: Building records containing building-detail columns.

        Returns:
            A copy of the retained records.

        Raises:
            ValueError: If the input DataFrame is empty.

        Side Effects:
            Writes filtering module logger.
        """
        _validate_dataframe_not_empty(data, "Input data for H3 indexing")

        bp = self.bdot_params
        detail_build = bp.bdot_detail
        exluded_build = bp.h3_excluded_type

        df = data.copy()
        initial_count = len(df)
        if detail_build in df.columns:
            mask = ~df[detail_build].isin(list(exluded_build))
            df = df.loc[mask].copy()
            logger.info(f"Filtered {initial_count - len(df)} buildings with excluded types. Remaining: {len(df)}")

        return df

    def prep_final_h3(
        self,
        data_h3: pd.DataFrame,
        data_res: pd.DataFrame,
        bdot_data: pd.DataFrame,
    ) -> pd.DataFrame:
        """Join H3 evaluation results to building records and derive connectivity.

        Args:
            data_h3: Building records with H3 indexes.
            data_res: H3-level evaluation results containing classification and index values.
            bdot_data: Source BDOT records used to recompute H3 mappings for unmatched classifications.

        Returns:
            A copy of ``data_h3`` joined with evaluation results and containing a boolean``h3_connectivity`` column.
        """
        cfg = self.config
        bp = self.bdot_params
        join_h3 = cfg.h3_name
        bdot_id = bp.bdot_id
        geom_var = bp.bdot_geom_var
        coord_system = cfg.coord_system
        h3_resolution = cfg.h3_resolution
        bdot_heat = bp.bdot_heat
        final_data = data_h3.copy()
        final_data = final_data.merge(data_res, how="left", left_on=join_h3, right_on=join_h3)
        missing_mask = final_data["classification"].isna()
        if missing_mask.any():
            geom_series = bdot_data.get(geom_var, pd.Series(index=bdot_data.index, dtype=str))
            calc_h3 = _compute_h3_from_geometries(geom_series, coord_system, h3_resolution)
            temp_h3 = pd.DataFrame(
                {
                    bdot_id: bdot_data.get(bdot_id, pd.Series(range(len(bdot_data)))),
                    join_h3: calc_h3,
                }
            )
            lookup = data_res[[join_h3, "index", "classification"]].drop_duplicates()
            # Map H3 -> classification/index to avoid an extra merge
            h3_to_class = lookup.set_index(join_h3)["classification"]
            h3_to_index = lookup.set_index(join_h3)["index"]
            temp_h3["classification"] = temp_h3[join_h3].map(h3_to_class)
            temp_h3["index"] = temp_h3[join_h3].map(h3_to_index)
            if bdot_id in final_data.columns and bdot_id in temp_h3.columns:
                # Build mapping bdot_id -> classification/index from temp_h3 and fill missing values
                id_to_class = temp_h3.set_index(bdot_id)["classification"]
                id_to_index = temp_h3.set_index(bdot_id)["index"]
                missing = final_data["classification"].isna()
                if missing.any():
                    final_data.loc[missing, "classification"] = final_data.loc[missing, bdot_id].map(id_to_class)
                    final_data.loc[missing, "index"] = final_data.loc[missing, bdot_id].map(id_to_index)
        # Compute boolean mask for positive classifications once and reuse
        class_series = final_data["classification"].isin(POSITIVE_CLASSIFICATION_LABELS).fillna(False)
        class_arr = class_series.to_numpy(dtype=bool)

        if bdot_heat and bdot_heat in final_data.columns:
            # Compute boolean mask for heat from provided column (if present)
            heat_series = _to_bool_series(final_data[bdot_heat])
            heat_arr = heat_series.to_numpy(dtype=bool)

            # Single assignment using NumPy logical_or to avoid multiple Series temporaries
            final_data["h3_connectivity"] = np.logical_or(heat_arr, class_arr)
        else:
            final_data["h3_connectivity"] = class_arr
        return final_data


__all__ = ["BdotModificationPipeline"]
