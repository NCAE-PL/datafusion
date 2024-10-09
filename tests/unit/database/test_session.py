import pytest
from sqlalchemy import inspect

from datafusion.database.session import create_schema_if_not_exists
from tests.conftest import get_test_engine


@pytest.mark.usefixtures("setup_and_teardown_test_db")
def test_create_schema_if_not_exist() -> None:
    schema_name = "test_schema"
    engine = get_test_engine()

    assert schema_name not in inspect(engine).get_schema_names()

    create_schema_if_not_exists(schema_name, engine)

    assert schema_name in inspect(engine).get_schema_names()
