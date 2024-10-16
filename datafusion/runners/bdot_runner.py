from pathlib import Path

import click

from datafusion.configs.config_manager import ConfigManager
from datafusion.database.db_settings import db_settings
from datafusion.database.session import get_engine, get_session
from datafusion.readers.bdot_reader import BDOTReader


def run(config: Path) -> None:
    config_manager = ConfigManager.from_config_ini(config)
    session = next(iter(get_session()))
    engine = get_engine()

    BDOTReader(
        config_manager=config_manager,
        session=session,
        engine=engine,
        db_settings=db_settings,
    ).run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.ini"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def bdot_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    run(config)


if __name__ == "__main__":
    bdot_runner_cli()
