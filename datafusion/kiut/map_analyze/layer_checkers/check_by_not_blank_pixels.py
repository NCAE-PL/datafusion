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
    def __init__(self, layer: AllowedLayerNames, grid_existence_threshold: float):
        self.grid_existence_threshold = grid_existence_threshold
        self.layer = layer

    def get_existing_layers(self, array: np.ndarray) -> ExistingLayers:
        grid_exist = ~self._get_blank_pixels(array)
        is_grid = np.sum(grid_exist) / grid_exist.size >= self.grid_existence_threshold
        return [self.layer] if is_grid else []

    @staticmethod
    def _get_blank_pixels(arr: np.ndarray) -> np.ndarray:
        return is_background(arr)
