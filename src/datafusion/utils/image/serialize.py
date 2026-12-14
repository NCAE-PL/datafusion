"""Helpers for serializing images to bytes."""

import io

from PIL import Image


def image_to_bytes(image: Image.Image, file_format: str = "PNG") -> bytes:
    """Serialize an image to bytes in the given format.

    Args:
        image: Image to serialize.
        file_format: Pillow format name used when saving the image.

    Returns:
        Encoded image bytes.
    """
    with io.BytesIO() as output:
        image.save(output, format=file_format)
        return output.getvalue()
