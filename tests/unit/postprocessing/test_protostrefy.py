"""Tests for protostrefy."""

import pandas as pd
import pytest

from datafusion.postprocessing.protostrefy import (
    PROTOSTREFY_HEAT_CONNECTION_COLUMNS,
    PROTOSTREFY_STATIC_PREFIX_COLUMNS,
    PROTOSTREFY_STATIC_SUFFIX_COLUMNS,
    _build_protostrefy_columns,
    _is_fraction_column,
    _validate_fraction_sums,
    divide_living_energy,
)

# ---------------------------
# divide_living_energy
# ---------------------------


class TestDivideLivingEnergy:
    """Tests for divide living energy."""

    def test_happy_path(self) -> None:
        """Test happy path."""
        result = divide_living_energy(
            total_electricity=10_000,
            multi_family_area=500,
            single_family_area=500,
            multi_family_factor=1.0,
        )

        assert result["ee_multi"] == pytest.approx(10.0)
        assert result["ee_single"] == pytest.approx(10.0)

    def test_raises_on_zero_area(self) -> None:
        """Test raises on zero area."""
        with pytest.raises(ValueError, match="Sum of areas must be > 0"):
            divide_living_energy(
                total_electricity=10_000,
                multi_family_area=0,
                single_family_area=0,
                multi_family_factor=1.0,
            )

    def test_raises_on_negative_area_sum(self) -> None:
        """Test raises on negative area sum."""
        with pytest.raises(ValueError, match="Sum of areas must be > 0"):
            divide_living_energy(
                total_electricity=10_000,
                multi_family_area=-100,
                single_family_area=-200,
                multi_family_factor=1.0,
            )

    def test_single_family_area_zero(self) -> None:
        """Test single family area zero."""
        result = divide_living_energy(
            total_electricity=10_000,
            multi_family_area=1000,
            single_family_area=0,
            multi_family_factor=1.0,
        )

        assert result["ee_multi"] == pytest.approx(10.0)
        assert result["ee_single"] == 0.0

    def test_negative_total_electricity(self) -> None:
        """Test negative total electricity."""
        result = divide_living_energy(
            total_electricity=-5_000,
            multi_family_area=500,
            single_family_area=500,
            multi_family_factor=1.0,
        )

        assert result["ee_multi"] == 0.0
        assert result["ee_single"] == 0.0

    def test_clamps_negative_output(self) -> None:
        """Test clamps negative output."""
        result = divide_living_energy(
            total_electricity=10_000,
            multi_family_area=1000,
            single_family_area=100,
            multi_family_factor=5.0,
        )

        assert result["ee_multi"] == pytest.approx(45.454545, rel=1e-4)
        assert result["ee_single"] == 0.0


# ---------------------------
# _is_fraction_column
# ---------------------------


class TestIsFractionColumn:
    """Tests for is fraction column."""

    def test_returns_true_for_heat_source(self) -> None:
        """Test returns true for heat source."""
        assert _is_fraction_column("Kominek") is True

    def test_returns_true_for_cwu_fraction(self) -> None:
        """Test returns true for cwu fraction."""
        assert _is_fraction_column("cwu_Pompa_ciepła") is True

    def test_returns_false_for_static_prefix(self) -> None:
        """Test returns false for static prefix."""
        assert _is_fraction_column("zefir_termo") is False

    def test_returns_false_for_heat_connection(self) -> None:
        """Test returns false for heat connection."""
        assert _is_fraction_column("heat_connect") is False

    def test_returns_false_for_static_suffix(self) -> None:
        """Test returns false for static suffix."""
        assert _is_fraction_column("ee_demand") is False

    def test_returns_false_for_jk_suffix(self) -> None:
        """Test returns false for jk suffix."""
        assert _is_fraction_column("Kocioł_gazowy_jk") is False

    def test_returns_false_for_jk_se_suffix(self) -> None:
        """Test returns false for jk se suffix."""
        assert _is_fraction_column("cwu_Oil_boiler_jk_se") is False

    def test_returns_false_for_strata(self) -> None:
        """Test returns false for strata."""
        assert _is_fraction_column("strata") is False


