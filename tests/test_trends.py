"""Checks the trend section: python tests/test_trends.py"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "src"))
import trends
R = json.load(open(ROOT / "data/notes/themes.json"))["themes"]; T = json.load(open(ROOT / "out/tables.json"))["tables"]; N = json.load(open(ROOT / "data/notes/trends.json")) if (ROOT / "data/notes/trends.json").exists() else None
KINDS = {"technology", "energy", "commodity", "geopolitics", "macro", "sentiment", "finance", "health", "other", "past"}; VIEWS = {"early", "building", "crowded", "fading", "quiet"}

# 1. The list of themes is well formed
ids = [t["id"] for t in R]; assert len(ids) == len(set(ids)), "two themes share an id"
ind = {r["name"] for r in T["industries"]}; ser = {r["id"] for r in T["latest"]}
for t in R:
    assert re.fullmatch(r"[a-z0-9-]+", t["id"]) and t["name"] and t["kind"] in KINDS and t["status"] in ("active", "past", "retired"), t["id"]
    assert t["terms"]["filings"].count('"') >= 2, f"{t['id']}: the filings phrase needs an exact phrase in double quotes"
    p = t.get("proxy") or {}; assert not p or p.get("industry") in ind or p.get("series") in ser, f"{t['id']}: its price measure doesn't exist"
active = [t for t in R if t["status"] == "active"]; assert len(active) <= 60, "too many themes to follow well"
assert {t["id"] for t in active} == {r["id"] for r in T["themes"]}, "a theme is missing from the page"
for r in T["themes"]: assert (r["stage"] in trends.STAGES or (r["stage"] is None and not r["has"])) and (r["crowd"] is None or 0 <= r["crowd"] <= 100), r["id"]

# 2. The stage rules read simple cases the way they should
ms = trends.months("2022-01", __import__("datetime").date(2026, 6, 1)); ONE = {m: 1e6 for m in ms}; flat = {m: 100 for m in ms}; ramp = lambda a, b: {m: a+(b-a)*i/(len(ms)-1) for i, m in enumerate(ms)}
spike = {m: 100 if i < len(ms)-6 else 400 for i, m in enumerate(ms)}; gone = {m: 400 if len(ms)-20 <= i < len(ms)-8 else 100 for i, m in enumerate(ms)}
case = lambda filings, wiki: trends.path(dict(filings=filings, wiki=wiki), "2025-01", "2026-06", ONE)[-1]["stage"]
low = {m: (130 if i % 7 == 0 else 100) for i, m in enumerate(ms)}                                     # public attention bumping along, last months at its usual level
assert case(ramp(5, 150), low) == "Early", case(ramp(5, 150), low)
assert case(ramp(5, 150), spike) == "Crowded"
assert case(flat, gone) == "Fading", case(flat, gone)
assert case(flat, low) == "Quiet"

# 3. No peeking: a month's reading doesn't change when later months are removed
S = dict(filings=ramp(10, 90), wiki=spike, funds={m: i % 5 for i, m in enumerate(ms)}, ipos={m: i % 3 for i, m in enumerate(ms)})
full = {r["month"]: r for r in trends.path(S, "2024-06", "2026-06", ONE)}
for cut in ("2025-03", "2025-11"):
    part = trends.path({k: {m: v for m, v in s.items() if m <= cut} for k, s in S.items()}, "2024-06", cut, ONE)
    for r in part: assert r == full[r["month"]], f"the reading for {r['month']} changed when data after {cut} was removed"

# 4. Claude's notes point at real themes and real sources
if N:
    src = N["sources"]; assert len(N["picks"]) <= 5 and set(N["picks"]) <= {t["id"] for t in active}, "picks must be at most five followed themes"
    for k, n in N["themes"].items():
        assert k in ids, f"notes for a theme that isn't followed: {k}"; assert n["view"] in VIEWS and n["read"], k
        for e in n.get("evidence", []):
            for i in (e["src"] if isinstance(e["src"], list) else [e["src"]]): assert i is None or 0 <= i < len(src), f"{k}: source {i} doesn't exist"
        assert not re.search(r"price target|target price|\b(overweight|underweight|outperform|strong buy)\b", json.dumps(n), re.I), f"{k}: mentions analyst ratings or price targets"
        seen = set()
        for x in n.get("names", []):                                   # the companies and funds named on the card
            who = f"{k}: {x.get('name')}"; assert x.get("name") and x["name"] not in seen, f"{who} is missing or listed twice"; seen.add(x["name"])
            assert x.get("kind") in ("small", "large", "private", "fund"), f"{who}: kind must be small, large, private or fund"
            assert 20 <= len(x.get("role", "")) <= 240 and not re.search(r"\b(None|TODO|nan)\b|<[a-z]", x["role"]), f"{who}: needs one plain sentence on what it does in the theme"
            assert re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,9}", x.get("ticker") or "A"), f"{who}: odd ticker {x.get('ticker')}"; assert not (x["kind"] == "private" and x.get("ticker")), f"{who}: a private company has no ticker"
            assert x.get("exchange") or x["kind"] in ("private",) or x.get("ticker"), f"{who}: a listed company or fund needs its ticker"
            assert x.get("cik") is None or (isinstance(x["cik"], int) and x["cik"] > 0), f"{who}: cik must be the SEC number"
            i = x.get("src"); assert i is None or 0 <= i < len(src), f"{who}: source {i} doesn't exist"; assert i is not None or x["kind"] in ("large", "fund"), f"{who}: a small or private company needs a source"
    for s in src: assert re.match(r"https?://", s.get("url", "")), s
print(f"{len(active)} themes followed, {sum(r['crowd'] is not None for r in T['themes'])} with an attention reading; stage rules and no-look-ahead hold")
