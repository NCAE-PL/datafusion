from pathlib import Path

from pydantic import BaseModel


class TerytConfig(BaseModel):
    terc_urzedowy_xml_path: Path
