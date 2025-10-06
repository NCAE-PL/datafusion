from datafusion import ROOT_DIR
from datafusion.configs.address_config import AddressConfig
from datafusion.database.db_settings import DBSettings
from datafusion.readers.address_reader import AddressReader
from tests.conftest import get_test_engine


def test_address_reader(mock_database_settings: DBSettings):
    address_config = AddressConfig(
        terc="0201011",
        url=f"file://{ROOT_DIR}/tests/resources/address/",
        layer_name="PRG_PunktAdresowy",
        tmp_table_name="tmp_address_point_02",
        tmp_table_schema="tmp",
        geometry_column_name="pozycja",
    )
    engine = get_test_engine(mock_database_settings)
    reader = AddressReader(
        address_config, db_engine=engine, db_settings=mock_database_settings
    )
    reader.run()
