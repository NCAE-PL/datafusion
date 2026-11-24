"""Runner for importing address (PRG) data."""

import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.config import Config
from datafusion.constants import CONFIG_PATH
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine
from datafusion.readers.address_reader import AddressReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()


_logger = logging.getLogger(__name__)


class AddressRunner(Runner):
    """Run the address reader using address and borders configuration."""

    def __init__(
        self,
        config: AddressConfig,
        borders_config: BordersConfig,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        """Initialize the address runner.

        Args:
            config: Address reader configuration.
            borders_config: Borders reader configuration used for address lookup.
            engine: SQLAlchemy engine for database access.
            db_settings: Database connection settings.
        """
        super().__init__(config=config, engine=engine)
        self.borders_config = borders_config
        self.db_settings = db_settings

    def run(self) -> None:
        """Run the address reader with the configured database and borders.

        Returns:
            None: The reader's result is not returned.
        """
        AddressReader(
            config=self.config,
            borders_config=self.borders_config,
            db_engine=self.engine,
            db_settings=self.db_settings,
        ).run()


def address_runner(config: Config):
    """Run the address import pipeline using the application configuration.

    Args:
        config: Loaded application configuration containing address and borders settings.
    """
    _logger.info("Running address runner")

    engine = get_engine()
    db_settings = DBSettings()
    AddressRunner(
        config=config.address,
        borders_config=config.borders,
        engine=engine,
        db_settings=db_settings,
    ).run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path(CONFIG_PATH),
    type=click.Path(exists=True, dir_okay=False),
)
def address_runner_cli(config: Path) -> None:
    """CLI entry point for the address runner.

    Args:
        config: Path to the configuration file.
    """
    if not isinstance(config, Path):
        config = Path(config)
    cfg = Config.from_file(config)
    address_runner(cfg)


if __name__ == "__main__":
    address_runner_cli()
