"""Checks the S&P 500 options section, when it is switched on: python tests/test_spx.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "src"))
import spx
T = json.load(open(ROOT / "out/tables.json"))["tables"]
if not spx.on(): assert "spx" not in T, "the section is switched off but still in the data"; print("S&P 500 options section is switched off"); sys.exit()
if "spx" not in T: print("::warning::S&P 500 options section is on but has no data in this build"); sys.exit()
G = {g["id"]: g for g in T["spx_gauges"]}; i = T["spx"][0]
assert {"vix", "term", "skew"} <= set(G), "a core gauge is missing"
assert 5 < G["vix"]["value"] < 120 and .4 < G["term"]["value"] < 2.5 and 90 < G["skew"]["value"] < 220, "an index reading is out of range"
for g in G.values(): assert 0 <= g["rank"] <= 100 and g["read"] and g["as_of"] >= "2026", g["id"]
for k in ("pcspx", "pcequity"):
    if k in G: assert .2 < G[k]["value"] < 4, f"{k} out of range"
assert len(T["spx_term"]) >= 4 and all(3 < r["now"] < 150 for r in T["spx_term"])
for r in T["spx_tests"]: assert r["days"] >= 40 and r["episodes"] >= 3 and 0 <= r["m1_up"] <= 100 and -40 < r["m1"] < 40, r["id"]
assert i["states_on"] == sum(r["on_now"] for r in T["spx_tests"])
# No peeking: a rank must not change when later days are removed
x = {f"2020-{m:02d}-{d:02d}": ((m*31+d)*37 % 101)/10 for m in range(1, 13) for d in range(1, 29)}; full = spx.ranks(x, 120, 30)
for cut in ("2020-05-15", "2020-10-01"):
    part = spx.ranks({d: v for d, v in x.items() if d <= cut}, 120, 30); assert all(part[d] == full[d] for d in part), "a rank used later days"
print(f"{len(G)} option gauges, {len(T['spx_tests'])} tested states, {i['states_on']} true now; ranks use no later data")
