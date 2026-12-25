"""Checks the short-dated and long-dated options pages, if this build has them: python tests/test_vol.py"""
import json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; T = json.load(open(ROOT / "out/tables.json"))["tables"]; H = {s["s"] for s in json.load(open(ROOT / "out/history.json"))["series"]}
if "vol_short" not in T: print("no short- and long-dated options pages in this build"); sys.exit(0)
ten = {r["id"]: r for r in T["vol_tenors"]}; s, l = T["vol_short"][0], T["vol_long"][0]; mv = {r["days"]: r for r in T["vol_moves"]}
assert list(ten) == ["VIX1D", "VIX9D", "VIX", "VIX3M", "VIX6M", "VIX1Y"], "a horizon is missing"
for r in ten.values():
    assert 3 < r["now"] < 150 and r["low_1y"] <= r["now"] <= r["high_1y"] and (r["rank"] is None or 0 <= r["rank"] <= 100), r["id"]
    t = 1/252 if r["days"] == 1 else r["days"]/365; assert abs(r["move_pct"]-r["now"]*math.sqrt(t)) < .011, f"{r['id']}: the move does not follow from the volatility"
# the move for any number of days must rise with the days and pass through the published horizons
ds = sorted(mv); assert all(mv[a]["move_pct"] < mv[b]["move_pct"] for a, b in zip(ds, ds[1:])), "the priced move does not grow with time"
assert abs(mv[365]["vol"]-ten["VIX1Y"]["now"]) < .06 and abs(mv[1]["vol"]-ten["VIX1D"]["now"]) < .06 and mv[400]["beyond"] and not mv[365]["beyond"]
assert all(r["low"] < s["spx"] < r["high"] for r in T["vol_moves"])
# the test of the one-day index: shares are shares, and each weekday has its cases
assert s["tested"] > 900 and 10 < s["beyond"] < 50 and 0 <= s["beyond2"] < s["beyond"] and .5 < s["ratio"] < 1.5
assert len(T["vol_dow"]) == 5 and abs(sum(r["days"] for r in T["vol_dow"])-s["tested"]) <= 5 and len(T["vol_days"]) == 90
last = T["vol_days"][-1]; assert last["date"] == s["as_of"], "the day-by-day list does not end on the latest day"
assert 0 < l["beta"] < 1 and 50 < l["gap_positive"] <= 100 and l["gap_days"] > 3000 and sum(r["now"] for r in T["vol_long_tests"]) == 1
assert l["forward"] is None or l["forward"] > 0
if "vx" in T:
    f = T["vx"]; i = T["vx_info"][0]; assert len(f) >= 3 and [r["days"] for r in f] == sorted(r["days"] for r in f) and all(5 < r["settle"] < 120 for r in f) and i["front"] == f[0]["settle"]
sys.path.insert(0, str(ROOT / "src")); import datetime as dt, vol
e = vol.vx_expiries(4, dt.date(2026, 12, 25)); assert [d.isoformat() for d in e[:3]] == ["2027-01-20", "2027-02-17", "2027-03-17"] and all(d.weekday() == 2 for d in e), "VIX futures expiry dates are wrong"
assert {"o_vix1d", "o_vix1y", "v_r1", "v_fwd", "v_ahead", "v_gap1y"} <= H, "a chart line is missing"
print(f"options by horizon: 1 day {ten['VIX1D']['now']} to 1 year {ten['VIX1Y']['now']}; next-day move ±{s['move_pct']}%, exceeded on {s['beyond']}% of {s['tested']} days; {len(T.get('vx', []))} VIX futures")
