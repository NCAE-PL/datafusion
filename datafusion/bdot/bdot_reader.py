from io import BytesIO
from tempfile import TemporaryDirectory
from typing import BinaryIO
from pathlib import Path
import requests

from zipfile import ZipFile

from sqlalchemy import Table, column
from sqlalchemy.orm import Session

from datafusion.base_reader import Reader
from datafusion.bdot.bdot_config import BDOTConfig
from datafusion.bdot.ogr import OgrCaller
from datafusion.database.session import get_session
from datafusion.utils.crud import create_import_metadata
from datafusion.database.models.bdot import BDOT
from datafusion.database.models.base import Base


class BDOTReader(Reader):
    def __init__(self) -> None:
        self.config = BDOTConfig()

    def run(self) -> None:
        session = next(iter(get_session()))
        meta_obj = create_import_metadata(
            session=session,
            table_name=BDOT.__tablename__,
            metadata={"config": dict(self.config)},
        )
        self._get_raw_bdot_data()
        raw_table = Table(
            self.config.table_name,
            Base.metadata,
            autoload_with=session.bind,
            schema=self.config.table_schema,
        )
        self._append_bdot_table(
            session,
            meta_obj.id,
            raw_table,
            self.config.geom_col_name,
        )

    def _append_bdot_table(
        self,
        session: Session,
        import_id: int,
        raw_table: Table,
        geometry_column_name: str,
    ):
        jsonized_cols = [
            column(col.name)
            for col in raw_table.columns
            if col.name != geometry_column_name
        ]

    def _fetch_layer(self, content: BinaryIO, tmp_dir: Path) -> Path:
        with ZipFile(content) as zip:
            building_xmls = [
                file
                for file in zip.infolist()
                if self.config.layer_name in file.filename
            ]
            if len(building_xmls) == 1:
                building_xml = building_xmls[0]
            filepath = zip.extract(building_xml.filename, path=tmp_dir)
        return Path(filepath)

    def _get_raw_bdot_data(self):
        with TemporaryDirectory() as tmp_dir:
            content = BytesIO(self.read())
            layer = self._fetch_layer(content, Path(tmp_dir))
            OgrCaller(self.config.layer_name, self.config.table_name)(layer)

    def read(self) -> bytes:
        response = requests.get(self.config.url)
        return response.content
