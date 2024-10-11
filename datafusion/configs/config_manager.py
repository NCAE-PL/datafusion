import configparser
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Self

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.exceptions import ConfigManagerValidationException
from datafusion.configs.kiut_config import (
    AnalyzeColorsOnMapConfig,
    KIUTConfig,
    KIUTImportParams,
    NotBlankMapConfig,
    PolygonizationMethodsConfig_T,
    WMSConfig,
)
from datafusion.configs.teryt_config import TerytConfig
from datafusion.constants import BACKGROUND_RGBA
from datafusion.kiut.layers import LAYERS_COLORS, AllowedLayerNames
from datafusion.utils.typings import RGBA_T

_logger = logging.getLogger(__name__)


POLYGONIZATION_LABEL: Final[str] = "polygonization"
KIUT_LABEL: Final[str] = "kiut"
KIUT_IMPORT_PARAMS_LABEL: Final[str] = "kiut_import_params"
BORDERS_LABEL: Final[str] = "borders"
LAYERS_COLORS_LABEL: Final[str] = "layers_colors"
WMS_LABEL: Final[str] = "wms"
POLYGONIZATION_NOT_BLANK_MAP_LABEL: Final[str] = "NOT_BLANK_MAP"
POLYGONIZATION_ANALYZE_COLORS_ON_MAP_LABEL: Final[str] = "ANALYZE_COLORS_ON_MAP"
BDOT_LABEL: Final[str] = "bdot"
CEEB_LABEL: Final[str] = "ceeb"
PVGIS_LABEL: Final[str] = "pvgis"
TERYT_LABEL: Final[str] = "teryt"

LAYERS_LABEL: Final[str] = "layers"
TERC_LABEL: Final[str] = "terc"

_DEFAULT_CONFIG_SECTIONS = [
    BDOT_LABEL,
    KIUT_LABEL,
    KIUT_IMPORT_PARAMS_LABEL,
    CEEB_LABEL,
    PVGIS_LABEL,
    TERYT_LABEL,
    BORDERS_LABEL,
    POLYGONIZATION_LABEL,
    LAYERS_COLORS_LABEL,
    WMS_LABEL,
]


class ConfigManagerMeta(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            instance = super().__call__(*args, **kwargs)
            cls._instances[cls] = instance
        return cls._instances[cls]


@dataclass(frozen=True)
class ConfigManager(metaclass=ConfigManagerMeta):
    bdot: BDOTConfig
    teryt: TerytConfig
    border: BordersConfig
    kiut_config: KIUTConfig
    kiut_import_params: KIUTImportParams
    ceeb: CEEBConfig

    @classmethod
    def from_config_ini(cls, path: Path) -> Self:
        if not path.exists() or path.suffix != ".ini":
            raise ConfigManagerValidationException(
                f"Path: {path} does not exist or it is not an 'ini' extension."
            )
        config = configparser.ConfigParser()
        config.read(path)
        cls._validate_sections(config)

        bdot_config = BDOTConfig(**config["bdot"])
        teryt_config = TerytConfig(**config["teryt"])
        borders_config = BordersConfig(**config[BORDERS_LABEL])
        kiut_config = cls.parse_kiut(config)
        kiut_import_params = cls.parse_kiut_import_params(config)
        ceeb_config = CEEBConfig(**config["ceeb"])

        return cls(
            bdot=bdot_config,
            teryt=teryt_config,
            border=borders_config,
            kiut_config=kiut_config,
            kiut_import_params=kiut_import_params,
            ceeb=ceeb_config,
        )

    @staticmethod
    def parse_kiut(config) -> KIUTConfig:
        kiut_sec = config[KIUT_LABEL] if KIUT_LABEL in config else None
        polygonization_sec = (
            config[POLYGONIZATION_LABEL] if POLYGONIZATION_LABEL in config else None
        )
        layers_sec = (
            config[LAYERS_COLORS_LABEL] if LAYERS_COLORS_LABEL in config else None
        )

        _logger.info("Parsing KIUT config")
        grid_existence_threshold = polygonization_sec.getfloat(
            "grid_existence_threshold"
        )
        polygonization_config = ConfigManager.get_polygonization_config(
            polygonization_sec=polygonization_sec,
            layers_sec=layers_sec,
            grid_existence_threshold=grid_existence_threshold,
        )
        wms_config = WMSConfig(**config[WMS_LABEL])
        _logger.debug("Polygonization methods")
        kiut_config = KIUTConfig(
            number_of_slices_of_image_size=int(
                kiut_sec.get("number_of_slices_of_image_side")
            ),
            grid_existence_threshold=grid_existence_threshold,
            polygonization=polygonization_config,
            wms=wms_config,
        )
        return kiut_config

    @staticmethod
    def parse_kiut_import_params(config) -> KIUTImportParams:
        kiut_import_params_sec = (
            config[KIUT_IMPORT_PARAMS_LABEL]
            if KIUT_IMPORT_PARAMS_LABEL in config
            else None
        )
        layers_split = kiut_import_params_sec[LAYERS_LABEL].split(",")
        layers = tuple([AllowedLayerNames(layer.strip()) for layer in layers_split])
        return KIUTImportParams(terc=kiut_import_params_sec[TERC_LABEL], layers=layers)

    @staticmethod
    def get_polygonization_config(
        polygonization_sec: configparser.SectionProxy,
        layers_sec: configparser.SectionProxy,
        grid_existence_threshold: float,
    ) -> PolygonizationMethodsConfig_T:
        poly_method = polygonization_sec.get("method")
        if poly_method == POLYGONIZATION_ANALYZE_COLORS_ON_MAP_LABEL:
            if "background_rgba" in polygonization_sec:
                background_rgba = ConfigManager.get_rgba_from_string(
                    polygonization_sec["background_rgba"]
                )
            else:
                background_rgba = BACKGROUND_RGBA
            if layers_sec is None:
                layers_colors = LAYERS_COLORS
                _logger.warning(
                    "Layers colors not specified in config. Using default ones: %s",
                    layers_colors,
                )
            else:
                layers_colors = {
                    AllowedLayerNames(key): ConfigManager.get_rgba_from_string(value)
                    for key, value in layers_sec.items()
                }
                for layer in AllowedLayerNames:
                    if (
                        layer not in layers_colors
                        and layer != AllowedLayerNames.przewod_specjalny
                    ):
                        raise ValueError("Missing value for layer: %s", layer.value)

            polygonization_method = AnalyzeColorsOnMapConfig(
                grid_existence_threshold=grid_existence_threshold,
                background_rgba=background_rgba,
                layers_colors=layers_colors,
            )
        else:
            polygonization_method = NotBlankMapConfig(
                grid_existence_threshold=grid_existence_threshold
            )
            if poly_method is None:
                _logger.warning("Using default method NOT BLANK MAP LABEL")
            elif poly_method == POLYGONIZATION_NOT_BLANK_MAP_LABEL:
                _logger.warning("Using NOT BLANK MAP LABEL")

        return polygonization_method

    @staticmethod
    def get_rgba_from_string(input_str: str) -> RGBA_T:
        split_str = input_str.split(",")
        if len(split_str) != 4:
            raise ValueError(f"Invalid RGBA string format: {input_str}")

        rgba = tuple([int(color) for color in split_str])
        return rgba  # type: ignore

    @staticmethod
    def _validate_sections(config: configparser.ConfigParser) -> None:
        diff = [s for s in config.sections() if s not in _DEFAULT_CONFIG_SECTIONS]
        if diff:
            raise ConfigManagerValidationException(
                f"Sections defined in config file are invalid: {diff}"
            )
