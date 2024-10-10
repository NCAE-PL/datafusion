import logging
from pathlib import Path

import click

from datafusion.configs.config_manager import ConfigManager
from datafusion.readers.kiut_reader import KIUTReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


def run_kiut(config_path: Path) -> None:
    _logger.info(f"Running KIUT with config: {config_path}")
    config_manager = ConfigManager.from_config_ini(config_path)
    kiut_reader = KIUTReader(
        config=config_manager.kiut_config,
        import_params=config_manager.kiut_import_params,
    )
    kiut_reader.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.ini"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def kiut_runner_cli(config: Path) -> None:
    if not isinstance(config, Path):
        config = Path(config)
    run_kiut(config)


if __name__ == "__main__":
    kiut_runner_cli()
