import logging
import time
from typing import Final

import docker
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy_utils import drop_database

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
    TEST_DATABASE_CONFIG,
)
from tests.utils import get_alembic_path

logger = logging.getLogger(__name__)
mock_sett: Final = DBSettings(**TEST_DATABASE_CONFIG)


@pytest.fixture(scope="session")
def setup_and_teardown_test_db():
    """Fixture to set up and tear down a Docker container for the test session."""
    logger.info("Setup test database.")
    client = docker.from_env()

    uri = mock_sett.connection_string
    container = client.containers.run(
        "postgis/postgis:12-3.2",
        environment={
            "POSTGRES_USER": mock_sett.POSTGRES_USER,
            "POSTGRES_PASSWORD": mock_sett.POSTGRES_PASSWORD,
            "POSTGRES_DB": mock_sett.POSTGRES_DB,
        },
        ports={"5432": f"{mock_sett.POSTGRES_PORT}/tcp"},
        detach=True,
    )
    time.sleep(10)
    run_alembic_migrations(uri, get_test_engine(), testing_flag="True")
    yield container

    logger.info("Tear down test database.")
    drop_database(uri)
    container.stop()
    container.remove()


def run_alembic_migrations(
    db_uri: str, engine: Engine, testing_flag: str = "False"
) -> None:
    """Run Alembic migrations to set up the database schema."""
    logger.info("Setup alembic config")
    path = get_alembic_path()
    alembic_cfg = Config(path)
    alembic_cfg.set_main_option("is_testing", testing_flag)
    alembic_cfg.set_main_option("sqlalchemy.url", db_uri)
    with engine.begin() as conn:
        alembic_cfg.attributes["connection"] = conn
    command.upgrade(alembic_cfg, "head")


def get_test_engine() -> Engine:
    return create_engine(mock_sett.connection_string)


@pytest.fixture
def test_session() -> Session:
    session_maker = sessionmaker(
        autocommit=False, autoflush=False, bind=get_test_engine()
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
    return DBSettings(**TEST_DATABASE_CONFIG)
