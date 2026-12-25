"""Checks the real estate section, if this build has one: python tests/test_realestate.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; T = json.load(open(ROOT / "out/tables.json"))["tables"]; H = {s["s"] for s in json.load(open(ROOT / "out/history.json"))["series"]}
if "realestate" not in T: print("no real estate section in this build"); sys.exit(0)
i, rows = T["realestate"][0], T["re_states"]; D = json.load(open(ROOT / "out/re/states.json")); n = len(D["months"])
assert len(rows) == 51 == len(D["states"]) and n >= 120, "a state or the history is missing"
assert D["months"] == sorted(D["months"]) and D["months"][-1] == i["month"][:7]
for fp, s in D["states"].items():
    for k in ("lp", "ppsf", "act", "new", "dom", "cut", "pend", "inv", "temp", "aff"): assert len(s[k]) == n, f"{s['a']} {k} has the wrong length"
    assert len(s["hpi"]) == len(D["quarters"]) and all(v is None or -100 <= v <= 100 for v in s["temp"]) and s["w"] > 0
    f = ROOT / "out/re/st" / f"{s['a']}.json"; assert f.exists(), f"no county file for {s['a']}"
az = json.load(open(ROOT / "out/re/st/AZ.json")); assert len(az["counties"]) == 15 and "04013" in az["counties"] and len(az["counties"]["04013"]["temp"]) == n and az["metros"], "Arizona's counties or metros are wrong"
assert all(k[:2] == "04" for k in az["counties"]) and "38060" in az["metros"]
tx = json.load(open(ROOT / "out/re/st/TX.json")); assert len(tx["counties"]) > 240
# the temperature uses nothing later than its own month: cutting the data short must not change an earlier reading
sys.path.insert(0, str(ROOT / "src")); import realestate as R
if (R.RE / "rdc_state.csv").exists():
    states, _ = R.read("state", lambda r: R.AB.get((r.get("state_id") or "").upper())); us, _ = R.read("us", lambda r: "US"); months = sorted(us["US"]["act"]); R.calibrate(states, months)
    a = states["04"]; m = months[-20]; before = R.parts(a, m); cut = {k: {q: v for q, v in x.items() if q <= m} for k, x in a.items()}
    assert R.parts(cut, m) == before, "a temperature reading depends on later months"
assert {"re_act", "re_temp", "rn_m30", "rn_pay", "rn_s1"} <= H, "a national chart line is missing"
assert all(r["cases"] >= 30 for r in T["re_check"]) and len(T["re_check"]) >= 4
print(f"real estate: {len(rows)} states, {i['counties']} counties, {i['metros']} metros, {n} months; map files {i['files_mb']} MB; no look-ahead in the temperature parts")
