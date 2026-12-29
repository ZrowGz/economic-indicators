"""US companies: where each sector and industry is in its cycle, what the leading businesses report, what options and
forecasters expect, and where these disagree. Prices are Nasdaq's US industry indexes from FRED; company figures are from SEC filings."""
import bisect, csv, datetime as dt, gzip, json, math, statistics as st
from series import *
from company import D

SECTORS = dict(tech=("Technology", "10"), comm=("Communications", "10101020"), disc=("Consumer discretionary", "40"), staples=("Consumer staples", "45"), health=("Health care", "20"), fin=("Financials", "30"),
    ind=("Industrials", "50"), energy=("Energy", "60"), materials=("Materials", "55"), util=("Utilities", "65"), re=("Real estate", "35"))
# The largest US fund that holds each sector (the Select Sector SPDR funds), shown beside the sector as one way to hold it. The index charted here is Nasdaq's, not the fund's own.
ETF = dict(tech="XLK", comm="XLC", disc="XLY", staples="XLP", health="XLV", fin="XLF", ind="XLI", energy="XLE", materials="XLB", util="XLU", re="XLRE")
# industry: (sector, FRED index, is the index a close match?). A bare number is a Nasdaq US Benchmark code
INDUSTRIES = {
"AI chips": ("tech", "NASDAQSOX", 1), "Memory and storage": ("tech", "NASDAQSOX", 0), "Chip equipment": ("tech", "10102020", 1), "Software": ("tech", "10101015", 1), "Cybersecurity": ("tech", "NASDAQNQCYBR", 1), "Hardware": ("tech", "10102030", 1),
"Internet": ("comm", "10101020", 1), "Media": ("comm", "40301010", 1), "Telecom": ("comm", "15102015", 1), "Cable": ("comm", "15102010", 1),
"Retail and travel": ("disc", "404010", 1), "Autos": ("disc", "4010", 1), "Homebuilders": ("disc", "40202010", 1), "Airlines": ("disc", "40501010", 1), "Restaurants": ("disc", "40501040", 1), "Hotels": ("disc", "40501025", 1),
"Stores": ("staples", "45201010", 1), "Food and drinks": ("staples", "451010", 1), "Household and personal": ("staples", "45201020", 1), "Tobacco": ("staples", "451030", 1),
"Biotech": ("health", "NASDAQNBI", 1), "Small biotech": ("health", "NASDAQNQUSS20103010", 1), "Drugmakers": ("health", "20103015", 1), "Insurers and hospitals": ("health", "20101020", 1), "Devices": ("health", "20102010", 1),
"Banks": ("fin", "3010", 1), "Payments": ("fin", "50205015", 1), "Insurance": ("fin", "303020", 1), "Asset managers and brokers": ("fin", "30202015", 1), "Consumer lending": ("fin", "30201020", 1),
"Aerospace and defense": ("ind", "502010", 1), "Machinery": ("ind", "502040", 1), "Power equipment": ("ind", "502020", 1), "Transport": ("ind", "502060", 1), "Construction": ("ind", "50101010", 1),
"Integrated oil": ("energy", "60101000", 1), "Producers": ("energy", "60101010", 1), "Oil services": ("energy", "NASDAQOSX", 1), "Refiners": ("energy", "60101020", 1), "Pipelines": ("energy", "60101035", 1), "Renewables": ("energy", "60102020", 1),
"Gold": ("materials", "NASDAQXAU", 1), "Copper": ("materials", "551020", 0), "Steel": ("materials", "55102010", 1), "Chemicals": ("materials", "55201000", 1),
"Regulated": ("util", "65101015", 1), "Power producers": ("util", "65101010", 0),
"Industrial REITs": ("re", "35102020", 1), "Office REITs": ("re", "35102030", 1), "Residential REITs": ("re", "35102040", 1), "Retail REITs": ("re", "35102045", 1), "Health care REITs": ("re", "35102010", 1), "Tower and data REITs": ("re", "35102025", 1)}
fid = lambda c: c if c.startswith("NASDAQ") else "NASDAQNQUSB"+c
MARKET = "NASDAQNQUSB"
# option-implied volatility index: (what it covers, series to compare it with)
VOLS = dict(VIXCLS=("S&P 500", "SP500"), VXNCLS=("Nasdaq-100", "NASDAQ100"), RVXCLS=("Small companies", "NASDAQNQUSS"), OVXCLS=("Oil", "DCOILWTICO"), GVZCLS=("Gold", None), VXAPLCLS=("Apple", None), VXAZNCLS=("Amazon", None), VXGOGCLS=("Alphabet", None), VXGSCLS=("Goldman Sachs", None), VXEEMCLS=("Emerging markets", None))
SPF = ("RGDP_Level", "UNEMP_Level", "COREPCE_Level", "TBOND_Level", "TBILL_Level", "CPI10_Level")
PRICE_IDS = list(dict.fromkeys([MARKET]+[fid(c) for _, c in SECTORS.values()]+[fid(c) for _, c, _ in INDUSTRIES.values()]))
FRED_IDS = PRICE_IDS+[v for k, (_, r) in VOLS.items() for v in (k, r) if v]+["GDPC1MD", "UNRATEMD", "JCXFEMD"]
COMPANIES = list(csv.DictReader(open(ROOT / "data/companies.csv")))

