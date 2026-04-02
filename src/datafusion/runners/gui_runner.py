from __future__ import annotations

import logging
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path

import yaml
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from datafusion.configs.config import Config
from datafusion.constants import CONFIG_PATH
from datafusion.database.session import get_engine
from datafusion.runners.all_runner import run_all
from datafusion.utils.setup_logging import setup_logging

os.environ["LOG_CFG"] = "logging_gui.yml"
setup_logging()
_logger = logging.getLogger(__name__)

_config_dir_lock = threading.Lock()


class PipelineWorker(QThread):
    """Worker thread for running the pipeline to avoid blocking GUI."""

    log_signal = Signal(str)
    finished_signal = Signal(bool, str)  # success, message
    paused_signal = Signal(str)  # input folder path when postprocessing pauses

    def __init__(self, config_path: Path, terc_code: str, ceeb_devices_path: str, ceeb_class_path: str):
        super().__init__()
        self.config_path = config_path
        self.terc_code = terc_code
        self.ceeb_devices_path = ceeb_devices_path
        self.ceeb_class_path = ceeb_class_path

    def _build_config(self) -> Config:
        """Load raw YAML, apply user overrides, and create Config."""
        import datafusion.configs.config as config_module

        try:
            with _config_dir_lock:
                config_module._current_config_dir = self.config_path.parent
            with self.config_path.open("r", encoding="utf-8") as f:
                config_dict = yaml.safe_load(f) or {}
        finally:
            with _config_dir_lock:
                config_module._current_config_dir = None

        config_dict.setdefault("global", {})["terc"] = self.terc_code
        config_dict.setdefault("ceeb", {})["ceeb_devices_file_path"] = self.ceeb_devices_path
        config_dict.setdefault("ceeb", {})["ceeb_class_file_path"] = self.ceeb_class_path

        return Config.from_dict(config_dict, validate_files=False)

    def run(self):
        """Run the pipeline in a separate thread."""
        try:
            _logger.info("Starting datafusion pipeline with TERC code: %s", self.terc_code)
            self.log_signal.emit("Processing started...")

            config = self._build_config()
            self.log_signal.emit("Config created in-memory")

            if self.isInterruptionRequested():
                self.log_signal.emit("Pipeline interrupted before execution.")
                self.finished_signal.emit(False, "Pipeline interrupted.")
                return

            completed = run_all(config, gui_mode=True)

            if self.isInterruptionRequested():
                self.log_signal.emit("Pipeline interrupted after execution.")
                self.finished_signal.emit(False, "Pipeline interrupted.")
                return

            if not completed:
                input_dir = config.postprocessing.input_path / self.terc_code / "postprocessing" / "inventory_files"
                self.log_signal.emit(f"Postprocessing paused. Place data files in:\n  {input_dir}")
                self.paused_signal.emit(str(input_dir))
                return

            message = f"Pipeline completed successfully for TERC: {self.terc_code}"
            self.log_signal.emit(message)
            self.finished_signal.emit(True, message)

        except Exception as e:
            error_msg = f"Error running pipeline: {e}"
            _logger.error(error_msg)
            _logger.exception(e)
            self.log_signal.emit(error_msg)
            self.finished_signal.emit(False, error_msg)


