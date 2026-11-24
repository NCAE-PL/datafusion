"""Run the checkpointed postprocessing pipeline for one territorial unit."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from datafusion.configs.postprocessing_config import PostprocessingConfig
from datafusion.postprocessing.assign_termo_class import (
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
from datafusion.readers.base_reader import Reader
from datafusion.utils.crud import get_process_state, save_process_state

_logger = logging.getLogger(__name__)

InventoryHandler = Callable[[Path, Path, "_InventoryInspection | None"], bool]
"""Handle the manual inventory checkpoint and return whether processing may continue."""


def get_base_directories(terc: str, config: PostprocessingConfig) -> dict[str, Path]:
    """Create and return the city-specific postprocessing input and output directories.

    Args:
        terc: Territorial unit code used as the city directory name.
        config: Postprocessing configuration providing the input and output roots.

    Returns:
        dict[str, Path]: Paths stored under ``"input"`` and ``"output"``.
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


def _log_inventory_report(inspection: _InventoryInspection) -> None:
    """Log inventory validation details for non-interactive execution.

    Args:
        inspection: Inventory inspection with per-file reports and errors.
    """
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


class PostprocessingReader(Reader):
    """Run the checkpointed postprocessing pipeline for a territorial unit.

    A fresh run executes operat creation, global-value calculation and sampling,
    then pauses for manual field inventory. Resume runs validate the inventory
    files, restore the saved global-values snapshot and continue with
    classification, estimation and protostrefy. The optional inventory handler
    owns the interactive presentation; when it is absent the reader remains
    paused and reports the required actions through logging.
    """

    PROCESS_NAME = "postprocessing"

    def __init__(
        self,
        config: PostprocessingConfig,
        engine: Engine,
        gui_mode: bool = False,
        force_from_start: bool = False,
        inventory_handler: InventoryHandler | None = None,
    ) -> None:
        """Initialize the reader.

        Args:
            config: Postprocessing configuration.
            engine: SQLAlchemy engine used by the postprocessing stages.
            gui_mode: Whether execution is controlled by the GUI, which skips
                interactive CLI validation when resuming.
            force_from_start: Ignore any paused checkpoint and start from Step 1.
            inventory_handler: Optional callback that displays the inventory
                state and prompts for validation. It receives the input and
                output directories plus the current inspection, and returns
                whether processing may continue.
        """
        self.config = config
        self.engine = engine
        self.gui_mode = gui_mode
        self.force_from_start = force_from_start
        self.inventory_handler = inventory_handler
        self._global_values: pd.DataFrame | None = None

    def _load_state(self) -> dict | None:
        """Load the saved postprocessing checkpoint for the configured TERC.

        Returns:
            Checkpoint mapping with step, status, and data, or None when no
                checkpoint exists.
        """
        return get_process_state(self.PROCESS_NAME, self.config.terc, self.engine)

    def _save_state(self, step: int, status: str) -> None:
        """Save the postprocessing checkpoint to the database.

        Args:
            step: Pipeline step reached by this checkpoint.
            status: Checkpoint status (e.g. "paused" or "completed").
        """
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
        """Restore the global-values snapshot from a paused checkpoint.

        Args:
            state: Checkpoint mapping holding the serialized global values.

        Returns:
            Global-values DataFrame with calibration parameters.

        Raises:
            RuntimeError: If the checkpoint holds no global-values snapshot.
        """
        records = state.get("global_values")
        if records is None:
            raise RuntimeError(
                "Paused postprocessing has no global-values snapshot. "
                "Restart postprocessing with force_from_start=True."
            )
        return pd.DataFrame.from_records(records, columns=["global_par", "global_value"])

    def run(self) -> bool:
        """Run or resume the six-stage pipeline around the inventory checkpoint.

        A fresh run pauses after sampling for manual inventory. GUI and
        non-interactive runs return at that checkpoint; runs with an inventory
        handler can validate inventory and continue. A paused run restores its
        saved global-values snapshot before continuing.

        Returns:
            bool: True if all stages completed; False if execution remains paused.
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
            if self.inventory_handler is None:
                _logger.info("Paused: place data files in %s/inventory_files/", input_dir.resolve())
                _logger.info("Templates generated in %s: inwentaryzacja.xlsx, wylosowane.xlsx", output_dir.resolve())
                _logger.info("Run again to resume from this point.")
                return False
            if not self.inventory_handler(input_dir, output_dir, None):
                return False
        else:
            if not self.gui_mode:
                inspection = _inspect_inventory_files((input_dir / "inventory_files").resolve())
                if self.inventory_handler is None:
                    _log_inventory_report(inspection)
                    if not inspection.ready:
                        _logger.info("Postprocessing remains paused. Run again after fixing the inventory files.")
                        return False
                    _logger.info("Inventory files validated; resuming postprocessing.")
                else:
                    if not self.inventory_handler(input_dir, output_dir, inspection):
                        return False
                    if inspection.ready:
                        _logger.info("Inventory files validated; resuming postprocessing.")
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
    """Check whether postprocessing is paused for the given TERC.

    Args:
        terc: Territorial unit code to look up.
        engine: SQLAlchemy engine holding the process-state table.

    Returns:
        True when a paused checkpoint exists for the TERC, False otherwise.
    """
    state = get_process_state(PostprocessingReader.PROCESS_NAME, terc, engine)
    return state is not None and state.get("status") == "paused"