# ---------------------------------------------------------------- price cycle
def month_end(x):
    o = {}
    for d, v in x: o[mi(d)] = v
    return o
def place(p, m):
    """The stage of a price index at month m: where it is against its ten-month average, which way that average points, and whether it is unusually far above its three-year average."""
    w = [p.get(m-i) for i in range(13)]
    if None in w: return None
    avg, before = sum(w[:10])/10, sum(w[3:13])/10
    if w[0] < avg: return "Turning down" if avg >= before else "Falling"
    if avg < before: return "Turning up"
    far = lambda k: p[k]/(sum(t)/len(t))-1 if k in p and len(t := [p[k-i] for i in range(36) if k-i in p]) >= 30 else None
    now = far(m); past = sorted(v for k in p if k < m and (v := far(k)) is not None)
    return "Hot" if now is not None and now > .15 and (now > .35 if len(past) < 36 else now >= past[int(.9*len(past))]) else "Rising"
def phase(p, m):
    """Where a price index is on a clock face, in degrees clockwise from the top. The top is a peak and the bottom a trough: turning up runs from 180 to 270, rising 270 to 360, turning down 0 to 90 and falling 90 to 180. It uses the same two facts as place(): the gap to the ten-month average, and which way that average points."""
    w = [p.get(m-i) for i in range(13)]
    if None in w: return None
    avg, before = sum(w[:10])/10, sum(w[3:13])/10; gap, slope = w[0]/avg-1, avg/before-1
    if w[0] >= avg and gap == 0: gap = 1e-9                                                   # exactly on the average counts as above it, as in place()
    if slope == 0: slope = 1e-9
    return round(-math.degrees(math.atan2(gap/.05, slope/.02)) % 360, 1), round(min(1, math.hypot(gap/.05, slope/.02)/3), 2)       # the angle, and how far from the middle: 0 is right on a flat trend
ORDER = ["Turning up", "Rising", "Hot", "Turning down", "Falling"]
def moves(x):
    ds = [d for d, _ in x]; v = x[-1][1]
    def ago(n): i = bisect.bisect_right(ds, (D(ds[-1])-dt.timedelta(days=n)).isoformat())-1; return None if i < 0 else round((v/x[i][1]-1)*100, 1)
    yr = [q for q in x if q[0] > (D(ds[-1])-dt.timedelta(days=730)).isoformat()]; top = max(yr, key=lambda q: q[1]); low = min((q for q in yr if q[0] >= top[0]), key=lambda q: q[1])
    return dict(m1=ago(30), m3=ago(91), m12=ago(365), m24=ago(730), off_high=round((v/top[1]-1)*100, 1), high_on=top[0], off_low=round((v/low[1]-1)*100, 1), as_of=ds[-1])

# ---------------------------------------------------------------- business cycle
def quarter_no(d): m = mi(d) if int(d[8:10]) > 15 else mi(d)-1; return m//3
def profit(r):
    """Operating profit if the company reports it up to date, otherwise net profit."""
    a, b = r["operating"], r["net"]; last = max(r["revenue"], default=""); return (a, "Operating") if a and max(a) >= last else (b, "Net")
