"""Configuration schema for the BDOT source."""

from pathlib import Path
from urllib.parse import urljoin

from pydantic import BaseModel

from datafusion.constants import BDOT_BASE_URL
from datafusion.jsons.bdot_mapper import BDOT_MAPPER
from datafusion.utils.utils import read_json


class BDOTConfig(BaseModel):
    """Configure BDOT source retrieval, column mapping, and temporary storage."""

    url: str | None = None
    terc: str
    layer_name: str = "OT_BUBD_A"
    tmp_table_name: str
    tmp_table_schema: str = "tmp"
    geom_col_name: str
    source_column_map: dict[str, str] | None = None

    model_config = {"extra": "forbid"}

    def model_post_init(self, __context):
        """Fill in the source URL and column map when they are not provided.

        Args:
            __context: Pydantic post-init context, unused.
        """
        if not self.url:
            self.url = self._set_url()
        if not self.source_column_map:
            self.source_column_map = BDOT_MAPPER

    def _set_url(self) -> str:
        nr_wojewodztwa = self.terc[:2]
        nr_powiatu = self.terc[2:4]
        return urljoin(BDOT_BASE_URL, f"{nr_wojewodztwa}/{nr_wojewodztwa}{nr_powiatu}_GML.zip")

    @staticmethod
    def _get_map_from_json(file: Path) -> dict[str, str]:
        return read_json(file)
