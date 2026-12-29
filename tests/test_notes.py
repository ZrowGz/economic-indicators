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
# Trade ideas: each must say what to trade, why, what would confirm it and what would prove it wrong, with sources
f = ROOT / "data/notes/ideas.json"; n = json.load(open(f)) if f.exists() else None
if n:
    day(n["written"]); prose("ideas", n["read"]); S = n["sources"]; PX = set(corp.SECTORS) | set(corp.INDUSTRIES); seen = set()
    for k, s in enumerate(S):
        if not re.match(r"https?://[^\s/]+\.[^\s/]+", s.get("url", "")): bad.append(f"ideas: source {k} has no web address")
    for status, rows in (("open", n["ideas"]), ("closed", n.get("closed", []))):
        for r in rows:
            w = f"idea {r.get('id')}"
            if r["id"] in seen: bad.append(f"{w}: used twice")
            seen.add(r["id"]); prose(w, r["name"], r["title"], r["trade"], r["why"], r["confirm"], r["wrong"], r["risk"], *[r[k] for k in ("trigger", "test", "outcome") if r.get(k)]); day(r["opened"])
            if r["side"] not in ("long", "short", "hedge", "pair"): bad.append(f"{w}: side {r['side']}")
            if r["horizon"] not in ("short", "long"): bad.append(f"{w}: horizon {r['horizon']}")
            known = lambda k: k in PX or re.fullmatch(r"fred:(DGS10|SP500)|yen:(USD|EUR|GBP|AUD|CHF|CAD)", k or "")
            legs = r.get("legs", []); plan = r.get("plan") or {}; ways = r.get("ways", [])
            if r.get("kind") not in ("single", "pair", "hedge", "currency"): bad.append(f"{w}: kind {r.get('kind')}")
            if r.get("kind") == "pair":
                if sorted(g["side"] for g in legs) != ["long", "short"] or not all(g.get("follow") in PX for g in legs): bad.append(f"{w}: a pair needs one long and one short leg, each following a sector or an industry on the Cycles page")
            elif not known(r.get("follow")): bad.append(f"{w}: follows {r.get('follow')}, which the site has no series for")
            for g in legs: prose(w, g["what"])
            if plan.get("target") is None or not plan.get("until") or (plan.get("stop") is None and r["side"] != "hedge"): bad.append(f"{w}: the plan needs a target, a time limit and, unless it is a hedge, a stop")
            if plan.get("basis") != "level" and any(plan.get(k) is not None and not (plan[k] > 0) == (k in ("trim", "target")) for k in ("add", "trim", "target", "stop")): bad.append(f"{w}: trim and target are gains (above zero); add and stop are losses (below zero)")
            if plan.get("until"): day(plan["until"])
            if plan.get("note"): prose(w, plan["note"])
            if len(ways) < 2: bad.append(f"{w}: give at least two ways to put it on")
            for q in ways: prose(w, q["label"], q["how"], q["loss"])
            for v in r.get("versus", []):
                if v["ccy"] != "JPY": prose(w, v["name"], v["pair"], v["note"])
            if not r.get("pages"): bad.append(f"{w}: names no page for its data")
            if not r.get("src"): bad.append(f"{w}: no sources")
            for k in r.get("src", []):
                if not isinstance(k, int) or not 0 <= k < len(S): bad.append(f"{w}: source {k} doesn't exist")
            if status == "closed":
                if r.get("result") not in ("right", "wrong", "mixed") or not r.get("outcome") or not r.get("closed"): bad.append(f"{w}: a closed idea needs closed, result (right, wrong or mixed) and outcome")
            elif r.get("review") and (dt.date.today()-day(r["review"])).days > 3: warn.append(f"{w}: its review date has passed; close it or set the next test")
    if len(n["ideas"]) > 10: bad.append("ideas: more than ten open")
    if (dt.date.today()-day(n["written"])).days > 7: warn.append("ideas: written more than a week ago")
# The AI and cyber risk briefings: every row has a known kind, its text, and sources that exist
WKINDS = dict(ai={"news", "model", "country", "timeline", "coming", "project"}, cyber={"incident", "threat", "quantum", "estimate", "deadline", "crypto", "coming"})
for wid, kinds in WKINDS.items():
    f = ROOT / f"data/notes/{wid}.json"; n = json.load(open(f)) if f.exists() else None
    if not n: continue
    day(n["written"]); prose(wid, n["headline"], n["read"], *n.get("watch", [])); S = n["sources"]
    for k, s in enumerate(S):
        if not re.match(r"https?://[^\s/]+\.[^\s/]+", s.get("url", "")): bad.append(f"{wid}: source {k} has no web address")
    for j, r in enumerate(n["rows"]):
        w = f"{wid} row {j} ({r.get('title') or r.get('when') or r.get('kind')})"
        if r.get("kind") not in kinds: bad.append(f"{w}: kind {r.get('kind')}")
        prose(w, *[r[k] for k in ("title", "detail", "said", "use", "why", "needs", "terms", "who", "tag") if r.get(k)])
        if not r.get("detail"): bad.append(f"{w}: no detail")
        if r.get("date") and not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", r["date"]): bad.append(f"{w}: date {r['date']}")
        if r.get("tone") not in (None, "", "ok", "warn", "bad"): bad.append(f"{w}: tone {r['tone']}")
        if r["kind"] not in ("project",) and not r.get("src"): bad.append(f"{w}: no sources")
        for k in r.get("src", []):
            if not isinstance(k, int) or not 0 <= k < len(S): bad.append(f"{w}: source {k} doesn't exist")
        if r["kind"] == "model" and r.get("group") not in ("public", "restricted", "internal", "open"): bad.append(f"{w}: group {r.get('group')}")
        if r["kind"] == "coming" and r.get("date", "9") < (dt.date.today()-dt.timedelta(days=3)).isoformat(): warn.append(f"{w}: its date has passed; move it to news or incidents, or remove it")
    if (dt.date.today()-day(n["written"])).days > 7: warn.append(f"{wid}: written more than a week ago")
for w in warn: print("::warning::"+w)
if bad: sys.exit("Notes need fixing:\n  "+"\n  ".join(bad))
print(f"notes for {len(corp.SECTORS)} sectors and the economy are well formed")

# The theme list and its notes live in data/notes too, so they are checked with the rest
import runpy; runpy.run_path(str(ROOT / "tests/test_trends.py"))
