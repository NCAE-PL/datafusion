# Uncomment to debug
# from datafusion.database.settings import db_settings
#
# from datafusion.configs.config_manager import ConfigManager
# from datafusion.configs.default_paths import CONFIG_INI_PATH
# from datafusion.database.session import get_session, get_engine
# from datafusion.readers.bdot_reader import BDOTReader
#
#
# def run() -> None:
#     session = next(iter(get_session()))
#     config_manager = ConfigManager.from_config_ini(CONFIG_INI_PATH)
#     engine = get_engine()
#     BDOTReader(
#         config_manager=config_manager,
#         session=session,
#         engine=engine,
#         db_settings=db_settings,
#     ).run()
#
#
# if __name__ == "__main__":
#     run()
