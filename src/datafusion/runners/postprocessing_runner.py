from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click
import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.config import Config
from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import CONFIG_PATH
from datafusion.database.db_settings import DBSettings
from datafusion.database.session import get_engine
from datafusion.postprocessing.assign_termo_class import (
    _discover_inventory_files,
    _inspect_inventory_files,
    _InventoryInspection,
    run_assign_termo_class,
)
from datafusion.postprocessing.creating_operat_losowania import run_creating_operat_losowania
from datafusion.postprocessing.estimation_a import run_estimation_a
from datafusion.postprocessing.estimation_b import run_estimation_b
from datafusion.postprocessing.find_global_values import run_find_global_values
from datafusion.postprocessing.protostrefy import run_protostrefy
from datafusion.postprocessing.sampling_miasta import run_sampling_miasta
from datafusion.runners.runner import Runner
from datafusion.utils.crud import get_process_state, save_process_state
from datafusion.utils.setup_logging import setup_logging

setup_logging()
_logger = logging.getLogger(__name__)

CHECKPOINT_WIDTH = 72


def get_base_directories(terc: str, config: PostprocessingConfig) -> dict[str, Path]:
    """Create and return postprocessing input and output directories.

    Args:
        terc: TERC code used as the city-level directory name.
        config: Postprocessing input and output path configuration.

    Returns:
        Paths keyed as ``input`` and ``output``.

    Side Effects:
        Creates the input, inventory, and output directories when absent.
    """
    output_base_dir = config.output_path / terc / "postprocessing"
    input_base_dir = config.input_path / terc / "postprocessing"
    input_base_dir.mkdir(parents=True, exist_ok=True)
    (input_base_dir / "inventory_files").mkdir(parents=True, exist_ok=True)
    output_base_dir.mkdir(parents=True, exist_ok=True)

    return {
        "input": input_base_dir,
        "output": output_base_dir,
    }


def _show_inventory_checkpoint(input_dir: Path, output_dir: Path) -> None:
    """Show the interactive manual-inventory handoff instructions."""
    inventory_dir = (input_dir / "inventory_files").resolve()
    output_dir = output_dir.resolve()
    inventory_files, _ = _discover_inventory_files(inventory_dir)

    click.echo()
    click.secho("=" * CHECKPOINT_WIDTH, fg="yellow", bold=True)
    click.secho("POSTPROCESSING PAUSED", fg="yellow", bold=True)
    click.secho("=" * CHECKPOINT_WIDTH, fg="yellow", bold=True)
    click.echo("Step 3 of 6 completed successfully.")
    click.echo()
    click.secho("ACTION REQUIRED", fg="yellow", bold=True)
    click.echo("Complete the field inventory, then place the resulting Excel files in:")
    click.echo(f"  {inventory_dir}")
    click.echo()
    click.echo("Templates generated in:")
    click.echo(f"  {output_dir}")
    click.echo("  inwentaryzacja.xlsx")
    click.echo("  wylosowane.xlsx")
    click.echo()
    click.echo(f"Current status: {len(inventory_files)} Excel files found.")
    click.echo("Expected files must contain an exact 'Zrobione' column with completed rows.")
    click.echo()
    click.echo("[Enter] Check files and continue")
    click.echo("[q]     Save progress and exit")
    click.echo("[exit]  Save progress and exit")
    click.secho("=" * CHECKPOINT_WIDTH, fg="yellow", bold=True)


def _show_inventory_report(inspection: _InventoryInspection) -> None:
    """Show the results of inventory-file validation."""
    click.echo()
    click.secho("Inventory file check", bold=True)
    if inspection.files:
        for report in inspection.files:
            if report.error is not None:
                click.secho(f"  {report.filename}: {report.error}", fg="red")
            elif report.warning is not None:
                click.secho(f"  {report.filename}: {report.warning}", fg="yellow")
            else:
                click.secho(f"  {report.filename}: {report.completed_rows} completed rows", fg="green")
    else:
        click.echo("  No Excel files found.")

    for filename in inspection.ignored_files:
        click.secho(f"  {filename}: ignored; only .xlsx files are processed", fg="yellow")

    completed_rows = sum(report.completed_rows for report in inspection.files)
    click.echo(f"Completed rows found: {completed_rows}")
    if inspection.duplicate_rows:
        click.echo(f"Duplicate IDs removed: {inspection.duplicate_rows}")
    click.echo(f"Usable inventory rows: {inspection.usable_rows}")

    for error in inspection.errors:
        click.secho(f"ERROR: {error}", fg="red")


