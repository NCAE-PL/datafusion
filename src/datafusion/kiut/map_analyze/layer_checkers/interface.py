from abc import ABC, abstractmethod
from typing import TypeVar

import numpy as np

from datafusion.kiut.layers import LayerNames

ExistingLayers = list[LayerNames]


class LayerChecker(ABC):
    """Define the interface implemented by image layer detectors."""

    @abstractmethod
    def get_existing_layers(self, array: np.ndarray) -> ExistingLayers:
        """Return layers detected in an image array.

        Args:
            array: Image data to analyze.

        Returns:
            Detected layer identifiers.
        """
        pass


LayerChecker_T = TypeVar("LayerChecker_T", bound=LayerChecker)
