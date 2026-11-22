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
        """Initialize the array slicer.

        Args:
            number_of_slices_of_image_side (int, optional): Number of intervals created along each image dim.
            This will slice the array into n pieces Defaults to 100.

        Note:
            The value is not validated. Zero or negative values can cause NumPy errors or unexpected slicing, and a
            value larger than an image dimension can produce empty tiles.
        """
        self.number_of_slices_of_image_side = number_of_slices_of_image_side

    def to_tiles(
        self,
        obj: GeomapRGBAArray,
    ) -> list[tuple[GeomapRGBAArray, dict[str, Any]]]:
        """Split a georeferenced RGBA array while preserving coordinate bounds.

        Args:
            obj (GeomapRGBAArray): Georeferenced RGBA array to split.

        Returns:
            Tile and debug-metadata pairs ordered by the Cartesian product of row and column slices. Debug metadata
            contains the source row and column slice boundaries as strings.

        Raises:
            ValueError: If the configured number of intervals is invalid for ``numpy.linspace``.

        Note:
            Tile boundary coordinates are computed at slice end indexes. Verify whether the resulting bounds are
            intended to describe pixel edges rather than the centers of the final pixels.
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
