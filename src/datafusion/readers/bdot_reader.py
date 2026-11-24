"""Import BDOT10k topographic data into the database.

This module provides the ``BDOTReader`` class, which downloads BDOT archive
files, extracts the configured GML layer, loads it through a staging table
with OGR, and appends the transformed records to the BDOT table.
"""

import logging
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO
from zipfile import ZipFile

import requests
from sqlalchemy import Table, bindparam, column, func
from sqlalchemy.engine import Engine
from sqlalchemy.orm.session import Session

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.database.db_settings import DBSettings
from datafusion.database.models.base_class import Base
from datafusion.database.models.bdot import BDOT10k
from datafusion.database.session import SessionContext
from datafusion.readers.base_reader import Reader
from datafusion.utils.ogr import OgrCaller
from datafusion.utils.sql import build_insert, build_json_column

_logger = logging.getLogger(__name__)


class BDOTReader(Reader):
    """Reader importing BDOT10k topographic data into the database."""

    def __init__(
        self,
        config: BDOTConfig,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        """Initialize the BDOT reader.

        Args:
            config: BDOT configuration with the download URL, layer name,
                and column mappings.
            engine: SQLAlchemy engine used for database access.
            db_settings: Database settings passed to the OGR importer.
        """
        self.config = config
        self.db_settings = db_settings
        self.engine = engine

    def run(self) -> None:
        """Import the configured BDOT layers into the database.

        Downloads and extracts each configured archive, imports the selected
        layers through a temporary table, and appends the transformed records
        to the BDOT table.
        """
        _logger.info("Running BDOT reader")
        _logger.info("Getting meta data")
        meta_obj = self.get_meta_obj(
            table_name=BDOT10k.__tablename__,
            config=self.config,
            engine=self.engine,
        )
        full_table_name = f"{self.config.tmp_table_schema}.{self.config.tmp_table_name}"
        _logger.info("Getting raw BDOT data")
        self._get_raw_bdot_data(table_name=full_table_name)
        with SessionContext(self.engine) as session:
            raw_table = Table(
                self.config.tmp_table_name,
                Base.metadata,
                autoload_with=session.bind,
                schema=self.config.tmp_table_schema,
            )
            _logger.info("Appending BDOT table")
            self._append_bdot_table(
                session,
                meta_obj.id,
                raw_table,
            )
            session.commit()

    def _append_bdot_table(
        self,
        session: Session,
        import_id: int,
        raw_table: Table,
    ) -> None:
        """Append staging table rows to the BDOT10k table.

        Args:
            session: Open database session used for the insert.
            import_id: Import metadata id stamped onto the inserted rows.
            raw_table: Reflected staging table holding the raw OGR import.
        """
        _logger.debug("Appending bdot data")
        jsonized_cols = [
            column(col.name)
            for col in raw_table.columns
            if col.name != self.config.geom_col_name and col.name not in self.config.source_column_map
        ]

        geom = column(self.config.geom_col_name)
        raw_geom = func.ST_AsEWKT(geom).label(BDOT10k.geom.name)
        jsonized_cols.append(raw_geom)

        placeholder = "import_id"
        columns = [
            bindparam(placeholder).label(BDOT10k.import_id.name),
            geom.label(BDOT10k.geom.name),
            build_json_column(jsonized_cols).label(BDOT10k.other.name),
        ]
        columns.extend([column(col).label(label) for col, label in self.config.source_column_map.items()])
        _logger.debug("Inserting bdot data")
        ins = build_insert(columns=columns, source=raw_table, destination=BDOT10k.__table__)
        session.execute(ins, {placeholder: import_id})

    def _fetch_layer(self, content: BinaryIO, tmp_dir: Path) -> Path | None:
        """Extract the configured layer file from a BDOT archive.

        Args:
            content: Binary stream of the downloaded ZIP archive.
            tmp_dir: Directory into which the layer file is extracted.

        Returns:
            Path to the extracted layer file.

        Raises:
            ValueError: If the archive does not contain exactly one file
                matching the configured layer name.
        """
        _logger.info("Fetching layer from %s", tmp_dir)
        with ZipFile(content) as _zip:
            building_xmls = [file for file in _zip.infolist() if self.config.layer_name in file.filename]
            if len(building_xmls) != 1:
                raise ValueError(f"Layer name {self.config.layer_name} not found config")
            # TODO: Print all available layers in xml
            building_xml = building_xmls[0]
            filepath = _zip.extract(building_xml.filename, path=tmp_dir)
        return Path(filepath)

    def _get_raw_bdot_data(self, table_name: str) -> None:
        """Download the BDOT archive and load it into the staging table.

        Args:
            table_name: Fully qualified staging table name used by OGR.
        """
        _logger.info("Getting raw BDOT data %s", table_name)
        with TemporaryDirectory() as tmp_dir:
            _logger.debug("Using temporary directory: %s", tmp_dir)
            content = BytesIO(self.read(self.config.url))
            layer = self._fetch_layer(content, Path(tmp_dir))
            OgrCaller(
                table_name=table_name,
                layer_name=self.config.layer_name,
            )(layer, self.db_settings)

    @staticmethod
    def read(url: str) -> bytes:
        """Download binary content from a URL.

        Args:
            url: Resource URL passed to ``requests.get``.

        Returns:
            Response body bytes.

        Raises:
            requests.RequestException: If the HTTP request itself fails.

        Side Effects:
            Performs an HTTP GET request and logs the URL.

        Note:
            The method does not set a timeout or call ``raise_for_status``. HTTP error responses are therefore returned
            as bytes and may fail later during ZIP processing.
        """
        _logger.info("Reading from %s", url)
        response = requests.get(url)
        return response.content
