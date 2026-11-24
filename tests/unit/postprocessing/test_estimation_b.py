"""Tests for estimation b."""

from __future__ import annotations

from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from datafusion.postprocessing import estimation_b as estimation_b_module
from datafusion.postprocessing.estimation_b import run_estimation_b
from tests.unit.postprocessing.estimation_fixtures import (
    build_estimation_config,
    build_global_values_b,
    build_nonliving_operat_df,
    build_nonliving_termo_df,
    make_estimation_b,
)

pytestmark = pytest.mark.filterwarnings("ignore")


def _config(tmp_path, **overrides):
    return build_estimation_config(tmp_path, **overrides)


def _prepared_b(config, global_values=None):
    estimation = make_estimation_b(
        config,
        build_nonliving_operat_df(),
        build_nonliving_termo_df(),
        global_values if global_values is not None else build_global_values_b(),
    )
    estimation.compute_latent_area()
    return estimation


def _fully_prepared_b(config):
    estimation = _prepared_b(config)
    estimation.build_global_calibration_vectors()
    estimation.calibrate_operat_and_build_super_global()
    return estimation


class TestConstructor:
    """Tests for constructor."""

    def test_resolves_nonliving_settings(self, tmp_path) -> None:
        """Test resolves nonliving settings."""
        config = _config(tmp_path, params={"niemieszkalne_pv": 0.2, "krakow_factor": 1.0})
        estimation = make_estimation_b(
            config, build_nonliving_operat_df(), build_nonliving_termo_df(), build_global_values_b()
        )

        assert estimation.building_types == ("inny", "biuro", "handlowy")
        assert estimation.non_residential_pv_factor == pytest.approx(0.2)
        assert estimation.krakow_factor == pytest.approx(1.0)
        assert estimation.raking_bounds_operat == [-float("inf"), float("inf")]


class TestComputeLatentArea:
    """Tests for compute latent area."""

    def test_formula_and_filtering(self, tmp_path) -> None:
        """Test formula and filtering."""
        estimation = _prepared_b(_config(tmp_path))

        assert set(estimation.operat["Rodzaj_budynku"]).issubset({"inny", "biuro", "handlowy"})
        assert "jednorodzinny" not in set(estimation.operat["Rodzaj_budynku"])

        first = estimation.operat.iloc[0]
        assert first["latent_area"] == pytest.approx(1000.0 * 1.0 * 1.2)
        assert first["strata"].startswith("inny_Gas boiler")

    def test_missing_weight_column_does_not_crash(self, tmp_path) -> None:
        """Test missing weight column does not crash."""
        operat = build_nonliving_operat_df().drop(columns=["weight"])
        estimation = make_estimation_b(_config(tmp_path), operat, build_nonliving_termo_df(), build_global_values_b())

        estimation.compute_latent_area()

        assert (estimation.operat["weight"] == 1.0).all()

    def test_raises_when_no_nonliving_rows(self, tmp_path) -> None:
        """Test raises when no nonliving rows."""
        operat = build_nonliving_operat_df()
        operat["Rodzaj_budynku"] = "jednorodzinny"
        estimation = make_estimation_b(_config(tmp_path), operat, build_nonliving_termo_df(), build_global_values_b())

        with pytest.raises(ValueError, match="no rows in operat"):
            estimation.compute_latent_area()


class TestBuildGlobalCalibrationVectors:
    """Tests for build global calibration vectors."""

    def test_populates_targets(self, tmp_path) -> None:
        """Test populates targets."""
        config = _config(tmp_path, params={"calib_area": True})
        estimation = _prepared_b(config)

        estimation.build_global_calibration_vectors()

        assert "heat_biuro_area" in estimation.calibration_operat
        assert "gas_handlowy_area" in estimation.calibration_operat
        assert any(key.startswith("inny_871") for key in estimation.calibration_operat)
        assert any(column.startswith("inny_") for column in estimation.operat.columns)


