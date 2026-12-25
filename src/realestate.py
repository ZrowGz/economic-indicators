"""Real estate: the housing market for the country, each state, each county and each metro area.

python src/realestate.py        download what is new into raw/re/ (best-effort: the build goes on with what it has)

Listings come from Realtor.com's monthly research files, which cover every county since July 2016. State house prices since 1975,
unemployment, building permits, population and income come from FRED. The map's shapes are the Census Bureau's, as packaged in us-atlas.

build() writes the map's data as separate files under out/re/ (the page loads them only when the map is opened) and returns the tables and
chart lines that go in the page itself.
"""
import bisect, collections, csv, datetime as dt, json, math, os, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "raw"; RE = RAW / "re"; OUT = ROOT / "out" / "re"; REF = ROOT / "data" / "realestate"
RDC = "https://econdata.s3-us-west-2.amazonaws.com/Reports/Core/RDC_Inventory_Core_Metrics_{}_History.csv"
LEVELS = {"us": "Country", "state": "State", "metro": "Metro", "county": "County"}
ST = dict(l.split(":") for l in """01:AL 02:AK 04:AZ 05:AR 06:CA 08:CO 09:CT 10:DE 11:DC 12:FL 13:GA 15:HI 16:ID 17:IL 18:IN 19:IA 20:KS 21:KY 22:LA 23:ME 24:MD 25:MA 26:MI 27:MN 28:MS 29:MO 30:MT 31:NE
32:NV 33:NH 34:NJ 35:NM 36:NY 37:NC 38:ND 39:OH 40:OK 41:OR 42:PA 44:RI 45:SC 46:SD 47:TN 48:TX 49:UT 50:VT 51:VA 53:WA 54:WV 55:WI 56:WY""".split())
AB = {v: k for k, v in ST.items()}
# FRED, for the country
NATIONAL = """MSPUS MSPNHSUS MSACSR HOUST HOUST1F HOUST5F PERMIT COMPUTSA UNDCONTSA RRVRUSQ156N RHVRUSQ156N RHORUSQ156N DRSFRMACBS DRCRELEXFACBS MDSP HOEREPHRE COMREPUSQ159N
TLRESCONS TLNRESCONS MORTGAGE30US MORTGAGE15US GS10 CUSR0000SEHA CUSR0000SEHC USSTHPI MEHOINUSA646N WPU081 SUBLPDRCSC QUSR628BIS HSN1F""".split()
# FRED, one of each for every state
BY_STATE = dict(hpi="{}STHPI", ur="{}UR", permits="{}BPPRIVSA", pop="{}POP", income="MEHOINUS{}A646N", own="{}HOWN", rvac="{}RVAC")
METRICS = dict(lp="median_listing_price", ppsf="median_listing_price_per_square_foot", act="active_listing_count", new="new_listing_count", dom="median_days_on_market",
               cut="price_reduced_share", pend="pending_ratio", tot="total_listing_count")

# ---------------------------------------------------------------- downloads
def fresh(f, hours): return f.exists() and f.stat().st_size > 200 and time.time()-f.stat().st_mtime < hours*3600
def grab(url, f, ok, tries=(0, 3, 10)):
    err = None
    for wait in tries:
        time.sleep(wait)
        try:
            with urllib.request.urlopen(url, timeout=120) as r: body = r.read()
            if not ok(body): raise ValueError("unexpected answer: "+repr(body[:60]))
            f.write_bytes(body); return None
        except Exception as e: err = e
    return f"{f.name}: {type(err).__name__} {str(err)[:80]}"
