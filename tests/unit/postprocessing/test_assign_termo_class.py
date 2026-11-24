"""Tests for assign termo class."""

from __future__ import annotations

import pandas as pd

from datafusion.postprocessing.assign_termo_class import _inspect_inventory_files


def _write_workbook(path, data: dict[str, list[object]]) -> None:
    pd.DataFrame(data).to_excel(path, index=False)


def test_inspect_inventory_files_reports_rows_warnings_and_duplicates(tmp_path) -> None:
    """Test inspect inventory files reports rows warnings and duplicates."""
    _write_workbook(tmp_path / "survey.XLSX", {"id": [1, 2], "Zrobione": ["yes", "  "]})
    _write_workbook(tmp_path / "second.xlsx", {"id": [1, 3], "Zrobione": ["yes", "yes"]})
    _write_workbook(tmp_path / "missing.xlsx", {"id": [4]})
    _write_workbook(tmp_path / "empty.xlsx", {"id": [5], "Zrobione": [None]})
    (tmp_path / "notes.txt").write_text("not an inventory workbook")
    (tmp_path / "~$survey.xlsx").write_text("Excel lock file")

    inspection = _inspect_inventory_files(tmp_path)

    assert inspection.ready is True
    assert inspection.usable_rows == 2
    assert inspection.duplicate_rows == 1
    assert [report.filename for report in inspection.files] == [
        "empty.xlsx",
        "missing.xlsx",
        "second.xlsx",
        "survey.XLSX",
    ]
    assert any("missing the required" in (report.warning or "") for report in inspection.files)
    assert any("no completed rows" in (report.warning or "") for report in inspection.files)
    assert inspection.ignored_files == ("notes.txt",)
    assert inspection.errors == ()


def test_inspect_inventory_files_blocks_unreadable_workbooks(tmp_path) -> None:
    """Test inspect inventory files blocks unreadable workbooks."""
    _write_workbook(tmp_path / "valid.xlsx", {"id": [1], "Zrobione": ["yes"]})
    (tmp_path / "broken.xlsx").write_text("not an xlsx workbook")

    inspection = _inspect_inventory_files(tmp_path)

    assert inspection.ready is False
    assert inspection.usable_rows == 1
    assert inspection.errors == ("broken.xlsx: could not be read as a valid Excel workbook",)


def test_inspect_inventory_files_requires_usable_rows(tmp_path) -> None:
    """Test inspect inventory files requires usable rows."""
    _write_workbook(tmp_path / "missing.xlsx", {"id": [1]})

    inspection = _inspect_inventory_files(tmp_path)

    assert inspection.ready is False
    assert inspection.usable_rows == 0
    assert inspection.errors == (f"No usable inventory rows found in {tmp_path}",)
