"""Abstract interface for map layer checkers."""

from abc import ABC, abstractmethod
from typing import TypeVar

import numpy as np

from datafusion.kiut.layers import LayerNames

ExistingLayers = list[LayerNames]


class LayerChecker(ABC):
    """Define the interface implemented by image layer detectors."""

    @abstractmethod
    def get_existing_layers(self, array: np.ndarray) -> ExistingLayers:
        """Return the layers detected in the given RGBA array.

        Args:
            array (np.ndarray): RGBA array to analyze.

        Returns:
            ExistingLayers: Layers detected in the array.
        """
        pass


LayerChecker_T = TypeVar("LayerChecker_T", bound=LayerChecker)
