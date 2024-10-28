from pydantic import BaseModel


class AddressConfig(BaseModel):
    teryt: str
    url: str
    layer_name: str
    tmp_table_name: str
    tmp_table_schema: str
    geometry_column_name: str
