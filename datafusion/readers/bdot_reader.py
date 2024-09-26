from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO
from zipfile import ZipFile

import requests
from sqlalchemy import Table, bindparam, column, func
from sqlalchemy.orm.session import Session

from datafusion.base_reader import Reader
from datafusion.configs.config_manager import config_manager
from datafusion.database.models.base import Base
from datafusion.database.models.bdot import BDOT
from datafusion.database.session import create_schema_if_not_exists, get_session
from datafusion.utils.crud import create_import_metadata
from datafusion.utils.ogr import OgrCaller
from datafusion.utils.sql import build_insert, build_json_column


class BDOTReader(Reader):

    def run(self) -> None:
        session = next(iter(get_session()))
        meta_obj = create_import_metadata(
            session=session,
            table_name=BDOT.__tablename__,
            metadata={"config": dict(config_manager.bdot)},
        )

        full_table_name = f"{config_manager.bdot.tmp_table_schema}.{config_manager.bdot.tmp_table_name}"
        create_schema_if_not_exists(schema=config_manager.bdot.tmp_table_schema)
        self._get_raw_bdot_data(table_name=full_table_name)

        raw_table = Table(
            config_manager.bdot.tmp_table_name,
            Base.metadata,
            autoload_with=session.bind,
            schema=config_manager.bdot.tmp_table_schema,
        )
        self._append_bdot_table(
            session,
            meta_obj.id,
            raw_table,
            config_manager.bdot.geom_col_name,
        )
        session.commit()

    @staticmethod
    def _append_bdot_table(
        session: Session,
        import_id: int,
        raw_table: Table,
        geometry_column_name: str,
    ):
        jsonized_cols = [
            column(col.name)
            for col in raw_table.columns
            if col.name != geometry_column_name
            and col.name not in config_manager.bdot.source_column_map
        ]

        geom = column(geometry_column_name)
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
                for col, label in config_manager.bdot.source_column_map.items()
            ]
        )
        ins = build_insert(
            columns=columns, source=raw_table, destination=BDOT.__table__
        )
        session.execute(ins, {placeholder: import_id})

    @staticmethod
    def _fetch_layer(content: BinaryIO, tmp_dir: Path) -> Path:
        with ZipFile(content) as _zip:
            building_xmls = [
                file
                for file in _zip.infolist()
                if config_manager.bdot.layer_name in file.filename
            ]
            if len(building_xmls) == 1:
                building_xml = building_xmls[0]
            filepath = _zip.extract(building_xml.filename, path=tmp_dir)
        return Path(filepath)

    def _get_raw_bdot_data(self, table_name: str):
        with TemporaryDirectory() as tmp_dir:
            content = BytesIO(self.read())
            layer = self._fetch_layer(content, Path(tmp_dir))
            OgrCaller(
                table_name=table_name,
                layer_name=config_manager.bdot.layer_name,
            )(layer)

    @staticmethod
    def read() -> bytes:
        response = requests.get(config_manager.bdot.url)
        return response.content
