"""Tests for find global values."""

from unittest.mock import Mock

import pandas as pd
import pytest

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import TABLE_OPERAT_LOSOWANIA, TABLE_PROCESSED_BDOT
from datafusion.postprocessing import find_global_values
from datafusion.postprocessing.estimation_a import EstimationA
from datafusion.postprocessing.estimation_b import EstimationB
from tests.mock_configs import POSTPROCESSING_CONFIG


@pytest.fixture
def config() -> PostprocessingConfig:
    """Provide a postprocessing config fixture."""
    result = PostprocessingConfig.model_validate(POSTPROCESSING_CONFIG)
    result.params.gus_factor = 2.0
    result.params.calib_area = False
    result.params.calib_heat = True
    result.params.calib_gas = True
    return result


@pytest.fixture
def source_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Provide BDOT and sampling fixture frames."""
    bdot = pd.DataFrame(
        {
            "merged_id": [1, 1, 2],
            "funkcja_szczegolowa_budynku": ["budynek jednorodzinny", "budynek jednorodzinny", "bank"],
            "pow_uzytkowa_m2": [100.0, 100.0, 80.0],
            "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy": [0.5, 0.5, 0.5],
            "heat_connected": [True, True, False],
            "gas_connected": [False, False, True],
        }
    )
    sampling = pd.DataFrame(
        {
            "building_type": ["Budynek wielorodzinny"] * 3,
            "Rodzaj_budynku": ["inny", "wielorodzinny", "biuro"],
            "losowania": ["B", "A", "B"],
            "nazwa_funkcji_ogolnej": [
                "Budynki o trzech i więcej mieszkaniach",
                "Budynki o trzech i więcej mieszkaniach",
                "Budynki biurowe",
            ],
            "pow_uzytkowa_m2": [50.0, 1000.0, 1000.0],
            "weight": [3.0, 1.0, 1.0],
            "wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy": [0.4, 1.0, 1.0],
            "heat_connected": [False, True, True],
            "gas_connected": [True, False, False],
        }
    )
    return bdot, sampling


def test_targets_use_canonical_labels_and_weighted_areas(
    monkeypatch: pytest.MonkeyPatch,
    config: PostprocessingConfig,
    source_frames: tuple[pd.DataFrame, pd.DataFrame],
) -> None:
    """Test targets use canonical labels and weighted areas."""
    monkeypatch.setattr(find_global_values, "read_global_inputs", lambda engine: source_frames)
    output = find_global_values.run_find_global_values(Mock(), config)
    values = output.set_index("global_par")["global_value"].to_dict()

    assert values == {
        "jednorodzinny_heat_connect_area": 100.0,
        "jednorodzinny_heat_connect_count": 1.0,
        "jednorodzinny_gas_disconnect_area": 100.0,
        "jednorodzinny_gas_disconnect_count": 1.0,
        "biuro_heat_disconnect_area": 40.0,
        "biuro_heat_disconnect_count": 1.0,
        "biuro_gas_connect_area": 40.0,
        "biuro_gas_connect_count": 1.0,
        "inny_heat_disconnect_area": 60.0,
        "inny_heat_disconnect_count": 1.0,
        "inny_gas_connect_area": 60.0,
        "inny_gas_connect_count": 1.0,
    }
    assert source_frames[1].iloc[0]["building_type"] == "Budynek wielorodzinny"


def test_repeated_runs_reload_current_database_inputs(
    monkeypatch: pytest.MonkeyPatch,
    config: PostprocessingConfig,
    source_frames: tuple[pd.DataFrame, pd.DataFrame],
) -> None:
    """Test repeated runs reload current database inputs."""
    bdot, sampling = source_frames
    loader = Mock(side_effect=lambda engine, table: bdot if table == TABLE_PROCESSED_BDOT else sampling)
    monkeypatch.setattr(find_global_values, "load_dataframe_from_db", loader)
    engine = Mock()

    first = find_global_values.run_find_global_values(engine, config).set_index("global_par")
    bdot.loc[bdot["merged_id"] == 1, "pow_uzytkowa_m2"] = 200.0
    second = find_global_values.run_find_global_values(engine, config).set_index("global_par")

    assert first.loc["jednorodzinny_heat_connect_area", "global_value"] == 100.0
    assert second.loc["jednorodzinny_heat_connect_area", "global_value"] == 200.0
    assert [call.args[1] for call in loader.call_args_list] == [
        TABLE_PROCESSED_BDOT,
        TABLE_OPERAT_LOSOWANIA,
        TABLE_PROCESSED_BDOT,
        TABLE_OPERAT_LOSOWANIA,
    ]


def test_empty_sampling_still_produces_bdot_targets(
    monkeypatch: pytest.MonkeyPatch,
    config: PostprocessingConfig,
    source_frames: tuple[pd.DataFrame, pd.DataFrame],
) -> None:
    """Test empty sampling still produces bdot targets."""
    monkeypatch.setattr(find_global_values, "read_global_inputs", lambda engine: (source_frames[0], pd.DataFrame()))
    output = find_global_values.run_find_global_values(Mock(), config).set_index("global_par")

    assert output.loc["jednorodzinny_heat_connect_area", "global_value"] == 100.0
    assert not output.index.str.startswith("inny_").any()


@pytest.mark.parametrize(
    ("estimator_class", "building_types"),
    [(EstimationA, ["jednorodzinny"]), (EstimationB, ["inny", "biuro"])],
)
def test_generated_targets_match_estimator_design_columns(
    monkeypatch: pytest.MonkeyPatch,
    config: PostprocessingConfig,
    source_frames: tuple[pd.DataFrame, pd.DataFrame],
    estimator_class: type[EstimationA] | type[EstimationB],
    building_types: list[str],
) -> None:
    """Test generated targets match estimator design columns."""
    monkeypatch.setattr(find_global_values, "read_global_inputs", lambda engine: source_frames)
    targets = find_global_values.run_find_global_values(Mock(), config)
    estimator = estimator_class(Mock(), config, targets)
    estimator.operat = pd.DataFrame(
        {
            config.columns.rodzaj_budynku: building_types,
            "latent_area": [1.0] * len(building_types),
            "heat_connected": [kind == "jednorodzinny" for kind in building_types],
            "gas_connected": [kind != "jednorodzinny" for kind in building_types],
        }
    )
    estimator.termo = estimator.operat.copy()
    estimator.build_global_calibration_vectors()

    assert len(estimator.calibration_operat) == 2 * len(building_types)
    for target, value in estimator.calibration_operat.items():
        assert value > 0
        assert estimator.operat[target].sum() > 0
        assert estimator.termo[target].sum() > 0
