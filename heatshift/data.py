"""Synthetic city day: hourly demand per zone and hourly weather.

Everything here is SYNTHETIC. Demand follows a two-peak quick-commerce day
(lunch and evening). Weather is a smooth pre-monsoon day curve
(hot afternoon, humid evening). Replace with real order logs and a real
forecast (scripts/fetch_weather.py pulls an hourly forecast from Open-Meteo).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

HOURS = list(range(7, 24))  # 07:00 to 23:00 start hours


@dataclass
class Day:
    zones: list[str]
    hours: list[int]
    demand: dict[tuple[str, int], int]      # orders per zone-hour
    temp_c: dict[int, float]
    rh: dict[int, float]


def synthetic_day(seed: int = 1, zones: int = 4, base_orders: int = 18, peak_temp: float = 41.0) -> Day:
    r = random.Random(seed)
    zs = [f"Z{i + 1}" for i in range(zones)]
    scale = {z: r.uniform(0.7, 1.3) for z in zs}
    demand = {}
    for z in zs:
        for h in HOURS:
            shape = 0.35 + 0.9 * math.exp(-((h - 13) ** 2) / 4.0) + 1.1 * math.exp(-((h - 20) ** 2) / 3.0)
            demand[(z, h)] = max(0, round(base_orders * scale[z] * shape * r.uniform(0.9, 1.1)))
    temp = {h: round(peak_temp - 9 + 9 * math.exp(-((h - 15) ** 2) / 10.0), 1) for h in HOURS}
    rh = {h: round(min(90, 35 + 2.2 * abs(h - 15)), 1) for h in HOURS}
    return Day(zs, HOURS, demand, temp, rh)
