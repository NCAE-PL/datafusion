"""Tests for the KIUT grid checker factory."""

from pytest import approx

from datafusion.configs.kiut_config import AnalyzeColorsOnMapConfig, NotBlankMapConfig
from datafusion.kiut.map_analyze.factory import get_grid_checker
from datafusion.kiut.map_analyze.layer_checkers.check_by_colors import CheckByLayerColor
from datafusion.kiut.map_analyze.layer_checkers.check_by_not_blank_pixels import CheckByNotBlankPixels


def test_get_grid_checker_not_blank_map() -> None:
    """Test that the factory returns a not-blank-pixels checker."""
    checker = get_grid_checker(
        layer_name="przewod_gazowy",
        params=NotBlankMapConfig(grid_existence_threshold=0.01),
    )

    assert isinstance(checker, CheckByNotBlankPixels)
    assert checker.grid_existence_threshold == approx(0.01)


def test_get_grid_checker_analyze_colors_accepts_list_rgba() -> None:
    """Test that the factory accepts a list RGBA background."""
    checker = get_grid_checker(
        layer_name="przewod_gazowy",
        params=AnalyzeColorsOnMapConfig(
            grid_existence_threshold=0.02,
            background_rgba=[0, 0, 0, 0],
        ),
    )

    assert isinstance(checker, CheckByLayerColor)
    assert checker.grid_existence_threshold == approx(0.02)
    assert checker.background_rgba == (0, 0, 0, 0)
