from __future__ import annotations

from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from datafusion.postprocessing import estimation_a as estimation_a_module
from datafusion.postprocessing.estimation_a import run_estimation_a
from tests.unit.postprocessing.estimation_fixtures import (
    build_estimation_config,
    build_global_values_a,
    build_operat_df,
    build_termo_df,
    make_estimation_a,
)

pytestmark = pytest.mark.filterwarnings("ignore")


def _config(tmp_path, **overrides):
    return build_estimation_config(tmp_path, **overrides)


def _prepared_a(config, global_values=None):
    estimation = make_estimation_a(
        config,
        build_operat_df(),
        build_termo_df(),
        global_values if global_values is not None else build_global_values_a(),
    )
    estimation.compute_latent_area()
    return estimation


def _fully_prepared_a(config):
    estimation = _prepared_a(config)
    estimation.build_global_calibration_vectors()
    estimation.estimate_propensity()
    return estimation


class TestConstructor:
    def test_resolves_default_columns_and_params(self, tmp_path) -> None:
        estimation = make_estimation_a(_config(tmp_path), build_operat_df(), build_termo_df(), build_global_values_a())

        assert estimation.building_type_column == "Rodzaj_budynku"
        assert estimation.central_heating_column == "centralne"
        assert estimation.hot_water_column == "cwu"
        assert estimation.h3_estimation_column == "h3_7"
        assert estimation.hex_size == pytest.approx(0.65)
        assert estimation.gus_factor == pytest.approx(0.8403)

    def test_raking_bounds_operat_falls_back_to_b(self, tmp_path) -> None:
        estimation = make_estimation_a(_config(tmp_path), build_operat_df(), build_termo_df(), build_global_values_a())

        assert estimation.raking_bounds_operat == [-float("inf"), float("inf")]

    def test_raking_bounds_operat_uses_a_when_set(self, tmp_path) -> None:
        config = _config(tmp_path, params={"raking_bounds_operat_a": [0.1, 10.0]})
        estimation = make_estimation_a(config, build_operat_df(), build_termo_df(), build_global_values_a())

        assert estimation.raking_bounds_operat == [0.1, 10.0]

    def test_custom_columns_override(self, tmp_path) -> None:
        config = _config(tmp_path, columns={"centralne": "co_source", "cwu": "cwu_source"})
        estimation = make_estimation_a(config, build_operat_df(), build_termo_df(), build_global_values_a())

        assert estimation.central_heating_column == "co_source"
        assert estimation.hot_water_column == "cwu_source"

    def test_mieszkalne_pv_falls_back_to_mieszkalne_r(self, tmp_path) -> None:
        config = _config(tmp_path, params={"mieszkalne_pv": 0.0, "mieszkalne_r": 0.33})
        estimation = make_estimation_a(config, build_operat_df(), build_termo_df(), build_global_values_a())

        assert estimation.mieszkalne_pv == pytest.approx(0.33)


class TestComputeLatentArea:
    def test_formula_filtering_and_strata(self, tmp_path) -> None:
        estimation = _prepared_a(_config(tmp_path))

        assert set(estimation.operat["Rodzaj_budynku"]).issubset({"jednorodzinny", "wielorodzinny", "kamienica"})
        assert "inny" not in set(estimation.operat["Rodzaj_budynku"])

        first = estimation.operat.iloc[0]
        assert first["latent_area"] == pytest.approx(120.0 * 0.8403 * 1.0 * 1.1)
        assert first["strata"].startswith("jednorodzinny_Gas boiler")

    def test_missing_ratio_defaults_to_one_and_nan_weight_to_one(self, tmp_path) -> None:
        operat = build_operat_df().drop(columns=["wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy"])
        operat.loc[0, "weight"] = np.nan
        estimation = make_estimation_a(_config(tmp_path), operat, build_termo_df(), build_global_values_a())

        estimation.compute_latent_area()

        row = estimation.operat.loc[estimation.operat["pow_uzytkowa_m2"] == 120.0].iloc[0]
        assert row["weight"] == pytest.approx(1.0)
        assert row["latent_area"] == pytest.approx(120.0 * 0.8403 * 1.0 * 1.0)

    def test_raises_when_no_living_rows(self, tmp_path) -> None:
        operat = build_operat_df()
        operat["Rodzaj_budynku"] = "inny"
        estimation = make_estimation_a(_config(tmp_path), operat, build_termo_df(), build_global_values_a())

        with pytest.raises(ValueError, match="no rows in operat"):
            estimation.compute_latent_area()


