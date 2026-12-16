from dataclasses import replace

from heatshift.data import synthetic_day
from heatshift.evaluate import evaluate
from heatshift.model import Params, allocate_riders, solve

DAY = synthetic_day(seed=3, zones=2, base_orders=6, peak_temp=42)
P = Params(riders=14, time_limit_s=30)


def test_allocation_uses_whole_pool():
    z = allocate_riders(DAY, 14)
    assert len(z) == 14 and set(z.values()) == set(DAY.zones)


def test_heat_aware_plan_keeps_the_heat_rules():
    plan = solve(DAY, P)
    assert plan.status in ("OPTIMAL", "FEASIBLE")
    m = evaluate(DAY, plan, P)
    assert m["longest_unbroken_danger_run_h"] <= P.max_hot_run
    assert m["danger_hours_per_rider_max"] <= P.max_hot_hours


def test_shift_patterns_follow_the_rules():
    from heatshift.heat import heat_index_c
    from heatshift.model import shift_patterns
    hot = {h: heat_index_c(DAY.temp_c[h], DAY.rh[h]) >= P.hot_threshold_c for h in DAY.hours}
    pats = shift_patterns(DAY.hours, hot, P)
    assert pats
    for paid, work in pats:
        assert P.min_shift <= paid <= P.max_shift
        assert work == tuple(sorted(work)) and work[-1] - work[0] < paid
        assert sum(hot[h] for h in work) <= P.max_hot_hours


def test_solve_is_repeatable():
    a, b = evaluate(DAY, solve(DAY, P), P), evaluate(DAY, solve(DAY, P), P)
    assert a == b and solve(DAY, P).status == "OPTIMAL"


def test_blind_plan_overpromises_on_a_hot_day():
    blind = replace(P, heat_aware=False)
    m = evaluate(DAY, solve(DAY, blind), blind)
    assert m["served_on_time_pct"] <= m["planned_on_time_pct"]
