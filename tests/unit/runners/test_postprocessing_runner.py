"""Tests for the postprocessing runner."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import pandas as pd

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.readers import postprocessing_reader
from datafusion.runners import postprocessing_runner
from tests.mock_configs import POSTPROCESSING_CONFIG


def _config(tmp_path) -> PostprocessingConfig:
    config_data: dict[str, Any] = {
        **POSTPROCESSING_CONFIG,
        "input_path": tmp_path / "input",
        "output_path": tmp_path / "output",
    }
    return PostprocessingConfig(**config_data)


def test_postprocessing_runner_delegates_to_reader(monkeypatch, tmp_path) -> None:
    """Test that the runner delegates to PostprocessingReader."""
    captured: dict[str, Any] = {}

    class FakeReader:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

        def run(self) -> bool:
            return True

    monkeypatch.setattr(postprocessing_runner, "PostprocessingReader", FakeReader)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)

    runner = postprocessing_runner.Postprocessing(_config(tmp_path), Mock(), gui_mode=False, force_from_start=True)

    assert runner.run() is True
    assert captured["gui_mode"] is False
    assert captured["force_from_start"] is True
    assert captured["inventory_handler"] is postprocessing_runner._handle_inventory


def test_postprocessing_runner_passes_no_inventory_handler_when_noninteractive(monkeypatch, tmp_path) -> None:
    """Test that no inventory handler is passed when non-interactive."""
    captured: dict[str, Any] = {}

    class FakeReader:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

        def run(self) -> bool:
            return False

    monkeypatch.setattr(postprocessing_runner, "PostprocessingReader", FakeReader)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)

    runner = postprocessing_runner.Postprocessing(_config(tmp_path), Mock())

    assert runner.run() is False
    assert captured["inventory_handler"] is None


def test_postprocessing_runner_interactive_checkpoint_validates_and_resumes(monkeypatch, tmp_path, capsys) -> None:
    """Test that an interactive run validates the checkpoint and resumes."""
    config = _config(tmp_path)
    inventory_directory = config.input_path / config.terc / "postprocessing" / "inventory_files"
    inventory_directory.mkdir(parents=True)
    pd.DataFrame({"id": [1], "Zrobione": ["yes"]}).to_excel(inventory_directory / "survey.XLSX", index=False)
    calls: list[str] = []
    saved_states: list[tuple[int, str]] = []

    monkeypatch.setattr(postprocessing_reader.PostprocessingReader, "_load_state", lambda self: None)
    monkeypatch.setattr(
        postprocessing_reader,
        "run_creating_operat_losowania",
        lambda *args: calls.append("step1"),
    )
    monkeypatch.setattr(
        postprocessing_reader,
        "run_find_global_values",
        lambda *args: calls.append("step2") or pd.DataFrame({"global_par": ["area"], "global_value": [1.0]}),
    )
    monkeypatch.setattr(postprocessing_reader, "run_sampling_miasta", lambda *args: calls.append("step3"))
    monkeypatch.setattr(postprocessing_reader, "run_assign_termo_class", lambda *args: calls.append("step4"))
    monkeypatch.setattr(postprocessing_reader, "run_estimation_a", lambda *args: calls.append("step5a"))
    monkeypatch.setattr(postprocessing_reader, "run_estimation_b", lambda *args: calls.append("step5b"))
    monkeypatch.setattr(postprocessing_reader, "run_protostrefy", lambda *args: calls.append("step6"))
    monkeypatch.setattr(
        postprocessing_reader.PostprocessingReader,
        "_save_state",
        lambda self, step, status: saved_states.append((step, status)),
    )
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "")

    runner = postprocessing_runner.Postprocessing(config, Mock())

    assert runner.run() is True
    assert calls == ["step1", "step2", "step3", "step4", "step5a", "step5b", "step6"]
    assert saved_states == [(3, "paused"), (6, "completed")]
    output = capsys.readouterr().out
    assert "POSTPROCESSING PAUSED" in output
    assert "survey.XLSX: 1 completed rows" in output
    assert "Resuming postprocessing..." in output


def test_postprocessing_runner_interactive_checkpoint_quit_returns_paused(monkeypatch, tmp_path) -> None:
    """Test that quitting an interactive run returns paused."""
    config = _config(tmp_path)
    calls: list[str] = []

    monkeypatch.setattr(postprocessing_reader.PostprocessingReader, "_load_state", lambda self: None)
    monkeypatch.setattr(
        postprocessing_reader,
        "run_creating_operat_losowania",
        lambda *args: calls.append("step1"),
    )
    monkeypatch.setattr(
        postprocessing_reader,
        "run_find_global_values",
        lambda *args: calls.append("step2") or pd.DataFrame({"global_par": ["area"], "global_value": [1.0]}),
    )
    monkeypatch.setattr(postprocessing_reader, "run_sampling_miasta", lambda *args: calls.append("step3"))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: " exit ")

    runner = postprocessing_runner.Postprocessing(config, Mock())

    assert runner.run() is False
    assert calls == ["step1", "step2", "step3"]
