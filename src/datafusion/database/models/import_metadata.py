"""ORM model recording metadata about data imports."""

import datetime

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy_json import mutable_json_type

from datafusion.database.models.base_class import Base


class ImportMetadata(Base):
    """Metadata about a single data import, including its timestamp.

    Attributes:
        table_name: Name of the table the import populated.
        import_datetime_utc: UTC timestamp of the import.
        meta: Additional import metadata stored as JSON.
    """

    __tablename__ = "import_metadata"

    id = Column(Integer, primary_key=True)
    table_name = Column(String)
    import_datetime_utc = Column(DateTime, default=datetime.datetime.now())
    meta = Column(mutable_json_type(dbtype=JSONB, nested=True))
