"""Color predicates used when classifying image pixels."""

import numpy as np

from datafusion.utils.typings import RGB_T

DEFAULT_TRANSPARENT_THRESHOLD = 100
DEFAULT_WHITE_THRESHOLD = (220, 220, 220)


def is_white(arr: np.ndarray, filter_value: RGB_T = DEFAULT_WHITE_THRESHOLD) -> bool:
    """Check whether pixels are white.

    Args:
        arr: Image array with channels in the last axis.
        filter_value: RGB sum threshold above which a pixel is considered white.

    Returns:
        Boolean mask of white pixels.
    """
    return arr[:, :, :3].astype(int).sum(2) >= sum(filter_value)
    # white if red+blue+green >= 220 * 3


def is_transparent(arr: np.ndarray, filter_value: int = 100) -> np.ndarray:
    """Check whether pixels are transparent.

    Args:
        arr: Image array with an alpha channel in the last axis.
        filter_value: Alpha value at or below which a pixel is considered transparent.

    Returns:
        Boolean mask of transparent pixels.
    """
    return arr[:, :, 3] <= filter_value  # alpha channel < 100


def is_background(
    arr: np.ndarray,
    white_threshold: RGB_T = DEFAULT_WHITE_THRESHOLD,
    transparent_threshold: int = DEFAULT_TRANSPARENT_THRESHOLD,
) -> np.ndarray:
    """Check whether pixels are background, meaning white or transparent.

    Args:
        arr: Image array with channels in the last axis.
        white_threshold: RGB sum threshold above which a pixel is considered white.
        transparent_threshold: Alpha value at or below which a pixel is considered transparent.

    Returns:
        Boolean mask of background pixels.
    """
    white = is_white(arr, white_threshold)
    transp = is_transparent(arr, transparent_threshold)
    return white | transp
