from io import BytesIO
from tempfile import TemporaryDirectory
from typing import BinaryIO
from pathlib import Path
import requests

from zipfile import ZipFile
from datafusion.base_reader import Reader
from datafusion.bdot.bdot_config import BDOTConfig
from datafusion.bdot.ogr import OgrCaller
from datafusion.database.models.bdot_model import BDOT
from datafusion.database.session import get_session


class BDOTReader(Reader):
    def __init__(self) -> None:
        self.config = BDOTConfig()

    def run(self) -> None:
        self._get_raw_bdot_data()

    def _fetch_layer(self, content: BinaryIO, tmp_dir: Path) -> Path:
        with ZipFile(content) as zip:
            building_xmls = [
                file
                for file in zip.infolist()
                if self.config.layer_name in file.filename
            ]
            if len(building_xmls) == 1:
                building_xml = building_xmls[0]
            filepath = zip.extract(building_xml.filename, path=tmp_dir)
        return Path(filepath)

    def _get_raw_bdot_data(self):
        with TemporaryDirectory() as tmp_dir:
            content = BytesIO(self.read())
            layer = self._fetch_layer(content, Path(tmp_dir))
            OgrCaller(self.config.layer_name, self.config.table_name)(layer)

    def read(self) -> bytes:
        response = requests.get(self.config.url)
        return response.content
