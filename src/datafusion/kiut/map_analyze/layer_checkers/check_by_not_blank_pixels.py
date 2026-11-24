"""Layer checker that detects layers by the share of non-background pixels."""

import logging

import numpy as np

from datafusion.kiut.layers import AllowedLayerNames
from datafusion.kiut.map_analyze.layer_checkers.interface import (
    ExistingLayers,
    LayerChecker,
)
from datafusion.utils.image.color import is_background

logger = logging.getLogger(__name__)


class CheckByNotBlankPixels(LayerChecker):
    """Detect a configured layer from the proportion of non-background pixels."""

    def __init__(self, layer: AllowedLayerNames, grid_existence_threshold: float):
        """Initialize the non-background-pixel checker.

        Args:
            layer: Layer returned when the non-background pixel proportion reaches the configured threshold.
            grid_existence_threshold: Minimum proportion of non-background pixels required to report the layer.

        Note:
            The threshold is not validated. Values below 0 always report the layer, while values above 1 never report
            it for non-empty arrays.
        """
        self.grid_existence_threshold = grid_existence_threshold
        self.layer = layer

    def get_existing_layers(self, array: np.ndarray) -> ExistingLayers:
        """Return the configured layer when enough pixels are not background.

        Args:
            array: Image array evaluated by the shared background detector.

        Returns:
            A one-element list containing the configured layer when the non-background pixel ratio meets the threshold;
            otherwise, an empty list.

        Raises:
            ZeroDivisionError: If the background mask contains no elements.
        """
        grid_exist = ~self._get_blank_pixels(array)
        is_grid = np.sum(grid_exist) / grid_exist.size >= self.grid_existence_threshold
        return [self.layer] if is_grid else []

    @staticmethod
    def _get_blank_pixels(arr: np.ndarray) -> np.ndarray:
        """Gets blank pixels according to the given array.

        Args:
            arr: (np.ndarray): Array to be checked.

        Returns:
             np.ndarray: Array with boolean values representing blank pixels.

        """
        return is_background(arr)
