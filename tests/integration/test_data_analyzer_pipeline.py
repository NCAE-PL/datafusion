import tempfile
from pathlib import Path

import pandas as pd
from pytest import fixture

from datafusion.configs.config import Config
from datafusion.data_analyzer.main import execute_r_calculation
from datafusion.data_analyzer.structures import DataAnalyzerInputStructure
from datafusion.database.db_settings import DBSettings
from datafusion.readers.data_analyzer_reader import DataAnalyzerReader
from tests.conftest import get_test_engine
from tests.utils import get_resources


@fixture
def resource_input_structure() -> DataAnalyzerInputStructure:
    paths_dict = {
        "ceeb_devices": get_resources("data_analyzer/ceeb_devices.xlsx"),
        "ceeb_classes": get_resources("data_analyzer/ceeb_classes.xlsx"),
        "buildings_report": get_resources("data_analyzer/buildings_report.xlsx"),
    }
    data_frames = {name: pd.read_excel(path) for name, path in paths_dict.items()}

    return DataAnalyzerInputStructure(**data_frames)


def test_data_analyzer_run(
    mock_config: Config,
    mock_database_settings: DBSettings,
    resource_input_structure: DataAnalyzerInputStructure,
) -> None:
    test_engine = get_test_engine(mock_database_settings)
    data_analyzer_reader = DataAnalyzerReader(
        config=mock_config.data_analyzer,
        engine=test_engine,
        db_settings=mock_database_settings,
    )
    output = execute_r_calculation(resource_input_structure)
    data_analyzer_reader.save_result_to_database(output)

    with test_engine.connect() as conn:
        tested_df = pd.read_sql_table(
            table_name="merged_bdot_ceeb",
            con=conn,
        )
        assert isinstance(tested_df, pd.DataFrame)
        for col in [
            "funkcja_szczegolowa_budynku",
            "classification",
            "merged_id",
            "Typ_deklaracji",
            "terc",
            "bdot_key",
            "ulica_mod",
        ]:
            assert col in tested_df.columns


def test_data_analyzer_run_local_save(
    mock_config: Config,
    mock_database_settings: DBSettings,
    resource_input_structure: DataAnalyzerInputStructure,
) -> None:
    test_engine = get_test_engine(mock_database_settings)
    with tempfile.TemporaryDirectory() as tmp_dir:
        mock_config.data_analyzer.output_path = Path(tmp_dir)
        data_analyzer_reader = DataAnalyzerReader(
            config=mock_config.data_analyzer,
            engine=test_engine,
            db_settings=mock_database_settings,
        )

        output = execute_r_calculation(resource_input_structure)
        data_analyzer_reader.save_result_to_excel(output)
        tested_df = pd.read_excel(
            mock_config.data_analyzer.output_path / "merged_bdot_ceeb.xlsx"
        )

        assert isinstance(tested_df, pd.DataFrame)
        for col in [
            "funkcja_szczegolowa_budynku",
            "classification",
            "merged_id",
            "Typ_deklaracji",
            "bdot_key",
            "ulica_mod",
        ]:
            assert col in tested_df.columns
