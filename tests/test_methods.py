"""Checks the page on inflation by other methods: python tests/test_methods.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; T = json.load(open(ROOT / "out/tables.json"))["tables"]; H = {s["s"]: s for s in json.load(open(ROOT / "out/history.json"))["series"]}
if "infl_alt" not in T: print("no inflation methods page in this build"); sys.exit(0)
i = T["infl_alt"][0]; R = {r["id"]: r for r in T["infl_methods"]}
assert abs(i["cpi"]+i["d_price"]+i["d_interest"]-i["house"]) < .11 and abs(i["house"]+i["formula"]-i["both"]) < .11, "the steps don't add up to the totals"
assert {"cpi", "chained", "pce", "older", "noshelter", "house", "both"} <= set(R) and all(R[k]["kind"] == "Official" for k in ("cpi", "chained", "pce"))
assert R["chained"]["worth"] > R["cpi"]["worth"] > R["house"]["worth"] > R["both"]["worth"] > 20, "purchasing power is out of order"      # a newer method has always meant less measured inflation
assert -10 < i["low"] < 0 < i["cpi"] < 15 and 8 < i["peak"] < 30 and i["peak_month"][:4] == "2022", "the estimate is out of its expected range"
def monthly(s): h = H[s]; return {h["m0"]+k*h["step"]: v for k, v in enumerate(h["v"]) if v is not None}
cpi, house, both = monthly("im_cpi"), monthly("im_house"), monthly("im_both")
assert all(abs(both[m]-house[m]-(0.28 if m >= 2000*12 else 0)) < .011 for m in house), "the formula step is not a constant"
assert monthly("ip_cpi")[2000*12] == 100 and monthly("ip_both")[2000*12] == 100
print(f"inflation methods: reported {i['cpi']}%, housing the old way {i['house']}%, both changes undone {i['both']}%; $100 of 2000 buys ${R['cpi']['worth']:.0f} reported and ${R['both']['worth']:.0f} with both undone")
