"""Define configuration models for KIUT WMS imagery and polygonization methods."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

from datafusion.constants import BACKGROUND_RGBA, POLAND_CS92_SRID
from datafusion.utils.typings import RGBA_T

KIUT_URL = "https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaUzbrojeniaTerenu"


class PolygonizationMethodNames(StrEnum):
    """Enumerate the supported polygonization method names."""

    NOT_BLANK_MAP = "NOT_BLANK_MAP"
    ANALYZE_COLORS_ON_MAP = "ANALYZE_COLORS_ON_MAP"


class IPolygonizationMethodConfig(BaseModel):
    """Define settings shared by all polygonization method configurations."""

    grid_existence_threshold: float = 0.005

    model_config = {"extra": "forbid"}


class NotBlankMapConfig(IPolygonizationMethodConfig):
    """Configure polygonization that detects any non-blank map areas."""

    method: Literal[PolygonizationMethodNames.NOT_BLANK_MAP] = PolygonizationMethodNames.NOT_BLANK_MAP

    @property
    def name(self) -> str:
        """Return the name of the polygonization method."""
        return str(self.method.value)


class AnalyzeColorsOnMapConfig(IPolygonizationMethodConfig):
    """Configure polygonization that analyzes map colors to identify areas."""

    method: Literal[PolygonizationMethodNames.ANALYZE_COLORS_ON_MAP] = PolygonizationMethodNames.ANALYZE_COLORS_ON_MAP
    background_rgba: RGBA_T = BACKGROUND_RGBA
    # layer_colors: dict[AllowedLayerNames, RGBA_T] = LAYERS_COLORS

    @property
    def name(self) -> str:
        """Return the name of the polygonization method."""
        return str(self.method.value)


PolygonizationMethodsConfig_T = NotBlankMapConfig | AnalyzeColorsOnMapConfig


class WMSConfig(BaseModel):
    """Configure WMS requests for KIUT map imagery."""

    bbox_size: int = 1000
    image_size: int = 1000
    max_connections: int = 3
    url: str = KIUT_URL
    version: str = "1.3.0"
    srid: int = POLAND_CS92_SRID  # ask server for this srid

    model_config = {"extra": "forbid"}


class KIUTConfig(BaseModel):
    """Configure KIUT layers, WMS imagery, polygonization, and territorial data."""

    terc_urzedowy_xml_path: str
    terc: str
    layers: list[str]
    polygonization: PolygonizationMethodsConfig_T
    wms: WMSConfig
    number_of_slices_of_image_side: int

    model_config = {"extra": "forbid"}
