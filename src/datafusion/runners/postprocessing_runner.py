"""Runner for the checkpointed postprocessing pipeline."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import click
from sqlalchemy.engine import Engine

from datafusion.configs.config import Config
from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.constants import CONFIG_PATH
from datafusion.database.session import get_engine
from datafusion.postprocessing.assign_termo_class import (
    _discover_inventory_files,
    _inspect_inventory_files,
    _InventoryInspection,
)
from datafusion.readers.postprocessing_reader import (
    PostprocessingReader,
    get_base_directories,
    is_postprocessing_paused,
)
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

__all__ = [
    "Postprocessing",
    "get_base_directories",
    "is_postprocessing_paused",
    "postprocessing_runner",
    "postprocessing_runner_cli",
]

setup_logging()
_logger = logging.getLogger(__name__)

CHECKPOINT_WIDTH = 72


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


def _handle_inventory(input_dir: Path, output_dir: Path, inspection: _InventoryInspection | None = None) -> bool:
    """Display inventory status and wait for manually completed files.

    Args:
        input_dir: Postprocessing input directory containing ``inventory_files``.
        output_dir: Postprocessing output directory with the generated templates.
        inspection: Current validation result. ``None`` indicates a fresh pause;
            a ready result is reported without prompting.

    Returns:
        bool: True when inventory is valid and processing should continue.
    """
    if inspection is None:
        _show_inventory_checkpoint(input_dir, output_dir)
    elif inspection.ready:
        _show_inventory_report(inspection)
        return True
    else:
        _show_inventory_report(inspection)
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


class Postprocessing(Runner):
    """Run the checkpointed postprocessing pipeline, with optional GUI handoff.

    The workflow lives in :class:`PostprocessingReader`. This runner supplies
    the CLI inventory prompt and delegates execution to the reader. A paused
    pipeline can resume after the manual inventory step, unless
    ``force_from_start`` requests a fresh run.
    """

    PROCESS_NAME = PostprocessingReader.PROCESS_NAME

    def __init__(
        self,
        config: PostprocessingConfig,
        engine: Engine,
        gui_mode: bool = False,
        force_from_start: bool = False,
    ) -> None:
        """Initialize the postprocessing runner.

        Args:
            config: Postprocessing configuration.
            engine: SQLAlchemy engine for database access.
            gui_mode: Whether the run was launched from the GUI.
            force_from_start: Whether to discard checkpoint state and start fresh.
        """
        super().__init__(config=config, engine=engine)
        self.config: PostprocessingConfig = config
        self.gui_mode = gui_mode
        self.force_from_start = force_from_start

    def run(self) -> bool:
        """Delegate the postprocessing workflow to the reader.

        Interactive CLI runs receive an inventory handler; GUI and
        non-interactive runs leave the reader to pause and log the next steps.

        Returns:
            bool: True if all stages completed; False if execution remains paused.
        """
        inventory_handler = None
        if not self.gui_mode and sys.stdin.isatty():
            inventory_handler = _handle_inventory

        return PostprocessingReader(
            config=self.config,
            engine=self.engine,
            gui_mode=self.gui_mode,
            force_from_start=self.force_from_start,
            inventory_handler=inventory_handler,
        ).run()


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

    runner = Postprocessing(
        config=config.postprocessing,
        engine=engine,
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
