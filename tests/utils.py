from pathlib import Path

_ROOT_DIR = Path(__file__).parent.parent

_RESOURCES_PATH = Path(__file__).parent / "resources"
_ALEMBIC_PATH = _ROOT_DIR / "alembic.ini"


def get_resources(x: str | None) -> Path:
    if x is not None:
        return _RESOURCES_PATH / Path(x)
    return _RESOURCES_PATH


def get_alembic_path() -> Path:
    return _ALEMBIC_PATH