def _log_inventory_report(inspection: _InventoryInspection) -> None:
    """Log inventory validation details for non-interactive execution."""
    for report in inspection.files:
        if report.error is not None:
            _logger.error("Inventory file %s: %s", report.filename, report.error)
        elif report.warning is not None:
            _logger.warning("Inventory file %s: %s", report.filename, report.warning)
        else:
            _logger.info("Inventory file %s: %d completed rows", report.filename, report.completed_rows)
    for filename in inspection.ignored_files:
        _logger.warning("Ignoring non-Excel inventory file: %s", filename)
    for error in inspection.errors:
        _logger.error("Inventory validation: %s", error)
    _logger.info("Usable inventory rows: %d", inspection.usable_rows)


def _prompt_for_inventory(
    input_dir: Path, output_dir: Path, initial_inspection: _InventoryInspection | None = None
) -> bool:
    """Wait for and validate manually completed inventory files."""
    if initial_inspection is None:
        _show_inventory_checkpoint(input_dir, output_dir)
    else:
        _show_inventory_report(initial_inspection)
        click.secho("Fix the files above, then try again.", fg="red")

    inventory_dir = (input_dir / "inventory_files").resolve()
    while True:
        try:
            user_input = input("Action [Enter=check, q/exit=quit]: ")
        except (EOFError, KeyboardInterrupt):
            _logger.info("Exiting. Run again to resume from this point.")
            click.echo("Postprocessing remains paused. Run the command again to resume.")
            return False

        command = user_input.strip().casefold()
        if command in {"q", "exit"}:
            _logger.info("Exiting. Run again to resume from this point.")
            click.echo("Postprocessing remains paused. Run the command again to resume.")
            return False
        if command:
            click.secho("Unknown command. Press Enter to check files, or type q/exit to quit.", fg="red")
            continue

        inspection = _inspect_inventory_files(inventory_dir)
        _show_inventory_report(inspection)
        if inspection.ready:
            click.secho(
                f"Inventory validated: {inspection.usable_files} files, {inspection.usable_rows} usable rows.",
                fg="green",
                bold=True,
            )
            click.secho("Resuming postprocessing...", fg="green")
            return True

        click.secho("Validation failed. Fix the files and try again.", fg="red", bold=True)
        click.echo("[Enter] Check again    [q]/[exit] Quit and resume later")


def _validate_resumed_inventory(input_dir: Path, output_dir: Path) -> bool:
    """Validate inventory files before a CLI run resumes from Step 3."""
    inspection = _inspect_inventory_files((input_dir / "inventory_files").resolve())
    if not sys.stdin.isatty():
        _log_inventory_report(inspection)
        if inspection.ready:
            _logger.info("Inventory files validated; resuming postprocessing.")
            return True
        _logger.info("Postprocessing remains paused. Run again after fixing the inventory files.")
        return False

    if inspection.ready:
        _show_inventory_report(inspection)
        _logger.info("Inventory files validated; resuming postprocessing.")
        return True

    return _prompt_for_inventory(input_dir, output_dir, initial_inspection=inspection)


