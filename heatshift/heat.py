"""Heat index (NOAA Rothfusz regression) and risk bands.

Input temperature in °C and relative humidity in %. Bands follow the US
National Weather Service heat-index categories, used here as a simple,
public scale; an operator can swap in IMD or local thresholds.
"""
from __future__ import annotations


def heat_index_c(temp_c: float, rh: float) -> float:
    t = temp_c * 9 / 5 + 32
    simple = 0.5 * (t + 61.0 + (t - 68.0) * 1.2 + rh * 0.094)
    if (simple + t) / 2 < 80:
        hi = simple
    else:
        hi = (-42.379 + 2.04901523 * t + 10.14333127 * rh - 0.22475541 * t * rh - 6.83783e-3 * t * t
              - 5.481717e-2 * rh * rh + 1.22874e-3 * t * t * rh + 8.5282e-4 * t * rh * rh - 1.99e-6 * t * t * rh * rh)
        if rh < 13 and 80 <= t <= 112:
            hi -= ((13 - rh) / 4) * ((17 - abs(t - 95)) / 17) ** 0.5
        elif rh > 85 and 80 <= t <= 87:
            hi += ((rh - 85) / 10) * ((87 - t) / 5)
    return (hi - 32) * 5 / 9


BANDS = [(54.0, "extreme danger"), (41.0, "danger"), (32.0, "extreme caution"), (27.0, "caution"), (-100.0, "ok")]


def band(hi_c: float) -> str:
    return next(name for lim, name in BANDS if hi_c >= lim)


def productivity(hi_c: float) -> float:
    """Share of normal deliveries per hour a rider can safely do. A planning assumption, set in config."""
    return 1.0 if hi_c < 32 else 0.9 if hi_c < 41 else 0.75 if hi_c < 54 else 0.5
