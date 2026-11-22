from sqlalchemy import Column, DateTime, Float, Integer

from datafusion.database.models.base_class import Base


class PVGis(Base):
    """Represent photovoltaic and meteorological time-series data from PVGIS.

    Attributes:
        latitude: Geographic latitude.
        longitude: Geographic longitude.
        peakpower: Configured peak power of the photovoltaic system.
        loss: Configured system loss.
        time: Timestamp associated with the measurements.
        P - PV system power units: W
        G_i - Global irradiance on the inclined plane (plane of the array) units: W/m2
        H_sun - Sun height units: degree
        T2m 2-m air temperature units: degree Celsius
        WS10m - 10-m total wind speed: units m/s
        Int - 1 means solar radiation values are reconstructed

    Note:
        The code does not identify the units of ``peakpower`` and ``loss`` or the timezone of ``time``. Verify these
        details against the PVGIS import source and API configuration.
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
