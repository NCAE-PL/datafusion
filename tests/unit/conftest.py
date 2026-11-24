"""Fixtures shared by the unit test suite."""

import pytest
import requests

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.database.db_settings import DBSettings
from datafusion.readers.bdot_reader import BDOTReader
from tests.conftest import get_test_engine
from tests.mock_configs import BDOT_CONFIG


@pytest.fixture
def bdot_reader(
    mock_database_settings: DBSettings,
) -> BDOTReader:
    """Build a BDOT reader wired to the test database.

    Args:
        mock_database_settings: Test database connection settings.

    Returns:
        BDOTReader: A reader configured with the test settings.
    """
    return BDOTReader(
        config=BDOTConfig(**BDOT_CONFIG),
        engine=get_test_engine(mock_database_settings),
        db_settings=mock_database_settings,
    )


@pytest.fixture
def bdot_endpoint_available(bdot_reader: BDOTReader) -> None:
    """Skip network-dependent BDOT tests when the external endpoint is unreachable."""
    url = bdot_reader.config.url
    assert url is not None
    try:
        requests.head(url, timeout=15, allow_redirects=True)
    except requests.RequestException as exc:
        pytest.skip(f"BDOT endpoint unreachable: {exc}")
