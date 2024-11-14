import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.bdot_config import BDOTConfig
from datafusion.configs.config import Config
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.bdot_reader import BDOTReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


class BDOTRunner(Runner):
    def __init__(
        self,
        config: BDOTConfig,
        session: Session,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        super().__init__(config, session, engine)
        self.db_settings = db_settings

    def run(self) -> None:
        BDOTReader(
            config=self.config,
            session=self.session,
            engine=self.engine,
            db_settings=self.db_settings,
        ).run()


def bdot_run(config: Path) -> None:
    _logger.info("Running BDOT runner")
    config = Config.from_file(config)
    session = next(iter(get_session()))
    engine = get_engine()
    db_settings = DBSettings()

    BDOTRunner(
        config=config.bdot,
        session=session,
        engine=engine,
        db_settings=db_settings,
    ).run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.yml"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def bdot_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    bdot_run(config)


if __name__ == "__main__":
    bdot_runner_cli()
