"""Checks the company section: python tests/test_corp.py"""
import datetime as dt, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "src"))
import corp
T = json.load(open(ROOT / "out/tables.json"))["tables"]; H = {s["s"]: s for s in json.load(open(ROOT / "out/history.json"))["series"]}
PRICE = {"Turning up", "Rising", "Hot", "Turning down", "Falling"}; BIZ = {"Recovering", "Improving", "Steady", "Weakening", "Depressed", "Peak profits", None}
S, I, C, E, F = T["sectors"], T["industries"], T["companies"], T["events"], T["flags"]; iso = dt.date.fromisoformat; today = iso(T["risk"][0]["built"]) if "built" in T["risk"][0] else dt.date.today()

# 1. Everything is there, and in range
assert len(S) == len(corp.SECTORS) and len(I) == len(corp.INDUSTRIES), "a sector or industry is missing"
assert len(C) >= .9*len(corp.COMPANIES), f"only {len(C)} of {len(corp.COMPANIES)} companies have figures"
for r in S+I:
    assert r["stage"] in PRICE and r["business"] in BIZ, (r["name"], r["stage"], r["business"])
    assert r["off_high"] <= 0 and -95 < r["m12"] < 900, (r["name"], r["off_high"], r["m12"])
    assert r["margin_rank"] is None or 0 <= r["margin_rank"] <= 100, r["name"]
for r in S+I:
    kind = "sector" if r in S else "industry"; assert any(k.startswith("x_") and r["id"] in k for k in H), f"no price chart for {kind} {r['name']}"
for r in T["stage_record"]: assert 0 <= r["beat"] <= 100 and r["cases"] >= 30, r
for r in T["options"]: assert 3 < r["implied"] < 250 and 0 <= r["rank"] <= 100, r
assert {r["id"] for r in T["rotation"]} == {r["id"] for r in S}

# 2. The calendar is in order, in the future and points somewhere real
assert [e["date"] for e in E] == sorted(e["date"] for e in E) and all(iso(e["date"]) >= today-dt.timedelta(days=22) and e["past"] == (iso(e["date"]) < today) for e in E), "calendar out of order or too far in the past"
assert all(e["title"] and e["sector"] in {"economy", *corp.SECTORS} for e in E)
same = [(e["ticker"], e["type"], e["date"]) for e in E if e["ticker"] and e["type"] == "earnings"]; assert len(same) == len(set(same)), "the same results date appears twice"
pages = {"trends", "spx", "stress", "overview", "risk", "models", "portfolio", "companies", "cycles", "calendar", "growth", "inflation", "labor", "households", "rates", "markets", "world", *corp.SECTORS}
for g in F: assert g["kind"] in {"risk", "opportunity", "turning", "disagree"} and g["page"] in pages and g["title"] and g["detail"], g
for r in E+F+C+I: assert not r.get("url") or r["url"].startswith("https://") or r["url"].startswith("http://"), r["url"]
assert len({g["title"] for g in F}) == len(F), "the same flag appears twice"

# 3. No peeking: a stage must not change when later prices are removed
def curve(phase): return {m: 100*1.01**(m-24000)*(1.3 if (m//18+phase) % 2 else 1) for m in range(24000, 24120)}
for p in (curve(0), curve(1)):
    for m in range(24060, 24118): assert corp.place(p, m) == corp.place({k: v for k, v in p.items() if k <= m}, m), "a stage used later prices"
print(f"{len(C)} companies, {len(I)} industries, {len(E)} dated events and {len(F)} flags are consistent; no look-ahead in stages")

# The stress page and the score's history are checked with the company pages, so every routine that runs this file covers them
import runpy; runpy.run_path(str(ROOT / "tests/test_stress.py"))
for extra in ("test_methods.py", "test_vol.py"):
    try: runpy.run_path(str(ROOT / "tests" / extra))
    except SystemExit: pass
