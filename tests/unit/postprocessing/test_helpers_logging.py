"""Tests for helpers logging."""

import logging

import pandas as pd
import pytest

from datafusion.postprocessing.helpers.helpers_logging import (
    format_block,
    format_table,
    format_weight_stats,
    log_block,
)


def test_format_block_structure_and_alignment() -> None:
    """Test format block structure and alignment."""
    text = format_block("Title", ["row one", "row two"])
    lines = text.splitlines()

    assert "Title" in text
    assert lines[0].startswith("╔") and lines[0].endswith("╗")
    assert lines[1].startswith("║") and "Title" in lines[1]
    assert lines[2].startswith("╠") and lines[2].endswith("╣")
    assert lines[-1].startswith("╚") and lines[-1].endswith("╝")
    assert len({len(line) for line in lines}) == 1


def test_format_block_empty_body() -> None:
    """Test format block empty body."""
    text = format_block("Empty", [])
    lines = text.splitlines()

    assert len(lines) == 5
    assert len({len(line) for line in lines}) == 1


def test_log_block_emits_single_record(caplog, monkeypatch: pytest.MonkeyPatch) -> None:
    # Some test modules configure the datafusion logger with propagation disabled.
    """Test log block emits single record."""
    monkeypatch.setattr(logging.getLogger("datafusion"), "propagate", True)

    with caplog.at_level(logging.INFO):
        log_block("T", ["a"])

    assert len(caplog.records) == 1
    assert "T" in caplog.records[0].getMessage()
    assert "a" in caplog.records[0].getMessage()


def test_format_table_prints_all_rows_and_formats_floats() -> None:
    """Test format table prints all rows and formats floats."""
    dataframe = pd.DataFrame({"kind": ["a", "b", "c"], "area": [1234.5, 6789.0, 10.0]})
    lines = format_table(dataframe)

    assert len(lines) == 4
    assert "1,234.50" in lines[1]
    assert "6,789.00" in lines[2]


def test_format_table_empty() -> None:
    """Test format table empty."""
    assert format_table(pd.DataFrame()) == ["(empty table)"]


def test_format_weight_stats_rows() -> None:
    """Test format weight stats rows."""
    weights = pd.Series([1.0, 2.0, 3.0, 4.0])
    lines = format_weight_stats(weights)

    labels = [line.split()[0] for line in lines]
    assert labels == ["stat", "n", "min", "q1", "med", "q3", "max"]
    assert "2.500000" in lines[4]  # med
    assert "1.000000" in lines[2]  # min
    assert "4.000000" in lines[6]  # max


def test_format_weight_stats_empty() -> None:
    """Test format weight stats empty."""
    assert format_weight_stats(pd.Series([], dtype=float)) == ["(no values)"]
