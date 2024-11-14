import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.address_config import AddressConfig
from datafusion.configs.config import Config
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.address_reader import AddressReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()


_logger = logging.getLogger(__name__)


class AddressRunner(Runner):
    def __init__(
        self,
        config: AddressConfig,
        session: Session,
        engine: Engine,
        db_settings: DBSettings,
    ) -> None:
        super().__init__(config, session, engine)
        self.db_settings = db_settings

    def run(self) -> None:
        AddressReader(
            config=self.config,
            db_engine=self.engine,
            db_settings=self.db_settings,
        ).run()


def address_runner(config_path: Path):
    _logger.info("Running address runner")

    config = Config.from_yml(config_path)
    engine = get_engine()
    session = next(iter(get_session()))
    db_settings = DBSettings()
    AddressRunner(
        config=config.address,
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
def address_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    address_runner(config)


if __name__ == "__main__":
    address_runner_cli()