# ---------------------------
# _build_protostrefy_columns
# ---------------------------


class TestBuildProtostrefyColumns:
    """Tests for build protostrefy columns."""

    def test_empty_dataframe_only_static(self) -> None:
        """Test empty dataframe only static."""
        dataframe = pd.DataFrame(columns=PROTOSTREFY_STATIC_PREFIX_COLUMNS)

        expected_columns, new_columns = _build_protostrefy_columns(dataframe)

        assert expected_columns == (
            PROTOSTREFY_STATIC_PREFIX_COLUMNS + PROTOSTREFY_HEAT_CONNECTION_COLUMNS + PROTOSTREFY_STATIC_SUFFIX_COLUMNS
        )
        assert len(new_columns) == len(expected_columns)

    def test_ordering_prefix_then_co_then_connections_then_cwu_then_suffix(self) -> None:
        """Test ordering prefix then co then connections then cwu then suffix."""
        dataframe = pd.DataFrame(
            columns=[
                "zefir_termo",
                "Rodzaj_budynku",
                "powierzchnia",
                "yearly_heat_demand",
                "yearly_cooling_demand",
                "yearly_heat_water_demand",
                "max_nominal_power_pv",
                "base_nominal_power_pv",
                "Kominek",
                "Kocioł_gazowy",
                "heat_connect",
                "heat_disconnect",
                "cwu_Kocioł_gazowy",
                "cwu_Oil_boiler",
                "ee_heat_demand",
                "ee_demand",
            ]
        )

        expected_columns, _ = _build_protostrefy_columns(dataframe)

        prefix_end = len(PROTOSTREFY_STATIC_PREFIX_COLUMNS)
        connections_start = expected_columns.index("heat_connect")
        connections_end = connections_start + len(PROTOSTREFY_HEAT_CONNECTION_COLUMNS)
        suffix_start = len(expected_columns) - len(PROTOSTREFY_STATIC_SUFFIX_COLUMNS)

        co_in_order = sorted(["Kominek", "Kocioł_gazowy"])
        cwu_in_order = sorted(["cwu_Kocioł_gazowy", "cwu_Oil_boiler"])

        assert expected_columns[:prefix_end] == PROTOSTREFY_STATIC_PREFIX_COLUMNS
        assert expected_columns[prefix_end:connections_start] == co_in_order
        assert expected_columns[connections_start:connections_end] == PROTOSTREFY_HEAT_CONNECTION_COLUMNS
        assert expected_columns[connections_end:suffix_start] == cwu_in_order
        assert expected_columns[suffix_start:] == PROTOSTREFY_STATIC_SUFFIX_COLUMNS

    def test_lengths_match(self) -> None:
        """Test lengths match."""
        dataframe = pd.DataFrame(
            columns=[
                "zefir_termo",
                "Rodzaj_budynku",
                "powierzchnia",
                "yearly_heat_demand",
                "yearly_cooling_demand",
                "yearly_heat_water_demand",
                "max_nominal_power_pv",
                "base_nominal_power_pv",
                "Kominek",
                "Kocioł_gazowy",
                "heat_connect",
                "heat_disconnect",
                "cwu_Kocioł_gazowy",
                "cwu_Oil_boiler",
                "ee_heat_demand",
                "ee_demand",
            ]
        )

        expected_columns, new_columns = _build_protostrefy_columns(dataframe)

        assert len(expected_columns) == len(new_columns)

    def test_excludes_jk_columns(self) -> None:
        """Test excludes jk columns."""
        dataframe = pd.DataFrame(
            columns=[
                "zefir_termo",
                "Rodzaj_budynku",
                "powierzchnia",
                "yearly_heat_demand",
                "yearly_cooling_demand",
                "yearly_heat_water_demand",
                "max_nominal_power_pv",
                "base_nominal_power_pv",
                "Kocioł_gazowy",
                "Kocioł_gazowy_jk",
                "heat_connect",
                "heat_disconnect",
                "cwu_Kocioł_gazowy",
                "cwu_Kocioł_gazowy_jk_se",
                "ee_heat_demand",
                "ee_demand",
            ]
        )

        expected_columns, _ = _build_protostrefy_columns(dataframe)

        assert "Kocioł_gazowy_jk" not in expected_columns
        assert "cwu_Kocioł_gazowy_jk_se" not in expected_columns

    def test_includes_dynamic_heat_sources(self) -> None:
        """Test includes dynamic heat sources."""
        dataframe = pd.DataFrame(
            columns=[
                "zefir_termo",
                "Rodzaj_budynku",
                "powierzchnia",
                "yearly_heat_demand",
                "yearly_cooling_demand",
                "yearly_heat_water_demand",
                "max_nominal_power_pv",
                "base_nominal_power_pv",
                "Kocioł_gazowy",
                "Kominek",
                "Kocioł_gazowy_jk",
                "heat_connect",
                "heat_disconnect",
                "cwu_Kocioł_gazowy",
                "cwu_Oil_boiler",
                "cwu_Oil_boiler_jk_se",
                "ee_heat_demand",
                "ee_demand",
            ]
        )

        expected_columns, new_columns = _build_protostrefy_columns(dataframe)

        assert "Kominek" in expected_columns
        assert "cwu_Oil_boiler" in expected_columns
        assert "Kocioł_gazowy_jk" not in expected_columns
        assert "cwu_Oil_boiler_jk_se" not in expected_columns
        assert "co_Kominek_[%]" in new_columns
        assert "cwu_Oil_boiler_[%]" in new_columns