def fetch():
    import concurrent.futures as cf
    RE.mkdir(parents=True, exist_ok=True); jobs = []
    for k, name in LEVELS.items():
        if not fresh(RE / f"rdc_{k}.csv", 20): jobs.append((RDC.format(name), RE / f"rdc_{k}.csv", lambda b: b.startswith(b"month_date_yyyymm")))
    for ab in AB:
        for k, pat in BY_STATE.items():
            f = RE / f"{pat.format(ab)}.csv"
            if not fresh(f, 20 if k in ("ur", "permits") else 24*6): jobs.append((f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={pat.format(ab)}", f, lambda b: b.startswith(b"observation_date,")))
    with cf.ThreadPoolExecutor(6) as ex: bad = [e for e in ex.map(lambda j: grab(*j), jobs) if e]
    print(f"Real estate: {len(jobs)-len(bad)} of {len(jobs)} files downloaded" + (f"; missing {', '.join(b.split(':')[0] for b in bad[:8])}" if bad else ""))
    if bad: print(f"::warning::{len(bad)} real estate files could not be downloaded; the last good copies are used where there are any")

# ---------------------------------------------------------------- reading
def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None
def ym(s): return int(s[:4])*12+int(s[4:6])-1
def read(level, key):
    """{area id: {metric: {month: value}}} and the areas' names, from one of Realtor.com's files."""
    f = RE / f"rdc_{level}.csv"; out, names = collections.defaultdict(lambda: collections.defaultdict(dict)), {}
    if not f.exists(): return out, names
    for r in csv.DictReader(open(f, encoding="utf-8", errors="replace")):
        if not (r.get("month_date_yyyymm") or "")[:6].isdigit(): continue
        m = ym(r["month_date_yyyymm"]); i = key(r)
        if i is None: continue
        names[i] = r
        for k, col in METRICS.items():
            v = num(r.get(col))
            if v is not None: out[i][k][m] = v*100 if k in ("cut", "pend") else v
    return out, names
def fred(s):
    f = RE / f"{s}.csv"
    if not f.exists(): f = RAW / f"{s}.csv"
    if not f.exists(): return []
    return [(r[0], float(r[1])) for r in list(csv.reader(open(f)))[1:] if len(r) > 1 and r[1] not in ("", ".")]

BASE = (2017*12, 2019*12+11)                                                              # the three years before the pandemic: the "normal" each area is compared with
def norm(x, m):
    """The average for this calendar month in 2017 to 2019."""
    v = [x[k] for k in range(BASE[0]+m % 12, BASE[1]+1, 12) if k in x]
    return sum(v)/len(v) if len(v) >= 2 else None
def parts(a, m):
    """What makes a market hot or cold this month, each against the same area's own normal for the time of year. Positive is hotter."""
    out = {}
    n = norm(a["act"], m)
    if n and m in a["act"]: out["inv"] = -math.log(max(a["act"][m], 1)/n)
    n = norm(a["dom"], m)
    if n and m in a["dom"]: out["dom"] = -math.log(max(a["dom"][m], 1)/n)
    n = norm(a["cut"], m)
    if n is not None and m in a["cut"]: out["cut"] = -(a["cut"][m]-n)
    if m in a["ppsf"] and m-12 in a["ppsf"] and a["ppsf"][m-12] > 0: out["price"] = 100*(a["ppsf"][m]/a["ppsf"][m-12]-1)
    return out
SCALE = {}
def temperature(a, m):
    p = parts(a, m)
    if len(p) < 3: return None
    z = [max(-2.5, min(2.5, (v-SCALE[k][0])/SCALE[k][1])) for k, v in p.items()]
    return round(100*math.tanh(sum(z)/len(z)/1.2))
def calibrate(states, months):
    """Centre and spread of each part, from every state in every month, so the four parts count equally."""
    pool = collections.defaultdict(list)
    for a in states.values():
        for m in months:
            for k, v in parts(a, m).items(): pool[k].append(v)
    for k, v in pool.items():
        v.sort(); mid = v[len(v)//2]; SCALE[k] = (0.0 if k != "price" else 5.0, max(1e-6, (v[int(.84*len(v))]-v[int(.16*len(v))])/2))
def pack(A, months, weight=None, **more):
    a = A
    r = lambda k, d: [None if m not in a[k] else round(a[k][m], d) if d else int(round(a[k][m])) for m in months]
    inv = [None if m not in a["act"] or not norm(a["act"], m) else round(100*(a["act"][m]/norm(a["act"], m)-1)) for m in months]
    return dict(lp=[None if v is None else round(v/1000, 1) for v in r("lp", 0)], ppsf=r("ppsf", 0), act=r("act", 0), new=r("new", 0), dom=r("dom", 0), cut=r("cut", 1), pend=r("pend", 0), inv=inv,
                temp=[temperature(a, m) for m in months], w=weight, **more)
def last(x, n=1): ks = sorted(x); return x[ks[-n]] if len(ks) >= n else None
def yoy(x, m): return None if m not in x or m-12 not in x or not x[m-12] else 100*(x[m]/x[m-12]-1)

# ---------------------------------------------------------------- build
def build(push):
    """push(name, [(date, value)]) adds a chart line to the page's history. Returns the tables for the page, or {} if the listing files are missing."""
    us, _ = read("us", lambda r: "US"); states, sn = read("state", lambda r: AB.get((r.get("state_id") or "").upper()))
    if "US" not in us or len(states) < 40: print("::warning::Real estate listing files are missing; the section is left out"); return {}
    counties, cn = read("county", lambda r: (r.get("county_fips") or "").zfill(5) if (r.get("county_fips") or "").strip().isdigit() else None)
    metros, mn = read("metro", lambda r: r.get("cbsa_code"))
    months = sorted(us["US"]["act"]); now = months[-1]; calibrate(states, months); iso = lambda m: f"{m//12}-{m%12+1:02d}"
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "st").mkdir(exist_ok=True)
    wt = lambda a: round(sum(a["tot"].get(m, a["act"].get(m, 0)) for m in months[-12:])/12)          # homes on the market in a typical month: how much an area counts
    # reference files kept in the repository: which counties make up each metro, and where each metro is on the map
    cbsa = collections.defaultdict(list)
    if (REF / "cbsa_counties.csv").exists():
        for r in csv.DictReader(open(REF / "cbsa_counties.csv")): cbsa[r["cbsa"]].append(r["county"])
    # state extras from FRED
    extra = {}
    for fp, ab in ST.items():
        e = {}
        for k, pat in BY_STATE.items():
            x = fred(pat.format(ab))
            if x: e[k] = x
        extra[fp] = e
    quarters = sorted({d[:7] for e in extra.values() for d, _ in e.get("hpi", [])}); qi = {q: i for i, q in enumerate(quarters)}
    rate = dict(); [rate.__setitem__(ym(d.replace("-", "")[:6]), v) for d, v in fred("MORTGAGE30US")]            # the month's last weekly rate
    def payment(price, m):                                                                 # monthly payment on 80% of the price at the month's 30-year rate
        r = rate.get(m) or rate.get(m-1)
        return None if not r or not price else .8*price*(r/1200)/(1-(1+r/1200)**-360)
    S = {}
    for fp, ab in ST.items():
        a = states.get(fp)
        if not a: continue
        e = extra[fp]; hpi = dict((d[:7], v) for d, v in e.get("hpi", [])); hy = [None]*len(quarters)
        for q, i in qi.items():
            p = f"{int(q[:4])-1}{q[4:]}"
            if q in hpi and p in hpi: hy[i] = round(100*(hpi[q]/hpi[p]-1), 1)
        inc = dict((int(d[:4]), v) for d, v in e.get("income", [])); iy = max(inc) if inc else None
        aff = [None if not inc or m not in a["lp"] or not payment(a["lp"][m], m) else round(100*payment(a["lp"][m], m)*12/(inc.get(m//12) or inc[iy]*1.0), 1) for m in months]
        S[fp] = pack(a, months, wt(a), n=sn[fp]["state"].title().replace(" Of ", " of "), a=ab, hpi=hy, aff=aff)
    U = pack(us["US"], months, wt(us["US"]), n="United States", a="US")
    ushpi = dict((d[:7], v) for d, v in fred("USSTHPI")); U["hpi"] = [None if q not in ushpi or f"{int(q[:4])-1}{q[4:]}" not in ushpi else round(100*(ushpi[q]/ushpi[f"{int(q[:4])-1}{q[4:]}"]-1), 1) for q in quarters]
    usinc = dict((int(d[:4]), v) for d, v in fred("MEHOINUSA646N"))
    U["aff"] = [None if not usinc or m not in us["US"]["lp"] or not payment(us["US"]["lp"][m], m) else round(100*payment(us["US"]["lp"][m], m)*12/(usinc.get(m//12) or usinc[max(usinc)]), 1) for m in months]
    json.dump(dict(months=[iso(m) for m in months], quarters=quarters, us=U, states=S), open(OUT / "states.json", "w"), separators=(",", ":"))
    # one file per state: its counties and its metros
    by_state = collections.defaultdict(dict)
    for fp, a in counties.items():
        if fp[:2] in ST and a["act"]: by_state[fp[:2]][fp] = a
    metro_state = collections.defaultdict(dict)
    for c, a in metros.items():
        t = mn[c]["cbsa_title"]; sts = t.rsplit(", ", 1)[-1].split("-") if ", " in t else []
        for ab in sts:
            if ab in AB: metro_state[AB[ab]][c] = a
    sizes = []
    for fp, ab in ST.items():
        C = {c: pack(a, months, wt(a)) for c, a in by_state[fp].items()}
        M = {c: pack(a, months, wt(a), n=mn[c]["cbsa_title"], rank=int(num(mn[c].get("HouseholdRank")) or 999), counties=cbsa.get(c, [])) for c, a in metro_state[fp].items() if a["act"]}
        e = extra[fp]; X = {k: [[d[:7], round(v, 2)] for d, v in e[k]] for k in e}
        s = json.dumps(dict(state=fp, counties=C, metros=M, extra=X), separators=(",", ":")); (OUT / "st" / f"{ab}.json").write_text(s); sizes.append(len(s))
    for f in ("us-albers.json",):
        if (ROOT / "vendor" / f).exists(): (OUT / "geo.json").write_bytes((ROOT / "vendor" / f).read_bytes())
    # ------------------------------------------------ tables and chart lines for the page itself
    A = us["US"]; day = lambda m: f"{m//12}-{m%12+1:02d}-01"
    for k, x in (("re_lp", A["lp"]), ("re_ppsf", A["ppsf"]), ("re_act", A["act"]), ("re_new", A["new"]), ("re_dom", A["dom"]), ("re_cut", A["cut"]), ("re_pend", A["pend"])): push(k, [(day(m), round(v, 1)) for m, v in sorted(x.items())])
    push("re_inv", [(day(m), v) for m, v in zip(months, U["inv"]) if v is not None]); push("re_temp", [(day(m), v) for m, v in zip(months, U["temp"]) if v is not None]); push("re_aff", [(day(m), v) for m, v in zip(months, U["aff"]) if v is not None])
    push("re_ppsf_y", [(day(m), round(yoy(A["ppsf"], m), 1)) for m in months if yoy(A["ppsf"], m) is not None])
    national(push, rate, usinc)
    rows = []
    for fp, s in S.items():
        a = states[fp]; e = extra[fp]; g = lambda k: s[k][-1]
        rows.append(dict(id=s["a"], fips=fp, state=s["n"], temp=g("temp"), temp_year_ago=s["temp"][-13] if len(months) > 12 else None, price=round(a["lp"].get(now, 0)) or None, ppsf=g("ppsf"), ppsf_change=None if yoy(a["ppsf"], now) is None else round(yoy(a["ppsf"], now), 1),
            listings=g("act"), listings_change=None if yoy(a["act"], now) is None else round(yoy(a["act"], now)), listings_vs_normal=g("inv"), days=g("dom"), cuts=g("cut"), pending=g("pend"), payment_share=g("aff"),
            hpi_change=next((v for v in reversed(s["hpi"]) if v is not None), None), unemployment=e["ur"][-1][1] if e.get("ur") else None, weight=s["w"]))
    rows.sort(key=lambda r: -(r["temp"] if r["temp"] is not None else -999))
    t = U["temp"]; hot = [r for r in rows if r["temp"] is not None]
    info = dict(id="now", month=day(now), temp=t[-1], temp_year_ago=t[-13], price=round(A["lp"][now]), ppsf=round(A["ppsf"][now]), ppsf_change=round(yoy(A["ppsf"], now), 1), listings=round(A["act"][now]), listings_change=round(yoy(A["act"], now)), listings_vs_normal=U["inv"][-1],
                days=round(A["dom"][now]), days_normal=round(norm(A["dom"], now)), cuts=round(A["cut"][now], 1), cuts_normal=round(norm(A["cut"], now), 1), payment_share=U["aff"][-1], rate=rate.get(now) or rate.get(now-1),
                hottest=", ".join(r["state"] for r in hot[:3]), coldest=", ".join(r["state"] for r in hot[-3:][::-1]), states_hot=sum(r["temp"] >= 20 for r in hot), states_cold=sum(r["temp"] <= -20 for r in hot), states=len(hot),
                counties=sum(len(v) for v in by_state.values()), metros=len(metros), first_month=day(months[0]), largest_file_kb=max(sizes)//1024, files_mb=round(sum(sizes)/1e6, 1))
    # does the temperature say anything about what prices do next? The 200 largest metro areas, every month with a year of prices after it
    word = lambda t: "Hot" if t >= 50 else "Warm" if t >= 20 else "Balanced" if t > -20 else "Cool" if t > -50 else "Cold"; B = collections.defaultdict(list)
    for c, a in metros.items():
        if (num(mn[c].get("HouseholdRank")) or 999) > 200: continue
        for m in months:
            if m in a["ppsf"] and m+12 in a["ppsf"] and a["ppsf"][m] > 0 and (t := temperature(a, m)) is not None: B[word(t)].append(100*(a["ppsf"][m+12]/a["ppsf"][m]-1))
    check = []
    for i, (k, rng) in enumerate((("Hot", "50 or more"), ("Warm", "20 to 49"), ("Balanced", "-19 to 19"), ("Cool", "-49 to -20"), ("Cold", "-50 or less"))):
        x = sorted(B[k])
        if len(x) >= 30: check.append(dict(id=k, order=i, reading=k, range=rng, cases=len(x), median=round(x[len(x)//2], 1), low=round(x[len(x)//10], 1), high=round(x[9*len(x)//10], 1), fell=round(100*sum(q < 0 for q in x)/len(x))))
    return dict(realestate=[info], re_states=rows, re_check=check)

def national(push, rate, income):
    """Chart lines for the country from FRED: prices, payments, building, credit, rents and commercial property."""
    F = {s: fred(s) for s in NATIONAL}; q = lambda s: dict((d[:7], v) for d, v in F[s]); day = lambda k: k+"-01"
    def yo(s, n=12):
        x = F[s]; return [(d, round(100*(v/x[i-n][1]-1), 2)) for i, (d, v) in enumerate(x) if i >= n and x[i-n][1]]
    def put(k, x):
        if x: push(k, [(d, v) for d, v in x if d >= "1970"])
    put("rn_hpi", yo("USSTHPI", 4)); put("rn_real", F["QUSR628BIS"]); put("rn_new_price", [(d, v/1000) for d, v in F["MSPNHSUS"]]); put("rn_price", [(d, v/1000) for d, v in F["MSPUS"]])
    m30, m15, t10 = (dict((d[:7], v) for d, v in F[s]) for s in ("MORTGAGE30US", "MORTGAGE15US", "GS10"))                 # the month's last weekly rate
    put("rn_m30", [(day(k), v) for k, v in sorted(m30.items())]); put("rn_m15", [(day(k), v) for k, v in sorted(m15.items())]); put("rn_spread", [(day(k), round(v-t10[k], 2)) for k, v in sorted(m30.items()) if k in t10])
    pay, pti = [], []
    for d, p in F["MSPUS"]:
        r, inc = m30.get(d[:7]), income.get(int(d[:4])) or (income[max(income)] if income and int(d[:4]) > max(income) else None)
        if r and inc: pay.append((d, round(100*12*.8*p*(r/1200)/(1-(1+r/1200)**-360)/inc, 1))); pti.append((d, round(p/inc, 2)))
    put("rn_pay", pay); put("rn_pti", pti)
    cs, rent = q("USSTHPI"), q("CUSR0000SEHA"); b = "2000-01"
    if b in cs and b in rent: put("rn_ptr", [(day(k), round(100*(cs[k]/cs[b])/(rent[k]/rent[b]), 1)) for k in sorted(cs) if k in rent])
    for k, s in (("rn_s1", "HOUST1F"), ("rn_s5", "HOUST5F"), ("rn_permits", "PERMIT"), ("rn_done", "COMPUTSA"), ("rn_under", "UNDCONTSA"), ("rn_supply", "MSACSR"), ("rn_rvac", "RRVRUSQ156N"), ("rn_hvac", "RHVRUSQ156N"), ("rn_own", "RHORUSQ156N"),
                 ("rn_delinq", "DRSFRMACBS"), ("rn_cre_delinq", "DRCRELEXFACBS"), ("rn_service", "MDSP"), ("rn_equity", "HOEREPHRE"), ("rn_cre", "COMREPUSQ159N"), ("rn_cre_std", "SUBLPDRCSC")): put(k, F[s])
    put("rn_rent", yo("CUSR0000SEHA")); put("rn_oer", yo("CUSR0000SEHC")); put("rn_lumber", yo("WPU081")); put("rn_build", yo("TLRESCONS")); put("rn_build_non", yo("TLNRESCONS"))

if __name__ == "__main__": fetch()
