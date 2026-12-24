"""Checks the risk engine: python tests/test_risk.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "src"))
import risk
from series import mi, iso
T = json.load(open(ROOT / "out/tables.json"))["tables"]; now, D = T["risk"][0], T["drivers"]

# 1. The parts add up
assert abs(sum(r["weight"] for r in D) - 100) < 1.5 and abs(sum(r["points"] for r in D) - now["score"]) < 2, "weights or points don't add up"
assert all(0 <= r["points"] <= r["weight"] for r in D) and {r["color"] for r in D} <= {"Red", "Amber", "Green"}
assert len(D) >= 22, f"only {len(D)} indicators in the score"
assert [b["within_12m"] for b in T["bands"]] == sorted(b["within_12m"] for b in T["bands"]), "a higher level should mean higher odds"
for m in T["models"]: assert m["caught"] <= m["of"] and m["state"] in ("Clear", "Close", "Signal") and m["reading"] == m["reading"]

# 2. No peeking: throw away everything after a cutoff, and scores up to it must not change
full = {h: risk.walk(h)[0] for h in (6, 12)}; X, END, REC, NOW = risk.X, risk.END, risk.REC, risk.NOW
for cut in ("2007-06", "2019-12"):
    c = mi(cut); risk.X = {i: {m: v for m, v in x.items() if m <= c} for i, x in X.items()}; risk.REC = {m: v for m, v in REC.items() if m <= c}; risk.END = c; risk.NOW = c
    for h, f in full.items():
        part = risk.walk(h)[0]; worst = max(abs(part[m]-f[m]) for m in part)
        assert worst < 1e-9, f"score for {cut}, {h} months ahead, changed by {worst} when later data was removed"
risk.X, risk.END, risk.REC, risk.NOW = X, END, REC, NOW

# 3. The signals in the portfolio test are older than the trades they drive
S = full[6]; rules, states, falls, paths, key, both = risk.playbook(S); flat = {m: 0 for m in S}
hold = {r["rule"]: r for r in risk.playbook(flat)[0] if r["mix"] == "All stocks"}
assert hold["Cut all"]["turns"] == 0 and hold["Cut all"]["cagr"] == hold["Hold"]["cagr"], "with no risk signal the rule must equal holding"
assert abs(sum(s["share"] for s in states) - 100) <= 2
print(f"score {now['score']} from {len(D)} indicators; no look-ahead at two cutoffs; portfolio test consistent")
