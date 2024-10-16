from sqlalchemy import inspect

from datafusion.database.session import create_schema_if_not_exists
from tests.conftest import get_test_engine


def test_create_schema_if_not_exist(mock_database_settings) -> None:
    schema_name = "test_schema"
    engine = get_test_engine(mock_database_settings)

    assert schema_name not in inspect(engine).get_schema_names()

    create_schema_if_not_exists(schema_name, engine)

    assert schema_name in inspect(engine).get_schema_names()
