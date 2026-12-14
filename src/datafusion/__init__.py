"""DataFusion data integration platform."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def _read_version() -> str:
    try:
        return version("datafusion")
    except PackageNotFoundError:
        root = Path(__file__).resolve().parents[2]
        version_file = root / "__version__.py"
        if version_file.is_file():
            for line in version_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("__version__"):
                    return line.split("=", 1)[1].strip().strip("\"'")
        return "0.0.0"


__version__ = _read_version()


def get_resource_path(filename: str) -> Path:
    """Get the path to a resource file in the datafusion.resources package.

    This function works regardless of whether the package is installed
    in editable mode or as a regular package in site-packages.

    Args:
        filename: Name of the resource file (e.g., 'building_parameters.xlsx')

    Returns:
        Path to the resource file.
    """
    return Path(__file__).resolve().parent / "resources" / filename


ROOT_DIR = Path(__file__).resolve().parent.parent
