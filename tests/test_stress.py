"""Checks the financial stress page and the history behind the risk score: python tests/test_stress.py"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent; T = json.load(open(ROOT / "out/tables.json"))["tables"]; H = {s["s"]: s for s in json.load(open(ROOT / "out/history.json"))["series"]}
R, i = T["stress_checks"], T["stress"][0]
assert {"Credit", "Banks", "Short-term funding", "Volatility", "Jobs"} <= {r["area"] for r in R}, "an area of the stress check is missing"
for r in R:
    assert (r["status"] in ("Calm", "Watch", "Stress") or (r["status"] is None and r["stale"])) and r["shown"] and r["calm_at"] and r["stress_at"] and r["what"], r["id"]
    assert r["series"] is None or r["series"] in H, f"no chart line for {r['id']}"
assert i["calm"]+i["watch"]+i["stress"] == i["areas"] <= 6
by = {r["id"]: r for r in R}
assert -80 <= by["bankfall"]["value"] <= 0 and -30 < by["deposits"]["value"] < 30 and -100 < by["repo"]["value"] < 300, "a stress reading is out of range"
# The parts recorded for each month must add up to that month's score
def monthly(s): h = H[s]; return {h["m0"]+k*h["step"]: v for k, v in enumerate(h["v"]) if v is not None}
score = monthly("score"); parts = [monthly(k) for k in H if k.startswith("sp_")]; assert len(parts) >= 20, "the score's parts are missing"
for m in list(score)[::7]: assert abs(sum(p.get(m, 0) for p in parts)-score[m]) < .6, f"the parts for month {m} don't add up to the score"
print(f"{len(R)} stress checks in {i['areas']} areas; the score's parts add up in every month tested")
