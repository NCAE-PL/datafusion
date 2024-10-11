from pathlib import Path
from typing import Optional

from osgeo import gdal

from datafusion.database.db_settings import DBSettings


class OgrCaller:
    def __init__(
        self,
        table_name: str,
        layer_name: str,
        layer_type: Optional[str] = "PROMOTE_TO_MULTI",
    ) -> None:
        self.table_name = table_name
        self.layer_name = layer_name
        self.layer_type = layer_type

    def __call__(
        self, file: Path, db_settings: DBSettings, replace: bool = True
    ) -> None:
        db_params = (
            f"PG:host={db_settings.POSTGRES_HOST_ADDRESS} "
            f"user={db_settings.POSTGRES_USER} "
            f"port={db_settings.POSTGRES_PORT} "
            f"password={db_settings.POSTGRES_PASSWORD} "
            f"dbname={db_settings.POSTGRES_DB}"
        )
        options = gdal.VectorTranslateOptions(
            format="PostgreSQL",
            layerName=self.table_name,
            datasetCreationOptions=["PRECISION=NO"],
            accessMode="overwrite" if replace else "append",
            skipFailures=False,
            forceNullable=True,
            geometryType=self.layer_type,
        )
        src_ds = gdal.OpenEx(
            str(file), gdal.OF_VECTOR, open_options=["FORCE_SRS_DETECTION=YES"]
        )
        gdal.VectorTranslate(destNameOrDestDS=db_params, srcDS=src_ds, options=options)
