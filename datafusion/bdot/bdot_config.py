from pydantic_settings import BaseSettings

from datafusion.constants import DEFAULT_BDOT_URL
from datafusion.database.models import BDOT
from datafusion.settings import db_settings


class BDOTConfig(BaseSettings):
    # TODO: move it to some input config
    url: str = DEFAULT_BDOT_URL
    layer_name: str = "OT_BUBD_A"
    tmp_table_name: str = "tmp_bdot"
    tmp_table_schema: str = db_settings.DB_STAGING_SCHEMA
    geom_col_name: str = "geometria"
    source_column_map: dict[str, str] = {
        "funogolnabudynku": BDOT.general_function.name,
        "funszczegolowabudynku": BDOT.special_function.name,
        "liczbakondygnacji": BDOT.nfloors.name,
        "kodkst": BDOT.kst.name,
        "zabytek": BDOT.is_monument.name,
    }
