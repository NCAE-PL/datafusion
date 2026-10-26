"""Helpers for rendering prominent, box-delimited blocks with key tables in logs."""

from __future__ import annotations

import logging
from collections.abc import Iterable

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike

logger = logging.getLogger(__name__)


def format_block(title: str, body_lines: Iterable[str]) -> str:
    """
    Render a title and body lines as a Unicode box-drawing block.

    Args:
        title: header text of the block.
        body_lines: lines displayed inside the block.

    Returns:
        The whole block as a single multi-line string.
    """
    lines = [str(line).rstrip() for line in body_lines] or [""]
    width = max(len(title), *(len(line) for line in lines)) + 1
    top = "╔" + "═" * width + "╗"
    title_row = "║" + (" " + title).ljust(width) + "║"
    separator = "╠" + "═" * width + "╣"
    body_rows = ["║" + (" " + line).ljust(width) + "║" for line in lines]
    bottom = "╚" + "═" * width + "╝"
    return "\n".join([top, title_row, separator, *body_rows, bottom])


def log_block(title: str, body_lines: Iterable[str]) -> None:
    """
    Log body lines as a visually delimited block that stands out from regular one-line logs.

    Args:
        title: header text of the block.
        body_lines: lines displayed inside the block.
    """
    logger.info("%s", format_block(title, body_lines))


def format_table(dataframe: pd.DataFrame) -> list[str]:
    """
    Render a DataFrame as aligned text rows, printing every row and formatting floats.

    Args:
        dataframe : frame to render.

    Returns:
        List of text lines (header row plus one line per DataFrame row).
    """
    if dataframe.empty:
        return ["(empty table)"]
    return dataframe.to_string(index=False, float_format=lambda value: f"{value:,.2f}").splitlines()


def format_weight_stats(weights: ArrayLike, *, decimals: int = 6) -> list[str]:
    """
    Render summary statistics of a weight column as aligned label-value rows.

    Args:
        weights : weights to summarize.
        decimals : number of decimal places for the statistics.

    Returns:
        List of text lines: header plus n/min/q1/med/q3/max rows.
    """
    values = np.asarray(weights, dtype=float).ravel()
    values = values[np.isfinite(values)]
    if values.size == 0:
        return ["(no values)"]

    stats = [
        ("n", f"{values.size:,}"),
        ("min", f"{float(np.min(values)):,.{decimals}f}"),
        ("q1", f"{float(np.quantile(values, 0.25)):,.{decimals}f}"),
        ("med", f"{float(np.median(values)):,.{decimals}f}"),
        ("q3", f"{float(np.quantile(values, 0.75)):,.{decimals}f}"),
        ("max", f"{float(np.max(values)):,.{decimals}f}"),
    ]

    label_width = max(len(name) for name, _ in stats)
    value_width = max(len(value) for _, value in stats)
    lines = ["stat".ljust(label_width) + "  " + "value".rjust(value_width)]
    for name, value in stats:
        lines.append(name.ljust(label_width) + "  " + value.rjust(value_width))
    return lines
