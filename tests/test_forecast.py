from datetime import date

import numpy as np
import pandas as pd

from engine.forecast import project

MONTH_ENDS = pd.to_datetime(["2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"])
AS_OF = date(2026, 12, 14)


def rising():
    return pd.Series([0.50, 0.52, 0.54, 0.56, 0.58, 0.60], index=MONTH_ENDS)


def test_linear_crossing():
    p = project(rising(), 0.65, AS_OF, 180)
    assert date(2027, 2, 5) <= p.crossing_date <= date(2027, 2, 25)
    assert p.band_low <= p.value_at_horizon <= p.band_high
    assert p.slope_per_day > 0


def test_no_crossing_beyond_horizon():
    assert project(rising(), 0.65, AS_OF, 30).crossing_date is None


def test_down_direction():
    s = pd.Series([0.30, 0.28, 0.26, 0.24, 0.22, 0.21], index=MONTH_ENDS)
    p = project(s, 0.20, AS_OF, 120, direction="down")
    assert p.crossing_date is not None and p.crossing_date > AS_OF


def test_short_series_no_projection():
    assert project(rising().iloc[-2:], 0.65, AS_OF, 180) is None


def test_flat_series_no_crossing():
    p = project(pd.Series([0.5] * 6, index=MONTH_ENDS), 0.6, AS_OF, 180)
    assert p.crossing_date is None
    assert abs(p.slope_per_day) < 1e-12


def test_nan_values_dropped():
    s = rising()
    s.iloc[2] = np.nan
    assert project(s, 0.65, AS_OF, 180).crossing_date is not None


def test_lookback_uses_recent_points_only():
    idx = pd.date_range("2025-06-30", periods=18, freq="ME")
    s = pd.Series([0.9] * 12 + [0.50, 0.52, 0.54, 0.56, 0.58, 0.60], index=idx)
    assert project(s, 0.65, AS_OF, 180).slope_per_day > 0
