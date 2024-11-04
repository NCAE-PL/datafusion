import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.database.db_settings import db_settings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.pvgis_reader import PVGISReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


def run_pvgis(config_path: Path) -> None:
    _logger.info("Starting PVGIS runner")

    config = Config.from_yml((config_path)).pvgis

    _logger.info(f"Running PVGIS with parameters: {config.short_rep()}")
    session = next(iter(get_session()))
    engine = get_engine()

    pvgis_reader = PVGISReader(
        config=config, session=session, engine=engine, db_settings=db_settings
    )

    pvgis_reader.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.yml"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def pvgis_runner_cli(config: Path):
    run_pvgis(config)


if __name__ == "__main__":
    pvgis_runner_cli()
