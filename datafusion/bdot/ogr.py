import subprocess
from pathlib import Path

from datafusion.settings import bdot_config


class OgrCaller:
    def __init__(self, layer_name: str, table_name: str = "tmp_bdot") -> None:
        self.layer_name = layer_name
        self.table_name = table_name

    def __call__(self, file: Path) -> None:
        db_params = (
            f"PG:host={bdot_config.POSTGRES_HOST_ADDRESS} "
            f"user={bdot_config.POSTGRES_USER} "
            f"port={bdot_config.POSTGRES_PORT} "
            f"password={bdot_config.POSTGRES_PASSWORD} "
            f"dbname={bdot_config.POSTGRES_DB}"
        )
        cmd = [
            "ogr2ogr",
            "-f PostgreSQL",
            db_params,
            file,
            f"-nln {self.table_name}",
            "-lco PRECISION=no",
            self.layer_name,
            "-oo FORCE_SRS_DETECTION=YES",
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True)
