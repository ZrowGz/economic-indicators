"""Checks the written notes in data/notes before they are published: python tests/test_notes.py"""
import datetime as dt, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "src")); import corp
bad, warn = [], []; IND = corp.INDUSTRIES; TICK = {c["ticker"]: c["sector"] for c in corp.COMPANIES}
STAGES = {"early", "mid", "late", "peaking", "falling", "bottoming", "steady"}; TYPES = {"earnings", "dividend", "fda", "trial", "investor", "product", "policy", "other"}; KINDS = {"risk", "opportunity", "turning", "disagree"}
RATING = re.compile(r"price target|target price|\b(up|down)grade[ds]?\b.*\b(analyst|to buy|to sell|rating)|\b(overweight|underweight|outperform|strong buy)\b", re.I)
day = lambda s: dt.date.fromisoformat(s[:10])
def prose(where, *texts):
    for t in texts:
        if not isinstance(t, str) or not t.strip(): bad.append(f"{where}: empty text"); continue
        if RATING.search(t): bad.append(f"{where}: mentions analyst ratings or price targets: {t[:90]}")
        if re.search(r"</?[a-z]+[ >]|\bTODO\b|\bNone\b(?! of)|\bnan\b", t): bad.append(f"{where}: stray markup or placeholder: {t[:90]}")
def flag(where, g):
    prose(where, g["title"], g["detail"])
    if g["kind"] not in KINDS: bad.append(f"{where}: flag kind {g['kind']}")
    if len(g["title"]) > 90: warn.append(f"{where}: long flag title: {g['title']}")
for i in corp.SECTORS:
    f = ROOT / f"data/notes/{i}.json"
    if not f.exists(): bad.append(f"{i}: no notes"); continue
    n = json.load(open(f)); S = n["sources"]; day(n["written"])
    def ref(where, s):
        for k in (s if isinstance(s, list) else [s]):
            if not isinstance(k, int) or not 0 <= k < len(S): bad.append(f"{where}: source {k} doesn't exist")
    for k, s in enumerate(S):
        if not re.match(r"https?://[^\s/]+\.[^\s/]+", s.get("url", "")): bad.append(f"{i}: source {k} has no web address")
    prose(i, n["headline"], n["read"], n["doing"])
    for part in ("tailwinds", "headwinds", "watch"):
        if not n[part]: bad.append(f"{i}: no {part}")
        for x in n[part]: prose(f"{i} {part}", x["text"]); ref(f"{i} {part}", x["src"])
    for name, c in n["cycle"].items():
        if name not in IND or IND[name][0] != i: bad.append(f"{i}: unknown industry {name}")
        if c["stage"] not in STAGES: bad.append(f"{i} {name}: stage {c['stage']}")
        prose(f"{i} {name}", c["why"]); ref(f"{i} {name}", c["src"])
    for t, c in n["companies"].items():
        if TICK.get(t) != i: bad.append(f"{i}: {t} is not one of this sector's companies")
        prose(f"{i} {t}", c["line"]); ref(f"{i} {t}", c["src"])
    for t in (t for t, s in TICK.items() if s == i and t not in n["companies"]): warn.append(f"{i}: nothing written about {t}")
    for e in n["events"]:
        prose(f"{i} event", e["title"]); ref(f"{i} event {e['title'][:40]}", e["src"])
        if e["type"] not in TYPES: bad.append(f"{i}: event type {e['type']}")
        if day(e["date"]) > dt.date.today()+dt.timedelta(days=400): bad.append(f"{i}: event far in the future: {e['title']}")
        if e.get("options_move") is not None and not 0 < e["options_move"] < 60: bad.append(f"{i}: odd option move {e['options_move']}")
    for g in n["flags"]: flag(i, g); ref(f"{i} flag", g["src"])
    if (dt.date.today()-day(n["written"])).days > 7: warn.append(f"{i}: written more than a week ago")
f = ROOT / "data/notes/economy.json"; n = json.load(open(f)) if f.exists() else None
if not n: bad.append("economy: no notes")
else:
    day(n["written"]); o = n["overview"]; prose("overview", o["headline"], *[p["title"]+" "+p["text"] for p in o["parts"]], *o["watch"]); prose("areas", *n["areas"].values())
    for g in n["flags"]: flag("economy", g)
    missing = {"risk", "portfolio", "companies", "growth", "inflation", "labor", "households", "rates", "markets", "world"}-set(n["areas"])
    if missing: bad.append(f"economy: no read for {', '.join(sorted(missing))}")
for w in warn: print("::warning::"+w)
if bad: sys.exit("Notes need fixing:\n  "+"\n  ".join(bad))
print(f"notes for {len(corp.SECTORS)} sectors and the economy are well formed")

# The theme list and its notes live in data/notes too, so they are checked with the rest
import runpy; runpy.run_path(str(ROOT / "tests/test_trends.py"))
