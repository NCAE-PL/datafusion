"""ORM model for BDOT10k geospatial features."""

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, Column, ForeignKey, Index, Integer, String
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declared_attr
from sqlalchemy_json import mutable_json_type

from datafusion.database.db_settings import db_settings
from datafusion.database.models.base_class import Base


class BDOT10k(Base):
    """A BDOT10k database feature with geometry and attribute data.

    Attributes:
        identyfikator: Feature identifier.
        funkcja_ogolna: General function of the feature.
        funkcja_szczegolowa: Detailed functions of the feature.
        liczba_kondygnacji: Number of storeys.
        kst: Land use code.
        czy_zabytek: Whether the feature is a heritage site.
        other: Additional source attributes stored as JSON.
        geom: Multipolygon geometry in the configured SRID.
    """

    __tablename__ = "bdot10k"

    id = Column(Integer, primary_key=True)
    import_id = Column(Integer, ForeignKey("import_metadata.id", ondelete="CASCADE"))
    identyfikator = Column(String)
    funkcja_ogolna = Column(String)
    funkcja_szczegolowa = Column(postgresql.ARRAY(String))
    liczba_kondygnacji = Column(Integer)
    kst = Column(String)
    czy_zabytek = Column(Boolean)
    other = Column(mutable_json_type(dbtype=JSONB, nested=True))
    geom = Column(Geometry("Multipolygon", spatial_index=False, srid=db_settings.DB_SRID))

    @declared_attr
    def __table_args__(self) -> tuple[Index]:
        """Create a GiST index on the geometry column."""
        return (
            Index(
                f"idx_{self.__tablename__}_geom",
                "geom",
                postgresql_using="gist",
            ),
        )