class TestBuildGlobalCalibrationVectors:
    def test_populates_targets_and_wide_columns(self, tmp_path) -> None:
        estimation = _prepared_a(_config(tmp_path))

        estimation.build_global_calibration_vectors()

        assert "heat_jednorodzinny_area" in estimation.calibration_operat
        assert "gas_wielorodzinny_area" in estimation.calibration_operat
        assert any(key.startswith("jednorodzinny_871") for key in estimation.calibration_operat)
        assert any(column.startswith("jednorodzinny_") for column in estimation.operat.columns)

    def test_selection_is_deterministic(self, tmp_path) -> None:
        config = _config(tmp_path)
        first = _prepared_a(config)
        second = _prepared_a(config)

        first.build_global_calibration_vectors()
        second.build_global_calibration_vectors()

        assert first.calibration_operat == second.calibration_operat

    def test_age_calibration_adds_termo_targets(self, tmp_path) -> None:
        config = _config(tmp_path, params={"calib_wiek": True})
        estimation = _prepared_a(config)

        estimation.build_global_calibration_vectors()

        assert estimation.calibration_termo["stary"] == pytest.approx(10.0)
        assert estimation.calibration_termo["po 1950r."] == pytest.approx(20.0)


class TestEstimatePropensity:
    def test_probabilities_and_weights(self, tmp_path) -> None:
        estimation = _fully_prepared_a(_config(tmp_path))

        probabilities = estimation.operat["non_random_prob"]
        assert ((probabilities > 0) & (probabilities < 1)).all()
        assert np.allclose(estimation.operat["non_random_weight"], 1.0 / probabilities)
        assert hasattr(estimation, "_logit_model_")

    def test_raises_without_central_heating_info(self, tmp_path) -> None:
        operat = build_operat_df()
        operat["centralne"] = None
        estimation = make_estimation_a(_config(tmp_path), operat, build_termo_df(), build_global_values_a())
        estimation.compute_latent_area()

        with pytest.raises(ValueError, match="no rows with non-NA central heating"):
            estimation.estimate_propensity()


class TestInitialHeatStructure:
    def test_shares_sum_to_hundred(self, tmp_path) -> None:
        estimation = _fully_prepared_a(_config(tmp_path))

        estimation.build_initial_heat_structure()

        long = estimation.initial_heat_structure_long
        assert {"Rodzaj_budynku", "centralne", "area", "share_pct"}.issubset(long.columns)
        shares = long.groupby("Rodzaj_budynku")["share_pct"].sum()
        assert np.allclose(shares.to_numpy(), 100.0)
        assert "Rodzaj_budynku" in estimation.initial_heat_structure_wide.columns

    def test_empty_sample_yields_empty_frames(self, tmp_path) -> None:
        operat = build_operat_df()
        operat["centralne"] = None
        estimation = make_estimation_a(_config(tmp_path), operat, build_termo_df(), build_global_values_a())
        estimation.compute_latent_area()

        estimation.build_initial_heat_structure()

        assert estimation.initial_heat_structure_long.empty
        assert estimation.initial_heat_structure_wide.empty