# ---------------------------
# _validate_fraction_sums
# ---------------------------


class TestValidateFractionSums:
    """Tests for validate fraction sums."""

    def test_passes_on_valid_data(self) -> None:
        """Test passes on valid data."""
        dataframe = pd.DataFrame(
            {
                "co_Kocioł_gazowy_[%]": [0.5, 0.3],
                "co_Kominek_[%]": [0.5, 0.7],
            }
        )

        _validate_fraction_sums(dataframe, "co_")

    def test_raises_on_no_fraction_columns(self) -> None:
        """Test raises on no fraction columns."""
        dataframe = pd.DataFrame({"some_other_col": [1.0]})

        with pytest.raises(KeyError, match="No co fraction columns found"):
            _validate_fraction_sums(dataframe, "co_")

    def test_rejects_missing_probability_mass(self) -> None:
        """Test rejects missing probability mass."""
        dataframe = pd.DataFrame(
            {
                "co_Kocioł_gazowy_[%]": [0.9],
                "co_Kominek_[%]": [0.05],
            }
        )

        with pytest.raises(ValueError, match="CO fractions do not sum to 1.0"):
            _validate_fraction_sums(dataframe, "co_")

    def test_rejects_mixed_valid_invalid_rows(self) -> None:
        """Test rejects mixed valid invalid rows."""
        dataframe = pd.DataFrame(
            {
                "co_Kocioł_gazowy_[%]": [0.5, 0.9],
                "co_Kominek_[%]": [0.5, 0.05],
            }
        )

        with pytest.raises(ValueError, match="CO fractions do not sum to 1.0"):
            _validate_fraction_sums(dataframe, "co_")

    def test_with_tolerance(self) -> None:
        """Test with tolerance."""
        dataframe = pd.DataFrame(
            {
                "co_A_[%]": [0.500_000_1],
                "co_B_[%]": [0.499_999_9],
            }
        )

        _validate_fraction_sums(dataframe, "co_", tolerance=1e-5)
