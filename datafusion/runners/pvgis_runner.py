import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.config import Config
from datafusion.configs.pvgis_config import PVGISConfig
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.pvgis_reader import PVGISReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


class PVGISRunner(Runner):
    def __init__(
        self,
        config: PVGISConfig,
        session: Session,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        super().__init__(config, session, engine)
        self.db_settings = db_settings

    def run(self) -> None:
        PVGISReader(
            config=self.config,
            session=self.session,
            engine=self.engine,
            db_settings=self.db_settings,
        ).run()


def run_pvgis(config_path: Path) -> None:
    _logger.info("Starting PVGIS runner")

    config = Config.from_yml(config_path)
    _logger.info(f"Running PVGIS with parameters: {config.short_rep()}")
    session = next(iter(get_session()))
    engine = get_engine()
    db_settings = DBSettings()

    PVGISRunner(
        config=config.pvgis, session=session, engine=engine, db_settings=db_settings
    ).run()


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
