"""Tests for the address WFS client."""

import logging
from typing import Any, cast

import pytest
from sqlalchemy.engine import Engine

from datafusion.configs.address_config import AddressConfig
from datafusion.readers.address_reader.wfs_client import AddressWfsClient

_LAYER_NAME = "adresyUlice:A07_Punkty_adresowe"

_BBOX = (1.0, 2.0, 3.0, 4.0, "urn:ogc:def:crs:EPSG::2180")


class _FakeResponse:
    def __init__(self, content: bytes) -> None:
        self._content = content

    def read(self) -> bytes:
        return self._content


class _FakeWFS:
    """Fake OWSLib WebFeatureService returning scripted pages."""

    def __init__(self, pages: list[bytes]) -> None:
        self.contents = {_LAYER_NAME: object()}
        self.url = "https://example.test/wfs"
        self._pages = pages
        self.getfeature_calls: list[dict[str, Any]] = []

    def getfeature(self, **params: Any) -> _FakeResponse:
        self.getfeature_calls.append(params)
        page_index = len(self.getfeature_calls) - 1
        if page_index >= len(self._pages):
            return _FakeResponse(b"")
        return _FakeResponse(self._pages[page_index])


def _make_page(number_returned: int, number_matched: int | str | None) -> bytes:
    members = b"".join(
        b"<wfs:member><adresyUlice:A07_Punkty_adresowe "
        b'xmlns:adresyUlice="https://mapy.geoportal.gov.pl/wss/ext/wfs/KrajowaIntegracjaNumeracjiAdresowej" '
        b"/></wfs:member>"
        for _ in range(number_returned)
    )
    attributes = f'numberReturned="{number_returned}"'
    if number_matched is not None:
        attributes += f' numberMatched="{number_matched}"'
    return (
        b'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" '
        + attributes.encode()
        + b">"
        + members
        + b"</wfs:FeatureCollection>"
        + b" " * 150  # pad above minimum response size
    )


@pytest.fixture
def wfs_client() -> AddressWfsClient:
    """Build an AddressWfsClient with a test config."""
    config = AddressConfig(
        terc="0207011",
        url="https://example.test/wfs",
        layer_name=_LAYER_NAME,
        tmp_table_name="tmp_address_point_test",
        page_size=2,
    )
    return AddressWfsClient(config, db_engine=cast(Engine, object()))


@pytest.fixture
def bbox_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the WFS bounding box lookup."""
    monkeypatch.setattr(
        "datafusion.readers.address_reader.wfs_client.get_wfs_bbox_tuple",
        lambda *args, **kwargs: _BBOX,
    )


def _patch_wfs(monkeypatch: pytest.MonkeyPatch, pages: list[bytes]) -> _FakeWFS:
    fake = _FakeWFS(pages)
    monkeypatch.setattr(
        "datafusion.readers.address_reader.wfs_client.WebFeatureService",
        lambda *args, **kwargs: fake,
    )
    return fake


def test_fetch_data_pages_until_short_page(
    wfs_client: AddressWfsClient, bbox_stub: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test that paging stops at the first short page."""
    pages = [_make_page(2, 3), _make_page(1, 3)]
    fake_wfs = _patch_wfs(monkeypatch, pages)

    result = wfs_client.fetch_data()

    assert result == pages
    assert len(fake_wfs.getfeature_calls) == 2
    assert fake_wfs.getfeature_calls[0]["startindex"] == 0
    assert fake_wfs.getfeature_calls[1]["startindex"] == 2
    assert all(call["maxfeatures"] == 2 for call in fake_wfs.getfeature_calls)
    assert all(call["bbox"] == _BBOX for call in fake_wfs.getfeature_calls)


def test_fetch_data_stops_when_number_matched_reached(
    wfs_client: AddressWfsClient, bbox_stub: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test that paging stops once numberMatched is reached."""
    pages = [_make_page(2, 4), _make_page(2, 4)]
    fake_wfs = _patch_wfs(monkeypatch, pages)

    result = wfs_client.fetch_data()

    assert result == pages
    assert len(fake_wfs.getfeature_calls) == 2


def test_fetch_data_warns_on_number_matched_shortfall(
    wfs_client: AddressWfsClient,
    bbox_stub: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test that a shortfall against numberMatched logs a warning."""
    pages = [_make_page(2, 4), _make_page(1, 4)]
    _patch_wfs(monkeypatch, pages)
    # logging.yml disables propagation for the datafusion logger, which
    # prevents caplog (root handler) from seeing module log records.
    monkeypatch.setattr(logging.getLogger("datafusion"), "propagate", True)

    with caplog.at_level(logging.WARNING):
        wfs_client.fetch_data()

    assert any(
        "Fetched 3 of 4 matched features" in record.message
        for record in caplog.records
        if record.levelno == logging.WARNING
    )


def test_fetch_data_raises_without_bbox(
    wfs_client: AddressWfsClient, bbox_stub: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing BBOX raises instead of silently fetching the whole country."""
    _patch_wfs(monkeypatch, pages=[_make_page(2, 3)])
    monkeypatch.setattr(
        "datafusion.readers.address_reader.wfs_client.get_wfs_bbox_tuple",
        lambda *args, **kwargs: None,
    )

    with pytest.raises(RuntimeError, match="No administrative boundary found for TERC 0207011"):
        wfs_client.fetch_data()


def test_validate_wfs_response_accepts_features(wfs_client: AddressWfsClient) -> None:
    """Test that a response with features validates."""
    response = _make_page(1, None)

    wfs_client._validate_wfs_response(response)


def test_validate_wfs_response_rejects_empty_feature_collection(wfs_client: AddressWfsClient) -> None:
    """Test that an empty feature collection raises ValueError."""
    response = _make_page(0, 0)

    with pytest.raises(ValueError, match="contains no address features for TERC 0207011"):
        wfs_client._validate_wfs_response(response)


def test_validate_wfs_response_allows_empty_page_when_not_first(wfs_client: AddressWfsClient) -> None:
    """Test that an empty non-first page validates."""
    response = _make_page(0, 3)

    wfs_client._validate_wfs_response(response, fail_on_empty=False)
