"""Tests for reporting."""

import logging
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock

import pandas as pd
import pytest
from sqlalchemy.engine import Engine

from datafusion.configs.global_config import GlobalConfig
from datafusion.reporting.constants import (
    BUD_UWZGLEDNIANY_POWYZEJ,
    CZY_OGRZEWANY,
    FUNKCJA_OGOLNA,
    FUNKCJA_SZCZEGOLOWA,
    FUNKCJA_SZCZEGOLOWA_1,
    M2_MIN_DO_SIECI,
    MIN_POW_ZABUD,
    ODLEGLOSC_OD_SIECI,
    PODL_DO_GAZ_I_SYSTEM_GS,
    POW_UZYTKOWA_OGRZEWANA,
    POZA_PODL_DO_SIECI_GAZ_I_CIEP_N,
    PROCENT_POWIERZCHNI_OGRZEWANYCH_BUDYNKOW,
    QUERY_GAS_DISTANCE,
    QUERY_HEAT_DISTANCE,
    QUERY_LICZBA_KONDYGNACJI,
    QUERY_POW_OBRYSU_M2,
    TYLKO_PODL_DO_GAZU_G,
    TYLKO_PODL_DO_SYSTEM_S,
    WSPOLCZYNNIK_POWIERZCHNI_UZYTKOWEJ_DO_POWIERZCHNI_ZABUDOWY,
)
from datafusion.reporting.reporting import (
    ReportError,
    Reporting,
    _warn_if_connectivity_is_all_false,
)


def _make_reporting(output_folder: Path | None = None) -> Reporting:
    config = (
        GlobalConfig(terc="1234567")
        if output_folder is None
        else GlobalConfig(terc="1234567", output_folder=output_folder)
    )
    return Reporting(config=config, db_engine=cast(Engine, MagicMock()))


