"""CP-SAT shift-planning model.

Riders are attached to a zone (a dark store), as in most quick-commerce
fleets; the pool is split across zones in proportion to each zone's demand.
Decision: for each rider, whether they work, a start hour and shift length
(4-8 h, contiguous), and break hours. Coverage per zone-hour = sum over working
riders of orders/hour x heat productivity. Unserved orders roll into a
penalty (they're late or lost).

Heat-aware rules (switch off with heat_aware=False to get the baseline):
  - in 'danger' hours or worse, a rider works at most `max_hot_run` hours in a row,
    then takes a break hour
  - a rider works at most `max_hot_hours` danger-or-worse hours per day
  - capacity uses heat-adjusted productivity
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from .data import Day
from .heat import heat_index_c, productivity


@dataclass
class Params:
    riders: int = 70
    orders_per_rider_hour: float = 2.5
    wage_per_hour: int = 90               # ₹, planning assumption
    late_penalty: int = 150               # ₹ per late or lost order (refund + lost repeat), planning assumption
    min_shift: int = 4
    max_shift: int = 8
    max_hot_run: int = 2
    max_hot_hours: int = 3
    hot_threshold_c: float = 41.0
    heat_aware: bool = True
    time_limit_s: float = 20.0
    seed: int = 0


@dataclass
class Plan:
    status: str
    work: dict[tuple[int, int], bool]                 # (rider, hour) -> working
    zone_of: dict[int, str]
    served: dict[tuple[str, int], float]
    unserved: dict[tuple[str, int], float]
    hi: dict[int, float]
    objective: float
    meta: dict = field(default_factory=dict)


def solve(day: Day, p: Params) -> Plan:
    m = cp_model.CpModel()
    R, H, Z = range(p.riders), day.hours, day.zones
    hi = {h: heat_index_c(day.temp_c[h], day.rh[h]) for h in H}
    hot = {h: hi[h] >= p.hot_threshold_c for h in H}
    prod = {h: productivity(hi[h]) if p.heat_aware else 1.0 for h in H}

    zone_of = allocate_riders(day, p.riders)
    on = {(r, h): m.NewBoolVar(f"on_{r}_{h}") for r in R for h in H}          # in shift
    work = {(r, h): m.NewBoolVar(f"w_{r}_{h}") for r in R for h in H}         # working (in shift and not on break)
    used = {r: m.NewBoolVar(f"used_{r}") for r in R}
    start = {(r, h): m.NewBoolVar(f"s_{r}_{h}") for r in R for h in H}

    for r in R:
        m.Add(sum(start[r, h] for h in H) == used[r])
        for i, h in enumerate(H):
            prev = on[r, H[i - 1]] if i else None
            if prev is None:
                m.Add(start[r, h] == on[r, h])
            else:
                m.AddBoolOr([on[r, h].Not(), prev, start[r, h]])  # on & !prev -> start
                m.AddImplication(start[r, h], on[r, h]); m.AddImplication(start[r, h], prev.Not())
            m.AddImplication(work[r, h], on[r, h])
            # breaks are only allowed in hot hours, and only in the heat-aware plan
            if not p.heat_aware or not hot[h]:
                m.Add(work[r, h] == on[r, h])
        length = sum(on[r, h] for h in H)
        m.Add(length >= p.min_shift).OnlyEnforceIf(used[r]); m.Add(length <= p.max_shift)
        m.Add(length == 0).OnlyEnforceIf(used[r].Not())
        if p.heat_aware:
            m.Add(sum(work[r, h] for h in H if hot[h]) <= p.max_hot_hours)
            for i in range(len(H) - p.max_hot_run):
                win = H[i:i + p.max_hot_run + 1]
                if all(hot[h] for h in win):
                    m.Add(sum(work[r, h] for h in win) <= p.max_hot_run)

    cap_scale = 100  # integer arithmetic
    served = {}
    for z in Z:
        rz = [r for r in R if zone_of[r] == z]
        for a, b in zip(rz, rz[1:]):          # symmetry breaking inside a zone
            m.AddImplication(used[b], used[a])
        for h in H:
            d = day.demand[(z, h)] * cap_scale
            per = round(p.orders_per_rider_hour * prod[h] * cap_scale)
            s = m.NewIntVar(0, d, f"srv_{z}_{h}")
            m.Add(s <= per * sum(work[r, h] for r in rz))
            served[(z, h)] = s
    unserved = {k: day.demand[k] * cap_scale - v for k, v in served.items()}

    wage = p.wage_per_hour * sum(on.values())                  # riders are paid for breaks too
    penalty = p.late_penalty * sum(unserved.values())
    m.Minimize(wage * cap_scale + penalty)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = p.time_limit_s
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = p.seed
    st = solver.Solve(m)
    name = solver.StatusName(st)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Plan(name, {}, {}, {}, {}, hi, float("nan"))
    return Plan(name,
                {(r, h): bool(solver.Value(work[r, h])) for r in R for h in H},
                {r: zone_of[r] for r in R if solver.Value(used[r])},
                {k: solver.Value(v) / cap_scale for k, v in served.items()},
                {k: (day.demand[k] * cap_scale - solver.Value(served[k])) / cap_scale for k in served},
                hi, solver.ObjectiveValue() / cap_scale,
                {"on_hours": sum(solver.Value(v) for v in on.values()), "best_bound": solver.BestObjectiveBound() / cap_scale})


def allocate_riders(day: Day, riders: int) -> dict[int, str]:
    """Split the rider pool across zones in proportion to demand (largest remainder)."""
    tot = {z: sum(day.demand[(z, h)] for h in day.hours) for z in day.zones}
    grand = sum(tot.values()) or 1
    raw = {z: riders * tot[z] / grand for z in day.zones}
    n = {z: int(raw[z]) for z in day.zones}
    for z in sorted(day.zones, key=lambda z: raw[z] - n[z], reverse=True)[: riders - sum(n.values())]:
        n[z] += 1
    out, r = {}, 0
    for z in day.zones:
        for _ in range(n[z]):
            out[r] = z; r += 1
    return out
