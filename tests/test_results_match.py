"""The committed results and the README must match what the code produces now."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_committed_results_reproduce(tmp_path):
    saved = json.loads((ROOT / "results" / "comparison.json").read_text())
    subprocess.run([sys.executable, str(ROOT / "scripts" / "run_experiment.py")], check=True, cwd=ROOT, capture_output=True)
    fresh = json.loads((ROOT / "results" / "comparison.json").read_text())
    assert fresh == saved


def test_readme_quotes_the_results():
    r = json.loads((ROOT / "results" / "comparison.json").read_text())
    readme = (ROOT / "README.md").read_text()
    b, a = r["heat_blind"], r["heat_aware"]
    for v in (b["planned_on_time_pct"], b["served_on_time_pct"], a["planned_on_time_pct"], a["served_on_time_pct"]):
        assert f"{v}%" in readme
    assert f"₹{b['cost_per_order_inr']}" in readme and f"₹{a['cost_per_order_inr']}" in readme
    for s in r["pool_sweep"]:
        assert f"{s['blind_on_time_pct']}%" in readme and f"{s['aware_on_time_pct']}%" in readme