class TestCalibrateOperat:
    """Tests for calibrate operat."""

    def test_uses_neutral_weights(self, tmp_path) -> None:
        """Test uses neutral weights."""
        estimation = _fully_prepared_b(_config(tmp_path))

        assert not estimation.super_global.empty
        assert estimation.super_global["calib_par"].str.match(r"^centralne_(inny|biuro|handlowy)_").all()

    def test_raises_without_central_heating_sample(self, tmp_path) -> None:
        """Test raises without central heating sample."""
        operat = build_nonliving_operat_df()
        operat["centralne"] = None
        estimation = make_estimation_b(_config(tmp_path), operat, build_nonliving_termo_df(), build_global_values_b())
        estimation.compute_latent_area()

        with pytest.raises(ValueError, match="no rows with non-NA central heating"):
            estimation.calibrate_operat_and_build_super_global()


class TestFinalEstimation:
    """Tests for final estimation."""

    def test_returns_domains_and_average_parameters(self, tmp_path) -> None:
        """Test returns domains and average parameters."""
        config = _config(tmp_path, params={"niemieszkalne_pv": 0.2})
        estimation = _fully_prepared_b(config)

        result, average_parameters = estimation.final_estimation()

        assert not result.empty
        assert list(average_parameters.columns) == ["Rodzaj_budynku", "centralne", "avg_param"]
        assert set(average_parameters["Rodzaj_budynku"]).issubset({"inny", "biuro", "handlowy"})
        assert (average_parameters["avg_param"] >= 0).all()
        assert set(result["Rodzaj_budynku"]).issubset({"inny", "biuro", "handlowy"})
        assert not any(column.endswith("_jk") for column in result.columns)

    def test_does_not_add_jackknife_columns(self, tmp_path) -> None:
        """Test does not add jackknife columns."""
        estimation = _fully_prepared_b(_config(tmp_path))

        result, _ = estimation.final_estimation()

        assert not any(column.endswith("_jk_se") for column in result.columns)

    def test_base_nominal_power_uses_nonresidential_factor(self, tmp_path) -> None:
        """Test base nominal power uses nonresidential factor."""
        config = _config(tmp_path, params={"niemieszkalne_pv": 0.2})
        estimation = _fully_prepared_b(config)

        estimation.final_estimation()

        calibrated = estimation.termo_calibrated_B
        assert np.allclose(
            calibrated["base_nominal_power"],
            calibrated["weight"] * calibrated["pow_obrysu_m2"] * 0.2,
        )

    def test_central_heating_pivot_names_are_space_normalized(self, tmp_path) -> None:
        """Test central heating pivot names are space normalized."""
        estimation = _fully_prepared_b(_config(tmp_path))

        estimation.final_estimation()

        assert "centralne_inny_Gas_boiler" in estimation.termo_calibrated_B.columns

    def test_raises_on_empty_termo(self, tmp_path) -> None:
        """Test raises on empty termo."""
        estimation = make_estimation_b(
            _config(tmp_path),
            build_nonliving_operat_df(),
            build_nonliving_termo_df().iloc[0:0],
            build_global_values_b(),
        )
        estimation.compute_latent_area()

        with pytest.raises(ValueError, match="termo dataframe is empty"):
            estimation.final_estimation()


class TestRunEstimationB:
    """Tests for run estimation b."""

    def test_runs_pipeline_and_saves_outputs(self, tmp_path, monkeypatch) -> None:
        """Test runs pipeline and saves outputs."""
        config = _config(tmp_path)
        captured: dict[str, pd.DataFrame] = {}

        monkeypatch.setattr(
            estimation_b_module,
            "read_estimations_inputs",
            lambda engine: {"operat": build_nonliving_operat_df(), "estimation": build_nonliving_termo_df()},
        )

        def fake_save(engine, dataframe, table_name, **kwargs):
            captured[table_name] = dataframe.copy()

        monkeypatch.setattr(estimation_b_module, "save_dataframe_to_db", fake_save)

        run_estimation_b(Mock(), config, build_global_values_b())

        assert "protostrefy_b" in captured
        assert "avg_params_b" in captured
        assert list(captured["avg_params_b"].columns) == ["Rodzaj_budynku", "centralne", "avg_param"]

    def test_raises_on_empty_global_values(self, tmp_path) -> None:
        """Test raises on empty global values."""
        with pytest.raises(ValueError, match="global_values dataframe is empty"):
            run_estimation_b(Mock(), _config(tmp_path), pd.DataFrame())
