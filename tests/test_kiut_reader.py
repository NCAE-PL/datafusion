import pytest

from datafusion.configs.kiut_config import KIUTConfig, KIUTImportParams
from datafusion.kiut.modes import DefaultModes
from datafusion.readers.kiut_reader import DEFAULT_LAYERS, KIUTReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()


@pytest.mark.skip
def test_kiut_reader():
    config = KIUTConfig()
    import_params = KIUTImportParams(
        terc="2212011",
        config=DefaultModes.SHOULD_BE_MOST_ACCURATE,
        layers=DEFAULT_LAYERS,
    )
    kiut_reader = KIUTReader(config=config, import_params=import_params)
    kiut_reader.run()
