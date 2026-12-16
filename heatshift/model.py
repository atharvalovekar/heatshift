"""CP-SAT shift-planning model.

Riders are attached to a zone (a dark store), as in most quick-commerce
fleets; the pool is split across zones in proportion to each zone's demand.
Every allowed shift is listed up front (start hour, 4-8 paid hours, and which
hot hours are rest breaks), and the model picks how many riders in each zone
take each shift. Coverage per zone-hour = riders working x orders/hour x heat
productivity. Unserved orders carry a penalty (they're late or lost).

Heat-aware rules (switch off with heat_aware=False to get the baseline):
  - in 'danger' hours or worse, a rider works at most `max_hot_run` hours in a row
  - a rider works at most `max_hot_hours` danger-or-worse hours per day; breaks are paid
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
    time_limit_s: float = 60.0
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


def shift_patterns(hours: list[int], hot: dict[int, bool], p: Params) -> list[tuple[int, tuple[int, ...]]]:
    """Every allowed shift as (paid hours, working hours).

    A shift is one contiguous block of min_shift..max_shift hours. Outside hot hours
    a rider works every paid hour. In the heat-aware plan a rider may rest during hot
    hours, and must keep to max_hot_run in a row and max_hot_hours a day.
    """
    out = []
    for i in range(len(hours)):
        for length in range(p.min_shift, p.max_shift + 1):
            block = hours[i:i + length]
            if len(block) < length:
                break
            hot_hours = [h for h in block if hot[h]]
            if not p.heat_aware or not hot_hours:
                out.append((length, tuple(block)))
                continue
            for mask in range(1 << len(hot_hours)):
                worked_hot = {h for k, h in enumerate(hot_hours) if mask >> k & 1}
                if len(worked_hot) > p.max_hot_hours:
                    continue
                run = longest = 0
                for h in block:
                    run = run + 1 if h in worked_hot else 0
                    longest = max(longest, run)
                if longest > p.max_hot_run:
                    continue
                work = tuple(h for h in block if not hot[h] or h in worked_hot)
                if work:
                    out.append((length, work))
    return out


def solve(day: Day, p: Params) -> Plan:
    """Choose how many riders in each zone take each allowed shift (an integer program).

    Riders in a zone are interchangeable, so the model counts riders per shift pattern
    rather than naming each rider. This keeps it small enough to solve to proven optimality,
    which makes every run return the same plan.
    """
    m = cp_model.CpModel()
    H, Z = day.hours, day.zones
    hi = {h: heat_index_c(day.temp_c[h], day.rh[h]) for h in H}
    hot = {h: hi[h] >= p.hot_threshold_c for h in H}
    prod = {h: productivity(hi[h]) if p.heat_aware else 1.0 for h in H}
    pats = shift_patterns(H, hot, p)
    zone_of = allocate_riders(day, p.riders)
    pool = {z: sum(1 for r in zone_of if zone_of[r] == z) for z in Z}

    n = {(z, k): m.NewIntVar(0, pool[z], f"n_{z}_{k}") for z in Z for k in range(len(pats))}
    cap_scale = 100
    served = {}
    for z in Z:
        m.Add(sum(n[z, k] for k in range(len(pats))) <= pool[z])
        for h in H:
            d = day.demand[(z, h)] * cap_scale
            per = round(p.orders_per_rider_hour * prod[h] * cap_scale)
            s = m.NewIntVar(0, d, f"srv_{z}_{h}")
            m.Add(s <= per * sum(n[z, k] for k, (_, work) in enumerate(pats) if h in work))
            served[(z, h)] = s
    wage = p.wage_per_hour * sum(n[z, k] * pats[k][0] for z in Z for k in range(len(pats)))
    unserved = sum(day.demand[k] * cap_scale - v for k, v in served.items())
    m.Minimize(wage * cap_scale + p.late_penalty * unserved)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = p.time_limit_s
    solver.parameters.num_workers = 1          # single worker: same answer on every run
    solver.parameters.random_seed = p.seed
    st = solver.Solve(m)
    name = solver.StatusName(st)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Plan(name, {}, {}, {}, {}, hi, float("nan"))

    work, riders_zone, r, on_hours = {}, {}, 0, 0
    for z in Z:
        for k, (length, hrs) in enumerate(pats):
            for _ in range(solver.Value(n[z, k])):
                riders_zone[r] = z
                for h in H:
                    work[(r, h)] = h in hrs
                on_hours += length
                r += 1
    return Plan(name, work, riders_zone,
                {k: solver.Value(v) / cap_scale for k, v in served.items()},
                {k: (day.demand[k] * cap_scale - solver.Value(served[k])) / cap_scale for k in served},
                hi, solver.ObjectiveValue() / cap_scale,
                {"on_hours": on_hours, "best_bound": solver.BestObjectiveBound() / cap_scale, "patterns": len(pats)})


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