@pytest.mark.parametrize(
    ("data", "expected_warnings"),
    [
        (
            pd.DataFrame({"heat_connected": [False, False], "gas_connected": [False, True]}),
            ["heat_connected"],
        ),
        (
            pd.DataFrame({"heat_connected": [False, True], "gas_connected": [False, False]}),
            ["gas_connected"],
        ),
        (
            pd.DataFrame({"heat_connected": [False, False], "gas_connected": [False, False]}),
            ["heat_connected", "gas_connected"],
        ),
        (
            pd.DataFrame({"heat_connected": [False, True], "gas_connected": [False, True]}),
            [],
        ),
        (pd.DataFrame(columns=["heat_connected", "gas_connected"]), []),
    ],
)
def test_warn_if_connectivity_is_all_false(
    data: pd.DataFrame,
    expected_warnings: list[str],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # setup_logging() disables propagation for the datafusion logger, hiding
    # these records from caplog's root handler when the full suite is loaded.
    """Test warn if connectivity is all false."""
    monkeypatch.setattr(logging.getLogger("datafusion"), "propagate", True)

    with caplog.at_level(logging.WARNING, logger="datafusion.reporting.reporting"):
        _warn_if_connectivity_is_all_false(data, "1234567")

    warning_messages = [record.message for record in caplog.records]
    assert len(warning_messages) == len(expected_warnings)
    for column in expected_warnings:
        assert any(column in message and "1234567" in message for message in warning_messages)


@pytest.mark.parametrize("fail_fast_query", [False, True], ids=["optimized-query", "safe-fallback"])
def test_get_data_from_db_warns_for_all_false_connectivity(
    fail_fast_query: bool,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test get data from db warns for all false connectivity."""
    monkeypatch.setattr(logging.getLogger("datafusion"), "propagate", True)
    reporting = Reporting(
        config=GlobalConfig(terc="1234567"),
        db_engine=cast(Engine, MagicMock()),
    )
    query_names: list[str] = []
    data = pd.DataFrame(
        {
            "funkcja_szczegolowa": ["ABC"],
            "other": ["(example)"],
            "heat_connected": [False],
            "gas_connected": [True],
        }
    )

    def fetch_data(function_name: str) -> pd.DataFrame:
        query_names.append(function_name)
        if fail_fast_query and function_name == "get_gis_data_for_given_terc":
            raise ReportError("Optimized query validation failed")
        return data.copy()

    monkeypatch.setattr(reporting, "_fetch_from_db", fetch_data)

    with caplog.at_level(logging.WARNING, logger="datafusion.reporting.reporting"):
        result = reporting._get_data_from_db()

    assert query_names == [
        "get_gis_data_for_given_terc",
        *(["get_gis_data_for_given_terc_safe"] if fail_fast_query else []),
    ]
    assert result["funkcja_szczegolowa_1"].tolist() == ["A"]
    assert result["funkcja_szczegolowa_2"].tolist() == ["B"]
    assert result["funkcja_szczegolowa_3"].tolist() == ["C"]
    assert result["other"].tolist() == ["example"]

    connectivity_warnings = [record.message for record in caplog.records if "All values in" in record.message]
    assert len(connectivity_warnings) == 1
    assert "heat_connected" in connectivity_warnings[0]
    assert "1234567" in connectivity_warnings[0]


def test_run_returns_empty_dataframe_when_report_has_no_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test run returns empty dataframe when report has no rows."""
    monkeypatch.setattr(logging.getLogger("datafusion"), "propagate", True)
    reporting = _make_reporting(output_folder=tmp_path)
    monkeypatch.setattr(reporting, "_create_buildings_report", pd.DataFrame)

    with caplog.at_level(logging.INFO, logger="datafusion.reporting.reporting"):
        result = reporting.run()

    assert result.empty
    assert "No data for given terc: '1234567'" in caplog.text
    assert not (tmp_path / "1234567").exists()


def test_run_writes_non_empty_report_to_terc_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test run writes non empty report to terc directory."""
    reporting = _make_reporting(output_folder=tmp_path)
    report_data = pd.DataFrame({"id": [42], "value": [3.5]})
    monkeypatch.setattr(reporting, "_create_buildings_report", lambda: report_data)

    result = reporting.run()

    output_file = tmp_path / "1234567" / "buildings_report_1234567.xlsx"
    assert output_file.is_file()
    pd.testing.assert_frame_equal(result, report_data)
    pd.testing.assert_frame_equal(pd.read_excel(output_file), report_data)


def test_create_buildings_report_reads_template_and_passes_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test create buildings report reads template and passes inputs."""
    reporting = _make_reporting()
    city_data = pd.DataFrame({"id": [1]})
    expected_result = pd.DataFrame({"id": [1], "calculated": [True]})
    monkeypatch.setattr(reporting, "_get_data_from_db", lambda: city_data)
    received: list[tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, int | float]]] = []

    def extend_data(
        actual_city_data: pd.DataFrame,
        detailed_mapping: pd.DataFrame,
        general_mapping: pd.DataFrame,
        params: dict[str, int | float],
    ) -> pd.DataFrame:
        received.append((actual_city_data, detailed_mapping, general_mapping, params))
        return expected_result

    monkeypatch.setattr(reporting, "get_extended_buildings_data", extend_data)

    result = reporting._create_buildings_report()

    assert result is expected_result
    actual_city, detailed, general, params = received[0]
    assert actual_city is city_data
    assert FUNKCJA_SZCZEGOLOWA in detailed.columns
    assert FUNKCJA_OGOLNA in general.columns
    assert params == {
        MIN_POW_ZABUD: 30,
        ODLEGLOSC_OD_SIECI: 3,
        M2_MIN_DO_SIECI: 200,
    }


def test_get_parameters_from_template_reads_bundled_workbook() -> None:
    """Test get parameters from template reads bundled workbook."""
    reporting = _make_reporting()

    params = reporting.get_parameters_from_template()

    assert params == {
        MIN_POW_ZABUD: 30,
        ODLEGLOSC_OD_SIECI: 3,
        M2_MIN_DO_SIECI: 200,
    }


