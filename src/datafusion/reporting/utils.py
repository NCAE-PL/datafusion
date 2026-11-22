from datafusion import get_resource_path


def get_building_parameters_path() -> str:
    """Return the packaged building-parameters workbook path.

    Returns:
        String path resolved by ``get_resource_path`` for ``building_parameters.xlsx``.
    """
    return str(get_resource_path("building_parameters.xlsx"))
