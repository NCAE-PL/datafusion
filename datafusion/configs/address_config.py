from pydantic import BaseModel


class AddressConfig(BaseModel):
    terc: str
    teryt: str | None = None
    url: str
    layer_name: str
    tmp_table_name: str
    tmp_table_schema: str
    geometry_column_name: str

    def model_post_init(self, __context):
        if not self.teryt:
            self.teryt = self._extract_teryt_from_terc()

    def _extract_teryt_from_terc(self) -> str:
        """Extract TERYT code (voivodeship code) from TERC code.
        TERC format: WWPPGG (where WW = voivodeship, PP = county, GG = municipality)
        TERYT is the voivodeship code (first 2 digits)
        """
        return self.terc[:2]
