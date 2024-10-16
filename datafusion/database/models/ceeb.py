from sqlalchemy import Column, ForeignKey, Integer

from datafusion.database.models.base_class import Base


class CEEB(Base):
    __tablename__ = "ceeb"

    id = Column(Integer, primary_key=True)
    import_id = Column(Integer, ForeignKey("import_metadata.id", ondelete="CASCADE"))
