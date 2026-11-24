"""Shared helpers for loading configuration and normalizing column names."""

from pathlib import Path

import pandas as pd
import yaml

# ---------------------------
# Config
# ---------------------------


def load_config(path: Path | str) -> dict:
    """Load YAML configuration.

    Args:
        path : Path to yaml config

    Return:
        Dict : yaml config
    """
    config_path = Path(path).expanduser().resolve()
    with open(config_path, encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


# ---------------------------
# Normalize to lowercase names of column
# ---------------------------


def normalize_col_names_lower(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize DataFrame column labels to lowercase strings.

    Args:
        df: DataFrame whose column labels should be normalized.

    Returns:
        A copy with labels converted to strings, non-breaking spaces replaced, surrounding whitespace removed, and
        letters converted to lowercase.
    """
    df = df.copy()
    df.columns = pd.Index(df.columns).map(lambda c: str(c).replace("\u00a0", " ").strip().lower())
    return df


__all__ = [
    "load_config",
    "normalize_col_names_lower",
]