class Postprocessing(Runner):
    """Runner of postprocessing"""

    PROCESS_NAME = "postprocessing"

    def __init__(
        self,
        config: PostprocessingConfig,
        engine: Engine,
        db_settings: DBSettings,
        gui_mode: bool = False,
        force_from_start: bool = False,
    ) -> None:
        """Initialize the postprocessing runner.

        Args:
            config: Postprocessing paths, TERC code, and algorithm configuration.
            engine: SQLAlchemy engine used by postprocessing stages and checkpoint storage.
            db_settings: Database settings retained by the runner.
            gui_mode: Whether to pause non-interactively for the GUI at the inventory checkpoint.
            force_from_start: Whether to ignore a saved paused state and restart from step 1.
        """
        super().__init__(config=config, engine=engine)
        self.config: PostprocessingConfig = config
        self.db_settings = db_settings
        self.gui_mode = gui_mode
        self.force_from_start = force_from_start
        self._global_values: pd.DataFrame | None = None

    def _load_state(self) -> dict | None:
        """Load postprocessing state from database."""
        return get_process_state(self.PROCESS_NAME, self.config.terc, self.engine)

    def _save_state(self, step: int, status: str) -> None:
        """Save postprocessing state to database."""
        checkpoint_data = None
        if status == "paused" and self._global_values is not None:
            serialized = self._global_values.to_json(orient="records", double_precision=15)
            assert serialized is not None
            checkpoint_data = {"global_values": json.loads(serialized)}
        save_process_state(
            process_name=self.PROCESS_NAME,
            terc=self.config.terc,
            step=step,
            status=status,
            engine=self.engine,
            checkpoint_data=checkpoint_data,
        )

    def _restore_global_values(self, state: dict) -> pd.DataFrame:
        """Restore the calibration snapshot from the database checkpoint."""
        records = state.get("global_values")
        if records is None:
            raise RuntimeError(
                "Paused postprocessing has no global-values snapshot. "
                "Restart postprocessing with force_from_start=True."
            )
        return pd.DataFrame.from_records(records, columns=["global_par", "global_value"])

    def run(self) -> bool:
        """Run or resume all postprocessing stages.

        Returns:
            ``True`` after all six stages finish, or ``False`` when processing remains paused for inventory files.

        Raises:
            RuntimeError: If a resumed checkpoint does not contain the saved global-values snapshot.
            Exception: Propagates errors raised by processing stages, checkpoint persistence, and inventory validation.

        Side Effects:
            Creates directories and output files, reads inventory workbooks, accesses the database, saves checkpoint
            state, displays CLI prompts when applicable, and logs progress.
        """
        _logger.info("Postprocessing started")

        state = self._load_state()
        is_resumed = not self.force_from_start and state is not None and state.get("status") == "paused"

        if is_resumed:
            _logger.info("Resuming from paused state (step 4)")

        io_dirs = get_base_directories(self.config.terc, self.config)
        input_dir, output_dir = io_dirs["input"], io_dirs["output"]

        if not is_resumed:
            _logger.info("Step 1/6: creating_operat_losowania...")
            run_creating_operat_losowania(self.engine, self.config)

            _logger.info("Step 2/6: find_global_values...")
            global_values = run_find_global_values(self.engine, self.config)
            self._global_values = global_values

            _logger.info("Step 3/6: sampling_miasta...")
            run_sampling_miasta(output_dir, self.engine, self.config, input_dir)

            self._save_state(3, "paused")
            if self.gui_mode:
                _logger.info("Paused: place data files in %s/inventory_files/", input_dir)
                _logger.info("Run again to resume from this point.")
                return False
            if not sys.stdin.isatty():
                _logger.info("Paused: place data files in %s/inventory_files/", input_dir.resolve())
                _logger.info("Templates generated in %s: inwentaryzacja.xlsx, wylosowane.xlsx", output_dir.resolve())
                _logger.info("Run again to resume from this point.")
                return False
            if not _prompt_for_inventory(input_dir, output_dir):
                return False
        else:
            if not self.gui_mode and not _validate_resumed_inventory(input_dir, output_dir):
                return False
            assert state is not None
            global_values = self._restore_global_values(state)
            self._global_values = global_values

        _logger.info("Step 4/6: assign_termo_class...")
        run_assign_termo_class(input_dir, self.engine, self.config)

        _logger.info("Step 5A/6: estimation_A...")
        run_estimation_a(self.engine, self.config, global_values)

        _logger.info("Step 5B/6: estimation_B...")
        run_estimation_b(self.engine, self.config, global_values)

        _logger.info("Step 6/6: protostrefy...")
        run_protostrefy(output_dir, self.engine, self.config)

        self._save_state(6, "completed")
        _logger.info("\n 🏁 Postprocessing successfully finished 🏁")
        return True


def is_postprocessing_paused(terc: str, engine: Engine) -> bool:
    """Check whether postprocessing is paused for a TERC code.

    Args:
        terc: TERC code associated with the saved process state.
        engine: SQLAlchemy engine used to query state.

    Returns:
        ``True`` when a saved state exists with status ``paused``.
    """
    state = get_process_state(Postprocessing.PROCESS_NAME, terc, engine)
    return state is not None and state.get("status") == "paused"


def postprocessing_runner(config: Config, gui_mode: bool = False, force_from_start: bool = False) -> bool:
    """Create dependencies and run or resume postprocessing.

    Args:
        config: Complete application configuration containing the postprocessing section.
        gui_mode: Whether to return at the manual checkpoint without CLI prompting.
        force_from_start: Whether to discard a paused state and restart processing.

    Returns:
        ``True`` after completion or ``False`` while waiting for inventory files.
    """
    _logger.info("Starting postprocessing runner")
    engine = get_engine()
    db_settings = DBSettings()

    runner = Postprocessing(
        config=config.postprocessing,
        engine=engine,
        db_settings=db_settings,
        gui_mode=gui_mode,
        force_from_start=force_from_start,
    )
    return runner.run()


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path(CONFIG_PATH),
    type=click.Path(exists=True, dir_okay=False),
    help="Path to config.yml",
)
def postprocessing_runner_cli(config: Path) -> None:
    """Load application configuration and run postprocessing from the command line.

    Args:
        config: Path to an existing configuration file supplied by Click.

    Side Effects:
        Loads configuration and may interactively pause for inventory-file validation.
    """
    if not isinstance(config, Path):
        config = Path(config)
    cfg = Config.from_file(config)
    postprocessing_runner(cfg)


if __name__ == "__main__":
    postprocessing_runner_cli()
