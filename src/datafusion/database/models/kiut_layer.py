from sqlalchemy import Column, SmallInteger, String

from datafusion.database.models.base_class import Base


class KIUTLayer(Base):
    """Represent a utility-network layer available to KIUT map records."""

    id = Column(SmallInteger, primary_key=True)
    name = Column(String)
