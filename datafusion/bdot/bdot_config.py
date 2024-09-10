from pydantic import HttpUrl
from pydantic_settings import BaseSettings


class BDOTConfig(BaseSettings):
    url: HttpUrl = "https://opendata.geoportal.gov.pl/bdot10k/08/0811_GML.zip"
    layer_name: str = "OT_BUBD_A"
    table_name: str = "tmp_bdot"
