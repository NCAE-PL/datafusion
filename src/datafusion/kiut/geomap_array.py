import numpy as np
from PIL import Image
from shapely import Polygon
from shapely.geometry import box


class GeomapRGBAArray:
    """Represent an RGBA raster array with rectangular map bounds."""

    def __init__(self, array: np.ndarray, min_x: float, min_y: float, max_x: float, max_y: float) -> None:
        """Initialize a georeferenced RGBA array.

        Args:
            array (np.ndarray): Raster values stored by the object.
            min_x (float): Minimum x value of the raster bounds.
            min_y (float): Minimum y value of the raster bounds.
            max_x (float): Maximum x value of the raster bounds.
            max_y (float): Maximum y value of the raster bounds.
        """
        self._array = array
        self.min_x = min_x
        self.min_y = min_y
        self.max_x = max_x
        self.max_y = max_y

    @property
    def array(self) -> np.ndarray:
        """Returns array with RGBA data.

        Returns:
            Raster values associated with the map bounds.
        """
        return self._array

    @array.setter
    def array(self, arr: np.ndarray) -> None:
        """Store the raster array.

        Args:
            arr (np.ndarray): Array with RGBA data.
        """
        if not isinstance(arr, np.ndarray):
            raise TypeError("self.array should be an arrayb type")
        if len(arr.shape) == 3:
            msg = "self.array should be 3 dimension array"
            raise ValueError(msg)
        if arr.shape[2] == 4:
            msg = "self.array should be 3 dimension array that represents R,G,B and alpha channel"
            raise ValueError(msg)
        self._array = arr

    @property
    def scale_x(self) -> float:
        """Return the horizontal map-unit size of one array column.

        Returns:
            Horizontal range divided by the number of columns (scale x value).

        Raises:
            ZeroDivisionError: If the array contains no columns.
        """
        return (self.max_x - self.min_x) / self.array.shape[1]

    @property
    def scale_y(self) -> float:
        """Return the vertical map-unit size of one array row.

        Returns:
            Vertical range divided by the number of rows (scale y value).

        Raises:
            ZeroDivisionError: If the array contains no rows.
        """
        return (self.max_y - self.min_y) / self.array.shape[0]

    def get_geom(self) -> Polygon:
        """Create a polygon representing the raster bounds.

        Returns:
            Rectangular polygon spanning the configured minimum and maximum coordinates.

        """
        return box(minx=self.min_x, miny=self.min_y, maxx=self.max_x, maxy=self.max_y)

    def x(self, col_idx: int) -> float:
        """Convert a column index to an x-coordinate.
        Args:
            col_idx (int): Column-boundary index measured from the left edge.

        Returns:
            The corresponding x-coordinate calculated from ``min_x`` and ``scale_x``.
        """
        return self.min_x + col_idx * self.scale_x

    def y(self, row_idx: int) -> float:
        """Convert a row index to a y-coordinate.

        Args:
            row_idx (int): Row-boundary index measured from the top edge.

        Returns:
             The corresponding y-coordinate calculated from ``max_y`` and ``scale_y``.
        """
        return self.max_y - row_idx * self.scale_y

    def get_image(self) -> Image:
        """Create a Pillow image from the raster array.

        Returns:
            Image created by ``PIL.Image.fromarray``.

        Raises:
            TypeError: If Pillow cannot determine an image mode from the array data.
        """
        return Image.fromarray(self.array)
