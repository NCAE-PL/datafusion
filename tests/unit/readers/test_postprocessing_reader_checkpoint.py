"""Tests for PostprocessingReader checkpointing."""

from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pandas as pd
import pytest

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.readers import postprocessing_reader as module
from datafusion.utils import crud
from tests.mock_configs import POSTPROCESSING_CONFIG


@pytest.fixture
def pipeline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[module.PostprocessingReader, dict[str, Any], Mock]:
    """Build a PostprocessingReader with mocked steps and checkpoint store."""
    config = PostprocessingConfig.model_validate(
        {**POSTPROCESSING_CONFIG, "input_path": tmp_path / "input", "output_path": tmp_path / "output"}
    )
    runner = module.PostprocessingReader(config, Mock(), gui_mode=True)
    checkpoint: dict[str, Any] = {}
    monkeypatch.setattr(module, "get_process_state", lambda *args: checkpoint.copy() or None)

    def save_state(**kwargs: Any) -> None:
        checkpoint.clear()
        checkpoint.update({**(kwargs["checkpoint_data"] or {}), "step": kwargs["step"], "status": kwargs["status"]})

    monkeypatch.setattr(module, "save_process_state", save_state)
    for name in (
        "run_creating_operat_losowania",
        "run_sampling_miasta",
        "run_assign_termo_class",
        "run_estimation_b",
        "run_protostrefy",
    ):
        monkeypatch.setattr(module, name, Mock())
    estimator = Mock()
    monkeypatch.setattr(module, "run_estimation_a", estimator)
    return runner, checkpoint, estimator


def test_pause_resume_and_completion_use_database_snapshot(
    monkeypatch: pytest.MonkeyPatch, pipeline: tuple[module.PostprocessingReader, dict[str, Any], Mock]
) -> None:
    """Test that pause, resume, and completion use the database snapshot."""
    runner, checkpoint, estimator = pipeline
    targets = pd.DataFrame({"global_par": ["area"], "global_value": [123.1234567890123]})
    calculator = Mock(return_value=targets)
    monkeypatch.setattr(module, "run_find_global_values", calculator)

    assert runner.run() is False
    assert checkpoint == {"step": 3, "status": "paused", "global_values": targets.to_dict(orient="records")}
    output_dir = runner.config.output_path / runner.config.terc / "postprocessing"
    assert not (output_dir / "global_values.csv").exists()

    resumed = module.PostprocessingReader(runner.config, runner.engine, gui_mode=True)
    assert resumed.run() is True
    pd.testing.assert_frame_equal(estimator.call_args.args[2], targets)
    calculator.assert_called_once_with(runner.engine, runner.config)
    assert checkpoint == {"step": 6, "status": "completed"}


@pytest.mark.parametrize("force_restart", [False, True])
def test_fresh_runs_ignore_legacy_csv_and_old_checkpoint(
    monkeypatch: pytest.MonkeyPatch,
    pipeline: tuple[module.PostprocessingReader, dict[str, Any], Mock],
    force_restart: bool,
) -> None:
    """Test that fresh runs ignore legacy CSV files and old checkpoints."""
    runner, checkpoint, _ = pipeline
    checkpoint.update(
        {
            "status": "paused" if force_restart else "completed",
            "global_values": [{"global_par": "old", "global_value": 9}],
        }
    )
    runner.force_from_start = force_restart
    output_dir = module.get_base_directories(runner.config.terc, runner.config)["output"]
    pd.DataFrame({"global_par": ["stale"], "global_value": [42]}).to_csv(output_dir / "global_values.csv", index=False)
    targets = pd.DataFrame({"global_par": ["new"], "global_value": [10.0]})
    calculator = Mock(return_value=targets)
    monkeypatch.setattr(module, "run_find_global_values", calculator)

    assert runner.run() is False
    assert checkpoint["global_values"] == targets.to_dict(orient="records")
    calculator.assert_called_once_with(runner.engine, runner.config)


def test_failure_preserves_snapshot_for_retry_and_success_completes(
    monkeypatch: pytest.MonkeyPatch,
    pipeline: tuple[module.PostprocessingReader, dict[str, Any], Mock],
) -> None:
    """Test that a failed step preserves the snapshot for retry."""
    runner, checkpoint, estimator = pipeline
    targets = pd.DataFrame({"global_par": ["area"], "global_value": [25.0]})
    checkpoint.update({"step": 3, "status": "paused", "global_values": targets.to_dict(orient="records")})
    output_dir = module.get_base_directories(runner.config.terc, runner.config)["output"]
    legacy_path = output_dir / "global_values.csv"
    targets.to_csv(legacy_path, index=False)
    monkeypatch.setattr(module, "run_find_global_values", Mock(side_effect=AssertionError("must not recalculate")))
    estimator.side_effect = RuntimeError("Estimation failed")

    with pytest.raises(RuntimeError, match="Estimation failed"):
        runner.run()
    assert checkpoint == {"step": 3, "status": "paused", "global_values": targets.to_dict(orient="records")}
    assert legacy_path.exists()

    estimator.side_effect = None
    assert runner.run() is True
    pd.testing.assert_frame_equal(estimator.call_args.args[2], targets)
    assert checkpoint == {"step": 6, "status": "completed"}
    assert legacy_path.exists()


@pytest.mark.parametrize("legacy_csv_exists", [False, True])
def test_missing_snapshot_stops_resume(
    pipeline: tuple[module.PostprocessingReader, dict[str, Any], Mock], legacy_csv_exists: bool
) -> None:
    """Test that resuming without a snapshot stops with an error."""
    runner, checkpoint, estimator = pipeline
    checkpoint.update({"step": 3, "status": "paused"})
    if legacy_csv_exists:
        output_dir = module.get_base_directories(runner.config.terc, runner.config)["output"]
        pd.DataFrame({"global_par": ["area"], "global_value": [25.0]}).to_csv(
            output_dir / "global_values.csv", index=False
        )

    with pytest.raises(RuntimeError, match="force_from_start=True"):
        runner.run()
    estimator.assert_not_called()
    assert checkpoint == {"step": 3, "status": "paused"}


def test_save_process_state_replaces_checkpoint_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test that saving state replaces the checkpoint payload."""
    session = Mock()
    row = Mock()
    session.query.return_value.filter.return_value.first.return_value = row
    context = Mock()
    context.__enter__ = Mock(return_value=session)
    context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(crud, "SessionContext", lambda engine: context)
    engine = Mock()
    records = [{"global_par": "area", "global_value": 10.0}]

    crud.save_process_state("postprocessing", "1863011", 3, "paused", engine, {"global_values": records})
    assert row.meta == {"step": 3, "status": "paused", "global_values": records}

    crud.save_process_state("postprocessing", "1863011", 6, "completed", engine)
    assert row.meta == {"step": 6, "status": "completed"}
    assert session.commit.call_count == 2
