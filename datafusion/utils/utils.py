import json
from pathlib import Path

TRUE_VALUES = ["Tak"]
FALSE_VALUES = ["Nie"]


def read_json(file: Path) -> dict[str, str]:
    with open(file, "r") as f:
        return json.load(f)
