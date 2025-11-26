import pandas as pd
from typing import Dict, Tuple, List, Sequence
import yaml

from pathlib import Path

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
