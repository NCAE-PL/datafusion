from logging import warning
from typing import Iterator

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateSchema

from datafusion.database.db_settings import db_settings

_engine = create_engine(db_settings.connection_string)
_session_maker = sessionmaker(autocommit=False, autoflush=False, bind=_engine)

SessionLocal = _session_maker


def get_engine() -> Engine:
    return _engine


def get_session() -> Iterator[Session]:
    global _session_maker
    session = _session_maker()
    try:
        yield session
    finally:
        session.close()


def create_schema_if_not_exists(schema: str, engine: Engine) -> None:
    inspector = inspect(engine)
    if schema not in inspector.get_schema_names():
        try:
            with engine.connect() as conn:
                conn.execute(CreateSchema(schema))
        except SQLAlchemyError as error_msg:
            # TODO: implement logger
            warning(error_msg)
