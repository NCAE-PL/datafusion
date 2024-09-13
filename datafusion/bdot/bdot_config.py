from pydantic_settings import BaseSettings

from datafusion.constants import DEFAULT_BDOT_URL
from datafusion.settings import db_settings


class BDOTConfig(BaseSettings):
    url: str = DEFAULT_BDOT_URL
    layer_name: str = "OT_BUBD_A"
    table_name: str = "tmp_bdot"
    table_schema: str = db_settings.DB_STAGING_SCHEMA
    geom_col_name: str = "wkb_geometry"
