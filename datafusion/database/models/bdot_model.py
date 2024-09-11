from geoalchemy2 import Geometry
from sqlalchemy import Integer, ForeignKey, String, Boolean, Index
from sqlalchemy.orm import declared_attr, Mapped, mapped_column

from datafusion.database.models.base import Base


class BDOT(Base):
    __tablename__ = "bdot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    import_id: Mapped[int] = mapped_column(Integer, ForeignKey("import_metadata.id", ondelete="CASCADE"))
    identifier: Mapped[str] = mapped_column(String)
    general_function: Mapped[str] = mapped_column(String)
    special_function: Mapped[str] = mapped_column(String)
    nfloors: Mapped[int] = mapped_column(Integer)
    kst: Mapped[str] = mapped_column(String)
    is_monument: Mapped[bool] = mapped_column(Boolean)
    geom: Mapped[Geometry] = mapped_column(Geometry("Polygon", spatial_index=False))

    @declared_attr
    def __table_args__(cls):
        return (
            Index(
                "idx_{}_geom".format(cls.__tablename__),
                "geom",
                postgresql_using="gist",
            ),
        )
