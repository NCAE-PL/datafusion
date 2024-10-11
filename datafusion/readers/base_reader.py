from abc import ABC, abstractmethod
from pathlib import Path

from sqlalchemy.orm import Session

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.database.models.import_metadata import ImportMetadata
from datafusion.database.session import create_schema_if_not_exists, get_engine
from datafusion.utils.crud import create_import_metadata


class Reader(ABC):

    @abstractmethod
    def run(self) -> None:
        pass

    def _get_meta_obj(
        self, session: Session, table_name: str, config: BDOTConfig | CEEBConfig
    ) -> ImportMetadata:
        engine = get_engine()
        config = self._cast_all_paths_to_str(config)
        meta_obj = create_import_metadata(
            session=session,
            table_name=table_name,
            metadata={"config": dict(config)},
        )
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
