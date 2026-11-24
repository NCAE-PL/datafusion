"""ORM model for KIUT utility layer definitions."""

from sqlalchemy import Column, SmallInteger, String

from datafusion.database.models.base_class import Base


class KIUTLayer(Base):
    """A named KIUT utility layer with its database identifier."""

    id = Column(SmallInteger, primary_key=True)
    name = Column(String)
