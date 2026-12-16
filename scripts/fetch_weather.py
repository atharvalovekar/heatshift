"""Pull an hourly temperature and humidity forecast from Open-Meteo (free, no key).

python scripts/fetch_weather.py --lat 19.07 --lon 72.88 --date 2027-05-10 > data/weather.json
The output has the same shape as Day.temp_c / Day.rh, so it can replace the synthetic weather.
"""
from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request


def fetch(lat: float, lon: float, date: str) -> dict:
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "hourly": "temperature_2m,relative_humidity_2m",
                                "start_date": date, "end_date": date, "timezone": "Asia/Kolkata"})
    with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=30) as r:
        js = json.load(r)
    hours = [int(t[11:13]) for t in js["hourly"]["time"]]
    return {"temp_c": dict(zip(hours, js["hourly"]["temperature_2m"])),
            "rh": dict(zip(hours, js["hourly"]["relative_humidity_2m"]))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, required=True); ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    print(json.dumps(fetch(a.lat, a.lon, a.date), indent=2))
