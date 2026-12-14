"""Tests for Pillow-based image helpers (requires Pillow 13)."""

import io

import numpy as np
from PIL import Image

from datafusion.kiut.geomap_array import GeomapRGBAArray
from datafusion.kiut.layers import LayerNames
from datafusion.utils.image.normalization import normalize_image, normalize_rgba_array
from datafusion.utils.image.serialize import image_to_bytes

RED = (255, 0, 0, 255)
BLUE = (32, 32, 160, 255)
BACKGROUND = (0, 0, 0, 0)


def _layer_mapping() -> dict:
    """Return a minimal two-color layer-to-color mapping."""
    return {
        LayerNames.przewod_elektroenergetyczny: RED,
        LayerNames.przewod_wodociagowy: BLUE,
    }


def _rgba_array() -> np.ndarray:
    """Return a small RGBA array split between red (top) and blue (bottom)."""
    arr = np.zeros((8, 8, 4), dtype=np.uint8)
    arr[:, :, 3] = 255
    arr[:4, :, 0] = 255
    arr[4:, :, 0:3] = (32, 32, 160)
    return arr


def test_image_to_bytes_png_roundtrip() -> None:
    """Test that PNG bytes decode back to the original pixels."""
    image = Image.fromarray(_rgba_array())
    raw = image_to_bytes(image)

    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    decoded = Image.open(io.BytesIO(raw)).convert("RGBA")

    assert decoded.mode == "RGBA"
    assert decoded.size == image.size
    assert (np.array(decoded) == _rgba_array()).all()


def test_geomap_array_get_image_roundtrip() -> None:
    """Test that GeomapRGBAArray builds a Pillow image from its array."""
    arr = _rgba_array()
    geoarray = GeomapRGBAArray(arr, min_x=0.0, min_y=0.0, max_x=8.0, max_y=8.0)

    image = geoarray.get_image()

    assert isinstance(image, Image.Image)
    assert image.mode == "RGBA"
    assert image.size == (8, 8)
    assert (np.array(image) == arr).all()


def test_normalize_rgba_array_snaps_to_palette() -> None:
    """Test that near-palette colors snap to exact palette values."""
    arr = np.zeros((4, 4, 4), dtype=np.uint8)
    arr[:, :, 3] = 255
    arr[:2, :, 0:3] = (250, 5, 5)
    arr[2:, :, 0:3] = (30, 30, 165)

    normarr = normalize_rgba_array(arr, _layer_mapping(), max_error=None)

    assert (normarr[:2] == np.array(RED, dtype=float)).all()
    assert (normarr[2:] == np.array(BLUE, dtype=float)).all()


def test_normalize_rgba_array_marks_background() -> None:
    """Test that white pixels are replaced with the transparent background."""
    arr = np.zeros((2, 2, 4), dtype=np.uint8)
    arr[:, :, :] = (255, 255, 255, 255)

    normarr = normalize_rgba_array(arr, _layer_mapping(), max_error=None)

    assert (normarr == np.array(BACKGROUND, dtype=float)).all()


def test_normalize_image_returns_rgba_image() -> None:
    """Test that normalize_image returns an RGBA image of the same size."""
    image = Image.fromarray(_rgba_array())

    normalized = normalize_image(image, layer_to_color=_layer_mapping(), max_error=255)

    assert isinstance(normalized, Image.Image)
    assert normalized.mode == "RGBA"
    assert normalized.size == image.size
    result = np.array(normalized)
    assert (result[:4] == np.array(RED, dtype=np.uint8)).all()
    assert (result[4:] == np.array(BLUE, dtype=np.uint8)).all()