class TestCalibrateOperat:
    def test_builds_super_global_with_expected_parameters(self, tmp_path) -> None:
        estimation = _fully_prepared_a(_config(tmp_path))

        estimation.calibrate_operat_and_build_super_global()

        assert not estimation.super_global.empty
        assert (
            estimation.super_global["calib_par"].str.match(r"^centralne_(jednorodzinny|wielorodzinny|kamienica)_").all()
        )
        assert (estimation.super_global["Freq"] != 0).all()

    def test_raises_without_central_heating_sample(self, tmp_path) -> None:
        operat = build_operat_df()
        operat["centralne"] = None
        estimation = make_estimation_a(_config(tmp_path), operat, build_termo_df(), build_global_values_a())
        estimation.compute_latent_area()

        with pytest.raises(ValueError, match="no rows with central heating"):
            estimation.calibrate_operat_and_build_super_global()


class TestFinalEstimation:
    def test_domain_output_and_jackknife_columns(self, tmp_path) -> None:
        estimation = _fully_prepared_a(_config(tmp_path))
        estimation.calibrate_operat_and_build_super_global()

        result = estimation.final_estimation()

        assert not result.empty
        assert {"rodzaj_budynku2", "strata", "powierzchnia", "yearly_heat_demand"}.issubset(result.columns)
        assert result["strata"].str.contains("_").all()
        assert "Kocioł_gazowy" in result.columns
        assert "Kocioł_gazowy_jk" in result.columns
        assert "Kocioł_gazowy_jk_se" in result.columns
        assert result["Kocioł_gazowy"].between(0.0, 1.0).all()
        assert "heat_disconnect" in result.columns
        assert result["heat_disconnect"].between(0.0, 1.0).all()

    def test_yearly_demand_uses_latent_area(self, tmp_path) -> None:
        estimation = _fully_prepared_a(_config(tmp_path))
        estimation.calibrate_operat_and_build_super_global()

        estimation.final_estimation()

        calibrated = estimation.termo_calibrated
        assert np.allclose(
            calibrated["yearly_heat_demand"],
            calibrated["latent_area"] * calibrated["heat"],
        )

    def test_jackknife_without_cluster_column(self, tmp_path) -> None:
        config = _config(tmp_path)
        operat = build_operat_df()
        termo = build_termo_df().drop(columns=["h3_7"])
        estimation = make_estimation_a(config, operat, termo, build_global_values_a())
        estimation.compute_latent_area()
        estimation.build_global_calibration_vectors()
        estimation.estimate_propensity()
        estimation.calibrate_operat_and_build_super_global()

        result = estimation.final_estimation()

        assert any(column.endswith("_jk_se") for column in result.columns)

    def test_raises_on_empty_termo(self, tmp_path) -> None:
        estimation = make_estimation_a(
            _config(tmp_path), build_operat_df(), build_termo_df().iloc[0:0], build_global_values_a()
        )
        estimation.compute_latent_area()

        with pytest.raises(ValueError, match="termo dataframe is empty"):
            estimation.final_estimation()


class TestRunEstimationA:
    def test_runs_pipeline_and_saves_outputs(self, tmp_path, monkeypatch) -> None:
        config = _config(tmp_path)
        captured: dict[str, pd.DataFrame] = {}

        monkeypatch.setattr(
            estimation_a_module,
            "read_estimations_inputs",
            lambda engine: {"operat": build_operat_df(), "estimation": build_termo_df()},
        )

        def fake_save(engine, dataframe, table_name, **kwargs):
            captured[table_name] = dataframe.copy()

        monkeypatch.setattr(estimation_a_module, "save_dataframe_to_db", fake_save)

        run_estimation_a(Mock(), config, build_global_values_a())

        assert "protostrefy_a" in captured
        assert "Rodzaj_budynku" in captured["protostrefy_a"].columns
        assert "rodzaj_budynku2" not in captured["protostrefy_a"].columns
        assert "protostrefy_a_precalib_heat_structure_long" in captured
        assert "protostrefy_a_precalib_heat_structure_wide" in captured

    def test_raises_on_empty_global_values(self, tmp_path) -> None:
        with pytest.raises(ValueError, match="global_values is empty"):
            run_estimation_a(Mock(), _config(tmp_path), pd.DataFrame())
