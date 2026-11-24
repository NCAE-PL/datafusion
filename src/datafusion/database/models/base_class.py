"""Declarative base class and shared metadata for ORM models."""

from importlib.metadata import metadata  # noqa
from typing import Any

from sqlalchemy import MetaData
from sqlalchemy.ext.declarative import as_declarative, declared_attr

meta = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)


@as_declarative(metadata=meta)
class Base:
    """Declarative base for all ORM models with automatic table names."""

    id: Any
    __name__: str

    # Generate __tablename__ automatically
    @declared_attr
    def __tablename__(self) -> str:
        """Return the table name derived from the model class name."""
        return self.__name__.lower()
