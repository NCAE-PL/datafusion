import json
from pathlib import Path

import pandas as pd

TRUE_VALUES = ["Tak"]
FALSE_VALUES = ["Nie"]


EXPECTED_CEEB_DATA_SCHEMA: dict[str, dict[str, list[str]]] = {
    "ceeb_devices": {
        "object": [
            "Ulica",
            "Numer budynku",
            "Źródło ciepła",
            "Rodzaj budynku A",
            "Typ deklaracji",
        ],
        "float64": [
            "Liczba eksploatowanych źródeł ciepła",
            "Liczba zainstalowanych źródeł ciepła",
        ],
        "bool": ["C.W.U.", "C.O."],
    },
    "ceeb_classes": {
        "object": [
            "Ulica",
            "Numer domu",
            "Klasa kotła",
            "Typ deklaracji",
        ]
    },
}


def read_json(file: Path) -> dict[str, str]:
    with open(file, "r") as f:
        return json.load(f)


def validate_dataframe_by_schema(
    df: pd.DataFrame, expected_schema: dict[str, list[str]]
) -> None:
    """
    Validates that the DataFrame contains the specified columns with the correct data types.

    Args:
        df (pd.DataFrame): The DataFrame to validate.
        expected_schema (Dict[str, List[str]]): A dictionary where each key is a data type
            (as a string, e.g., 'object', 'int64') and each value is a list of column names
            expected to have that data type.a
    Raises:
        ValueError: If any required column is missing from the DataFrame or if a column's data type
            does not match the expected data type.
    """
    for expected_type, columns in expected_schema.items():
        if isinstance(columns, str):
            columns = [columns]
        for col in columns:
            if col not in df.columns:
                raise ValueError(f"Required column {col} not found in DataFrame")
            if not pd.api.types.is_dtype_equal(df[col].dtype, expected_type):
                raise ValueError(
                    f"Column '{col}' is not of type '{expected_type}' (found type: {df[col].dtype})"
                )
