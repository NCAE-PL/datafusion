import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.constants import CONFIG_PATH
from datafusion.database.session import get_engine
from datafusion.runners.address_runner import address_runner
from datafusion.runners.bdot_runner import bdot_run
from datafusion.runners.borders_runner import import_borders
from datafusion.runners.ceeb_runner import ceeb_runner
from datafusion.runners.kiut_runner import run_kiut
from datafusion.runners.merge_runner import merge_runner
from datafusion.runners.postprocessing_runner import postprocessing_runner
from datafusion.runners.report_runner import run_report
from datafusion.utils.crud import get_postprocessing_state
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


def run_all(config_path: Path, force_from_start: bool = False) -> None:
    """Run all datafusion processes in sequence."""
    _logger.info("Starting complete datafusion pipeline")

    config = Config.from_file(config_path)
    terc = config.postprocessing.terc
    engine = get_engine()

    if not force_from_start:
        state = get_postprocessing_state(terc, engine)
        if state and state.get("status") == "paused":
            _logger.info("Found paused postprocessing state, resuming from postprocessing...")
            postprocessing_runner(config_path)
            _logger.info("Complete datafusion pipeline finished successfully")
            return

    try:
        # Run BDOT
        _logger.info("Step 1/8: Running BDOT")
        bdot_run(config_path)

        # Run borders
        _logger.info("Step 2/8: Running borders")
        import_borders(config_path)

        # Run KIUT
        _logger.info("Step 3/8: Running KIUT")
        run_kiut(config_path)

        # Run CEEB
        _logger.info("Step 4/8: Running CEEB")
        ceeb_runner(config_path)

        # Run PRG (address runner)
        _logger.info("Step 5/8: Running PRG")
        address_runner(config_path)

        # Run report
        _logger.info("Step 6/8: Running report")
        run_report(config)

        # Run merge
        _logger.info("Step 7/8: Running merge")
        merge_runner(config_path)

        # Run postprocessing
        _logger.info("Step 8/8: Running postprocessing")
        postprocessing_runner(config_path)

        _logger.info("Complete datafusion pipeline finished successfully")

    except Exception as e:
        _logger.error("Error in datafusion pipeline: %s", str(e))
        raise


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path(CONFIG_PATH),
    type=click.Path(exists=True, dir_okay=False),
    help="Path to configuration file",
)
@click.option(
    "--force-from-start",
    is_flag=True,
    default=False,
    help="Start from beginning instead of resuming from paused state",
)
def run_all_cli(config: Path, force_from_start: bool) -> None:
    """Run all datafusion processes in sequence: bdot, borders, kiut, ceeb, prg, report, merge."""
    if not isinstance(config, Path):
        config = Path(config)
    run_all(config, force_from_start=force_from_start)


if __name__ == "__main__":
    run_all_cli()
