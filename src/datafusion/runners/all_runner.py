"""Runner that executes the full datafusion pipeline in sequence."""

import logging
from pathlib import Path

import click
from sqlalchemy.engine import Engine

from datafusion.configs.config import Config
from datafusion.constants import CONFIG_PATH
from datafusion.database.session import get_engine
from datafusion.runners.address_runner import address_runner
from datafusion.runners.bdot_runner import bdot_run
from datafusion.runners.borders_runner import import_borders
from datafusion.runners.ceeb_runner import ceeb_runner
from datafusion.runners.kiut_runner import run_kiut
from datafusion.runners.merge_runner import merge_runner
from datafusion.runners.postprocessing_runner import is_postprocessing_paused, postprocessing_runner
from datafusion.utils.crud import get_process_state, save_process_state
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)

PROCESS_NAME = "building_data"


def _run_data_fetch(config: Config, terc: str, engine: Engine) -> None:
    """Run steps 1-5 of the datafusion pipeline."""
    # Run BDOT
    _logger.info("Step 1/7: Running BDOT")
    bdot_run(config)

    # Run borders
    _logger.info("Step 2/7: Running borders")
    import_borders(config)

    # Run PRG (address runner)
    _logger.info("Step 3/7: Running PRG")
    address_runner(config)

    # Run KIUT
    _logger.info("Step 4/7: Running KIUT")
    run_kiut(config)

    save_process_state(PROCESS_NAME, terc, 5, "completed", engine)


def run_all(config: Config, force_from_start: bool = False, gui_mode: bool = False) -> bool:
    """Run or resume the complete data-fusion pipeline.

    Args:
        config: Complete application configuration for all pipeline stages.
        force_from_start: Whether to ignore saved process state and restart from the first data-fetch stage.
        gui_mode: Whether postprocessing should use GUI-aware pause behavior.

    Returns:
        ``True`` when the pipeline completes and ``False`` when postprocessing pauses for user action.

    Raises:
        Exception: Propagates errors raised by pipeline stages after logging the failure.

    Side Effects:
        Reads and writes process state, executes import, merge, and postprocessing stages, accesses the database,
        and
        logs pipeline progress.

    Note:
        The helper records data-fetch stage 5 as completed after four runner calls, while CEEB is subsequently
        logged
        as step 5 of 7. Verify that saved stage numbering and displayed progress intentionally use different
        meanings.
    """
    _logger.info("Starting complete datafusion pipeline")

    terc = config.postprocessing.terc
    engine = get_engine()

    try:
        # If postprocessing was paused, skip directly to resuming it
        if not force_from_start and is_postprocessing_paused(terc, engine):
            _logger.info("Postprocessing was paused, resuming directly...")
            completed = postprocessing_runner(config, gui_mode=gui_mode, force_from_start=False)
            if not completed:
                _logger.info("Postprocessing paused, waiting for user action")
                return False
            _logger.info("Complete datafusion pipeline finished successfully")
            return True

        # Check if steps 1-5 need to run
        should_run_data_fetch = force_from_start
        if not force_from_start:
            state = get_process_state(PROCESS_NAME, terc, engine)
            if state and state.get("status") == "completed":
                _logger.info("Steps 1-5 already completed, skipping to step 6...")
            else:
                should_run_data_fetch = True

        if should_run_data_fetch:
            _run_data_fetch(config, terc, engine)
        # Run CEEB
        _logger.info("Step 5/7: Running CEEB")
        ceeb_runner(config)

        # Run merge
        _logger.info("Step 6/7: Running merge")
        merge_runner(config)

        # Run postprocessing
        _logger.info("Step 7/7: Running postprocessing")
        completed = postprocessing_runner(config, gui_mode=gui_mode, force_from_start=force_from_start)
        if not completed:
            _logger.info("Postprocessing paused, waiting for user action")
            return False

        _logger.info("Complete datafusion pipeline finished successfully")
        return True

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
    """Load configuration and run the complete pipeline from the command line.

    Args:
        config: Path to an existing configuration file supplied by Click.
        force_from_start: Whether to restart instead of resuming saved pipeline state.

    Side Effects:
        Reads configuration and executes the full pipeline.
    """
    if not isinstance(config, Path):
        config = Path(config)
    cfg = Config.from_file(config)
    run_all(cfg, force_from_start=force_from_start)


if __name__ == "__main__":
    run_all_cli()
