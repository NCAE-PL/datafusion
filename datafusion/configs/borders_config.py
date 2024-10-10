from pathlib import Path

from pydantic_settings import BaseSettings


class BordersConfig(BaseSettings):
    url: str
    layer_name: str
    tmp_table_name: str
    wfs_version: str
    timeout: int
    tmp_table_schema: str
    tmp_dir_root: str = str(Path.cwd())
