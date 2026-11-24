"""CRUD helpers for importing metadata and data frames into the database."""

from __future__ import annotations

import logging
from typing import Any, Literal

from pandas import DataFrame, read_sql
from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import NoSuchTableError, SQLAlchemyError
from sqlalchemy.orm import Session

from datafusion.database.models.import_metadata import ImportMetadata
from datafusion.database.models.kiut_layer import KIUTLayer
from datafusion.database.models.mapping_import_to_terc import MappingImportToTerc
from datafusion.database.session import SessionContext

_logger = logging.getLogger(__name__)

metadata = MetaData()


def create_import_metadata(db_engine: Engine, table_name: str, metadata: dict[str, Any]) -> ImportMetadata | None:
    """Create an import metadata record for a table.

    Args:
        db_engine: SQLAlchemy engine used to open a session.
        table_name: Name of the imported table.
        metadata: Metadata payload to persist.

    Returns:
        The created record, or None when the metadata table does not exist yet.
    """
    try:
        with SessionContext(db_engine) as session:
            obj = ImportMetadata(table_name=table_name, meta=metadata)
            session.add(obj)
            session.commit()
        return obj
    except SQLAlchemyError as e:
        # Handle case where table doesn't exist yet (first-time setup)
        if "does not exist" in str(e) or "UndefinedTable" in str(e):
            _logger.info(f"import_metadata table does not exist yet, cannot create metadata for {table_name}")
            return None
        raise


def create_import_to_terc_mapping(db_engine: Engine, import_id: int, terc: str) -> MappingImportToTerc:
    """Create a mapping between an import and a TERC unit.

    Args:
        db_engine: SQLAlchemy engine used to open a session.
        import_id: Identifier of the import.
        terc: TERC code of the administrative unit.

    Returns:
        The created mapping, or None when the mapping table does not exist yet.
    """
    try:
        with SessionContext(db_engine) as session:
            obj = MappingImportToTerc(import_id=import_id, terc=terc)
            session.add(obj)
            session.commit()
            return obj
    except SQLAlchemyError as e:
        # Handle case where tables don't exist yet (first-time setup)
        if "does not exist" in str(e) or "UndefinedTable" in str(e):
            _logger.info(f"import_to_terc table does not exist yet, cannot create mapping for import_id {import_id}")
            return None
        raise


def get_kiut_layer_by_name(db_engine: Engine, layer_name: str) -> KIUTLayer:
    """Get a KIUT layer record by its name.

    Args:
        db_engine: SQLAlchemy engine used to open a session.
        layer_name: Name of the KIUT layer.

    Returns:
        The matching KIUT layer record.
    """
    with SessionContext(db_engine) as session:
        obj = session.query(KIUTLayer).filter(KIUTLayer.name == layer_name).one()
        return obj


def get_process_state(process_name: str, terc: str, engine: Engine) -> dict | None:
    """Get process state from import_metadata table."""
    try:
        with SessionContext(engine) as session:
            meta = session.query(ImportMetadata).filter(ImportMetadata.table_name == f"{process_name}_{terc}").first()
            if meta and meta.meta:
                return meta.meta
            return None
    except SQLAlchemyError as e:
        # Handle case where table doesn't exist yet (first-time setup)
        if "does not exist" in str(e) or "UndefinedTable" in str(e):
            _logger.info(f"import_metadata table does not exist yet for {process_name}_{terc}, assuming first run")
            return None
        raise


def save_process_state(
    process_name: str,
    terc: str,
    step: int,
    status: str,
    engine: Engine,
    checkpoint_data: dict[str, Any] | None = None,
) -> None:
    """Save process state and optional checkpoint data, replacing the previous snapshot."""
    try:
        with SessionContext(engine) as session:
            meta = session.query(ImportMetadata).filter(ImportMetadata.table_name == f"{process_name}_{terc}").first()

            data = {**(checkpoint_data or {}), "step": step, "status": status}

            if meta:
                meta.meta = data
            else:
                obj = ImportMetadata(table_name=f"{process_name}_{terc}", meta=data)
                session.add(obj)
            session.commit()
    except SQLAlchemyError as e:
        # Handle case where table doesn't exist yet (first-time setup)
        if "does not exist" in str(e) or "UndefinedTable" in str(e):
            _logger.info(f"import_metadata table does not exist yet for {process_name}_{terc}, cannot save state")
            return
        raise


