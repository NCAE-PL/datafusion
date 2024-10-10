from pathlib import Path

from pydantic_settings import BaseSettings


class TerytConfig(BaseSettings):
    terc_urzedowy_xml_path: Path
