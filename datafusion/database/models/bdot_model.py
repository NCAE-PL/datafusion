from geoalchemy2 import Geometry
from sqlalchemy import Integer, ForeignKey, String, Boolean, Index, Column
from sqlalchemy.orm import declared_attr

from datafusion.database.models.base import Base


class BDOT(Base):
    __tablename__ = "bdot"

    id = Column(Integer, primary_key=True)
    import_id = Column(Integer, ForeignKey("import_metadata.id", ondelete="CASCADE"))
    identifier = Column(String)
    general_function = Column(String)
    special_function = Column(String)
    nfloors = Column(Integer)
    kst = Column(String)
    is_monument = Column(Boolean)
    geom = Column(Geometry("Polygon", spatial_index=False))

    @declared_attr
    def __table_args__(cls):
        return (
            Index(
                "idx_{}_geom".format(cls.__tablename__),
                "geom",
                postgresql_using="gist",
            ),
        )
