"""Shared base classes for data source readers.

This module defines the abstract ``Reader`` interface implemented by every
data source reader, along with helpers for recording import metadata.
"""

from abc import ABC, abstractmethod
from pathlib import Path

from sqlalchemy.engine import Engine

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.pvgis_config import PVGISConfig
from datafusion.database.models.import_metadata import ImportMetadata
from datafusion.database.session import create_schema_if_not_exists
from datafusion.utils.crud import create_import_metadata

_ALLOWED_CONFIGS_T = AddressConfig | BDOTConfig | BordersConfig | CEEBConfig | PVGISConfig


class Reader(ABC):
    """Abstract base class for data source readers.

    Each concrete reader implements :meth:`run` to fetch data from its
    external source and persist it to the database.
    """

    @abstractmethod
    def run(self) -> bool | None:
        """Execute the reader's import operation.

        Returns:
            An implementation-specific boolean result, or None.
        """
        pass

    @staticmethod
    def get_meta_obj(
        table_name: str,
        config: _ALLOWED_CONFIGS_T,
        engine: Engine,
        use_tmp_schema: bool = True,
    ) -> ImportMetadata:
        """Create an import metadata entry for the given table.

        Args:
            table_name: Name of the destination table the import targets.
            config: Reader configuration snapshot stored with the metadata.
            engine: SQLAlchemy engine used to persist the metadata row.
            use_tmp_schema: Whether to create the configured staging schema
                if it does not exist yet.

        Returns:
            The created import metadata record.

        Raises:
            RuntimeError: If the metadata record could not be created.
        """
        meta_obj = create_import_metadata(
            db_engine=engine,
            table_name=table_name,
            metadata={"config": dict(config)},
        )
        if meta_obj is None:
            raise RuntimeError(f"Could not create import metadata for table {table_name}")
        if use_tmp_schema:
            create_schema_if_not_exists(schema=config.tmp_table_schema, engine=engine)
        return meta_obj

    @staticmethod
    def _cast_all_paths_to_str(
        config: BDOTConfig | CEEBConfig,
    ) -> BDOTConfig | CEEBConfig:
        """Convert any ``Path`` config values to plain strings in place.

        Args:
            config: BDOT or CEEB configuration whose path values are cast.

        Returns:
            The same config object with path values replaced by strings.
        """
        for k, v in config.__dict__.items():
            if isinstance(v, Path):
                setattr(config, k, str(v))
        return config
