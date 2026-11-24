"""ORM model for TERC administrative division codes."""

from sqlalchemy import Column, String

from datafusion.database.models.base_class import Base


class Terc(Base):
    """A TERC code with its administrative division name and components.

    Attributes:
        kod: Full TERC code (primary key).
        woj: Voivodeship code.
        pow: County code.
        gmi: Municipality code.
        rodz: Type of the administrative unit.
        nazwa: Name of the administrative unit.
        nazwa_dod: Additional name of the administrative unit.
    """

    kod = Column(String(7), primary_key=True)
    woj = Column(String(2))
    pow = Column(String(2))
    gmi = Column(String(2))
    rodz = Column(String(1))
    nazwa = Column(String)
    nazwa_dod = Column(String)
