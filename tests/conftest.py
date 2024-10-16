import logging

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.config_manager import ConfigManager
from datafusion.configs.kiut_config import KIUTConfig, KIUTImportParams
from datafusion.configs.teryt_config import TerytConfig
from datafusion.database.db_settings import DBSettings
from tests.mock_configs import (
    BDOT_CONFIG,
    BORDER_CONFIG,
    CEEB_CONFIG,
    KIUT_CONFIG,
    KIUT_IMPORT_PARAMS,
    TERYT_CONFIG,
)

logger = logging.getLogger(__name__)


def get_test_engine(mock_database_settings: DBSettings) -> Engine:
    return create_engine(mock_database_settings.connection_string)


@pytest.fixture
def test_session(mock_database_settings) -> Session:
    session_maker = sessionmaker(
        autocommit=False, autoflush=False, bind=get_test_engine(mock_database_settings)
    )
    session = session_maker()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def mock_config_manager() -> ConfigManager:
    return ConfigManager(
        bdot=BDOTConfig(**BDOT_CONFIG),
        teryt=TerytConfig(**TERYT_CONFIG),
        border=BordersConfig(**BORDER_CONFIG),
        kiut_config=KIUTConfig(**KIUT_CONFIG),
        kiut_import_params=KIUTImportParams(**KIUT_IMPORT_PARAMS),
        ceeb=CEEBConfig(**CEEB_CONFIG),
    )


@pytest.fixture
def mock_database_settings() -> DBSettings:
    return DBSettings()
