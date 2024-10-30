import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.database.db_settings import db_settings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.ceeb_reader import CEEBReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


def ceeb_runner(config_path: Path) -> None:
    _logger.info("Starting CEEB runner")
    config = Config.from_yml((config_path))
    session = next(iter(get_session()))
    engine = get_engine()
    ceeb_reader = CEEBReader(
        config=config.ceeb,
        session=session,
        engine=engine,
        db_settings=db_settings,
    )
    ceeb_reader.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.yml"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def ceeb_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    ceeb_runner(config)


if __name__ == "__main__":
    ceeb_runner_cli()
