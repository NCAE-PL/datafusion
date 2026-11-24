"""SQL helpers for building JSON columns, inserts, and calling stored procedures."""

import logging

from sqlalchemy import Column, Table, column, func, select, text
from sqlalchemy.dialects.postgresql import Insert
from sqlalchemy.engine import Engine
from sqlalchemy.sql.elements import Label

from datafusion.database.session import SessionContext

_logger = logging.getLogger(__name__)


def build_json_column(
    jsonized_columns: list[Column],
) -> Label:
    """Build a JSON column expression that strips null values.

    Args:
        jsonized_columns: Columns to serialize into the JSON object.

    Returns:
        SQLAlchemy label expression producing the JSON object.
    """
    tmp_alias = "d"
    json_ = func.json_strip_nulls(
        func.row_to_json(
            select(column(tmp_alias)).select_from(select(*jsonized_columns).alias(tmp_alias)).scalar_subquery()
        )
    )
    return json_


def build_insert(columns: list[Column], source: Table, destination: Table) -> Insert:
    """Build an insert statement selecting data from a source table.

    Args:
        columns: Columns to select from the source table.
        source: Source table of the data.
        destination: Destination table of the insert.

    Returns:
        Insert statement populated from the source table.
    """
    sel = select(columns).select_from(source)
    ins = destination.insert().from_select(sel.subquery().columns, sel)
    return ins


def create_procedure(db_engine: Engine, procedure: str) -> None:
    """Create a stored procedure in the database.

    Args:
        db_engine: SQLAlchemy engine used to execute the statement.
        procedure: SQL statement defining the procedure.
    """
    with SessionContext(db_engine) as db:
        db.execute(procedure)
        db.commit()


def call_procedure(db_engine: Engine, procedure_name: str, *parameters) -> None:
    """Call a stored procedure with positional parameters.

    Args:
        db_engine: SQLAlchemy engine used to execute the statement.
        procedure_name: Name of the procedure to call.
        *parameters: Positional values bound to the procedure parameters.
    """
    with SessionContext(db_engine) as db:
        binded_params = {f"param{i}": value for i, value in enumerate(parameters)}
        placeholders = ", ".join(f":{k}" for k in binded_params.keys())
        sanitized_procedure_name = str(column(procedure_name))
        stm = f"CALL {sanitized_procedure_name}({placeholders})"
        db.execute(text(stm), binded_params)
        _logger.debug("Calling: `%s` with params: %s", stm, binded_params)
        db.commit()
