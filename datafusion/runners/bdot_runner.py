from datafusion.readers.bdot_reader import BDOTReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()


def run() -> None:
    BDOTReader().run()


if __name__ == "__main__":
    run()
