"""Themes: how much each one is talked about, by whom, and how far along it looks.

python src/trends.py        fetch what is missing into data/trends/series.json (kept in the repository, so each run only asks for new months)

Measures, all by month:
  filings   company reports to the SEC (10-K, 10-Q, 8-K) that use the theme's phrase: businesses talking about it
  funds     fund registration filings (N-1A, 485APOS) that use it: products being launched on it
  ipos      IPO documents (S-1, F-1) that use it: companies raising money on it
  wiki      English Wikipedia page views of its articles: public attention
  news      share of world news coverage (GDELT): media attention
  x         posts on X, by day. Only when X_BEARER_TOKEN is set; spending stops at X_MONTHLY_CAP_USD (25 unless set)
"""
import concurrent.futures as cf, datetime as dt, hashlib, json, os, pathlib, sys, threading, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent; CACHE = ROOT / "data/trends/series.json"; THEMES = ROOT / "data/notes/themes.json"
UA = {"User-Agent": "economic-indicators-dashboard/1.0"}; TODAY = dt.date.today()
FORMS = dict(filings="10-K,10-Q,8-K", funds="N-1A,485APOS", ipos="S-1,F-1")
SIC = {"2810": "Chemicals", "1700": "Construction", "8742": "Consulting", "7311": "Advertising", "4220": "Warehousing", "7380": "Business services", "5500": "Car dealers", "2090": "Food", "3714": "Car parts", "6770": "Blank-check companies (SPACs)", "2834": "Drugmakers", "2836": "Biotech", "8731": "Research labs", "7372": "Software", "7374": "Data and computing services", "7370": "Computer services", "7371": "Computer services", "7373": "Computer systems", "3841": "Medical devices", "3845": "Medical devices",
       "6221": "Commodity and crypto brokers", "6199": "Finance and crypto services", "6211": "Brokers", "4899": "Communications", "8200": "Education", "3760": "Space and missiles", "3812": "Defense electronics", "3674": "Chips", "3559": "Chip and factory equipment", "1040": "Gold mining", "1000": "Metal mining",
       "1090": "Uranium and other metals", "1094": "Uranium mining", "1311": "Oil and gas producers", "4911": "Electric power", "4931": "Electric power", "6798": "Real estate trusts", "6500": "Real estate", "3711": "Carmakers", "3690": "Batteries and electrical gear", "3621": "Motors and generators", "5990": "Retail", "7389": "Business services",
       "6022": "Banks", "6021": "Banks", "2860": "Chemicals", "3663": "Communications equipment", "4400": "Shipping", "4412": "Shipping", "3569": "Robots and machinery", "3721": "Aircraft", "3728": "Aircraft parts", "8000": "Health services", "8090": "Health services", "5812": "Restaurants", "2000": "Food", "2080": "Drinks", "6189": "Asset-backed securities",
       "3990": "Manufacturing", "7990": "Leisure", "4955": "Waste", "1400": "Mining", "1220": "Coal", "3620": "Electrical equipment", "3570": "Computer hardware", "3571": "Computer hardware", "3572": "Computer storage", "3576": "Networking gear", "4210": "Trucking", "4700": "Travel services", "5961": "Online retail", "7310": "Advertising", "6141": "Consumer lending", "6282": "Asset managers", "6331": "Insurance", "6411": "Insurance brokers"}

mkey = lambda d: d.isoformat()[:7]
def months(first, last=None):
    y, m = map(int, first.split("-")); out = []; end = mkey(last or TODAY)
    while f"{y}-{m:02d}" <= end: out.append(f"{y}-{m:02d}"); y, m = (y+1, 1) if m == 12 else (y, m+1)
    return out
def back(n, d=None): d = d or TODAY; i = d.year*12+d.month-1-n; return f"{i//12}-{i%12+1:02d}"
def span(mk): y, m = map(int, mk.split("-")); return f"{mk}-01", (dt.date(y+(m == 12), m % 12+1, 1)-dt.timedelta(days=1)).isoformat()
def themes(): return [t for t in json.load(open(THEMES))["themes"] if t["status"] in ("active", "past")]
def load(): return json.load(open(CACHE)) if CACHE.exists() else dict(updated=None, terms={}, series={}, pipeline={}, x_spend={}, asked={}, log={})
START = lambda t: "2016-01" if t["status"] == "past" else back(38)

