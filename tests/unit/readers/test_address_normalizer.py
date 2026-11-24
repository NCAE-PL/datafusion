"""Tests for the address normalizer."""

from typing import Any
from unittest.mock import Mock

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from datafusion.readers.address_reader.normalizer import AddressNormalizer

_NEW_JSONB_KEYS = ["nazwa_miejscowosci", "kod_pocztowy", "nazwa_ulicy", "numer_porzadkowy"]
_LEGACY_JSONB_KEYS = ["'miejscowosc'", "'kod'", "'ulica'", "'numer'"]


class _FakeSession:
    def __init__(self) -> None:
        self.executed_statement: Any = None
        self.executed_params: dict[str, Any] | None = None
        self.committed = False

    def __enter__(self) -> "_FakeSession":
        return self

    def __exit__(self, *exc_info: Any) -> bool:
        return False

    def execute(self, statement: Any, params: dict[str, Any] | None = None) -> None:
        self.executed_statement = statement
        self.executed_params = params

    def commit(self) -> None:
        self.committed = True


def test_normalize_uses_kina_wfs20_jsonb_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Normalization must extract the KINA WFS 2.0 property names from the other JSONB."""
    fake_session = _FakeSession()
    monkeypatch.setattr(
        "datafusion.readers.address_reader.normalizer.SessionContext",
        lambda *args, **kwargs: fake_session,
    )
    normalizer = AddressNormalizer(db_engine=Mock(spec=Engine))

    normalizer.normalize(import_id=42)

    assert isinstance(fake_session.executed_statement, type(text("")))
    statement_sql = str(fake_session.executed_statement)
    for key in _NEW_JSONB_KEYS:
        assert f"'{key}'" in statement_sql
    assert fake_session.executed_params == {"import_id": 42}
    assert fake_session.committed


def test_normalize_does_not_use_legacy_prg_wfs10_jsonb_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Legacy WFS 1.0 PRG property names must not be used (they yield NULLs)."""
    fake_session = _FakeSession()
    monkeypatch.setattr(
        "datafusion.readers.address_reader.normalizer.SessionContext",
        lambda *args, **kwargs: fake_session,
    )
    normalizer = AddressNormalizer(db_engine=Mock(spec=Engine))

    normalizer.normalize(import_id=42)

    statement_sql = str(fake_session.executed_statement)
    for key in _LEGACY_JSONB_KEYS:
        assert key not in statement_sql
