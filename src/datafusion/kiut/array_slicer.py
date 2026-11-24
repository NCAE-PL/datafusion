"""Utilities for slicing large geospatial RGBA arrays into smaller tiles."""

import logging
from itertools import product
from typing import Any

import numpy as np

from datafusion.kiut.geomap_array import GeomapRGBAArray
from datafusion.kiut.layers import LayerNames

logger = logging.getLogger(__name__)


ExistingLayers = list[LayerNames]


class ArraySlicer:
    """Split a georeferenced RGBA array into a regular grid of smaller arrays."""

    def __init__(self, number_of_slices_of_image_side: int = 100) -> None:
        """Initialize the slicer with the desired grid resolution.

        Args:
            number_of_slices_of_image_side (int, optional): Number of pieces to slice each
                side of the array into. Defaults to 100.
        """
        self.number_of_slices_of_image_side = number_of_slices_of_image_side

    def to_tiles(
        self,
        obj: GeomapRGBAArray,
    ) -> list[tuple[GeomapRGBAArray, dict[str, Any]]]:
        """Slice a geo array into smaller tiles while preserving the RGBA data.

        Args:
            obj (GeomapRGBAArray): Geo array to be split into tiles.

        Returns:
            list[tuple[GeomapRGBAArray, dict[str, Any]]]: Pairs of sliced geo arrays and
                their corresponding debug data describing the applied row and column slices.
        """
        x_idx = np.linspace(0, obj.array.shape[1], self.number_of_slices_of_image_side + 1, dtype="int")
        y_idx = np.linspace(0, obj.array.shape[0], self.number_of_slices_of_image_side + 1, dtype="int")
        x_slices = zip(x_idx[:-1], x_idx[1:])
        y_slices = zip(y_idx[:-1], y_idx[1:])
        slices = list(product(y_slices, x_slices))
        list_of_objs = []
        for row_slice, col_slice in slices:
            geoarr = GeomapRGBAArray(
                array=obj.array[slice(*row_slice), slice(*col_slice)],
                min_x=obj.x(col_idx=col_slice[0]),
                min_y=obj.y(row_idx=row_slice[0]),
                max_x=obj.x(col_idx=col_slice[1]),
                max_y=obj.y(row_idx=row_slice[1]),
            )
            debug_data = {"row_slice": str(row_slice), "col_slice": str(col_slice)}
            el = (geoarr, debug_data)
            list_of_objs.append(el)
        return list_of_objs
