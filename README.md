# HeatShift

[![CI](https://github.com/atharvalovekar/heatshift/actions/workflows/ci.yml/badge.svg)](https://github.com/atharvalovekar/heatshift/actions/workflows/ci.yml)

Python 3.12 · OR-Tools CP-SAT · matplotlib

Heat-aware shift planning for quick-commerce and food-delivery riders.

India's 10-minute delivery promise runs on riders who work through
45 °C+ afternoons. Most shift planners assume a rider in a 49 °C heat index
moves as fast as one at 30 °C. That plan looks fully staffed on paper, falls
short on the road, and keeps riders in the danger band for hours at a stretch.

HeatShift plans the day with the heat in it:

- **Heat index per hour** from temperature and humidity (NOAA Rothfusz formula), mapped to risk bands.
- **Heat-adjusted capacity**: a rider in the danger band completes fewer orders per hour.
- **Rider safety rules** as hard constraints: at most 2 danger-band hours in a row, then a paid break, and at most 3 danger-band hours a day.
- **Shift rules**: one contiguous 4–8 hour shift per rider, riders attached to a zone (dark store).
- **Fair scoring**: every plan, heat-aware or not, is scored under the *real* heat, so a heat-blind plan cannot hide its shortfall.

The planner lists every allowed shift (start hour, 4–8 paid hours, which hot
hours are rest breaks) and picks how many riders in each zone take each one,
minimising wages plus a penalty for each late or lost order. It is a CP-SAT
model (Google OR-Tools) that solves to proven optimality in under a second, so
every run gives the same plan and the same numbers.

## Result on a synthetic hot day

> All demand and weather below is **synthetic** (`heatshift/data.py`). Wage
> (₹90/h), late-order penalty (₹150) and productivity factors are planning
> assumptions set in `Params`. Every figure here comes from
> `results/comparison.json`, which `scripts/run_experiment.py` writes and a
> test checks against a fresh run.

897 orders across 4 zones, heat index peaking at about 50 °C at 3 PM.

| 70-rider pool | Heat-blind plan | Heat-aware plan |
|---|---|---|
| Orders on time, as planned | 98.8% | 88.9% |
| Orders on time, under real heat | **85.5%** | **88.8%** |
| Late or lost orders | 130 | 100 |
| Longest unbroken danger-band stretch for a rider | 6 h | 2 h |
| Most danger-band hours for one rider | 6 h | 3 h |
| Cost per delivered order | ₹43.4 | ₹52.3 |

The heat-blind plan promises 98.8% and delivers 85.5%. The heat-aware plan
promises what it can deliver, keeps every rider inside the safety rules, and
costs about ₹9 more per order because breaks are paid and more rider-hours
are needed in the heat.

Adding riders does not fix a heat-blind plan, because it believes it is
already fully staffed:

| Rider pool | 50 | 70 | 90 | 110 |
|---|---|---|---|---|
| Heat-blind, on time under real heat | 74.3% | 85.5% | 86.2% | 86.2% |
| Heat-aware, on time under real heat | 75.2% | 88.8% | 97.1% | 98.9% |

![day plan](results/day_plan.png)
![pool sweep](results/pool_sweep.png)

## Run it

```bash
pip install -r requirements.txt
python scripts/run_experiment.py            # a few seconds; writes results/
python scripts/run_experiment.py --riders 90 --peak 44 --sweep 70,90
pytest -q
```

Real forecast instead of the synthetic curve (Open-Meteo, free, no key):

```bash
python scripts/fetch_weather.py --lat 19.07 --lon 72.88 --date 2027-05-10
```

## Layout

```
heatshift/heat.py      heat index, risk bands, productivity factors
heatshift/data.py      synthetic day (demand per zone-hour, temperature, humidity)
heatshift/model.py     shift patterns, CP-SAT model, rider-to-zone allocation
heatshift/evaluate.py  scores any plan under real heat
scripts/               experiment, weather fetch
tests/                 heat formula, safety rules, shift rules, blind-plan gap, README numbers
```

## Limits

- Synthetic demand and weather; the next step is a real order log and a real forecast.
- Productivity factors are assumptions, not measured; they should be fitted from delivery times by heat band.
- Bands use the US NWS heat-index scale; swap in IMD or local thresholds as needed.
- One day at a time; no rider preferences, travel between zones or surge pay.