def save(C): CACHE.parent.mkdir(parents=True, exist_ok=True); CACHE.write_text(json.dumps(C, separators=(",", ":"), sort_keys=True))
# ---------------------------------------------------------------- fetching
gate = threading.Lock(); last = [0.0]
def get(url, headers=None, wait=.13, tries=3, timeout=30):
    for k in range(tries):
        with gate:                                                    # at most about 8 requests a second in total, the SEC's fair-use limit is 10
            time.sleep(max(0, last[0]+wait-time.time())); last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=timeout) as r: return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404): raise
            time.sleep(2+4*k)
        except Exception: time.sleep(2+4*k)
    raise OSError("no answer from "+url.split("?")[0])
def sec(q, forms, a, b, more="", **kw): return get("https://efts.sec.gov/LATEST/search-index?"+urllib.parse.urlencode(dict(q=q, forms=forms, dateRange="custom", startdt=a, enddt=b))+more, **kw)

def fetch_sec(C, T, log, budget=420):
    stop = time.time()+budget; jobs = []; fresh = {mkey(TODAY)} | ({back(1)} if TODAY.day <= 10 else set())   # this month is still filling in, and last month too for its first days
    for t in T:
        S = C["series"].setdefault(t["id"], {})
        for kind, forms in FORMS.items():
            have = S.setdefault(kind, {}); jobs += [(t, kind, forms, m) for m in months(START(t)) if m not in have or m in fresh]
    def one(j):
        t, kind, forms, m = j; a, b = span(m)
        if time.time() > stop: return j, None                         # out of time: what is missing is asked for again at the next run
        try: return j, sec(t["terms"]["filings"], forms, a, min(b, TODAY.isoformat()), tries=2, timeout=20)["hits"]["total"]["value"]
        except Exception as e: return j, None
    done = bad = 0
    with cf.ThreadPoolExecutor(6) as ex:
        for (t, kind, forms, m), v in ex.map(one, jobs):
            if v is None: bad += 1
            else: C["series"][t["id"]][kind][m] = v; done += 1
            if done and done % 300 == 0: save(C)                          # a long first download keeps what it has if it is cut short
    log(f"SEC filings: {done} monthly counts fetched" + (f", {bad} failed" if bad else ""))

def fetch_pipeline(C, log):
    """Who is filing to sell shares to the public: by industry, against the same 90 days a year earlier, and the newest names that aren't listed yet."""
    win = lambda d: ((d-dt.timedelta(days=89)).isoformat(), d.isoformat()); now, then = win(TODAY), win(TODAY-dt.timedelta(days=365))
    try:
        n, o = sec("", FORMS["ipos"], *now), sec("", FORMS["ipos"], *then); by = lambda d: {b["key"]: b["doc_count"] for b in d["aggregations"]["sic_filter"]["buckets"]}
        a, b = by(n), by(o); inds = {}
        for code in set(a) | set(b):
            name = SIC.get(code, f"Other (code {code})"); r = inds.setdefault(name, [0, 0]); r[0] += a.get(code, 0); r[1] += b.get(code, 0)
        docs = []
        for page in range(12):                                                                           # every document of the 90 days, a hundred at a time
            hits = sec("", FORMS["ipos"], *now, f"&from={100*page}")["hits"]["hits"]; docs += hits
            if len(hits) < 100: break
        filers, cos = {}, {}; recent = (TODAY-dt.timedelta(days=45)).isoformat()
        for h in sorted(docs, key=lambda h: h["_source"].get("file_date", ""), reverse=True):             # newest first, so each company keeps its latest document
            s = h["_source"]; parts = (s.get("display_names") or [""])[0].split("  (")                    # "Name  (TICKER)  (CIK 0001234567)"
            if len(parts) < 2 or not parts[-1].startswith("CIK "): continue
            listed = len(parts) > 2                                                                      # a ticker in brackets means it already trades
            cik = parts[-1][4:].rstrip(") "); adsh = s.get("adsh", ""); doc = h["_id"].split(":")[-1]; first = s.get("form") in ("S-1", "F-1")
            row = dict(name=parts[0].strip(), listed=listed, form=s.get("form", ""), date=s["file_date"], sic=(s.get("sics") or [""])[0], url=f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}/{doc}")
            c = cos.setdefault(cik, dict(row, ticker=parts[1].rstrip(") ") if listed else "", n=0, new=False)); c["n"] += 1; c["new"] = c["new"] or first
            if first and row["date"] >= recent: filers.setdefault(cik, row)                             # first filings only, not amendments
        C["pipeline"] = dict(as_of=TODAY.isoformat(), total=n["hits"]["total"]["value"], total_before=o["hits"]["total"]["value"], industries=sorted(([k, *v] for k, v in inds.items()), key=lambda r: -r[1]), filers=sorted(filers.values(), key=lambda r: r["date"], reverse=True), companies=sorted(cos.values(), key=lambda r: r["date"], reverse=True))
        log(f"IPO filings: {C['pipeline']['total']} in 90 days from {len(cos)} companies, {C['pipeline']['total_before']} a year earlier, {len(filers)} first filings in 45 days")
    except Exception as e: log(f"::warning::IPO filings could not be read ({type(e).__name__})")

