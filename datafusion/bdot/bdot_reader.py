from io import BytesIO
from typing import BinaryIO
from pathlib import Path

import requests

from zipfile import ZipFile
from datafusion.base_reader import Reader
from datafusion.bdot.bdot_config import BDOTConfig


class BDOTReader(Reader):
    def __init__(self) -> None:
        self.config = BDOTConfig.setup()

    def run(self) -> None:
        data = self._get_raw_bdot_data()


    def _fetch_layer(self, content: BinaryIO, outdir: Path):
        with ZipFile(content) as zip:
            building_xmls = [
                memb
                for memb in zip.infolist()
                if not zip.infolist()[0].is_dir() and self.config.layer_name in memb.filename
            ]
            if len(building_xmls) == 1:
                building_xml = building_xmls[0]
            filepath = zip.extract(building_xml.filename, path=outdir)
        return filepath

    def _get_raw_bdot_data(self):
        content = BytesIO(self.read())
        layer = self._fetch_layer(content, Path(__file__).parent)


    def read(self) -> bytes:
        response = requests.get(self.config.url)
        return response.content
