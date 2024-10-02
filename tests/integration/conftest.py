import pytest

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.config_manager import ConfigManager
from datafusion.database.settings import DBSettings
from tests.mock_configs import BDOT_CONFIG, TEST_DATABASE_CONFIG


@pytest.fixture
def mock_config_manager() -> ConfigManager:
    return ConfigManager(
        bdot=BDOTConfig(**BDOT_CONFIG),
    )


@pytest.fixture
def mock_database_settings() -> DBSettings:
    return DBSettings(**TEST_DATABASE_CONFIG)
