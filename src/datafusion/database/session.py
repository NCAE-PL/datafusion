import logging
from collections.abc import Iterator

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateSchema

from datafusion.database.db_settings import db_settings

_engine = create_engine(db_settings.connection_string)
_session_maker = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
_logger = logging.getLogger(__name__)


def get_engine() -> Engine:
    return _engine


def get_session() -> Iterator[Session]:
    """Yield a database session and close it after use.

    Yields:
        A session created by the module-level session factory.

    Side Effects:
        Opens a database session and closes it when iteration ends or an exception leaves the generator.

    Note:
        This function does not commit or roll back transactions. Callers must verify and implement the required
        transaction handling.
    """
    global _session_maker
    session = _session_maker()
    try:
        yield session
    finally:
        session.close()


def create_schema_if_not_exists(schema: str, engine: Engine) -> None:
    """Create a database schema when it is not already present.

    Args:
        schema: Schema name to inspect and, when absent, create.
        engine: SQLAlchemy engine used for inspection and schema creation.

    Side Effects:
        Queries database metadata, may execute a ``CREATE SCHEMA`` statement, and logs a warning when SQLAlchemy
        reports an error during creation.

    Note:
        SQLAlchemy errors raised while inspecting existing schemas are not caught. Errors during schema creation are
        logged and suppressed, so callers cannot determine success from the return value.
    """
    inspector = inspect(engine)
    if schema not in inspector.get_schema_names():
        try:
            with engine.connect() as conn:
                conn.execute(CreateSchema(schema))
        except SQLAlchemyError as error_msg:
            _logger.warning(error_msg)


class SessionContext:
    """Manage the lifetime of a SQLAlchemy session as a context manager.

    A session is created from the supplied engine or from the module-level session factory and is closed when the
    context exits.
    """

    def __init__(self, db_engine: Engine | None = None, expire_on_commit: bool = False):
        """Initialize the session context.

        Args:
            db_engine: Optional engine used to create a dedicated session factory. When omitted, the module-level
                factory is used.
            expire_on_commit: Whether ORM objects created by a dedicated session expire after commit. This option is
                applied only when ``db_engine`` is provided.
        """
        if db_engine is not None:
            session_maker = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=db_engine,
                expire_on_commit=expire_on_commit,
            )
            self._session = session_maker()
        else:
            global _session_maker
            self._session = _session_maker()

    def __enter__(self) -> Session:
        """
        Return the managed database session.

        Returns:
            The session created during initialization.
        """
        return self._session

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._session.close()
