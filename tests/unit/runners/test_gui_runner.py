import os
from pathlib import Path

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
QApplication = QtWidgets.QApplication
gui_runner = pytest.importorskip("datafusion.runners.gui_runner")


@pytest.fixture
def temp_configs(tmp_path: Path):
    config_path = tmp_path / "config.yml"
    template_path = tmp_path / "template_config.yml"
    return config_path, template_path


@pytest.fixture(autouse=True)
def patch_config_paths(temp_configs, monkeypatch):
    config_path, template_path = temp_configs
    # Patch module-level paths to point at temp files
    monkeypatch.setattr(gui_runner, "CONFIG_FILE", config_path, raising=False)
    monkeypatch.setattr(gui_runner, "TEMPLATE_CONFIG_FILE", template_path, raising=False)


def test_load_yaml_config_prefers_config_yaml(temp_configs):
    config_path, template_path = temp_configs

    config_path.write_text(
        """
        global:
            terc: "9999999"
        ceeb:
            ceeb_devices_file_path: path/to/devices.csv
            ceeb_class_file_path: path/to/classes.csv
        """,
        encoding="utf-8",
    )

    template_path.write_text(
        """
        global:
            terc: "1111111"
        """,
        encoding="utf-8",
    )

    data = gui_runner._load_yaml_config()
    assert data["global"]["terc"] == "9999999"
    assert data.get("ceeb", {}).get("ceeb_devices_file_path") == "path/to/devices.csv"
    assert data.get("ceeb", {}).get("ceeb_class_file_path") == "path/to/classes.csv"


def test_load_yaml_config_uses_template_when_config_missing(temp_configs):
    config_path, template_path = temp_configs

    # Ensure config does not exist
    if config_path.exists():
        config_path.unlink()

    template_path.write_text(
        """
        global:
          terc: "2222222"
        ceeb:
          ceeb_devices_file_path: path/to/devices.csv
          ceeb_class_file_path: path/to/classes.csv
        """,
        encoding="utf-8",
    )

    data = gui_runner._load_yaml_config()
    assert data["global"]["terc"] == "2222222"
    assert data.get("ceeb", {}).get("ceeb_devices_file_path") == "path/to/devices.csv"
    assert data.get("ceeb", {}).get("ceeb_class_file_path") == "path/to/classes.csv"


def test_load_yaml_config_raises_when_no_files(temp_configs):
    config_path, template_path = temp_configs

    # Ensure both files do not exist
    for p in (config_path, template_path):
        if p.exists():
            p.unlink()

    with pytest.raises(FileNotFoundError):
        gui_runner._load_yaml_config()


@pytest.fixture
def qapp():
    # Run Qt in offscreen mode to avoid display issues in CI/headless
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app
    # Avoid leaving stray app instances running in tests
    app.quit()


def test_gui_initializes_with_prefilled_terc(qapp, temp_configs, monkeypatch):
    # Simulate config dict having a global.terc
    cfg = {
        "global": {"terc": "1234567"},
    }
    window = gui_runner.DataFusionGUI(cfg)
    # The GUI should prefill the input from config
    assert window.terc_input.text() == "1234567"


def test_gui_initializes_with_empty_config(qapp):
    window = gui_runner.DataFusionGUI({})

    assert window.terc_input.text() == ""


def test_run_pipeline_requires_terc(qapp, tmp_path):
    window = gui_runner.DataFusionGUI({})

    devices = tmp_path / "devices.csv"
    classes = tmp_path / "classes.csv"
    devices.write_text("", encoding="utf-8")
    classes.write_text("", encoding="utf-8")

    window.ceeb_devices_path_input.setText(str(devices))
    window.ceeb_classes_path_input.setText(str(classes))
    window.terc_input.setText("")

    window.run_pipeline()
    assert window.status_label.text() == "Podaj kod TERC"


def test_run_pipeline_requires_ceeb_devices_path(qapp, tmp_path):
    window = gui_runner.DataFusionGUI({"global": {"terc": "1234567"}})
    # Missing devices; classes provided
    classes = tmp_path / "classes.csv"
    classes.write_text("", encoding="utf-8")
    window.ceeb_devices_path_input.setText("")
    window.ceeb_classes_path_input.setText(str(classes))

    window.run_pipeline()
    assert window.status_label.text() == "Podaj ścieżkę do pliku CEEB Urządzenia"


def test_run_pipeline_requires_ceeb_classes_path(qapp, tmp_path):
    window = gui_runner.DataFusionGUI({"global": {"terc": "1234567"}})
    # Missing classes; devices provided
    devices = tmp_path / "devices.csv"
    devices.write_text("", encoding="utf-8")
    window.ceeb_devices_path_input.setText(str(devices))
    window.ceeb_classes_path_input.setText("")

    window.run_pipeline()
    assert window.status_label.text() == "Podaj ścieżkę do pliku CEEB Klasy"


def test_checkbox_adds_save_report_flag(qapp, tmp_path, monkeypatch):
    cfg_path = tmp_path / "config.yml"
    tmpl_path = tmp_path / "template_config.yml"
    monkeypatch.setattr(gui_runner, "CONFIG_FILE", cfg_path, raising=False)
    monkeypatch.setattr(gui_runner, "TEMPLATE_CONFIG_FILE", tmpl_path, raising=False)

    window = gui_runner.DataFusionGUI({})
    window.terc_input.setText("1234567")
    devices = tmp_path / "devices.csv"
    classes = tmp_path / "classes.csv"
    devices.write_text("id,name\n1,x\n", encoding="utf-8")
    classes.write_text("id,class\n1,A\n", encoding="utf-8")
    window.ceeb_devices_path_input.setText(str(devices))
    window.ceeb_classes_path_input.setText(str(classes))

    # Enable checkbox
    assert hasattr(window, "save_report_checkbox")
    window.save_report_checkbox.setChecked(True)

    # Dummy runner captures args and exposes signal-like attributes
    class DummySignal:
        def connect(self, *args, **kwargs):
            pass

    class DummyRunner:
        def __init__(self, script, args, use_module=True, cwd=None):
            self.script = script
            self.args = args
            self.use_module = use_module
            self.cwd = cwd
            self.started = DummySignal()
            self.output = DummySignal()
            self.error = DummySignal()
            self.finished = DummySignal()

        def start(self):
            pass

    monkeypatch.setattr(gui_runner, "Runner", DummyRunner)

    window.run_pipeline()
    assert "--save-report" in window.current_runner.args


def test_run_postprocessing_requires_inventory_path(qapp):
    window = gui_runner.DataFusionGUI({})
    window.inventory_path_input.setEnabled(True)
    window.inventory_path_input.setText("")
    window.run_postprocessing()
    assert window.status_label.text() == "Podaj ścieżkę do folderu inwentaryzacji"
