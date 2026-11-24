"""Tests for the full-pipeline runner."""

from __future__ import annotations

from unittest.mock import Mock

from datafusion.runners import all_runner


def test_run_all_returns_paused_when_resumed_postprocessing_does_not_complete(monkeypatch, mock_config) -> None:
    """Test that run_all reports paused when resumed postprocessing is incomplete."""
    engine = Mock()
    monkeypatch.setattr(all_runner, "get_engine", lambda: engine)
    monkeypatch.setattr(all_runner, "is_postprocessing_paused", lambda terc, current_engine: True)
    monkeypatch.setattr(
        all_runner, "postprocessing_runner", lambda config, gui_mode=False, force_from_start=False: False
    )

    assert all_runner.run_all(mock_config) is False


def test_run_all_force_from_start_does_not_resume_paused_postprocessing(monkeypatch, mock_config) -> None:
    """Test that force_from_start restarts postprocessing instead of resuming."""
    engine = Mock()
    postprocessing_calls: list[bool] = []

    monkeypatch.setattr(all_runner, "get_engine", lambda: engine)
    monkeypatch.setattr(all_runner, "_run_data_fetch", lambda config, terc, current_engine: None)
    monkeypatch.setattr(all_runner, "ceeb_runner", lambda config: None)
    monkeypatch.setattr(all_runner, "merge_runner", lambda config: None)
    monkeypatch.setattr(
        all_runner,
        "postprocessing_runner",
        lambda config, gui_mode=False, force_from_start=False: postprocessing_calls.append(force_from_start) or True,
    )

    assert all_runner.run_all(mock_config, force_from_start=True) is True
    assert postprocessing_calls == [True]