def business(rs):
    """For a group of companies, by calendar quarter: sales growth, four-quarter margin and inventory growth, on a like-for-like basis."""
    q = collections.defaultdict(dict)
    for t, r in rs.items():
        pr = profit(r)[0]
        for e, v in r["revenue"].items(): q[quarter_no(e)][t] = (v, pr.get(e), r["inventory"].get(e))
    o = {}
    for c in sorted(q):
        a = [t for t in q[c] if t in q.get(c-4, {}) and q[c-4][t][0] > 0]
        if not a: continue
        full = [t for t in q[c] if all(q.get(c-i, {}).get(t, (0, None))[1] is not None for i in range(4))]; iv = [t for t in a if q[c][t][2] and q[c-4][t][2]]
        o[c] = dict(growth=sum(q[c][t][0] for t in a)/sum(q[c-4][t][0] for t in a)-1, margin=sum(q[c-i][t][1] for t in full for i in range(4))/sum(q[c-i][t][0] for t in full for i in range(4)) if full else None,
            stock=sum(q[c][t][2] for t in iv)/sum(q[c-4][t][2] for t in iv)-1 if iv else None, n=len(a))
    return o
def condition(b, c):
    """The state of the business at quarter c: where margins sit in their own history, and whether sales growth is speeding up."""
    if c not in b or c-2 not in b or b[c]["margin"] is None: return None
    past = [b[k]["margin"] for k in b if k <= c and b[k]["margin"] is not None][-44:]
    if len(past) < 12: return None
    rank = sum(v < b[c]["margin"] for v in past)/(len(past)-1); pace = b[c]["growth"]-b[c-2]["growth"]; year = b.get(c-4, {}).get("margin")
    up = year is not None and b[c]["margin"] > year
    s = "Peak profits" if rank >= .85 else "Recovering" if rank <= .25 and pace > .02 else "Depressed" if rank <= .15 else "Improving" if pace > .02 and up else "Weakening" if pace < -.02 and not up else "Steady"
    return dict(state=s, rank=rank, pace=pace)

