import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.database.initialize import initialize_kiut_util_database
from datafusion.database.session import get_engine, get_session
from datafusion.readers.kiut_reader import KIUTReader
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


class KIUTRunner(Runner):
    def run(self) -> None:
        KIUTReader(
            config=self.config,
            session=self.session,
            engine=self.engine,
        ).run()


def run_kiut(config_path: Path) -> None:
    _logger.info(f"Running KIUT with config: {config_path}")

    session = next(iter(get_session()))
    config = Config.from_file(config_path)
    initialize_kiut_util_database(session, config.kiut)
    engine = get_engine()
    KIUTRunner(
        config=config.kiut,
        session=session,
        engine=engine,
    ).run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.yml"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def kiut_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    run_kiut(config)


if __name__ == "__main__":
    kiut_runner_cli()
