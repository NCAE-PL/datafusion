import logging
from pathlib import Path

import click

from datafusion.configs.config_manager import ConfigManager
from datafusion.database.db_settings import db_settings
from datafusion.readers.borders_reader import BordersReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


def import_borders(config_path: Path) -> None:
    _logger.info("Importing borders with config from file %s", str(config_path))
    config_manager = ConfigManager.from_config_ini(Path(config_path))
    borders_reader = BordersReader(config_manager.border, db_settings)
    borders_reader.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.ini"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def import_borders_cli(config: Path) -> None:
    import_borders(config)


if __name__ == "__main__":
    _logger.info("Start import borders...")
    import_borders_cli()
