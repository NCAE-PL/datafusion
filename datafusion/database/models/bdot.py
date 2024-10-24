from geoalchemy2 import Geometry
from sqlalchemy import Boolean, Column, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declared_attr
from sqlalchemy_json import mutable_json_type

from datafusion.database.models.base_class import Base


class BDOT(Base):
    __tablename__ = "bdot"

    id = Column(Integer, primary_key=True)
    import_id = Column(Integer, ForeignKey("import_metadata.id", ondelete="CASCADE"))
    funkcja_ogolna = Column(String)
    funkcja_szczegolowa = Column(String)
    liczba_kondygnacji = Column(Integer)
    kst = Column(String)
    czy_zabytek = Column(Boolean)
    other = Column(mutable_json_type(dbtype=JSONB, nested=True))
    geom = Column(Geometry("Multipolygon", spatial_index=False))

    @declared_attr
    def __table_args__(self) -> tuple[Index]:
        return (
            Index(
                "idx_{}_geom".format(self.__tablename__),
                "geom",
                postgresql_using="gist",
            ),
        )
