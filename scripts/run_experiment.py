"""Compare a heat-blind plan with a heat-aware plan on the same synthetic day.

python scripts/run_experiment.py [--riders 70] [--peak 42]
Writes results/comparison.json and results/*.png
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from heatshift.data import synthetic_day  # noqa: E402
from heatshift.evaluate import evaluate  # noqa: E402
from heatshift.model import Params, solve  # noqa: E402

BLUE, ORANGE, TXT2, GRID = "#257de0", "#f47230", "#666666", "#e6e6e6"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--riders", type=int, default=70); ap.add_argument("--peak", type=float, default=42.0)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--time", type=float, default=60.0)
    ap.add_argument("--sweep", default="50,70,90,110", help="rider pool sizes to compare")
    a = ap.parse_args()
    day = synthetic_day(seed=a.seed, peak_temp=a.peak)
    base = Params(riders=a.riders, time_limit_s=a.time)
    blind = solve(day, replace(base, heat_aware=False))
    aware = solve(day, base)
    res = {"assumptions": {"synthetic_day": True, "riders_available": a.riders, "peak_temp_c": a.peak,
                           "wage_per_hour_inr": base.wage_per_hour, "orders_per_rider_hour": base.orders_per_rider_hour,
                           "max_danger_run_h": base.max_hot_run, "max_danger_hours_per_day": base.max_hot_hours},
           "heat_blind": {"solver": blind.status, **evaluate(day, blind, base)},
           "heat_aware": {"solver": aware.status, **evaluate(day, aware, base)}}
    sweep = []
    for n in [int(x) for x in a.sweep.split(",") if x]:
        b = Params(riders=n, time_limit_s=a.time)
        rb, ra = evaluate(day, solve(day, replace(b, heat_aware=False)), b), evaluate(day, solve(day, b), b)
        sweep.append({"riders": n, "blind_on_time_pct": rb["served_on_time_pct"], "aware_on_time_pct": ra["served_on_time_pct"],
                      "blind_max_danger_run_h": rb["longest_unbroken_danger_run_h"], "aware_max_danger_run_h": ra["longest_unbroken_danger_run_h"],
                      "blind_cost_per_order": rb["cost_per_order_inr"], "aware_cost_per_order": ra["cost_per_order_inr"]})
        print(sweep[-1], flush=True)
    res["pool_sweep"] = sweep
    out = ROOT / "results"; out.mkdir(exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))

    hrs = day.hours
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), dpi=150, sharex=True)
    ax = axes[0]
    ax.plot(hrs, [aware.hi[h] for h in hrs], color=ORANGE, lw=2, label="Heat index (°C)")
    ax.axhline(base.hot_threshold_c, color=TXT2, lw=1, ls="--"); ax.text(hrs[0], base.hot_threshold_c + 0.5, "danger band", fontsize=8, color=TXT2)
    ax.set_ylabel("Heat index °C", color=TXT2); ax.set_title(f"Synthetic hot day, {a.riders}-rider pool: heat index and riders on the road", loc="left", fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False); ax.yaxis.grid(True, color=GRID)
    ax = axes[1]
    for plan, col, name, ls in ((blind, TXT2, "Heat-blind plan", "--"), (aware, BLUE, "Heat-aware plan", "-")):
        ax.plot(hrs, [sum(plan.work.get((r, h), False) for r in plan.zone_of) for h in hrs], color=col, lw=2, ls=ls, label=name)
    ax.plot(hrs, [sum(day.demand[(z, h)] for z in day.zones) / base.orders_per_rider_hour for h in hrs], color="#9a9a9a", lw=1.5, ls=":", label="Riders needed at normal pace")  # reference line
    ax.set_ylabel("Riders working", color=TXT2); ax.set_xlabel("Hour of day", color=TXT2)
    ax.legend(frameon=False, fontsize=9); ax.spines[["top", "right"]].set_visible(False); ax.yaxis.grid(True, color=GRID)
    fig.text(0.01, 0.005, "Synthetic demand and weather. Productivity and wage values are planning assumptions.", fontsize=7.5, color=TXT2)
    fig.tight_layout(rect=(0, 0.02, 1, 1)); fig.savefig(out / "day_plan.png", facecolor="white")

    if sweep:
        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
        xs = [s["riders"] for s in sweep]
        ax.plot(xs, [s["blind_on_time_pct"] for s in sweep], color=TXT2, lw=2, ls="--", marker="o", ms=8, label="Heat-blind plan")
        ax.plot(xs, [s["aware_on_time_pct"] for s in sweep], color=BLUE, lw=2, marker="o", ms=8, label="Heat-aware plan")
        ax.set_xlabel("Riders in the pool", color=TXT2); ax.set_ylabel("Orders on time under real heat (%)", color=TXT2)
        ax.set_title("On-time orders by rider pool size", loc="left", fontweight="bold")
        ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False); ax.yaxis.grid(True, color=GRID)
        fig.text(0.01, 0.005, "Synthetic day. Heat-aware plan caps danger-band work at 2 h in a row and 3 h a day per rider.", fontsize=7.5, color=TXT2)
        fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(out / "pool_sweep.png", facecolor="white")


if __name__ == "__main__":
    main()
