import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from datafusion.configs.config_manager import ConfigManager
from datafusion.constants import CEEB_BOOLEAN_COLUMNS
from datafusion.database.db_settings import DBSettings
from datafusion.database.models.ceeb import CEEB
from datafusion.readers.ceeb_reader import CEEBReader
from datafusion.utils.utils import FALSE_VALUES, TRUE_VALUES
from tests.conftest import get_test_engine
from tests.mock_configs import CEEB_MOCK_FILE, ResourcesSubDirectory
from tests.utils import get_resources


def test_ceeb_run(
    mock_config_manager: ConfigManager,
    test_session: Session,
    mock_database_settings: DBSettings,
) -> None:
    test_engine = get_test_engine(mock_database_settings)
    ceeb_reader = CEEBReader(
        config_manager=mock_config_manager,
        session=test_session,
        engine=test_engine,
        db_settings=mock_database_settings,
    )
    ceeb_reader.run()

    with test_engine.connect() as conn:
        tested_df = pd.read_sql_table(
            table_name=CEEB.__tablename__,
            con=conn,
        )
    mock_file = get_resources(f"{ResourcesSubDirectory.CEEB}/{CEEB_MOCK_FILE}")
    expected_df = pd.read_csv(
        mock_file,
        true_values=TRUE_VALUES,
        false_values=FALSE_VALUES,
    )
    expected_df[CEEB_BOOLEAN_COLUMNS] = expected_df[CEEB_BOOLEAN_COLUMNS].fillna(False)

    import_id_dataset = tested_df["import_id"].to_numpy()
    assert np.all(import_id_dataset[0] == import_id_dataset)

    import_id = import_id_dataset[0]
    expected_df["import_id"] = import_id
    expected_df["id"] = expected_df.index

    pd.testing.assert_frame_equal(
        expected_df, tested_df, check_like=True, check_dtype=False
    )