def get_kiut_layer_name_to_id_dict(session: Session) -> dict[str, int]:
    """Build a mapping of KIUT layer names to their identifiers.

    Args:
        session: SQLAlchemy session used to query KIUT layers.

    Returns:
        Dictionary mapping layer names to layer identifiers.
    """
    return {obj.name: obj.id for obj in session.query(KIUTLayer).all()}


def load_dataframe_from_db(
    engine: Engine,
    table_name: str,
    columns: list[str] | None = None,
    allow_empty: bool = False,
) -> DataFrame:
    """Load a table from the database into a pandas DataFrame.

    Args:
        engine: SQLAlchemy engine for database connection.
        table_name: Name of the table to load.
        columns: Optional list of column names to load. If None, loads all columns.
        allow_empty: If True, allows loading empty tables without raising an error.

    Returns:
        DataFrame containing the table data.

    Raises:
        ValueError: If table_name is empty or contains invalid characters.
        RuntimeError: If table does not exist or is empty (when allow_empty=False).
        SQLAlchemyError: If database operation fails.
    """
    # Input validation
    if not table_name or not table_name.strip():
        raise ValueError("Table name cannot be empty")

    table_name = table_name.strip()

    try:
        # Load table metadata directly - this will raise NoSuchTableError if table doesn't exist
        table_obj = Table(table_name, metadata, autoload_with=engine)
        if table_obj is None:
            raise NoSuchTableError(f"Table '{table_name}' does not exist.")

        # Build query with optional column selection
        if columns:
            # Validate columns exist in table
            table_columns = set(table_obj.c.keys())
            invalid_columns = set(columns) - table_columns
            if invalid_columns:
                raise ValueError(
                    f"Table '{table_name}': Invalid columns: {invalid_columns}. Available columns: {table_columns}"
                )
            query = table_obj.select().with_only_columns(*[table_obj.c[col] for col in columns])
        else:
            query = table_obj.select()

        # Load data with proper error handling
        _logger.info(f"Loading table '{table_name}' from database")
        df = read_sql(query, engine)

        # Handle empty table case
        if not allow_empty and df.empty:
            raise RuntimeError(f"Table '{table_name}' is empty. Use allow_empty=True to load empty tables.")

        _logger.info(f"Loaded {len(df)} rows from '{table_name}'")
        return df

    except NoSuchTableError as e:
        raise NoSuchTableError(f"Table '{table_name}' does not exist.") from e
    except SQLAlchemyError as e:
        _logger.error(f"Database error loading table '{table_name}': {e}")
        raise
    except Exception as e:
        _logger.error(f"Unexpected error loading table '{table_name}': {e}")
        raise


def save_dataframe_to_db(
    engine: Engine,
    df: DataFrame,
    table_name: str,
    if_exists: Literal["fail", "replace", "append"] = "replace",
    chunk_size: int = 10000,
    add_index_column: str | None = None,
) -> None:
    """Safely save DataFrame to database with error handling.

    Args:
        engine: SQLAlchemy engine
        df: pandas DataFrame
        table_name: target table name
        if_exists: 'replace', 'append', or 'fail'
        chunk_size: number of rows per insert chunk
        add_index_column: optional column name for auto-increment integer values
    """
    try:
        with engine.begin() as connection:  # Auto-commits on success, rolls back on error
            df_to_save = df
            if add_index_column:
                start_value: int = 1
                if if_exists == "append":
                    try:
                        table_obj = Table(table_name, MetaData(), autoload_with=connection)
                        max_value = connection.execute(select(func.max(table_obj.c[add_index_column]))).scalar()
                        if max_value is not None:
                            start_value = int(max_value) + 1
                    except NoSuchTableError:
                        start_value = 1
                df_to_save = df.copy()
                df_to_save.insert(0, add_index_column, range(start_value, start_value + len(df_to_save)))

            df_to_save.to_sql(
                table_name,
                connection,
                if_exists=if_exists,
                index=False,
                chunksize=chunk_size,
                method="multi",  # Faster for many rows
            )
        logging.info(f"Successfully saved {len(df)} rows to {table_name}")

    except SQLAlchemyError as e:
        logging.error(f"Database error: {e}")
        raise
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        raise
    finally:
        engine.dispose()  # Clean up connection pool
