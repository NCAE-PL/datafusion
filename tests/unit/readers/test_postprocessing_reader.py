"""Tests for the PostprocessingReader run control."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import pandas as pd

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.readers import postprocessing_reader as postprocessing_reader_module
from tests.mock_configs import POSTPROCESSING_CONFIG


def _config(tmp_path) -> PostprocessingConfig:
    config_data: dict[str, Any] = {
        **POSTPROCESSING_CONFIG,
        "input_path": tmp_path / "input",
        "output_path": tmp_path / "output",
    }
    return PostprocessingConfig(**config_data)


def test_get_base_directories_creates_city_postprocessing_paths(tmp_path) -> None:
    """Test that base directories are created for the city."""
    config = _config(tmp_path)

    io_dirs = postprocessing_reader_module.get_base_directories(config.terc, config)

    assert io_dirs["input"].is_dir()
    assert io_dirs["output"].is_dir()
    assert (io_dirs["input"] / "inventory_files").is_dir()
    assert io_dirs["input"].name == "postprocessing"
    assert io_dirs["output"].name == "postprocessing"


def test_postprocessing_run_pauses_after_step_three_in_gui_mode(monkeypatch, tmp_path) -> None:
    """Test that a GUI run pauses after step three."""
    config = _config(tmp_path)
    calls: list[str] = []
    saved_states: list[tuple[int, str]] = []

    monkeypatch.setattr(postprocessing_reader_module.PostprocessingReader, "_load_state", lambda self: None)
    monkeypatch.setattr(
        postprocessing_reader_module, "run_creating_operat_losowania", lambda *args: calls.append("step1")
    )
    monkeypatch.setattr(
        postprocessing_reader_module,
        "run_find_global_values",
        lambda *args: calls.append("step2") or pd.DataFrame({"global_par": ["area"], "global_value": [1.0]}),
    )
    monkeypatch.setattr(postprocessing_reader_module, "run_sampling_miasta", lambda *args: calls.append("step3"))
    monkeypatch.setattr(postprocessing_reader_module, "run_assign_termo_class", lambda *args: calls.append("step4"))
    monkeypatch.setattr(postprocessing_reader_module, "run_estimation_a", lambda *args: calls.append("step5a"))
    monkeypatch.setattr(postprocessing_reader_module, "run_estimation_b", lambda *args: calls.append("step5b"))
    monkeypatch.setattr(postprocessing_reader_module, "run_protostrefy", lambda *args: calls.append("step6"))
    monkeypatch.setattr(
        postprocessing_reader_module.PostprocessingReader,
        "_save_state",
        lambda self, step, status: saved_states.append((step, status)),
    )

    runner = postprocessing_reader_module.PostprocessingReader(
        config=config,
        engine=Mock(),
        gui_mode=True,
    )
    assert runner.run() is False

    assert calls == ["step1", "step2", "step3"]
    assert saved_states == [(3, "paused")]


def test_postprocessing_run_resumes_from_paused_state(monkeypatch, tmp_path) -> None:
    """Test that a paused run resumes from the checkpoint snapshot."""
    config = _config(tmp_path)
    calls: list[str] = []
    saved_states: list[tuple[int, str]] = []

    def fail_recalculation(*args) -> None:
        raise AssertionError("Resumed runs must use the checkpoint snapshot")

    monkeypatch.setattr(
        postprocessing_reader_module.PostprocessingReader,
        "_load_state",
        lambda self: {"status": "paused", "global_values": [{"global_par": "area", "global_value": 1.0}]},
    )
    monkeypatch.setattr(
        postprocessing_reader_module,
        "run_find_global_values",
        fail_recalculation,
    )
    monkeypatch.setattr(postprocessing_reader_module, "run_assign_termo_class", lambda *args: calls.append("step4"))
    monkeypatch.setattr(postprocessing_reader_module, "run_estimation_a", lambda *args: calls.append("step5a"))
    monkeypatch.setattr(postprocessing_reader_module, "run_estimation_b", lambda *args: calls.append("step5b"))
    monkeypatch.setattr(postprocessing_reader_module, "run_protostrefy", lambda *args: calls.append("step6"))
    monkeypatch.setattr(
        postprocessing_reader_module.PostprocessingReader,
        "_save_state",
        lambda self, step, status: saved_states.append((step, status)),
    )

    runner = postprocessing_reader_module.PostprocessingReader(
        config=config,
        engine=Mock(),
        gui_mode=True,
    )
    assert runner.run() is True

    assert calls == ["step4", "step5a", "step5b", "step6"]
    assert saved_states == [(6, "completed")]


def test_postprocessing_run_force_from_start_ignores_paused_state(monkeypatch, tmp_path) -> None:
    """Test that force_from_start restarts a paused run from scratch."""
    config = _config(tmp_path)
    calls: list[str] = []
    saved_states: list[tuple[int, str]] = []

    monkeypatch.setattr(
        postprocessing_reader_module.PostprocessingReader, "_load_state", lambda self: {"status": "paused"}
    )
    monkeypatch.setattr(
        postprocessing_reader_module,
        "run_creating_operat_losowania",
        lambda *args: calls.append("step1"),
    )
    monkeypatch.setattr(
        postprocessing_reader_module,
        "run_find_global_values",
        lambda *args: calls.append("step2") or pd.DataFrame({"global_par": ["area"], "global_value": [1.0]}),
    )
    monkeypatch.setattr(postprocessing_reader_module, "run_sampling_miasta", lambda *args: calls.append("step3"))
    monkeypatch.setattr(
        postprocessing_reader_module.PostprocessingReader,
        "_save_state",
        lambda self, step, status: saved_states.append((step, status)),
    )

    runner = postprocessing_reader_module.PostprocessingReader(
        config=config,
        engine=Mock(),
        gui_mode=True,
        force_from_start=True,
    )

    assert runner.run() is False
    assert calls == ["step1", "step2", "step3"]
    assert saved_states == [(3, "paused")]


def test_is_postprocessing_paused_checks_saved_state(monkeypatch) -> None:
    """Test that the paused state is detected from saved state."""
    monkeypatch.setattr(
        postprocessing_reader_module,
        "get_process_state",
        lambda process_name, terc, engine: {"status": "paused"},
    )

    assert postprocessing_reader_module.is_postprocessing_paused("1863011", Mock()) is True


def test_postprocessing_run_noninteractive_pauses_without_prompt(monkeypatch, tmp_path, capsys) -> None:
    """Test that a non-interactive run pauses without prompting."""
    config = _config(tmp_path)

    monkeypatch.setattr(postprocessing_reader_module.PostprocessingReader, "_load_state", lambda self: None)
    monkeypatch.setattr(postprocessing_reader_module, "run_creating_operat_losowania", lambda *args: None)
    monkeypatch.setattr(postprocessing_reader_module, "run_find_global_values", lambda *args: pd.DataFrame())
    monkeypatch.setattr(postprocessing_reader_module, "run_sampling_miasta", lambda *args: None)

    def fail_prompt(_prompt: str) -> str:
        raise AssertionError("non-interactive run must not prompt")

    monkeypatch.setattr("builtins.input", fail_prompt)

    runner = postprocessing_reader_module.PostprocessingReader(config, Mock())

    assert runner.run() is False
    assert capsys.readouterr().out == ""


def test_postprocessing_run_resumed_noninteractive_validates_before_global_values(monkeypatch, tmp_path) -> None:
    """Test that a resumed non-interactive run stops before recalculating global values."""
    config = _config(tmp_path)
    calls: list[str] = []

    monkeypatch.setattr(
        postprocessing_reader_module.PostprocessingReader, "_load_state", lambda self: {"status": "paused"}
    )

    def fail_global_values(*args) -> dict[str, object]:
        raise AssertionError("must validate first")

    monkeypatch.setattr(postprocessing_reader_module, "run_find_global_values", fail_global_values)

    runner = postprocessing_reader_module.PostprocessingReader(config, Mock())

    assert runner.run() is False
    assert calls == []
