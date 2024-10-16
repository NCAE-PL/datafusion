import pytest
from sqlalchemy.orm import Session

from datafusion.configs.config_manager import ConfigManager
from datafusion.database.db_settings import DBSettings
from datafusion.readers.bdot_reader import BDOTReader
from tests.conftest import get_test_engine


@pytest.fixture
def bdot_reader(
    mock_config_manager: ConfigManager,
    test_session: Session,
    mock_database_settings: DBSettings,
) -> BDOTReader:
    return BDOTReader(
        config_manager=mock_config_manager,
        session=test_session,
        engine=get_test_engine(mock_database_settings),
        db_settings=mock_database_settings,
    )
