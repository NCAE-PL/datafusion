from sqlalchemy import Column, Table, column, func, select
from sqlalchemy.dialects.postgresql import Insert
from sqlalchemy.sql.elements import Label


def build_json_column(
    jsonized_columns: list[Column],
) -> Label:
    tmp_alias = "d"
    json_ = func.json_strip_nulls(
        func.row_to_json(
            select(column(tmp_alias))
            .select_from(select(*jsonized_columns).alias(tmp_alias))
            .scalar_subquery()
        )
    )
    return json_


def build_insert(columns: list[Column], source: Table, destination: Table) -> Insert:
    sel = select(columns).select_from(source)
    ins = destination.insert().from_select(sel.subquery().columns, sel)
    return ins