def fetch_wiki(C, T, log, budget=150):
    got = miss = 0; stamp = TODAY.isoformat()+" v2"; stop = time.time()+budget; why = set(); base = "https://wikimedia.org/api/rest_v1/metrics/pageviews/"
    try:                                                               # all of English Wikipedia, so a theme can be read as its share: total traffic has been falling
        d = get(base+f"aggregate/en.wikipedia/all-access/user/monthly/2015070100/{TODAY:%Y%m%d}00", wait=.2, tries=2, timeout=15); C["wiki_total"] = {it["timestamp"][:4]+"-"+it["timestamp"][4:6]: it["views"] for it in d["items"]}
    except Exception as e: why.add(f"total: {type(e).__name__} {getattr(e, 'code', '')}".strip())
    for t in T:
        if time.time() > stop: break
        S = C["series"].setdefault(t["id"], {}); tot = {}; ok = 0
        if C["asked"].get("wiki:"+t["id"]) == stamp: continue
        for art in t["terms"].get("wiki") or []:
            try:
                d = get(base+"per-article/en.wikipedia/all-access/user/"+urllib.parse.quote(art.replace(" ", "_"), safe="")+f"/monthly/{'20150701' if t['status'] == 'past' else START(t).replace('-', '')+'01'}00/{TODAY:%Y%m%d}00", wait=.25, tries=2, timeout=15)
                for it in d.get("items", []): k = it["timestamp"][:4]+"-"+it["timestamp"][4:6]; tot[k] = tot.get(k, 0)+it["views"]
                ok += 1
            except Exception as e: miss += 1; why.add(f"{type(e).__name__} {getattr(e, 'code', '')}".strip())
        if ok: S["wiki"] = tot; C["asked"]["wiki:"+t["id"]] = stamp; got += 1
    log(f"Wikipedia: {got} themes updated" + (f", {miss} articles not found or unreachable ({', '.join(sorted(why))})" if miss else ""))