def test_fetch_from_db_queries_configured_terc(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test fetch from db queries configured terc."""
    reporting = _make_reporting()
    expected_data = pd.DataFrame({"id": [1]})
    read_sql = MagicMock(return_value=expected_data)
    monkeypatch.setattr(pd, "read_sql", read_sql)

    result = reporting._fetch_from_db("get_gis_data_for_given_terc")

    assert result is expected_data
    read_sql.assert_called_once()
    statement, engine = read_sql.call_args.args
    assert "get_gis_data_for_given_terc(:terc)" in str(statement)
    assert engine is reporting.db_engine
    assert read_sql.call_args.kwargs["params"] == {"terc": "1234567"}


def _make_city_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5],
            FUNKCJA_OGOLNA: ["residential"] * 5,
            FUNKCJA_SZCZEGOLOWA: ["discarded"] * 5,
            FUNKCJA_SZCZEGOLOWA_1: ["A"] * 5,
            CZY_OGRZEWANY: [True] * 5,
            QUERY_POW_OBRYSU_M2: [100, 100, 100, 100, 100],
            QUERY_LICZBA_KONDYGNACJI: [3, 3, 3, 3, 2],
            QUERY_GAS_DISTANCE: [2, 2, 4, 4, 2],
            QUERY_HEAT_DISTANCE: [2, 4, 2, 4, 2],
        }
    )


def test_get_extended_buildings_data_computes_areas_and_connection_categories() -> None:
    """Test get extended buildings data computes areas and connection categories."""
    reporting = _make_reporting()
    city_data = _make_city_data()
    general_mapping = pd.DataFrame(
        {
            FUNKCJA_OGOLNA: ["residential"],
            WSPOLCZYNNIK_POWIERZCHNI_UZYTKOWEJ_DO_POWIERZCHNI_ZABUDOWY: [0.8],
        }
    )
    detailed_mapping = pd.DataFrame(
        {
            FUNKCJA_SZCZEGOLOWA: ["A"],
            PROCENT_POWIERZCHNI_OGRZEWANYCH_BUDYNKOW: [0.9],
        }
    )
    params: dict[str, int | float] = {
        MIN_POW_ZABUD: 30,
        ODLEGLOSC_OD_SIECI: 3,
        M2_MIN_DO_SIECI: 200,
    }

    result = reporting.get_extended_buildings_data(city_data, detailed_mapping, general_mapping, params)

    assert result[POW_UZYTKOWA_OGRZEWANA].tolist() == pytest.approx([216, 216, 216, 216, 144])
    assert result[BUD_UWZGLEDNIANY_POWYZEJ].tolist() == [1, 1, 1, 1, 1]
    assert result[PODL_DO_GAZ_I_SYSTEM_GS].tolist() == [True, False, False, False, False]
    assert result[TYLKO_PODL_DO_GAZU_G].tolist() == [False, True, False, False, True]
    assert result[TYLKO_PODL_DO_SYSTEM_S].tolist() == [False, False, True, False, False]
    assert result[POZA_PODL_DO_SIECI_GAZ_I_CIEP_N].tolist() == [False, False, False, True, False]


def test_get_extended_buildings_data_raises_for_duplicate_ids() -> None:
    """Test get extended buildings data raises for duplicate ids."""
    reporting = _make_reporting()
    city_data = _make_city_data()
    city_data.loc[1, "id"] = city_data.loc[0, "id"]
    general_mapping = pd.DataFrame(
        {
            FUNKCJA_OGOLNA: ["residential"],
            WSPOLCZYNNIK_POWIERZCHNI_UZYTKOWEJ_DO_POWIERZCHNI_ZABUDOWY: [0.8],
        }
    )
    detailed_mapping = pd.DataFrame({FUNKCJA_SZCZEGOLOWA: ["A"]})
    params: dict[str, int | float] = {}

    with pytest.raises(ReportError, match="Rows with ID"):
        reporting.get_extended_buildings_data(city_data, detailed_mapping, general_mapping, params)
