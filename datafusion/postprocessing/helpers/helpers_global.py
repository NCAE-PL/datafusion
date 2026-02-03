from pathlib import Path
from typing import Dict, List

import pandas as pd
import yaml
from sqlalchemy import inspect

# ---------------------------
# Helpers: validation
# ---------------------------


def _require_columns(df: pd.DataFrame, cols: List[str], context: str = "") -> None:
    """
    Checks if DataFrame contains required columns.

    Args:
        df : DataFrame
        cols : List of required columns

    Return:
        Info about missing columns
    """
    missing = [c for c in cols if c not in df.columns]
    if missing:
        ctx = f" ({context})" if context else ""
        raise KeyError(
            f"Missing columns{ctx}: {missing}. Present columns: {list(df.columns)}"
        )


# ---------------------------
# Config
# ---------------------------


def load_config(path: Path | str) -> Dict:
    """
    Load YAML configuration.

    Args:
        path : Path to yaml config

    Return:
        Dict : yaml config
    """
    config_path = Path(path).expanduser().resolve()
    with open(config_path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


# ---------------------------
# Load data
# ---------------------------


def load_data_from_database(
    engine,
    table_name: str,
) -> pd.DataFrame:
    inspector = inspect(engine)
    if table_name not in inspector.get_table_names():
        raise RuntimeError(f"Table '{table_name}' does not exist in the database.")
    query = f"SELECT * FROM {table_name}"
    df = pd.read_sql(query, engine)
    if df.empty:
        raise RuntimeError(f"Table '{table_name}' is empty or no rows.")
    return df


# ---------------------------
# Save data
# ---------------------------


def save_data_to_database(
    engine,
    df: pd.DataFrame,
    table_name: str,
    if_exists: str = "replace",
    index: bool = False,
) -> None:
    if df is None or df.empty:
        raise ValueError("DataFrame is empty. Nothing to save.")

    df.to_sql(
        name=table_name,
        con=engine,
        if_exists=if_exists,
        index=index,
    )


# ---------------------------
# Normalize to lowercase names of column
# ---------------------------


def normalize_colnames_lower(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = pd.Index(df.columns).map(
        lambda c: str(c).replace("\u00A0", " ").strip().lower()
    )
    return df