def fetch_news(C, T, log, budget=150):
    """GDELT's share-of-coverage timeline. Slow and sometimes unavailable, so it gets a time limit and is never required."""
    t0 = time.time(); got = 0; stamp = TODAY.isoformat(); why = set()
    for t in sorted(T, key=lambda t: C["asked"].get("news:"+t["id"], "")):     # the ones waiting longest go first, since only a few fit in each run
        if t["status"] == "past" or C["asked"].get("news:"+t["id"]) == stamp: continue
        if time.time()-t0 > budget: break
        q = t["terms"].get("news") or t["terms"]["filings"]
        try:
            d = get("https://api.gdeltproject.org/api/v2/doc/doc?"+urllib.parse.urlencode(dict(query=q+" sourcelang:english", mode="timelinevol", format="json", startdatetime=f"{START(t).replace('-', '')}01000000", enddatetime=f"{TODAY:%Y%m%d}000000")), wait=5.2, tries=1, timeout=25)
            pts = d["timeline"][0]["data"]; by = {}
            for p in pts: k = p["date"][:4]+"-"+p["date"][4:6]; by.setdefault(k, []).append(float(p["value"]))
            if by: C["series"].setdefault(t["id"], {})["news"] = {k: round(sum(v)/len(v), 5) for k, v in by.items()}; C["asked"]["news:"+t["id"]] = stamp; got += 1
        except Exception as e: why.add(f"{type(e).__name__} {getattr(e, 'code', '')}".strip())
    log(f"News coverage: {got} themes updated" + (f"; failures: {', '.join(sorted(why))}" if why else ""))

def fetch_x(C, T, log):
    token = os.environ.get("X_BEARER_TOKEN"); cap = float(os.environ.get("X_MONTHLY_CAP_USD") or 25)
    if not token: return log("X: no token set, skipped")
    month = mkey(TODAY); spent = C["x_spend"].get(month, 0); H = {"Authorization": "Bearer "+token}; got = 0
    def call(path, price, **q):
        nonlocal spent
        if spent+price > cap: raise OverflowError
        d = get("https://api.x.com/2/tweets/counts/"+path+"?"+urllib.parse.urlencode(q), H, wait=1.1, tries=2); spent += price; C["x_spend"][month] = round(spent, 3); return d
    try:
        for t in T:
            q = t["terms"].get("x")
            if not q or t["status"] != "active": continue
            S = C["series"].setdefault(t["id"], {}).setdefault("x", {}); newest = max(S, default="")
            if newest >= (TODAY-dt.timedelta(days=2)).isoformat(): continue                       # each call returns seven days, so every other day is enough
            if not S and os.environ.get("X_BACKFILL", "1") == "1":                                  # once per theme: a year of history
                for k in range(12, 0, -1):
                    a, b = span(back(k)); d = call("all", .01, query=q+" -is:retweet", granularity="day", start_time=a+"T00:00:00Z", end_time=(dt.date.fromisoformat(b)+dt.timedelta(days=1)).isoformat()+"T00:00:00Z")
                    for r in d.get("data", []): S[r["start"][:10]] = r["tweet_count"]
            d = call("recent", .005, query=q+" -is:retweet", granularity="day")
            for r in d.get("data", [])[:-1]: S[r["start"][:10]] = r["tweet_count"]                 # the last bucket is today so far
            got += 1
    except OverflowError: log(f"::warning::X spending reached the ${cap:.0f} limit for {month}; no more requests this month")
    except Exception as e: log(f"::warning::X could not be read ({type(e).__name__}: {str(e)[:80]})")
    log(f"X: {got} themes updated, about ${C['x_spend'].get(month, 0):.2f} spent in {month}")

def fetch(only=None):
    C = load(); T = themes(); log = print
    for t in T:                                                        # a theme whose search words changed starts again
        sig = hashlib.sha1(json.dumps(t["terms"], sort_keys=True).encode()).hexdigest()[:12]
        if C["terms"].get(t["id"]) != sig: C["series"].pop(t["id"], None); C["terms"][t["id"]] = sig; [C["asked"].pop(k, None) for k in list(C["asked"]) if k.endswith(":"+t["id"])]
    for k in [k for k in C["series"] if k not in {t["id"] for t in T}]: C["series"].pop(k); C["terms"].pop(k, None)
    steps = dict(wiki=lambda: fetch_wiki(C, T, log), sec=lambda: fetch_sec(C, T, log, float(os.environ.get("TRENDS_SEC_SECONDS") or 420)), pipeline=lambda: fetch_pipeline(C, log), x=lambda: fetch_x(C, T, log), news=lambda: fetch_news(C, T, log))
    for name, f in steps.items():                                      # quick and reliable sources first; each one is saved as it finishes, so a slow one can't cost the others
        if only and name not in only: continue
        t0 = time.time()
        try: f()
        except Exception as e: log(f"::warning::{name} failed ({type(e).__name__}: {str(e)[:100]})")
        log(f"  ({name} took {time.time()-t0:.0f} seconds)"); save(C)
    for t in T:                                                        # keep a dated record of each reading, so calls made in real time can be checked later
        S = C["series"].get(t["id"])
        if t["status"] != "active" or not S: continue
        now = path(S, back(27), back(1), C.get("wiki_total"))[-1]; L = C.setdefault("log", {}).setdefault(t["id"], []); row = [TODAY.isoformat(), now["stage"], now["crowd"], now["filings_yoy"]]
        if not L or L[-1][1:] != row[1:]: L.append(row)
    C["updated"] = TODAY.isoformat(); save(C)

