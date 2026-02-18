import logging
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from datafusion.runners.all_runner import run_all
from datafusion.utils.setup_logging import setup_logging

setup_logging()
_logger = logging.getLogger(__name__)


class PipelineWorker(QThread):
    """Worker thread for running the pipeline to avoid blocking GUI."""

    log_signal = Signal(str)
    finished_signal = Signal(bool, str)  # success, message

    def __init__(self, terc_code: str):
        super().__init__()
        self.terc_code = terc_code

    def run(self):
        """Run the pipeline in a separate thread."""
        try:
            _logger.info(f"Starting datafusion pipeline with TERC code: {self.terc_code}")
            self.log_signal.emit("Processing started...")

            # Run the all_runner with the provided config and TERC code
            config_path = Path("configs/config.yml")
            run_all(config_path, self.terc_code)

            # Update GUI to show completion
            message = f"Pipeline completed successfully for TERC: {self.terc_code}"
            self.log_signal.emit(message)
            self.finished_signal.emit(True, message)

        except Exception as e:
            error_msg = f"Error running pipeline: {str(e)}"
            _logger.error(error_msg)
            self.log_signal.emit(error_msg)
            self.finished_signal.emit(False, error_msg)


class DataFusionGUI(QMainWindow):
    """Main GUI window for DataFusion Pipeline."""

    def __init__(self):
        super().__init__()
        self.worker = None
        self.init_ui()

    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("DataFusion Pipeline")
        self.setGeometry(100, 100, 600, 500)

        # Create central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # Title
        title_label = QLabel("DataFusion Pipeline GUI")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        layout.addWidget(
            QLabel(
                '<a href="https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/wyszukiwanie/wyszukiwanie.aspx?contrast=default">Kody TERC mogą być wyszukane na stronie: eTeryt</a>'  # noqa: E501
            )
        )
        layout.itemAt(layout.count() - 1).widget().setOpenExternalLinks(True)

        # TERC Code input section
        input_layout = QHBoxLayout()
        terc_label = QLabel("Podaj kod TERC:")
        terc_label.setFixedWidth(150)
        self.terc_input = QLineEdit()
        self.terc_input.setPlaceholderText("Kod TERC...")
        input_layout.addWidget(terc_label)
        input_layout.addWidget(self.terc_input)
        layout.addLayout(input_layout)

        # Status label
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: blue;")
        self.status_label.setFixedHeight(40)
        layout.addWidget(self.status_label)

        # Buttons
        button_layout = QHBoxLayout()
        self.run_button = QPushButton("Uruchom")
        self.run_button.setFixedWidth(150)
        self.run_button.clicked.connect(self.run_pipeline)

        self.exit_button = QPushButton("Wyjdz")
        self.exit_button.setFixedWidth(100)
        self.exit_button.clicked.connect(self.close)

        button_layout.addWidget(self.run_button)
        button_layout.addWidget(self.exit_button)
        layout.addLayout(button_layout)

        # Output display
        self.output_display = QTextEdit()
        self.output_display.setReadOnly(True)
        self.output_display.setMaximumHeight(300)
        layout.addWidget(self.output_display)

        # Set focus to TERC input
        self.terc_input.setFocus()

    def run_pipeline(self):
        """Run the pipeline with the entered TERC code."""
        terc_code = self.terc_input.text().strip()

        if not terc_code:
            self.status_label.setText("Podaj kod TERC")
            self.status_label.setStyleSheet("color: red;")
            return

        # Clear previous output and update status
        self.output_display.clear()
        self.status_label.setText("Uruchomiono proces...")
        self.status_label.setStyleSheet("color: green;")

        # Disable run button during execution
        self.run_button.setEnabled(False)

        # Start the pipeline in a separate thread
        self.worker = PipelineWorker(terc_code)
        self.worker.log_signal.connect(self.append_output)
        self.worker.finished_signal.connect(self.pipeline_finished)
        self.worker.start()

    def append_output(self, message: str):
        """Append message to output display."""
        self.output_display.append(message)

    def pipeline_finished(self, success: bool, message: str):
        """Handle pipeline completion."""
        self.run_button.setEnabled(True)

        if success:
            self.status_label.setText("Proces zakonczony sukcesem")
            self.status_label.setStyleSheet("color: green;")
        else:
            self.status_label.setText("Proces zakonczony bledem")
            self.status_label.setStyleSheet("color: red;")
            QMessageBox.critical(self, "Pipeline Error", message)

    def close_event(self, event):
        """Handle window close event."""
        if self.worker and self.worker.isRunning():
            self.worker.terminate()
            self.worker.wait()
        event.accept()


def gui_runner_cli() -> None:
    """CLI entry point for the GUI runner."""
    app = QApplication([])
    window = DataFusionGUI()
    window.show()
    app.exec()


if __name__ == "__main__":
    gui_runner_cli()
