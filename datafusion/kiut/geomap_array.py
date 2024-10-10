import numpy as np
from PIL import Image
from shapely import Polygon
from shapely.geometry import box


class GeomapRGBAArray:
    def __init__(
        self, array: np.ndarray, min_x: float, min_y: float, max_x: float, max_y: float
    ) -> None:
        self._array = array
        self.min_x = min_x
        self.min_y = min_y
        self.max_x = max_x
        self.max_y = max_y

    @property
    def array(self) -> np.ndarray:
        return self._array

    @array.setter
    def array(self, arr: np.ndarray) -> None:
        if not isinstance(arr, np.ndarray):
            raise TypeError("self.array should be an arrayb type")
        if len(arr.shape) == 3:
            msg = "self.array should be 3 dimension array"
            raise ValueError(msg)
        if arr.shape[2] == 4:
            msg = (
                "self.array should be 3 dimension array that represents R,G,B and alpha"
                " channel"
            )
            raise ValueError(msg)
        self._array = arr

    @property
    def scale_x(self) -> float:
        return (self.max_x - self.min_x) / self.array.shape[1]

    @property
    def scale_y(self) -> float:
        return (self.max_y - self.min_y) / self.array.shape[0]

    def get_geom(self) -> Polygon:
        return box(minx=self.min_x, miny=self.min_y, maxx=self.max_x, maxy=self.max_y)

    def x(self, col_idx: int) -> float:
        return self.min_x + col_idx * self.scale_x

    def y(self, row_idx: int) -> float:
        return self.max_y - row_idx * self.scale_y

    def get_image(self) -> Image:
        return Image.fromarray(self.array)
