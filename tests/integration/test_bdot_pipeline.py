from sqlalchemy.orm import Session

from datafusion.configs.config_manager import ConfigManager
from datafusion.database.settings import DBSettings
from datafusion.readers.bdot_reader import BDOTReader
from tests.conftest import get_test_engine


def test_run(
    test_session: Session,
    mock_config_manager: ConfigManager,
    mock_database_settings: DBSettings,
) -> None:
    test_engine = get_test_engine()
    BDOTReader(
        config_manager=mock_config_manager,
        session=test_session,
        engine=test_engine,
        db_settings=mock_database_settings,
    ).run()

    # file_path = get_resources("bdot/mock_gml.zip")
    # mock_df = pd.read_csv(
    #     file_path,
    #     compression="zip",
    #     header=0,
    #     sep=",",
    #     quotechar='"',
    #     on_bad_lines="warn",
    # )
    # df = pd.read_sql(
    #     sql=select(BDOT),
    #     con=test_session,
    # )
