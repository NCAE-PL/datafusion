import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.borders_config import BordersConfig
from datafusion.configs.config import Config
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.borders_reader import BordersReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


class BordersRunner(Runner):
    def __init__(
        self,
        config: BordersConfig,
        session: Session,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        super().__init__(config, session, engine)
        self.db_settings = db_settings

    def run(self) -> None:
        BordersReader(
            config=self.config,
            session=self.session,
            engine=self.engine,
            db_settings=self.db_settings,
        ).run()


def import_borders(config: Path) -> None:
    _logger.info("Importing borders with config from file %s", str(config))

    config = Config.from_file(config)
    session = next(iter(get_session()))
    engine = get_engine()
    db_settings = DBSettings()
    BordersRunner(
        config=config.borders,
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
def import_borders_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    import_borders(config)


if __name__ == "__main__":
    _logger.info("Start import borders...")
    import_borders_cli()
