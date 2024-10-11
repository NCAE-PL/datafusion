from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO
from zipfile import ZipFile

import requests
from sqlalchemy import Table, bindparam, column, func
from sqlalchemy.engine import Engine
from sqlalchemy.orm.session import Session

from datafusion.configs.config_manager import ConfigManager
from datafusion.database.db_settings import DBSettings
from datafusion.database.models.base import Base
from datafusion.database.models.bdot import BDOT
from datafusion.database.session import create_schema_if_not_exists
from datafusion.readers.base_reader import Reader
from datafusion.utils.crud import create_import_metadata
from datafusion.utils.ogr import OgrCaller
from datafusion.utils.sql import build_insert, build_json_column


class BDOTReader(Reader):
    def __init__(
        self,
        config_manager: ConfigManager,
        session: Session,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        self.bdot_config = config_manager.bdot
        self.db_settings = db_settings
        self.session = session
        self.engine = engine

    def run(self) -> None:
        meta_obj = create_import_metadata(
            session=self.session,
            table_name=BDOT.__tablename__,
            metadata={"config": dict(self.bdot_config)},
        )

        full_table_name = (
            f"{self.bdot_config.tmp_table_schema}." f"{self.bdot_config.tmp_table_name}"
        )
        create_schema_if_not_exists(
            schema=self.bdot_config.tmp_table_schema, engine=self.engine
        )
        self._get_raw_bdot_data(table_name=full_table_name)
        raw_table = Table(
            self.bdot_config.tmp_table_name,
            Base.metadata,
            autoload_with=self.session.bind,
            schema=self.bdot_config.tmp_table_schema,
        )
        self._append_bdot_table(
            self.session,
            meta_obj.id,
            raw_table,
        )
        self.session.commit()

    def _append_bdot_table(
        self,
        session: Session,
        import_id: int,
        raw_table: Table,
    ):
        jsonized_cols = [
            column(col.name)
            for col in raw_table.columns
            if col.name != self.bdot_config.geom_col_name
            and col.name not in self.bdot_config.source_column_map
        ]

        geom = column(self.bdot_config.geom_col_name)
        raw_geom = func.ST_AsEWKT(geom).label(BDOT.geom.name)
        jsonized_cols.append(raw_geom)

        placeholder = "import_id"
        columns = [
            bindparam(placeholder).label(BDOT.import_id.name),
            geom.label(BDOT.geom.name),
            build_json_column(jsonized_cols).label(BDOT.other.name),
        ]
        columns.extend(
            [
                column(col).label(label)
                for col, label in self.bdot_config.source_column_map.items()
            ]
        )
        ins = build_insert(
            columns=columns, source=raw_table, destination=BDOT.__table__
        )
        session.execute(ins, {placeholder: import_id})

    def _fetch_layer(self, content: BinaryIO, tmp_dir: Path) -> Path:
        with ZipFile(content) as _zip:
            building_xmls = [
                file
                for file in _zip.infolist()
                if self.bdot_config.layer_name in file.filename
            ]
            if len(building_xmls) == 1:
                building_xml = building_xmls[0]
            filepath = _zip.extract(building_xml.filename, path=tmp_dir)
        return Path(filepath)

    def _get_raw_bdot_data(self, table_name: str):
        with TemporaryDirectory() as tmp_dir:
            content = BytesIO(self.read(self.bdot_config.url))
            layer = self._fetch_layer(content, Path(tmp_dir))
            OgrCaller(
                table_name=table_name,
                layer_name=self.bdot_config.layer_name,
            )(layer, self.db_settings)

    @staticmethod
    def read(url: str) -> bytes:
        response = requests.get(url)
        return response.content
