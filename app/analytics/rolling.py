"""Rolling average computations."""

from __future__ import annotations

from typing import Any

import numpy as np

from app.core.logging import get_logger

log = get_logger("analytics.rolling")


def compute_rolling_averages(
    values: list[float | None],
    window_size: int = 6,
) -> list[float | None]:
    """
    Compute a simple rolling average over a numeric series.

    None values are treated as NaN and excluded from window means.
    Returns a list of the same length with None at the start where
    the window is incomplete.
    """
    if not values:
        return []

    arr = np.array([v if v is not None else np.nan for v in values], dtype=float)
    result: list[float | None] = []

    for i in range(len(arr)):
        if i < window_size - 1:
            result.append(None)
        else:
            window = arr[i - window_size + 1 : i + 1]
            valid = window[~np.isnan(window)]
            if len(valid) > 0:
                result.append(round(float(np.mean(valid)), 2))
            else:
                result.append(None)

    return result
