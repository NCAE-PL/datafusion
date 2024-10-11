from datafusion.configs.config_manager import ConfigManager
from datafusion.configs.default_paths import get_config_ini_path
from datafusion.database.db_settings import db_settings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.ceeb_reader import CEEBReader


def ceeb_runner():
    config_manager = ConfigManager.from_config_ini(get_config_ini_path())
    session = next(iter(get_session()))
    engine = get_engine()
    ceeb_reader = CEEBReader(
        config_manager=config_manager,
        session=session,
        engine=engine,
        db_settings=db_settings,
    )
    ceeb_reader.run()


if __name__ == "__main__":
    ceeb_runner()
