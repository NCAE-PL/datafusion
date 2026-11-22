from abc import ABC, abstractmethod
from pathlib import Path

from sqlalchemy.engine import Engine

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.configs.kiut_config import KIUTConfig
from datafusion.configs.pvgis_config import PVGISConfig
from datafusion.database.models.import_metadata import ImportMetadata
from datafusion.database.session import create_schema_if_not_exists
from datafusion.utils.crud import create_import_metadata

_ALLOWED_CONFIGS_T = AddressConfig | BDOTConfig | CEEBConfig | KIUTConfig | PVGISConfig


class Reader(ABC):
    """Define the common interface and metadata helpers for data readers."""

    @abstractmethod
    def run(self) -> None:
        """Run the reader-specific import workflow.

        Raises:
            NotImplementedError: When a subclass does not implement the method.
        """
        pass

    @staticmethod
    def get_meta_obj(
        table_name: str,
        config: _ALLOWED_CONFIGS_T,
        engine: Engine,
        use_tmp_schema: bool = True,
    ) -> ImportMetadata:
        """Create import metadata and optionally ensure that the staging schema exists.

        Args:
            table_name: Destination table associated with the import.
            config: Reader configuration serialized into import metadata.
            engine: SQLAlchemy engine used for metadata creation and schema inspection.
            use_tmp_schema: Whether to create the configured temporary schema when it is absent.

        Returns:
            Created import-metadata database object.

        Side Effects:
            Inserts import metadata and may create a database schema.
        """
        meta_obj = create_import_metadata(
            db_engine=engine,
            table_name=table_name,
            metadata={"config": dict(config)},
        )
        if use_tmp_schema:
            create_schema_if_not_exists(schema=config.tmp_table_schema, engine=engine)
        return meta_obj

    @staticmethod
    def _cast_all_paths_to_str(
        config: BDOTConfig | CEEBConfig,
    ) -> BDOTConfig | CEEBConfig:
        for k, v in config.__dict__.items():
            if isinstance(v, Path):
                setattr(config, k, str(v))
        return config
