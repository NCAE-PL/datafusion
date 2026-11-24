"""Utility helpers for the reporting package."""

from datafusion import get_resource_path


def get_building_parameters_path() -> str:
    """Return the path to the building parameters Excel template.

    Returns:
        Path to the ``building_parameters.xlsx`` resource as a string.
    """
    return str(get_resource_path("building_parameters.xlsx"))
