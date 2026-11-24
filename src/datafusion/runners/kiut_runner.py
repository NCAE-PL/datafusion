"""Runner for importing KIUT data."""

import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.constants import CONFIG_PATH
from datafusion.database.initialize import initialize_kiut_util_database
from datafusion.database.session import get_engine
from datafusion.readers.kiut_reader import KIUTReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


class KIUTRunner(Runner):
    """Run the KIUT reader with a configuration and database engine."""

    def run(self) -> None:
        """Run the KIUT reader; database initialization is handled separately.

        Returns:
            None: The reader's result is not returned.
        """
        KIUTReader(
            config=self.config,
            engine=self.engine,
        ).run()


def run_kiut(config: Config) -> None:
    """Initialize the KIUT utility database and run the KIUT import.

    Args:
        config: Loaded application configuration containing KIUT settings.
    """
    _logger.info("Running KIUT with config")
    engine = get_engine()
    initialize_kiut_util_database(db_engine=engine, kiut_config=config.kiut)
    KIUTRunner(
        config=config.kiut,
        engine=engine,
    ).run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path(CONFIG_PATH),
    type=click.Path(exists=True, dir_okay=False),
)
def kiut_runner_cli(config: Path) -> None:
    """CLI entry point for the KIUT runner.

    Args:
        config: Path to the configuration file.
    """
    if not isinstance(config, Path):
        config = Path(config)
    cfg = Config.from_file(config)
    run_kiut(cfg)


if __name__ == "__main__":
    kiut_runner_cli()
