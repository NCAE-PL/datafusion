"""Tests for the AddressReader."""

from typing import Any

import pytest
from sqlalchemy.engine import Engine

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.database.db_settings import DBSettings
from datafusion.readers.address_reader import AddressReader
from datafusion.utils.spatial import BBOX, get_wfs_bbox
from tests.conftest import get_test_engine
from tests.mock_configs import BORDER_CONFIG


def _make_address_config() -> AddressConfig:
    return AddressConfig(
        terc="0201011",
        url="https://mapy.geoportal.gov.pl/wss/ext/wfs/KrajowaIntegracjaNumeracjiAdresowej",
        layer_name="adresyUlice:A07_Punkty_adresowe",
        tmp_table_name="tmp_address_point_test",
        geometry_column_name="geometria",
    )


def _make_reader(mock_database_settings: DBSettings, engine: Engine) -> AddressReader:
    return AddressReader(
        config=_make_address_config(),
        borders_config=BordersConfig(**BORDER_CONFIG),
        db_engine=engine,
        db_settings=mock_database_settings,
    )


class _FakeBordersReader:
    """Fake BordersReader recording instantiation and run() calls."""

    instances: list["_FakeBordersReader"] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.was_run = False
        _FakeBordersReader.instances.append(self)

    def run(self) -> None:
        self.was_run = True


@pytest.fixture
def fake_borders_reader(monkeypatch: pytest.MonkeyPatch) -> list[_FakeBordersReader]:
    """Replace BordersReader with a fake recording instantiations."""
    _FakeBordersReader.instances = []
    monkeypatch.setattr(
        "datafusion.readers.address_reader.address_reader.BordersReader",
        _FakeBordersReader,
    )
    return _FakeBordersReader.instances


def test_address_reader_instantiation(mock_database_settings: DBSettings):
    """Test that AddressReader can be instantiated with valid config."""
    engine = get_test_engine(mock_database_settings)

    reader = _make_reader(mock_database_settings, engine)

    assert isinstance(reader, AddressReader)
    assert reader.config == _make_address_config()
    assert reader.db_engine == engine
    assert reader.db_settings == mock_database_settings
    assert reader.borders_config == BordersConfig(**BORDER_CONFIG)


def test_ensure_administrative_boundary_skips_borders_when_bbox_exists(
    mock_database_settings: DBSettings,
    fake_borders_reader: list[_FakeBordersReader],
    monkeypatch: pytest.MonkeyPatch,
):
    """Borders import is not triggered when a boundary already exists for the TERC."""
    engine = get_test_engine(mock_database_settings)
    reader = _make_reader(mock_database_settings, engine)
    monkeypatch.setattr(
        "datafusion.readers.address_reader.address_reader.get_wfs_bbox",
        lambda *args, **kwargs: object(),
    )

    reader._ensure_administrative_boundary()

    assert fake_borders_reader == []


def test_ensure_administrative_boundary_runs_borders_when_bbox_missing(
    mock_database_settings: DBSettings,
    fake_borders_reader: list[_FakeBordersReader],
    monkeypatch: pytest.MonkeyPatch,
):
    """Borders import runs when no boundary exists for the TERC and succeeds."""
    engine = get_test_engine(mock_database_settings)
    reader = _make_reader(mock_database_settings, engine)
    bbox_results: list[Any] = [None, object()]
    monkeypatch.setattr(
        "datafusion.readers.address_reader.address_reader.get_wfs_bbox",
        lambda *args, **kwargs: bbox_results.pop(0),
    )

    reader._ensure_administrative_boundary()

    assert len(fake_borders_reader) == 1
    assert fake_borders_reader[0].was_run
    assert fake_borders_reader[0].kwargs["config"] == BordersConfig(**BORDER_CONFIG)


def test_ensure_administrative_boundary_raises_when_borders_yield_nothing(
    mock_database_settings: DBSettings,
    fake_borders_reader: list[_FakeBordersReader],
    monkeypatch: pytest.MonkeyPatch,
):
    """An error is raised when the borders import produces no boundary for the TERC."""
    engine = get_test_engine(mock_database_settings)
    reader = _make_reader(mock_database_settings, engine)
    monkeypatch.setattr(
        "datafusion.readers.address_reader.address_reader.get_wfs_bbox",
        lambda *args, **kwargs: None,
    )

    with pytest.raises(RuntimeError, match="produced no administrative boundary"):
        reader._ensure_administrative_boundary()

    assert len(fake_borders_reader) == 1
    assert fake_borders_reader[0].was_run


def test_address_config_bbox_generation(mock_database_settings: DBSettings):
    """Test BBOX generation from administrative boundary data."""
    engine = get_test_engine(mock_database_settings)

    # Test BBOX generation using new spatial.get_wfs_bbox
    bbox = get_wfs_bbox(engine, "0201011")

    # BBOX should be None if no administrative boundary data exists
    # In a real scenario with boundary data, this would return a BBOX object
    assert bbox is None or isinstance(bbox, BBOX)

    if bbox:
        # Verify BBOX object has correct attributes
        assert hasattr(bbox, "minx")
        assert hasattr(bbox, "miny")
        assert hasattr(bbox, "maxx")
        assert hasattr(bbox, "maxy")
        assert hasattr(bbox, "srid")

        # Verify BBOX string format: "minx,miny,maxx,maxy,srsname"
        bbox_string = bbox.to_string()
        coords = bbox_string.split(",")
        assert len(coords) == 5
        # First 4 coordinates should be numeric
        for coord in coords[:4]:
            assert coord.replace(".", "", 1).replace("-", "", 1).isdigit()
        # Last coordinate should be the SRS name
        assert coords[4].startswith("urn:ogc:def:crs:EPSG::")

        # Verify BBOX tuple format for OWSLib: (minx, miny, maxx, maxy, srsname)
        bbox_tuple = bbox.to_tuple()
        assert len(bbox_tuple) == 5
        assert isinstance(bbox_tuple[0], float)  # minx
        assert isinstance(bbox_tuple[1], float)  # miny
        assert isinstance(bbox_tuple[2], float)  # maxx
        assert isinstance(bbox_tuple[3], float)  # maxy
        assert isinstance(bbox_tuple[4], str)  # srsname
