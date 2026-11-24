"""Tests for the AddressRepository."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from datafusion.readers.address_reader.repository import AddressRepository


def test_append_from_staging_rejects_zero_inserted_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test that zero inserted rows raise ValueError."""
    monkeypatch.setattr(
        "datafusion.readers.address_reader.repository.build_insert",
        lambda *args: object(),
    )
    db = Mock()
    db.execute.return_value = SimpleNamespace(rowcount=0)
    raw_table = Mock()
    raw_table.columns = []

    with pytest.raises(ValueError, match="No address points inserted"):
        AddressRepository().append_from_staging(
            db=db,
            import_id=1,
            raw_table=raw_table,
            geometry_column_name="msgeometry",
        )