# ---------------------------------------------------------------- reading the measures
STAGES = ["Early", "Building", "Crowded", "Fading", "Quiet"]
def roll(s, m, n, f=sum):
    """Total (or average) of the n months ending at month m. None unless every month is there."""
    ks = [back(i, dt.date(int(m[:4]), int(m[5:]), 1)) for i in range(n)]; return f([s[k] for k in ks]) if all(k in s for k in ks) else None
avg = lambda v: sum(v)/len(v)
def rank(s, m, n=3, window=36):
    """Where the latest n-month average sits among the same averages over the window before it, 0 to 100."""
    now = roll(s, m, n, avg); d = dt.date(int(m[:4]), int(m[5:]), 1); past = [v for i in range(1, window+1) if (v := roll(s, back(i, d), n, avg)) is not None]
    return None if now is None or len(past) < min(24, window) else round(100*sum(v <= now for v in past)/len(past))
def loud(s, m):
    """How loud a theme is on one attention measure, 0 to 100: its rank against its own past three years, but never above 55 unless it is also at least a quarter above its usual level. Without that, small wobbles in a quiet theme would read as peaks."""
    k = rank(s, m); now = roll(s, m, 3, avg); d = dt.date(int(m[:4]), int(m[5:]), 1); past = sorted(v for i in range(1, 37) if (v := roll(s, back(i, d), 3, avg)) is not None)
    return None if k is None else k if now >= 1.25*past[len(past)//2] else min(k, 55)
def yoy(s, m, n=3):
    a, b = roll(s, m, n), roll(s, back(12, dt.date(int(m[:4]), int(m[5:]), 1)), n); return None if a is None or b is None or b < 5 else round(100*(a/b-1))
def read(S, m, total=None):
    """Everything known about a theme at month m, using nothing later. total: all Wikipedia page views by month."""
    S = {k: {q: v for q, v in s.items() if q[:7] <= m} for k, s in S.items()}
    if S.get("wiki"): S["wiki"] = {q: 1e6*v/total[q] for q, v in S["wiki"].items() if total.get(q)} if total else {}     # views per million of all views; unusable until the total is known
    if S.get("x"):                                                     # days to months, whole months only
        by = {}; [by.setdefault(d[:7], []).append(v) for d, v in S["x"].items()]; S["x"] = {k: avg(v) for k, v in by.items() if len(v) >= 25}
    crowd = [r for k in ("wiki", "news", "x") if S.get(k) and (r := loud(S[k], m)) is not None]; d = dt.date(int(m[:4]), int(m[5:]), 1)
    f = S.get("filings", {}); heat = {k: f2+S.get("ipos", {}).get(k, 0) for k, f2 in S.get("funds", {}).items()}
    r = dict(crowd=round(avg(crowd)) if crowd else None, filings=roll(f, m, 3), filings_yoy=yoy(f, m), filings_rank=rank(f, m, 12, 60) if len(f) > 30 else None, heat=roll(heat, m, 6), heat_yoy=yoy(heat, m, 6), wiki_yoy=yoy(S.get("wiki", {}), m), wiki_rank=loud(S["wiki"], m) if S.get("wiki") else None,
             news_rank=loud(S["news"], m) if S.get("news") else None, x_rank=loud(S["x"], m) if S.get("x") else None)
    return r
def stage(now, peak, peak2=None):
    """now: this month's reading. peak: the highest crowd score in the twelve months before. peak2: the highest in the two years before.
    Filings lag attention, so a theme that was loud a year ago and still shows rising filings is past its moment, not early: early needs a theme that has never been loud."""
    c, fy = now["crowd"], now["filings_yoy"]
    if c is None: return "Building" if fy is not None and fy >= 25 else "Quiet"                    # no attention measure yet: filings alone can't tell early from crowded
    if peak is not None and peak >= 80 and c <= peak-30: return "Fading"
    if c >= 85: return "Crowded"
    if fy is not None and fy >= 25 and c < 60 and (peak2 is None or peak2 < 70): return "Early"
    if (fy is not None and fy >= 10 and c >= 60) or c >= 70: return "Building"
    return "Quiet"
def path(S, first, last, total=None):
    """The reading and stage for every month from first to last, each made without later data."""
    out = []; crowds = []
    for m in months(first, dt.date(int(last[:4]), int(last[5:]), 1)):
        r = read(S, m, total); r["month"] = m; r["stage"] = stage(r, max((c for c in crowds[-12:] if c is not None), default=None), max((c for c in crowds[-24:] if c is not None), default=None)); crowds.append(r["crowd"]); out.append(r)
    return out

def build(industries, latest, peaks=None):
    """Tables and chart lines for the page. industries and latest come from the rest of the build and give each theme's price."""
    C = load(); T = themes(); m = back(1); rows, hist, past = [], {}, []; ind = {r["name"]: r for r in industries}; ser = {r["id"]: r for r in latest}
    for t in T:
        W = C.get("wiki_total") or {}; S = C["series"].get(t["id"], {}); p = path(S, back(27), m, C.get("wiki_total")) if S and t["status"] != "past" else []
        if S.get("wiki") and W: hist[f"t_{t['id']}_wiki"] = [(q+"-01", round(1e6*v/W[q], 2)) for q, v in sorted(S["wiki"].items()) if q <= m and W.get(q)]
        for k in ("filings", "funds", "ipos", "news"):
            if S.get(k): hist[f"t_{t['id']}_{k}"] = [(q+"-01", v) for q, v in sorted(S[k].items()) if q <= m]
        if S.get("x"): hist[f"t_{t['id']}_x"] = sorted(S["x"].items())
        if t["status"] == "past":                                    # for a finished theme, the plain order in which things peaked
            if not S: continue
            sm = lambda x, n=3, f=sum: {q: v for q in x if (v := roll(x, q, n, f)) is not None}; top = lambda x: max(x.items(), key=lambda kv: kv[1])[0] if x else None
            share = {q: v/W[q] for q, v in S.get("wiki", {}).items() if W.get(q)}; pk = (peaks or {}).get(t["id"], {})
            past.append(dict(id=t["id"], name=t["name"], attention_peak=top(sm(share, 3, avg)), ipo_peak=top(sm(S.get("ipos", {}))), filings_peak=top(sm(S.get("filings", {}))), price_peak=pk.get("peak"), what=pk.get("what"), url=pk.get("url"))); continue
        now = p[-1] if p else dict(read({}, m), stage=None); before = p[-2]["stage"] if len(p) > 1 else None; ago = p[-4]["crowd"] if len(p) > 3 else None
        px = t.get("proxy") or {}; q = ind.get(px.get("industry")) or {}; s = ser.get(px.get("series")) or {}
        price = dict(price_name=px.get("industry") and px["industry"]+" shares", price_3m=q.get("m3"), price_12m=q.get("m12"), price_off_high=q.get("off_high")) if q else dict(price_name=s.get("indicator"), price_3m=None, price_12m=round(100*(s["latest"]/s["year_ago"]-1), 1) if s.get("year_ago") and s.get("unit") != "%" else None, price_off_high=None)
        xs = sorted(S.get("x", {}).items()); x30 = round(avg([v for _, v in xs[-30:]])) if len(xs) >= 30 else None; xb = avg([v for _, v in xs[-60:-30]]) if len(xs) >= 60 else None
        rows.append(dict(id=t["id"], name=t["name"], kind=t["kind"], added=t["added"], origin=t.get("origin", "Claude"), stage=now["stage"], stage_before=before, changed=bool(before) and before != now["stage"], crowd=now["crowd"], crowd_3m_ago=ago, month=m,
                         filings=now["filings"], filings_yoy=now["filings_yoy"], heat=now["heat"], heat_yoy=now["heat_yoy"], funds=roll(S.get("funds", {}), m, 6), ipos=roll(S.get("ipos", {}), m, 6), wiki_yoy=now["wiki_yoy"], wiki_rank=now["wiki_rank"], news_rank=now["news_rank"], x_rank=now["x_rank"],
                         x_posts=x30, x_change=round(100*(x30/xb-1)) if x30 and xb else None, has=[k for k in ("filings", "funds", "ipos", "wiki", "news", "x") if S.get(k) and (k != "wiki" or W)], **price))
    P = C.get("pipeline") or {}; inds = [dict(id=n, industry=n, now=a, before=b, change=a-b) for n, a, b in P.get("industries", []) if a+b >= 4]
    filers = [dict(id=f["url"], **f, industry=SIC.get(f["sic"], "Other")) for f in P.get("filers", []) if not f["listed"]][:40]
    info = dict(id="now", month=m, updated=C.get("updated"), ipo_total=P.get("total"), ipo_before=P.get("total_before"), ipo_as_of=P.get("as_of"), crowd_measures=sorted({k for r in rows for k in r["has"] if k in ("wiki", "news", "x")}), x_on=any("x" in r["has"] for r in rows))
    inds = sorted(inds, key=lambda r: -r["now"])[:18]; shown = {r["industry"] for r in inds}; named = lambda c: SIC.get(c["sic"], f"Other (code {c['sic']})")
    filings = [dict(id=c["url"], name=c["name"], industry=named(c), form=c["form"], date=c["date"], docs=c["n"], new=c["new"], ticker=c.get("ticker", "")) for c in P.get("companies", []) if named(c) in shown]   # who is behind each industry's count
    return dict(trends=[info], themes=rows, past_themes=past, ipo_industries=inds, ipo_filings=filings, ipo_filers=filers), hist

FLAGS_ON = False                                                       # rule-based trend flags stay off until the attention measures have been checked against a few weeks of readings
def flags(rows):
    out = []
    if not FLAGS_ON: return out
    for r in rows:
        if r["stage"] == "Early": out.append(dict(kind="opportunity", weight=6.8+(1 if r["changed"] else 0), title=f"{r['name']}: companies talk about it more, the public doesn’t yet", detail=f"Company filings that mention it are up {r['filings_yoy']}% on a year ago, while public attention is at {r['crowd']} out of 100 against its own past three years. That is the pattern an early theme shows. It is also what a theme nobody ends up caring about looks like, so check the evidence."))
        elif r["stage"] == "Crowded" and (r["changed"] or (r["heat_yoy"] or 0) >= 50): out.append(dict(kind="risk", weight=6.6+(1 if r["changed"] else 0), title=f"{r['name']}: attention is near its high", detail=f"Public attention is at {r['crowd']} out of 100 against its own past three years" + (f", and fund and IPO filings that use the theme are up {r['heat_yoy']}% on a year ago" if (r["heat_yoy"] or 0) >= 50 else "") + ". Late buyers arrive at this point. It can stay crowded for a long time, so treat it as a reason for care, not a signal to sell."))
        elif r["stage"] == "Fading" and r["changed"]: out.append(dict(kind="turning", weight=6.4, title=f"{r['name']}: attention has dropped from its peak", detail=f"Public attention has fallen to {r['crowd']} out of 100 from a recent high. Themes that lose the crowd rarely get it back quickly, unless the evidence keeps improving underneath."))
    return [dict(g, id=f"t{i}", page="trends", source="Rule", url=None) for i, g in enumerate(out)]

if __name__ == "__main__": fetch(set(sys.argv[1:]) or None)
