import subprocess
from pathlib import Path

from datafusion.settings import db_settings


class OgrCaller:
    def __init__(self, layer_name: str, table_name: str) -> None:
        self.layer_name = layer_name
        self.table_name = table_name

    def __call__(self, file: Path) -> None:
        db_params = (
            f"PG:host={db_settings.POSTGRES_HOST_ADDRESS} "
            f"user={db_settings.POSTGRES_USER} "
            f"port={db_settings.POSTGRES_PORT} "
            f"password={db_settings.POSTGRES_PASSWORD} "
            f"dbname={db_settings.POSTGRES_DB}"
        )

        # TODO: refactor it to use python GDAL library instead of bash command.
        cmd = [
            "ogr2ogr",
            "-f",
            "PostgreSQL",
            db_params,
            file,
            "-nln",
            self.table_name,
            "-forceNullable",
            "-lco",
            "PRECISION=no",
            self.layer_name,
            "-oo",
            "FORCE_SRS_DETECTION=YES",
        ]

        subprocess.run(cmd, capture_output=True, text=True, check=True)
