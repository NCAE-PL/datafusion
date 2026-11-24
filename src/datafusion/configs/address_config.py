"""Configuration schema for the address WFS source."""

from pydantic import BaseModel


class AddressConfig(BaseModel):
    """Configure address WFS retrieval, paging, and the temporary database table."""

    terc: str
    teryt: str | None = None
    url: str
    layer_name: str
    tmp_table_name: str
    tmp_table_schema: str = "tmp"
    geometry_column_name: str = "geometria"
    wfs_version: str = "2.0.0"
    timeout: int = 600
    srid: int = 2180
    page_size: int = 10_000

    model_config = {"extra": "forbid"}

    def model_post_init(self, __context):
        """Derive the TERYT code from the TERC code when it is not provided.

        Args:
            __context: Pydantic post-init context, unused.
        """
        if not self.teryt:
            self.teryt = self._extract_teryt_from_terc()

    def _extract_teryt_from_terc(self) -> str:
        """Extract TERYT code (voivodeship code) from TERC code.

        TERC format: WWPPGG (where WW = voivodeship, PP = county, GG = municipality)
        TERYT is the voivodeship code (first 2 digits).
        """
        return self.terc[:2]


__all__ = ["AddressConfig"]
