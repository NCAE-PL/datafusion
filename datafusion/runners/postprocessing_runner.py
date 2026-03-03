from __future__ import annotations

import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine

from datafusion.configs.config import Config
from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import CONFIG_PATH
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine
from datafusion.postprocessing.assign_termo_class import run_assign_termo_class
from datafusion.postprocessing.creating_operat_losowania import run_creating_operat_losowania
from datafusion.postprocessing.estimation_a import run_estimation_a
from datafusion.postprocessing.estimation_b import run_estimation_b
from datafusion.postprocessing.find_global_values import run_find_global_values
from datafusion.postprocessing.protostrefy import run_protostrefy
from datafusion.postprocessing.sampling_miasta import run_sampling_miasta
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()
_logger = logging.getLogger(__name__)


def get_base_directories(terc: str, path: Path) -> dict[str, Path]:
    """
    Returns: Path to the base city directory, where all postprocessing files are stored.
    """
    output_base_dir = path / terc / "postprocessing"
    input_base_dir = path / terc / "postprocessing"
    input_base_dir.mkdir(parents=True, exist_ok=True)
    output_base_dir.mkdir(parents=True, exist_ok=True)

    return {
        "input": input_base_dir,
        "output": output_base_dir,
    }


class Postprocessing(Runner):
    """Runner of postprocessing"""

    def __init__(self, config: PostprocessingConfig, engine: Engine, db_settings: DBSettings) -> None:
        super().__init__(config=config, engine=engine)
        self.db_settings = db_settings

    def run(self) -> None:
        _logger.info("Postprocessing started")

        io_dirs = get_base_directories(self.config.terc, self.config.output_path)
        input_dir, output_dir = io_dirs["input"], io_dirs["output"]

        _logger.info("Step 1/6: creating_operat_losowania...")
        run_creating_operat_losowania(self.engine, self.config)

        _logger.info("Step 2/6: find_global_values...")
        global_values = run_find_global_values(self.engine, self.config)

        _logger.info("Step 3/6: sampling_miasta...")
        run_sampling_miasta(output_dir, self.engine, self.config)

        # Pause for manual visual inventory - user needs to provide data in input folder
        _logger.warning("=" * 60)
        _logger.warning("ACTION REQUIRED: Please place data files in folder:")
        _logger.warning("  %s", input_dir + "/inventory_files/")
        _logger.warning("After placing the files, press Enter to continue...")
        _logger.warning("=" * 60)
        input("Press Enter to continue after placing data files in input folder...")

        _logger.info("Step 4/6: assign_termo_class...")
        run_assign_termo_class(input_dir, self.engine, self.config)

        _logger.info("Step 5A/6: estimation_A...")
        run_estimation_a(self.engine, self.config, global_values)

        _logger.info("Step 5B/6: estimation_B...")
        run_estimation_b(self.engine, self.config, global_values)

        _logger.info("Step 6/6: protostrefy...")
        run_protostrefy(output_dir, self.engine, self.config)

        _logger.info(" 🏁Postprocessing finished")


def postprocessing_runner(config_path: Path) -> None:
    """Run the postprocessing pipeline with the given configuration."""
    _logger.info("Starting postprocessing runner")
    config = Config.from_file(config_path)
    engine = get_engine()
    db_settings = DBSettings()

    runner = Postprocessing(
        config=config.postprocessing,
        engine=engine,
        db_settings=db_settings,
    )
    runner.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path(CONFIG_PATH),
    type=click.Path(exists=True, dir_okay=False),
    help="Path to config.yml",
)
def postprocessing_runner_cli(config: Path) -> None:
    """CLI interface for the postprocessing runner."""
    if not isinstance(config, Path):
        config = Path(config)
    postprocessing_runner(config)


if __name__ == "__main__":
    postprocessing_runner_cli()