class DataFusionGUI(QMainWindow):
    """Main GUI window for DataFusion Pipeline."""

    def __init__(self, config: Config | None, config_path: Path):
        super().__init__()
        self.worker = None
        self.config = config
        self.config_path = config_path
        self.init_ui()
        self._check_paused_state()

    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("DataFusion")
        self.setGeometry(100, 100, 650, 800)
        self.center_on_screen()

        def add_section_header(text: str) -> None:
            container = QWidget()
            h = QHBoxLayout(container)
            h.setContentsMargins(0, 12, 0, 8)
            h.setSpacing(12)
            label = QLabel(text)
            label.setFont(QFont("Arial", 14, QFont.Bold))
            line = QFrame()
            line.setFrameShape(QFrame.HLine)
            line.setFrameShadow(QFrame.Sunken)
            line.setStyleSheet("background-color: #dee2e6;")
            line.setFixedHeight(1)
            h.addWidget(label)
            h.addWidget(line, 1)
            layout.addWidget(container)

        # Create central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Title
        title_label = QLabel("DataFusion")
        title_label.setFont(QFont("Arial", 20, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        layout.addSpacing(12)

        add_section_header("Informacje ogólne")

        link_label = QLabel(
            'Wyszukaj w rejestrze <a href="https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/wyszukiwanie/wyszukiwanie.aspx?contrast=default">eteryt.stat.gov.pl</a>'
        )
        link_label.setOpenExternalLinks(True)
        link_label.setAlignment(Qt.AlignRight)
        link_label.setFont(QFont("Arial", 12))
        layout.addWidget(link_label)

        # TERC Code input section
        input_layout = QHBoxLayout()
        terc_label = QLabel("Kod TERC")
        terc_label.setFixedWidth(200)
        self.terc_input = QLineEdit()
        self.terc_input.setPlaceholderText("Podaj 7-cyfrowy identyfikator")

        terc_initial = self.config.global_config.terc if self.config else None
        if terc_initial:
            self.terc_input.setText(str(terc_initial))

        input_layout.addWidget(terc_label)
        input_layout.addWidget(self.terc_input)
        layout.addLayout(input_layout)

        add_section_header("Ścieżki do plików CEEB")

        ceeb_devices_initial = self.config.ceeb.ceeb_devices_file_path if self.config else None
        self.ceeb_devices_path_input, self.ceeb_devices_pick_button = self._add_path_row(
            layout,
            "Urządzenia",
            "Wybierz plik .csv/.xlsx/.xls…",
            initial_value=ceeb_devices_initial,
            pick_fn=self.pick_file,
        )

        ceeb_class_file_path = self.config.ceeb.ceeb_class_file_path if self.config else None
        self.ceeb_classes_path_input, self.ceeb_classes_pick_button = self._add_path_row(
            layout,
            "Klasy",
            "Wybierz plik .csv/.xlsx/.xls…",
            initial_value=ceeb_class_file_path,
            pick_fn=self.pick_file,
        )

        layout.addSpacing(6)

        # --- Pause info label (hidden by default) ---
        self.pause_info_label = QLabel("")
        self.pause_info_label.setWordWrap(True)
        self.pause_info_label.setStyleSheet("color: #d63384; font-weight: bold; padding: 8px;")
        self.pause_info_label.hide()
        layout.addWidget(self.pause_info_label)

        # --- Validation errors ---
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: blue;")
        self.status_label.setFixedHeight(24)
        layout.addWidget(self.status_label)

        # --- Terminal output ---
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("terminal")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(300)
        self.log_view.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        layout.addWidget(self.log_view)

        # --- Buttons at the bottom ---
        button_layout = QHBoxLayout()

        self.run_button = QPushButton("Pobierz dane")
        self.run_button.setFixedWidth(140)
        self.run_button.clicked.connect(self.run_pipeline)
        self.run_button.setObjectName("primaryButton")

        self.exit_button = QPushButton("Zamknij")
        self.exit_button.setFixedWidth(90)
        self.exit_button.clicked.connect(self.close)
        self.exit_button.setObjectName("secondaryContainedButton")

        button_layout.addWidget(self.run_button)
        button_layout.addWidget(self.exit_button)
        button_layout.setContentsMargins(0, 12, 0, 12)
        layout.addLayout(button_layout)

        # --- Pause/resume buttons (hidden by default) ---
        pause_button_layout = QHBoxLayout()

        self.resume_button = QPushButton("Wznów")
        self.resume_button.setFixedWidth(140)
        self.resume_button.setObjectName("primaryButton")
        self.resume_button.clicked.connect(self._resume_postprocessing)
        self.resume_button.hide()

        self.pause_quit_button = QPushButton("Zamknij i wznów później")
        self.pause_quit_button.setFixedWidth(200)
        self.pause_quit_button.setObjectName("secondaryContainedButton")
        self.pause_quit_button.clicked.connect(self._on_pause_quit)
        self.pause_quit_button.hide()

        pause_button_layout.addWidget(self.resume_button)
        pause_button_layout.addWidget(self.pause_quit_button)
        pause_button_layout.setContentsMargins(0, 4, 0, 12)
        layout.addLayout(pause_button_layout)

        self.terc_input.setFocus()
        self._apply_stylesheet()

    # ------------------------------------------------------------------
    # Pipeline execution
    # ------------------------------------------------------------------

    def run_pipeline(self):
        """Run the pipeline with the entered TERC code."""
        terc_code = self.terc_input.text().strip()

        if not terc_code:
            self._show_error("Podaj kod TERC")
            return

        if not re.fullmatch(r"\d{7}", terc_code):
            self._show_error("Kod TERC musi składać się z dokładnie 7 cyfr")
            return

        # CEEB paths
        ceeb_devices_path = self._validate_file_path(
            self.ceeb_devices_path_input.text(),
            "CEEB Urządzenia",
        )
        if ceeb_devices_path is None:
            return

        ceeb_classes_path = self._validate_file_path(
            self.ceeb_classes_path_input.text(),
            "CEEB Klasy",
        )
        if ceeb_classes_path is None:
            return

        # Clear previous output and update status
        self.log_view.clear()
        self._hide_pause_ui()
        self._show_status("Uruchomiono proces...")

        # Disable buttons during execution
        self.run_button.setEnabled(False)

        # Run pipeline using PipelineWorker (in-process, not subprocess)
        self.worker = PipelineWorker(
            config_path=self.config_path,
            terc_code=terc_code,
            ceeb_devices_path=ceeb_devices_path,
            ceeb_class_path=ceeb_classes_path,
        )
        self.worker.log_signal.connect(self._append_log)
        self.worker.finished_signal.connect(self._on_pipeline_finished)
        self.worker.paused_signal.connect(self._on_pipeline_paused)
        self.worker.start()

    # ------------------------------------------------------------------
    # Pipeline callbacks
    # ------------------------------------------------------------------

    def _append_log(self, message: str):
        """Append message to terminal log view."""
        self.log_view.appendPlainText(message)
        self.log_view.ensureCursorVisible()

    def _on_pipeline_finished(self, success: bool, message: str):
        """Handle pipeline completion."""
        self.run_button.setEnabled(True)
        self._hide_pause_ui()
        if success:
            self._show_status("Proces zakończony sukcesem")
        else:
            self._show_error(f"Proces zakończony błędem: {message}")

    def _on_pipeline_paused(self, input_dir: str):
        """Handle pipeline pause."""
        self.run_button.setEnabled(False)
        self.pause_info_label.setText(
            f"Postprocessing wstrzymany.\nUmieść pliki inwentaryzacji w folderze:\n  {input_dir}"
        )
        self.pause_info_label.show()
        self.resume_button.show()
        self.pause_quit_button.show()
        self._show_status("Oczekiwanie na pliki...")

    def _resume_postprocessing(self):
        """Resume postprocessing after user placed files."""
        self._hide_pause_ui()
        self.log_view.clear()
        self._show_status("Wznawianie przetwarzania...")
        self.run_pipeline()

    def _on_pause_quit(self):
        """User chose to close the app and resume later."""
        self.run_button.setEnabled(True)
        self._hide_pause_ui()
        self._show_status("Zatrzymano. Uruchom ponownie, aby wznowić.")

    def _hide_pause_ui(self):
        """Hide pause/resume UI elements."""
        self.pause_info_label.hide()
        self.resume_button.hide()
        self.pause_quit_button.hide()

    # ------------------------------------------------------------------
    # Startup state check
    # ------------------------------------------------------------------

    def _check_paused_state(self):
        """On startup, check if postprocessing was paused and show resume prompt."""
        terc_code = self.terc_input.text().strip()
        if not terc_code or not self.config:
            return

        try:
            from datafusion.runners.postprocessing_runner import is_postprocessing_paused

            engine = get_engine()
            if is_postprocessing_paused(terc_code, engine):
                input_dir = self.config.postprocessing.input_path / terc_code / "postprocessing" / "inventory_files"
                self._on_pipeline_paused(str(input_dir))
                self._append_log("Wykryto wstrzymany postprocessing. Możesz wznowić przetwarzanie.\n")
        except Exception as exc:
            _logger.debug("Could not check paused state: %s", exc)

    # ------------------------------------------------------------------
    # Styling / layout helpers
    # ------------------------------------------------------------------

    def _apply_stylesheet(self) -> None:
        """Load QSS from file, resolve CSS variable references, and apply.
        Tries multiple paths:
        1. Site-packages location (installed package)
        2. Workspace location (mounted /datafusion)
        3. Relative to __file__ (development)
        """
        try:
            # Try multiple possible locations for the stylesheet
            possible_paths = [
                Path(__file__).resolve().parents[1] / "gui" / "style.qss",
                Path("/datafusion/datafusion/gui/style.qss"),
                Path("/app/datafusion/gui/style.qss"),
            ]

            style_path = None
            for path in possible_paths:
                if path.exists():
                    style_path = path
                    break

            if not style_path:
                _logger.debug("Stylesheet not found in any of: %s", possible_paths)
                return

            content = style_path.read_text(encoding="utf-8")

            # Extract CSS variables defined under :root { --var: value; }
            var_pattern = re.compile(r"--([a-zA-Z0-9_-]+)\s*:\s*([^;]+);")
            variables = {m.group(1): m.group(2).strip() for m in var_pattern.finditer(content)}

            # Replace var(--name) occurrences with the variable values
            def repl_var(match):
                name = match.group(1)
                return variables.get(name, match.group(0))

            content_resolved = re.sub(r"var\(--([a-zA-Z0-9_-]+)\)", repl_var, content)
            # Remove the :root block (Qt QSS doesn't use it)
            content_resolved = re.sub(r":root\s*\{.*?\}", "", content_resolved, flags=re.DOTALL)
            self.setStyleSheet(content_resolved)
        except Exception as e:
            _logger.warning("Failed to apply stylesheet: %s", e)

    def center_on_screen(self) -> None:
        """Move the window to the center of the primary screen."""
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        geom = screen.availableGeometry()
        x = geom.center().x() - self.width() // 2
        y = geom.center().y() - self.height() // 2
        self.move(x, y)

    def closeEvent(self, event):  # noqa: N802
        """Handle window close event."""
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            if not self.worker.wait(3000):
                _logger.warning("Worker did not stop in time, terminating")
                self.worker.terminate()
                self.worker.wait(1000)
        event.accept()

    def _show_error(self, message: str) -> None:
        """Display an error message in the status label."""
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: red;")

    def _show_status(self, message: str) -> None:
        """Display a success/info message in the status label."""
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: green;")

    def _add_path_row(
        self,
        layout: QVBoxLayout,
        label_text: str,
        placeholder: str,
        initial_value: str | None = None,
        pick_fn: Callable | None = None,
    ) -> tuple[QLineEdit, QPushButton]:
        """Create a label + line edit + pick button row and add it to the layout."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        label = QLabel(label_text)
        label.setFixedWidth(200)
        line_edit = QLineEdit()
        line_edit.setPlaceholderText(placeholder)
        if initial_value:
            line_edit.setText(str(initial_value))
        btn = QPushButton("Wybierz")
        btn.setObjectName("primaryOutlinedButton")
        btn.setFixedHeight(28)
        if pick_fn:
            btn.clicked.connect(lambda: pick_fn(line_edit))
        row.addWidget(label)
        row.addWidget(line_edit)
        row.addWidget(btn)
        layout.addLayout(row)
        return line_edit, btn

    _ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

    def _validate_file_path(self, raw_path: str, field_name: str) -> str | None:
        """Validate a file path input. Returns cleaned path or None on error."""
        path_str = raw_path.strip()
        if not path_str:
            self._show_error(f"Podaj ścieżkę do pliku {field_name}")
            return None
        p = Path(path_str)
        if not p.is_file() or p.suffix.lower() not in self._ALLOWED_EXTENSIONS:
            self._show_error(
                f"Nieprawidłowa ścieżka do pliku {field_name}. Plik nie istnieje lub ma nieobsługiwany format"
            )
            return None
        return path_str

    def pick_file(self, target_input: QLineEdit):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz plik CSV/Excel",
            str(Path.cwd()),
            "Pliki CSV/Excel (*.csv *.xlsx *.xls);;Wszystkie pliki (*)",
        )
        if filename:
            target_input.setText(filename)


def gui_runner_cli() -> None:
    """CLI entry point for the GUI runner."""
    app = QApplication([])
    try:
        config = Config.from_file(CONFIG_PATH)
    except Exception:
        config = None
    window = DataFusionGUI(config, CONFIG_PATH)
    window.show()
    app.exec()


if __name__ == "__main__":
    gui_runner_cli()
