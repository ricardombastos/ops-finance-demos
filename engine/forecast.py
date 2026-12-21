"""Trend projection: where a metric is heading and when it crosses a limit."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

import numpy as np
import pandas as pd

Z_80 = 1.28  # 80% band


@dataclass(frozen=True)
class Projection:
    value_at_horizon: float
    crossing_date: date | None
    band_low: float
    band_high: float
    slope_per_day: float


def project(
    series: pd.Series,
    threshold: float,
    as_of: date,
    horizon_days: int,
    direction: Literal["up", "down"] = "up",
    lookback: int = 6,
) -> Projection | None:
    """Fit a line to the last `lookback` points and extend it `horizon_days` past `as_of`.

    The index holds period-end dates. Returns None when there is too little data.
    """
    clean = series.dropna()
    clean = clean[np.isfinite(clean.astype(float))].sort_index().iloc[-lookback:]
    if len(clean) < 3:
        return None
    origin = pd.Timestamp(as_of)
    x = np.array([(pd.Timestamp(stamp) - origin).days for stamp in clean.index], dtype=float)
    y = clean.to_numpy(dtype=float)
    if np.ptp(x) == 0:
        return None
    slope, intercept = np.polyfit(x, y, 1)
    if abs(slope) < 1e-12:
        slope = 0.0
    residuals = y - (slope * x + intercept)
    spread = float(np.std(residuals, ddof=2)) if len(y) > 2 else 0.0
    value = float(slope * horizon_days + intercept)

    crossing: date | None = None
    heading_there = (direction == "up" and slope > 0) or (direction == "down" and slope < 0)
    if heading_there:
        days = (threshold - intercept) / slope
        if days <= horizon_days:
            # A trend line already past the limit (the latest actual is not) means "any day now".
            crossing = as_of + timedelta(days=max(1, math.ceil(days)))
    return Projection(
        value_at_horizon=value,
        crossing_date=crossing,
        band_low=value - Z_80 * spread,
        band_high=value + Z_80 * spread,
        slope_per_day=float(slope),
    )
