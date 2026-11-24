"""ORM model for PVGIS solar radiation data."""

from sqlalchemy import Column, DateTime, Float, Integer

from datafusion.database.models.base_class import Base


class PVGis(Base):
    """PVGIS solar radiation and photovoltaic output data.

    Stores PVGIS time-series variables for a location and time. ``P`` is
    PV system power in W, ``Gi`` is global irradiance on the inclined plane
    in W/m2, ``H_sun`` is sun height in degrees, ``T2m`` is 2-m air
    temperature in degrees Celsius, ``WS10m`` is 10-m total wind speed in
    m/s, and ``Int`` equals 1 when solar radiation values are reconstructed
    rather than measured.
    """

    __tablename__: str = "pvgis"

    id = Column(Integer, primary_key=True)
    latitude = Column(Float)
    longitude = Column(Float)
    peakpower = Column(Float)
    loss = Column(Float)
    time = Column(DateTime)
    P = Column(Float)
    Gi = Column(Float)
    H_sun = Column(Float)
    T2m = Column(Float)
    WS10m = Column(Float)
    Int = Column(Float)
