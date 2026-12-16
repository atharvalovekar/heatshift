"""Score a plan under the TRUE heat conditions, so a heat-blind plan is judged fairly."""
from __future__ import annotations

from collections import defaultdict

from .data import Day
from .heat import productivity
from .model import Params, Plan


def evaluate(day: Day, plan: Plan, p: Params) -> dict:
    hot = {h: plan.hi[h] >= p.hot_threshold_c for h in day.hours}
    riders = sorted(plan.zone_of)
    cap = defaultdict(float)
    for r in riders:
        for h in day.hours:
            if plan.work.get((r, h)):
                cap[(plan.zone_of[r], h)] += p.orders_per_rider_hour * productivity(plan.hi[h])
    demand = sum(day.demand.values())
    served = sum(min(day.demand[k], cap[k]) for k in day.demand)
    paid_hours = plan.meta.get("on_hours", 0)
    hot_hours, max_run = [], 0
    for r in riders:
        hh = [h for h in day.hours if plan.work.get((r, h)) and hot[h]]
        hot_hours.append(len(hh))
        run = best = 0
        for h in day.hours:
            run = run + 1 if plan.work.get((r, h)) and hot[h] else 0
            best = max(best, run)
        max_run = max(max_run, best)
    planned = sum(plan.served.values())
    bound = plan.meta.get("best_bound")
    gap = round(100 * (plan.objective - bound) / plan.objective, 1) if bound is not None and plan.objective else None
    return {
        "planned_on_time_pct": round(100 * planned / demand, 1) if demand else 100.0,
        "solver_gap_pct": gap,
        "riders_used": len(riders),
        "paid_rider_hours": paid_hours,
        "wage_cost_inr": paid_hours * p.wage_per_hour,
        "orders": demand,
        "served_on_time_pct": round(100 * served / demand, 1) if demand else 100.0,
        "late_or_lost_orders": round(demand - served),
        "danger_hours_worked_total": sum(hot_hours),
        "danger_hours_per_rider_max": max(hot_hours) if hot_hours else 0,
        "longest_unbroken_danger_run_h": max_run,
        "cost_per_order_inr": round(paid_hours * p.wage_per_hour / served, 1) if served else None,
    }
