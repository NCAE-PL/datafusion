"""Configuration loading, validation, and global value injection."""

import json
import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.global_config import GlobalConfig
from datafusion.configs.kiut_config import KIUTConfig
from datafusion.configs.merge_config import MergeConfig
from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.configs.pvgis_config import PVGISConfig

_logger = logging.getLogger(__name__)


class ConfigError(Exception):
    """Raised when a configuration cannot be loaded or validated."""


_ALLOWED_EXTENSION = {".json", ".yml", ".yaml"}


class _IncludeSafeLoader(yaml.SafeLoader):
    """YAML SafeLoader supporting local !include resolution."""


def _include_constructor(loader: _IncludeSafeLoader, node: yaml.Node) -> Any:
    filename = loader.construct_scalar(node)
    base_dir = Path(getattr(loader, "_base_dir", ""))

    if not base_dir:
        raise ConfigError("Config directory not set for include resolution")

    include_path = (base_dir / filename).resolve()

    if not include_path.exists() or not include_path.is_file():
        raise ConfigError(f"Included file not found: {include_path}")

    try:
        with include_path.open(encoding="utf-8") as included_file:
            nested_loader = _IncludeSafeLoader(included_file)
            nested_loader._base_dir = include_path.parent
            try:
                return nested_loader.get_single_data()
            finally:
                nested_loader.dispose()
    except yaml.YAMLError as error:
        raise ConfigError(f"Error parsing included YAML file: {include_path}. {error}") from error


_IncludeSafeLoader.add_constructor("!include", _include_constructor)


class Config(BaseModel):
    """Validated configuration of all data source sections."""

    global_config: GlobalConfig
    bdot: BDOTConfig
    kiut: KIUTConfig
    borders: BordersConfig
    ceeb: CEEBConfig
    address: AddressConfig
    pvgis: PVGISConfig
    merge_config: MergeConfig
    postprocessing: PostprocessingConfig

    model_config = {"extra": "forbid"}

    @classmethod
    def from_file(cls, path: Path) -> "Config":
        """Load and validate a configuration from a YAML or JSON file.

        Args:
            path: Path to a `.yml`, `.yaml`, or `.json` file. YAML supports
                relative `!include` directives.

        Returns:
            The validated configuration.

        Raises:
            ConfigError: If the file cannot be loaded or the configuration is invalid.
        """
        suffix = path.suffix.lower()
        if not path.exists() or suffix not in _ALLOWED_EXTENSION:
            raise ConfigError(
                f"File: {path} does not exist or it is not in expected extensions: {sorted(_ALLOWED_EXTENSION)}"
            )
        if suffix == ".json":
            return cls.from_json(path)
        return cls.from_yml(path)

    @classmethod
    def from_yml(cls, yml_path: Path) -> "Config":
        """Load and validate a configuration from a YAML file.

        Args:
            yml_path: Path to the YAML file. Relative ``!include`` directives are resolved.

        Returns:
            The validated configuration.

        Raises:
            ConfigError: If the file cannot be read or the configuration is invalid.
        """
        try:
            with yml_path.open(encoding="utf-8") as config_file:
                loader = _IncludeSafeLoader(config_file)
                loader._base_dir = yml_path.parent.resolve()
                try:
                    config = loader.get_single_data()
                finally:
                    loader.dispose()
        except OSError as error:
            raise ConfigError(f"Error reading YML file: {yml_path}. {error}") from error
        except yaml.YAMLError as error:
            _logger.error("Error parsing YML file: %s %s", yml_path, error)
            raise ConfigError(f"Error parsing YML file: {yml_path}. {error}") from error

        return cls._build_from_mapping(config, source=f"yaml:{yml_path}")

    @classmethod
    def from_dict(cls, config_dict: dict[str, Any], validate_files: bool = True) -> "Config":
        """Build and validate a configuration from a mapping.

        Args:
            config_dict: Mapping of configuration sections and global settings.
            validate_files: Whether to validate CEEB input files. Set to false
                to skip those file checks, for example in tests.

        Returns:
            The validated configuration.

        Raises:
            ConfigError: If the configuration is invalid.
        """
        return cls._build_from_mapping(config_dict, source="dict", validate_files=validate_files)

    @classmethod
    def from_json(cls, json_path: Path) -> "Config":
        """Load and validate a configuration from a JSON file.

        Args:
            json_path: Path to the JSON file.

        Returns:
            The validated configuration.

        Raises:
            ConfigError: If the file cannot be read or the configuration is invalid.
        """
        try:
            with json_path.open(encoding="utf-8") as config_file:
                config = json.load(config_file)
        except OSError as error:
            raise ConfigError(f"Error reading JSON file: {json_path}. {error}") from error
        except json.JSONDecodeError as error:
            _logger.error("Error parsing JSON file: %s %s", json_path, error)
            raise ConfigError(f"Error parsing JSON file: {json_path}. {error}") from error

        return cls._build_from_mapping(config, source=f"json:{json_path}")

    @classmethod
    def _build_from_mapping(
        cls,
        config_mapping: dict[str, Any] | None,
        source: str,
        validate_files: bool = True,
    ) -> "Config":
        if not isinstance(config_mapping, dict):
            raise ConfigError(
                f"Invalid configuration root in {source}: expected mapping, got {type(config_mapping).__name__}"
            )

        config = dict(config_mapping)

        try:
            global_config_data = config.pop("global", {})
            global_config = GlobalConfig(**global_config_data)

            cls._inject_global_config(config, global_config)

            if not validate_files and "ceeb" in config and config["ceeb"]:
                config["ceeb"]["skip_file_validation"] = True

            return cls(**config)
        except ValidationError as error:
            raise ConfigError(f"Config validation failed for {source}. {error}") from error

    @classmethod
    def _inject_global_config(cls, config: dict[str, Any], global_config: GlobalConfig) -> None:
        """Inject global config values into sub-configs that need them.

        Args:
            config: The configuration dictionary to update.
            global_config: The GlobalConfig object containing global values.
        """
        terc = global_config.terc
        tmp_table_schema = global_config.tmp_table_schema
        output_folder = global_config.output_folder
        input_folder = global_config.input_folder

        section_defaults: dict[str, dict[str, Any]] = {
            "bdot": {"terc": terc, "tmp_table_schema": tmp_table_schema},
            "kiut": {"terc": terc},
            "ceeb": {"terc": terc, "tmp_table_schema": tmp_table_schema},
            "address": {"terc": terc, "tmp_table_schema": tmp_table_schema},
            "borders": {"terc": terc, "tmp_table_schema": tmp_table_schema},
            "pvgis": {"tmp_table_schema": tmp_table_schema},
            "merge_config": {"terc": terc, "output_path": output_folder},
            "postprocessing": {"terc": terc, "output_path": output_folder, "input_path": input_folder},
        }

        for section_name, defaults in section_defaults.items():
            if section_name not in config:
                continue

            section = config[section_name]
            if section is None:
                section = {}
                config[section_name] = section

            if not isinstance(section, dict):
                raise ConfigError(
                    f"Invalid section '{section_name}': expected mapping or null, got {type(section).__name__}"
                )

            # No backward compatibility: explicit section values override global defaults.
            for key, value in defaults.items():
                section.setdefault(key, value)

        # Add global_config back to the config dict
        config["global_config"] = global_config
