import logging
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import IO
from urllib.parse import urljoin, urlparse
from zipfile import ZipFile

from sqlalchemy import Table, bindparam, column, func
from sqlalchemy.engine import Engine
from sqlalchemy.orm.session import Session

from datafusion.configs.address_config import AddressConfig
from datafusion.database.db_settings import DBSettings
from datafusion.database.models.address_point import AddressPoint
from datafusion.database.models.base_class import Base
from datafusion.database.session import SessionContext
from datafusion.prg.address_points_procedures import (
    ADDR_POINTS_UPDATE_PROCEDURE_NAME,
    CREATE_ADDR_POINTS_UPDATE_PROC,
)
from datafusion.readers.base_reader import Reader
from datafusion.utils.ogr import OgrCaller
from datafusion.utils.remote import get_content_from_remote
from datafusion.utils.sql import (
    build_insert,
    build_json_column,
    call_procedure,
    create_procedure,
)

_logger = logging.getLogger(__name__)


class AddressReader(Reader):
    """
    Class for reading addressed from geopportal

    The aim of this class is to parse the open data from geoportal and to
    import data to database.
    """

    def __init__(
        self, config: AddressConfig, db_engine: Engine, db_settings: DBSettings
    ):
        self.config = config
        self.db_engine = db_engine
        self.url = urljoin(config.url, f"{self.config.teryt}_Punkty_Adresowe.zip")
        self.db_settings = db_settings

    def run(self) -> None:
        """
        This function reads the data from geoportal and writes it to database.
        """
        _logger.info("Reading addresses...")
        self._import_address_points()

    def _import_address_points(self):
        """
        Private implementation of function to import address points to database.
        """
        _logger.info(
            "Start processing address points from url %s using layer %s",
            self.url,
            self.config.layer_name,
        )
        import_id = self._import_address_data_to_db(remove_staging_table=False)
        _logger.info(
            "Finished importing address points to db with import id %d", import_id
        )
        try:
            create_procedure(self.db_engine, CREATE_ADDR_POINTS_UPDATE_PROC)
            call_procedure(self.db_engine, ADDR_POINTS_UPDATE_PROCEDURE_NAME, import_id)
        except Exception:
            _logger.error(
                "(%s) Failed to normalize '%s'. Try to manually execute procedure"
                " 'CALL %s('%s');' on db to fix it.",
                import_id,
                AddressPoint.__tablename__,
                ADDR_POINTS_UPDATE_PROCEDURE_NAME,
                import_id,
            )
        _logger.info(
            "(%s) Completed processing address points for url '%s'.",
            import_id,
            self.url,
        )

    def _append_address_table(
        self, db: Session, import_id: int, raw_table: Table, geometry_column_name: str
    ):
        """
        Functino that adds address points to database.

        This functino is responsible for adding address points to database.
        Args:
            db (Session): Database session
            import_id (int): Import ID
            raw_table (Table): Raw table
            geometry_column_name (str): Column name of geometry column

        """
        jsonized_cols = [
            column(col.name)
            for col in raw_table.columns
            if col.name != geometry_column_name
        ]
        geom = column(geometry_column_name)
        transformed_geom = func.ST_Transform(geom, 4326)
        lat = func.ST_Y(transformed_geom).label("latitude")
        lon = func.ST_X(transformed_geom).label("longitude")
        # geom = func.ST_Transform(geom, Egib.geom.type.srid)
        # geom = func.ST_CurveToLine(geom)

        placeholder = "import_id"
        columns = [
            bindparam(placeholder).label(AddressPoint.import_id.name),
            geom.label(AddressPoint.geom.name),
            build_json_column(jsonized_cols).label(AddressPoint.other.name),
            lat,
            lon,
        ]
        ins = build_insert(columns, raw_table, AddressPoint.__table__)
        _logger.debug("Stm: %s", ins)
        db.execute(ins, {placeholder: import_id})

    def _import_address_data_to_db(self, remove_staging_table: bool):
        """
        Function that imports address points to database.
        Args:
            remove_staging_table: if True, will remove staging table from database
        """
        with SessionContext(self.db_engine) as db:
            try:
                meta_obj = self.get_meta_obj(
                    session=db,
                    table_name=AddressPoint.__tablename__,
                    config=self.config,
                    engine=self.db_engine,
                )
                self._import_raw_data_to_staging_schema()
                raw_table = Table(
                    self.config.tmp_table_name,
                    Base.metadata,
                    autoload_with=db.bind,
                    schema=self.config.tmp_table_schema,
                )
                self._append_address_table(
                    db=db,
                    import_id=meta_obj.id,
                    raw_table=raw_table,
                    geometry_column_name=self.config.geometry_column_name,
                )
                if remove_staging_table:
                    raw_table.drop(db.bind)
                db.commit()
                return meta_obj.id
            except Exception as e:
                _logger.error("Failed $%s. Changers are rolled back", self.config.url)
                db.rollback()
                raise e

    def _import_raw_data_to_staging_schema(self):
        """
        This functino imports raw data to staging table.
        """
        full_tablename = f"{self.config.tmp_table_schema}.{self.config.tmp_table_name}"
        _logger.info("Calling OGR call on %s", full_tablename)
        ogr2ogr = OgrCaller(
            table_name=full_tablename,
            layer_name=self.config.layer_name,
            layer_type="POINT",
            replace=True,
        )
        parsed_url = urlparse(self.url)
        if parsed_url.scheme == "file":
            _logger.debug("Importing data from local resource %s", parsed_url.path)
            with open(parsed_url.path, "rb") as file:
                stream = BytesIO(file.read())
        else:
            stream = BytesIO(get_content_from_remote(self.url))
        _logger.debug("Importing data from zip")
        self._import_data_from_zip(stream, ogr2ogr, os.getenv("TMP_DIR", "/tmp"))
        _logger.debug("Import raw data to staging schema has been staging schema")

    def _import_data_from_zip(self, source: IO[bytes], ogr: OgrCaller, tmpdir: str):
        """
        Import data from zip file.
        Args:
            source (IO[bytes]): Zip file IO beats object
            ogr (OgrCaller): OGR caller object
           tmpdir (str): Temporary directory
        """
        with ZipFile(source) as zip:
            files = zip.namelist()
            if len(files) != 1:
                raise ValueError(
                    f"Unexpected number of files. Expected 1. Given: {files}"
                )
            for file in files:
                with TemporaryDirectory(dir=tmpdir) as tmpdirname:
                    filepath = zip.extract(file, tmpdirname)
                    _logger.debug("Data extracted to %s.", filepath)
                    ogr(file=Path(filepath), db_settings=self.db_settings)
