from datafusion.settings import db_settings
from pydantic import HttpUrl
from pydantic_settings import BaseSettings


class BDOTConfig(BaseSettings):
    url: str = "https://opendata.geoportal.gov.pl/bdot10k/08/0811_GML.zip"
    layer_name: str = "OT_BUBD_A"
    table_name: str = "tmp_bdot"
    table_schema: str = db_settings.DB_STAGING_SCHEMA
    geom_col_name: str = "wkb_geometry"
