import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.ceeb_config import CEEBConfig
from datafusion.constants import CEEB_BOOLEAN_COLUMNS
from datafusion.database.db_settings import DBSettings
from datafusion.database.models.ceeb import CEEB
from datafusion.readers.base_reader import Reader
from datafusion.utils.ceeb_validator import CEEBValidator, get_valid_structure
from datafusion.utils.utils import FALSE_VALUES, TRUE_VALUES

_logger = logging.getLogger(__name__)


class CEEBReader(Reader):
    def __init__(
        self,
        config: CEEBConfig,
        session: Session,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        self.config = config
        self.db_settings = db_settings
        self.session = session
        self.engine = engine

    def run(self) -> None:
        _logger.info("Running CEEB reader")
        data = self.read_from_file(Path(self.config.file_path))
        self.validate(data=data)
        _logger.info("Getting meta obj")
        meta_obj = self.get_meta_obj(
            session=self.session,
            table_name=CEEB.__tablename__,
            config=self.config,
            engine=self.engine,
        )
        data["import_id"] = meta_obj.id
        _logger.info("Saving data to database")
        data.to_sql(
            name=CEEB.__tablename__,
            con=self.engine,
            if_exists="replace",
            index=True,
            index_label="id",
        )
        _logger.info("Commiting changes to database")
        self.session.commit()

    @staticmethod
    def validate(data: pd.DataFrame) -> None:
        columns_dict = {str(col): str(dtype.name) for col, dtype in data.dtypes.items()}
        valid_structure = get_valid_structure()
        CEEBValidator(
            columns_dict=columns_dict,
            valid_structure=valid_structure,
        ).validate(data)

    @staticmethod
    def read_from_file(file_path: Path) -> pd.DataFrame:
        _logger.info("Reading from file %s", file_path)
        data = pd.read_csv(
            file_path,
            true_values=TRUE_VALUES,
            false_values=FALSE_VALUES,
        )
        _logger.info("File has been read")
        data[CEEB_BOOLEAN_COLUMNS] = data[CEEB_BOOLEAN_COLUMNS].fillna(False)
        return data
