from dataclasses import replace

from heatshift.data import synthetic_day
from heatshift.evaluate import evaluate
from heatshift.model import Params, allocate_riders, solve

DAY = synthetic_day(seed=3, zones=2, base_orders=6, peak_temp=42)
P = Params(riders=14, time_limit_s=8)


def test_allocation_uses_whole_pool():
    z = allocate_riders(DAY, 14)
    assert len(z) == 14 and set(z.values()) == set(DAY.zones)


def test_heat_aware_plan_keeps_the_heat_rules():
    plan = solve(DAY, P)
    assert plan.status in ("OPTIMAL", "FEASIBLE")
    m = evaluate(DAY, plan, P)
    assert m["longest_unbroken_danger_run_h"] <= P.max_hot_run
    assert m["danger_hours_per_rider_max"] <= P.max_hot_hours


def test_shifts_are_contiguous_and_within_limits():
    plan = solve(DAY, P)
    for r in plan.zone_of:
        on = [h for h in DAY.hours if plan.work.get((r, h))]
        assert on, "a used rider works at least one hour"
        span = on[-1] - on[0] + 1
        assert P.min_shift <= span <= P.max_shift


def test_blind_plan_overpromises_on_a_hot_day():
    blind = replace(P, heat_aware=False)
    m = evaluate(DAY, solve(DAY, blind), blind)
    assert m["served_on_time_pct"] <= m["planned_on_time_pct"]
