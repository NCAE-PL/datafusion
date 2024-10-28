import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.database.db_settings import db_settings
from datafusion.database.session import get_engine
from datafusion.readers.address_reader import AddressReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()


_logger = logging.getLogger(__name__)


def address_runner(config_path: Path):
    _logger.info("Running address runner")
    config = Config.from_yml(config_path)
    engine = get_engine()
    reader = AddressReader(
        config=config.address, db_engine=engine, db_settings=db_settings
    )
    reader.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.yml"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def address_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    address_runner(config)


if __name__ == "__main__":
    address_runner_cli()