def evidence(price, biz, market):
    """What each stage and condition was followed by: the share of industries that beat the market over the next year, in both halves of the record."""
    last = max(market); hits = collections.defaultdict(list)
    for n, p in price.items():
        for m in p:
            if m+12 < last and m+12 in p and m+12 in market and m in market and (s := place(p, m)): hits["price", s].append((m, p[m+12]/p[m]-market[m+12]/market[m], p[m+12]/p[m]-1))
    for n, b in biz.items():
        p = price[n]
        for c in b:
            m = c*3+4                                                                     # results are out about two months after the quarter ends
            if m+12 < last and m in p and m+12 in p and m in market and m+12 in market and (k := condition(b, c)):
                r = (m, p[m+12]/p[m]-market[m+12]/market[m], p[m+12]/p[m]-1); hits["business", k["state"]].append(r)
                if k["state"] == "Peak profits" and k["pace"] < -.02: hits["business", "Peak profits, growth slowing"].append(r)
    out = []
    for (kind, s), v in hits.items():
        if len(v) < 25: continue
        half = sorted(m for m, *_ in v)[len(v)//2]; win = lambda q: round(100*sum(r > 0 for _, r, _ in q)/len(q)) if q else None
        out.append(dict(id=f"{kind}-{s}", kind=kind, stage=s, cases=len(v), beat=win(v), beat_early=win([q for q in v if q[0] < 2019*12]), beat_late=win([q for q in v if q[0] >= 2019*12]), typical=round(100*st.median(r for _, r, _ in v), 1), bad=round(100*sorted(a for *_, a in v)[len(v)//10])))
    rank = {**{s: i for i, s in enumerate(ORDER)}, **{s: 10+i for i, s in enumerate(["Recovering", "Improving", "Steady", "Weakening", "Depressed", "Peak profits", "Peak profits, growth slowing"])}}
    return sorted(out, key=lambda r: rank[r["stage"]])

# ---------------------------------------------------------------- options, forecasts, gaps
def realized(x, n):
    """How much a price has swung over its last n trading days, as a yearly rate."""
    r = [math.log(b/a) for (_, a), (_, b) in zip(x[-n-1:], x[-n:]) if a > 0 and b > 0]; return st.pstdev(r)*252**.5*100
def options():
    rows = []
    for s, (name, other) in VOLS.items():
        x = load(s); v = x[-1][1]; five = sorted(q for d, q in x if d > (D(x[-1][0])-dt.timedelta(days=1826)).isoformat()); rank = round(100*bisect.bisect_left(five, v)/len(five)); past = month = None
        if other:
            y = load(other); past = round(realized(y, 63), 1); month = round(realized(y, 21), 1)
        gap = None if past is None else round(v-past, 1); at = lambda n: next(q for d, q in reversed(x) if d <= (D(x[-1][0])-dt.timedelta(days=n)).isoformat())
        view = "Calm" if rank <= 25 else "Nervous" if rank >= 75 else "Normal"
        rows.append(dict(id=s, name=name, implied=round(v, 1), month_move=round(v/12**.5, 1), rank=rank, month_ago=round(at(30), 1), year_ago=round(at(365), 1), actual_3m=past, actual_1m=month, gap=gap, view=view, as_of=x[-1][0]))
    return rows
def after_gaps(limit=-6):
    """When options on the Nasdaq-100 priced much smaller swings than the last three months had seen: was the next month calmer, and how bad was the worst tenth? (since 2001)"""
    v = dict(load("VXNCLS")); x = load("NASDAQ100"); p = [q for _, q in x]; lr = [0]+[math.log(b/a) for a, b in zip(p, p[1:])]; wide, rest = [], []
    for i in range(70, len(p)-22, 5):
        if x[i][0] in v: (wide if v[x[i][0]]-st.pstdev(lr[i-62:i+1])*252**.5*100 <= limit else rest).append((st.pstdev(lr[i+1:i+22])*252**.5*100 < v[x[i][0]], p[i+21]/p[i]-1))
    bad = lambda q: round(100*sorted(a for _, a in q)[len(q)//10]); return dict(calmer=round(100*sum(c for c, _ in wide)/len(wide)), bad=bad(wide), usual_bad=bad(rest))
def forecasts():
    """The same questions put to economists, the Fed and the bond market."""
    P = {k: rows_of(f"spf_{k}.xlsx") for k in SPF}; L = lambda k, c: P[k][-1].get(c); year = int(L("UNEMP_Level", "YEAR")); q = int(L("UNEMP_Level", "QUARTER"))
    fed = lambda s: next((v for d, v in load(s) if d.startswith(str(year+1))), None); now = lambda s: load(s)[-1][1]
    pce = growth(monthly("PCEPILFE"), 12); y1, y2 = now("DGS1"), now("DGS2"); gdp = {k: L("RGDP_Level", "RGDP"+k) for k in "AB"}; un = P["UNEMP_Level"][-1]
    r = lambda v, d=1: None if v is None else round(v, d)
    rows = [dict(id="growth", what="Economic growth", unit="%", latest=r(now("A191RL1Q225SBEA")), economists=r((gdp["B"]/gdp["A"]-1)*100), fed=r(fed("GDPC1MD")), market=None, note="Economists: average for the year. Fed: fourth quarter on fourth quarter."),
        dict(id="unemployment", what="Unemployment", unit="%", latest=r(now("UNRATE")), economists=r(un.get("UNEMPB")), fed=r(fed("UNRATEMD")), market=None, note="Economists: average for the year. Fed: end of the year."),
        dict(id="inflation", what="Core inflation (PCE)", unit="%", latest=r(pce[max(pce)]), economists=r(L("COREPCE_Level", "COREPCEB")), fed=r(fed("JCXFEMD")), market=None, note="Both: fourth quarter on fourth quarter."),
        dict(id="funds", what="Fed funds rate", unit="%", latest=r(now("DFF"), 2), economists=r(L("TBILL_Level", "TBILLB"), 2), fed=r(fed("FEDTARMD"), 2), market=r(2*y2-y1, 2), note="Economists: 3-month Treasury bill, average for the year. Fed: end of the year. Market: the one-year rate a year from now, implied by Treasury yields."),
        dict(id="ten", what="10-year Treasury yield", unit="%", latest=r(now("DGS10"), 2), economists=r(L("TBOND_Level", "TBONDB"), 2), fed=None, market=None, note="Economists: average for the year."),
        dict(id="cpi10", what="Inflation over ten years", unit="%", latest=None, economists=r(L("CPI10_Level", "CPI10"), 2), fed=None, market=r(now("T10YIE"), 2), note="Market: implied by Treasury and inflation-protected yields.")]
    return rows, dict(year=year+1, survey=f"Q{q} {year}")
DRIVERS = [("Homebuilders", "mortgage rates", "MORTGAGE30US", -1, False), ("Producers", "the oil price", "DCOILWTICO", 1, True), ("Airlines", "the oil price", "DCOILWTICO", -1, True), ("Banks", "the yield curve", "T10Y3M", 1, False), ("Regulated", "10-year Treasury yields", "DGS10", -1, False), ("Gold", "real Treasury yields", "DFII10", -1, False), ("Copper", "the copper price", "PCOPPUSDM", 1, True), ("Software", "real Treasury yields", "DFII10", -1, False)]
def drivers(price, market):
    """Industries against the thing that usually moves them: three-month moves, less the market, compared with what the driver alone would suggest over the past ten years."""
    out = []
    for ind, name, s, sign, pct in DRIVERS:
        y = month_end(load(s)); p = price[ind]; pts = []
        for m in sorted(p):
            if all(k in z for k in (m, m-3) for z in (p, y, market)): pts.append((m, math.log(y[m]/y[m-3])*100 if pct else y[m]-y[m-3], (p[m]/p[m-3]-market[m]/market[m-3])*100))
        pts = pts[-120:]; n = len(pts)
        if n < 60: continue
        mx, my = sum(a for _, a, _ in pts)/n, sum(b for *_, b in pts)/n; sxx = sum((a-mx)**2 for _, a, _ in pts); beta = sum((a-mx)*(b-my) for _, a, b in pts)/sxx; res = [b-my-beta*(a-mx) for _, a, b in pts]
        syy = sum((b-my)**2 for *_, b in pts); out.append(dict(id=ind, driver=name, driver_move=round((math.exp(pts[-1][1]/100)-1)*100 if pct else pts[-1][1], 1 if pct else 2), driver_unit="%" if pct else "pts", moved=round(pts[-1][2], 1), expected=round(pts[-1][2]-res[-1], 1), surprise=round(res[-1]/st.pstdev(res), 1), explains=round(100*beta*beta*sxx/syy), usual=beta*sign > 0, as_of=iso(pts[-1][0])))
    return out

def next_report(rep):
    """When a company is likely to report next: the same quarter last year, moved on 52 weeks."""
    if len(rep) < 4: return None
    e = D(rep[3])+dt.timedelta(days=364)
    if (e-D(rep[0])).days < 70: e = D(rep[0])+dt.timedelta(days=91)
    return (e if e >= TODAY else TODAY+dt.timedelta(days=1)).isoformat()

def build():
    px = {s: load(s) for s in PRICE_IDS}; price = {n: month_end(px[fid(c)]) for n, (_, c, _) in INDUSTRIES.items()}; market = month_end(px[MARKET])
    k = min(market); sh = {mi(r["Date"]): float(r["SP500"]) for r in csv.DictReader(open(R / "shiller.csv")) if r["SP500"]}; market.update({m: v*market[k]/sh[k] for m, v in sh.items() if m < k and m >= mi("2003-01")})
    F = json.load(open(R / "companies.json")); mk = moves(px[MARKET]); old = lambda e: (TODAY-D(e)).days > 150
    groups = collections.defaultdict(dict)
    for c in COMPANIES: groups[c["industry"]][c["ticker"]] = F[c["ticker"]]["data"]; groups["sector:"+c["sector"]][c["ticker"]] = F[c["ticker"]]["data"]
    biz = {n: business(rs) for n, rs in groups.items()}; close = {n: p for n, p in price.items() if INDUSTRIES[n][2]}
    ev = evidence(close, {n: b for n, b in biz.items() if n in close}, market)
    def summary(n, p, x, b):
        m = max(p); s, before = place(p, m), place(p, m-1); mv = moves(x); r = dict(stage=s, stage_before=before, changed=s != before, phase=(phase(p, m) or (None, None))[0], pull=(phase(p, m) or (None, None))[1], phase_before=(phase(p, m-3) or (None, None))[0], **mv, vs_market_3m=round(mv["m3"]-mk["m3"], 1), vs_market_12m=None if mv["m12"] is None else round(mv["m12"]-mk["m12"], 1))
        c = max((q for q in b if b[q]["n"] >= max(1, .6*len(groups[n]))), default=None) if b else None; k = condition(b, c) if c else None
        g = lambda q, f: None if q not in b or b[q][f] is None else round(100*b[q][f], 1)
        r.update(business=k["state"] if k else None, margin_rank=round(100*k["rank"]) if k else None, growth=g(c, "growth") if c else None, growth_before=g(c-2, "growth") if c else None, margin=g(c, "margin") if c else None, margin_year_ago=g(c-4, "margin") if c else None, stock_growth=g(c, "stock") if c else None, quarter=f"Q{c%4+1} {c//4}" if c else None)
        return r
    sectors = [dict(id=i, name=n, etf=ETF.get(i), **summary("sector:"+i, month_end(px[fid(c)]), px[fid(c)], biz["sector:"+i])) for i, (n, c) in SECTORS.items()]
    industries = [dict(id=n, name=n, sector=s, own_index=bool(ok), **summary(n, price[n], px[fid(c)], biz.get(n, {}))) for n, (s, c, ok) in INDUSTRIES.items()]
    # relative rotation: strength against the market, and whether that strength is growing
    rot = []
    for i, (n, c) in SECTORS.items():
        p = month_end(px[fid(c)]); rs = {m: p[m]/market[m] for m in p if m in market}; ratio = {m: 100*v/(sum(rs[m-j] for j in range(10))/10)-100 for m, v in rs.items() if all(m-j in rs for j in range(10))}
        calm = {m: (ratio[m]+ratio[m-1]+ratio[m-2])/3 for m in ratio if m-1 in ratio and m-2 in ratio}      # three-month averages, so one odd month doesn't swing a sector across the map
        for j in range(4, -1, -1):
            m = max(calm)-j; rot.append(dict(id=i, name=n, step=4-j, month=iso(m), strength=round(calm[m], 2), momentum=round(calm[m]-calm[m-3], 2)))
    comp = []
    for c in COMPANIES:
        f = F[c["ticker"]]; r = f["data"]; rv = r["revenue"]; e = max(rv, default=None)
        if not e: continue
        pr, basis = profit(r); b = business({c["ticker"]: r}); q = quarter_no(e); k = condition(b, q); g = [b.get(q-j, {}).get("growth") for j in range(4, -1, -1)]
        mar = lambda d: None if d not in pr or not rv.get(d) else 100*pr[d]/rv[d]; ye = min((d for d in rv if 350 <= (D(e)-D(d)).days <= 380), default=None); inv = r["inventory"]; iv, iy = inv.get(e), inv.get(ye)
        ttm = lambda x: sum(list(x.values())[-4:]) if len(x) >= 4 else None; cap, prev = ttm(r["capex"]), sum(list(r["capex"].values())[-8:-4]) if len(r["capex"]) >= 8 else None
        comp.append(dict(id=c["ticker"], name=c["name"], sector=c["sector"], industry=c["industry"], quarter_end=e, late=old(e), revenue=rv[e], growth=None if g[-1] is None else round(100*g[-1], 1), trend=[None if v is None else round(100*v, 1) for v in g],
            margin=None if mar(e) is None else round(mar(e), 1), margin_year_ago=None if not ye or mar(ye) is None else round(mar(ye), 1), margin_basis=basis, margin_rank=round(100*k["rank"]) if k else None, business=k["state"] if k else None,
            stock_growth=round((iv/iy-1)*100) if iv and iy and iv > .02*rv[e] else None, capex_12m=cap, capex_growth=round((cap/prev-1)*100) if cap and prev else None, reported=f["reports"][0] if f["reports"] else None, next_report=next_report(f["reports"])))
    opt = options(); fc, about = forecasts(); drv = drivers(price, market); by = {r["stage"]: r for r in ev}
    gaps = find_gaps(sectors, industries, comp, opt, fc, drv, by, about, after_gaps())
    hist = {f"x_{i}": px[fid(c)] for i, (_, c) in SECTORS.items()} | {f"x_{n}": px[fid(c)] for n, (_, c, _) in INDUSTRIES.items()} | {"x_market": px[MARKET]} | {f"v_{r['id']}": load(r["id"]) for r in opt}
    bh = {}
    for n in list(INDUSTRIES)+["sector:"+i for i in SECTORS]:
        if n in biz:
            q = [c for c in sorted(biz[n]) if biz[n][c]["n"] >= max(1, .5*len(groups[n]))][-44:]; bh["g_"+n] = [(iso(c*3), round(100*biz[n][c]["growth"], 1)) for c in q]; bh["m_"+n+"_margin"] = [(iso(c*3), round(100*biz[n][c]["margin"], 1)) for c in q if biz[n][c]["margin"] is not None]
    info = [dict(id="now", market_3m=mk["m3"], market_12m=mk["m12"], prices_to=mk["as_of"], forecast_year=about["year"], survey=about["survey"], companies=len(comp), industries=len(industries))]
    return dict(corp=info, sectors=sectors, industries=industries, companies=comp, rotation=rot, stage_record=ev, options=opt, forecasts=fc, linked=drv, gaps=gaps), hist, bh

def find_gaps(sectors, industries, comp, opt, fc, drv, by, about, calm):
    """Places where two things that usually agree do not. Each names what would settle it."""
    out = []; name = {i: n for i, (n, _) in SECTORS.items()}
    def add(kind, page, weight, title, detail): out.append(dict(id=f"g{len(out)+1}", kind=kind, page=page, weight=round(weight, 1), title=title, detail=detail, source="Rule"))
    peak, slow, rec = by.get("Peak profits"), by.get("Peak profits, growth slowing"), by.get("Recovering")
    for r in industries:
        if r["growth"] is None or r["business"] is None: continue
        n = r["name"]; pg = r["sector"]; own = r["own_index"]
        if own and r["off_high"] <= -25 and r["growth"] >= 15 and (r["margin_rank"] or 0) >= 70:
            add("disagree", pg, 6+abs(r["off_high"])/10, f"{n}: record business, falling shares", f"Sales are up {r['growth']:.0f}% on a year ago with margins near the top of their range, but the shares are {abs(r['off_high']):.0f}% below their high. Either investors see a drop in profits that hasn’t shown up yet, or the fall has gone too far. Orders and guidance in the next reports will settle it.")
        elif r["business"] == "Peak profits" and r["stage"] in ("Hot", "Turning down"):
            q = slow if r["growth"] < (r["growth_before"] or 0)-2 and slow else peak; add("risk", pg, 5+(r["stage"] == "Turning down"), f"{n}: profits near a peak", f"Margins of {r['margin']:.0f}% are near the top of their range and the shares are {'far above their usual level' if r['stage'] == 'Hot' else 'starting to turn down'}. Industries in this position beat the market over the next year {q['beat'] if q else '--'}% of the time.")
        if r["business"] == "Recovering":
            add("opportunity", pg, 5, f"{n}: profits low, {'growth picking up' if r['growth'] > 0 else 'decline easing'}", f"Margins of {r['margin']:.0f}% are near the bottom of their range, but {'sales growth improved' if r['growth'] > 0 else 'sales are shrinking more slowly'}, from {r['growth_before']:.0f}% to {r['growth']:.0f}% in two quarters. Industries like this beat the market over the next year {rec['beat'] if rec else '--'}% of the time.")
        if r["stage"] in ("Rising", "Hot") and own and (r["m12"] or 0) >= 10 and r["business"] in ("Weakening", "Depressed"):
            add("disagree", pg, 5, f"{n}: shares rising, business weakening", f"The shares are up {r['m12'] or 0:.0f}% in a year, but {'margins of %.0f%% are near the bottom of their range' % r['margin'] if r['business'] == 'Depressed' else 'sales growth slowed from %.0f%% to %.0f%% in two quarters and margins are lower than a year ago' % (r['growth_before'], r['growth'])}. Investors are paying for a recovery that results don’t show yet.")
        if own and r["changed"] and r["stage"] in ("Turning up", "Turning down"): add("turning", pg, 3.5, f"{n}: shares {r['stage'].lower()}", f"The index crossed {'above' if r['stage'] == 'Turning up' else 'below'} its ten-month average this month, after being “{r['stage_before'].lower()}” last month. A first crossing is often a false start, so look for a second month.")
    piled = 0
    for r in sorted(comp, key=lambda r: (r["growth"] or 0)-(r["stock_growth"] or 0)):
        if piled < 4 and r["sector"] in ("tech", "disc", "staples", "ind", "materials") and r["stock_growth"] is not None and r["growth"] is not None and r["stock_growth"]-r["growth"] >= 25 and r["stock_growth"] > 25 and r["revenue"] > 3e9:
            piled += 1; add("risk", r["sector"], 3+min(2, (r["stock_growth"]-r["growth"])/40), f"{r['name']}: inventory growing faster than sales", f"Inventory is up {r['stock_growth']}% on a year ago and sales are up {r['growth']:.0f}%. That can mean building stock for orders already won, or goods that aren’t selling. Management’s comments on orders will tell you which.")
    tame = [r for r in opt if r["gap"] is not None and r["gap"] <= -5]
    if tame:
        w = min((r for r in tame if r["name"] in ("S&P 500", "Nasdaq-100")), key=lambda r: r["gap"], default=tame[0])
        add("disagree", "companies", 5.5, "Options expect a calmer market than the last three months", f"{w['name']} options price swings of {w['implied']:.0f}% a year. The actual swings over three months were {w['actual_3m']:.0f}%. After gaps like this the next month was indeed calmer {calm['calmer']}% of the time since 2001, but the worst tenth of months lost {abs(calm['bad'])}% or more, against {abs(calm['usual_bad'])}% usually.")
    for r in opt:
        if r["gap"] is not None and r["rank"] >= 60 and r["gap"] >= 8: add("disagree", "companies", 4, f"{r['name']}: options expect trouble", f"Options price swings of {r['implied']:.0f}% a year, against {r['actual_3m']:.0f}% in the past three months. Someone is paying up for protection.")
    f = {r["id"]: r for r in fc}; x = f["funds"]
    if x["market"] and x["fed"] and abs(x["market"]-x["fed"]) >= .3: add("disagree", "companies", 6.5, "No agreement on where interest rates are going", f"Treasury yields imply short-term rates near {x['market']:.1f}% a year from now. Fed officials project {x['fed']:.1f}% for the end of {about['year']}, and economists expect about {x['economists']:.1f}% on average. The rate is {x['latest']:.1f}% now. Whoever is wrong will move bonds, banks and growth stocks.")
    y = f["ten"]
    if y["latest"] and y["economists"] and abs(y["latest"]-y["economists"]) >= .35: add("disagree", "companies", 4.5, f"10-year yield is {'above' if y['latest'] > y['economists'] else 'below'} what economists expect", f"It is {y['latest']:.2f}% now. Economists expect it to average {y['economists']:.2f}% in {about['year']}. {'If they are right, bonds, utilities and property have room to recover.' if y['latest'] > y['economists'] else 'If they are right, bonds and rate-sensitive shares have further to fall.'}")
    for r in drv:
        if abs(r["surprise"]) >= 1.6 and r["explains"] >= 8 and r["usual"]:
            i = INDUSTRIES[r["id"]][0]; add("disagree", i, 3+abs(r["surprise"]), f"{r['id']} {'weaker' if r['surprise'] < 0 else 'stronger'} than {r['driver']} would suggest", f"Against the market, the shares moved {r['moved']:+.0f}% in three months. The move in {r['driver']} would usually go with about {r['expected']:+.0f}%. Something else is driving them, or they are due to catch up.")
    return sorted(out, key=lambda g: -g["weight"])
