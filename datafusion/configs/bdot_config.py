import json
from pathlib import Path
from urllib.parse import urljoin

from pydantic_settings import BaseSettings

from datafusion.configs.default_paths import MAPPER_PATH
from datafusion.constants import BDOT_BASE_URL


class BDOTConfig(BaseSettings):
    url: str | None = None
    nr_powiatu: str
    nr_wojewodztwa: str
    layer_name: str = "OT_BUBD_A"
    tmp_table_name: str
    tmp_table_schema: str
    geom_col_name: str
    source_column_map: dict[str, str] | None = None

    def model_post_init(self, __context):
        if not self.url:
            self.url = self._set_url()
        if not self.source_column_map:
            self.source_column_map = self._get_map_from_json(
                MAPPER_PATH / "bdot_mapper.json"
            )

    def _set_url(self) -> str:
        return urljoin(
            BDOT_BASE_URL, f"{self.nr_wojewodztwa}/{self.nr_powiatu}_GML.zip"
        )

    @staticmethod
    def _get_map_from_json(file: Path) -> dict[str, str]:
        with open(file, "r") as f:
            return json.load(f)
