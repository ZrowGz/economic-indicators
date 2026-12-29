"""Turns the downloads in raw/ into out/tables.json and out/history.json, which the page reads, and out/facts.json for the commentary."""
import csv, json, re, bisect, datetime as dt
import risk, corp, trends, spx, stress as plumbing, realestate, methods, ideas as tradeideas
from series import ROOT, R, O, TODAY, load, mi, iso, NOW
O.mkdir(exist_ok=True)
MAX_AGE = dict(D=14, W=21, M=165, Q=270)   # days since the reading's own date before it is flagged as late

def yago(d): return f"{int(d[:4])-1}{d[4:]}"
def yoy(s):
    x = dict(load(s))   # a month with no reading a year earlier (or none itself) is left out, not guessed
    return [(d, (x[d]/x[yago(d)]-1)*100) for d in sorted(x) if yago(d) in x]
def scale(x, k): return [(d, v*k) for d, v in x]
def diff(x): return [(b[0], b[1]-a[1]) for a, b in zip(x, x[1:])]
def ratio(a, b):
    b = dict(load(b)); return [(d, v/b[d]) for d, v in load(a) if d in b]
def avg(x, n): return sum(v for _, v in x[-n:])/n

# id, group, name, unit, decimals, frequency, source series, {line name: rows}
S = {}
def add(id, group, name, unit, dec, freq, src, **lines): S[id] = dict(group=group, name=name, unit=unit, dec=dec, freq=freq, src=src, lines=lines)
G = ["Growth", "Inflation", "Labor market", "Households and housing", "Fed and interest rates", "Credit and markets", "World"]
add("gdp", G[0], "Real GDP growth", "%", 1, "Q", "A191RL1Q225SBEA", gdp=load("A191RL1Q225SBEA"))
add("gdpnow", G[0], "GDPNow estimate", "%", 1, "Q", "GDPNOW", gdpnow=load("GDPNOW"))
add("cfnai", G[0], "National activity index", "", 2, "M", "CFNAIMA3", cfnai=load("CFNAIMA3"))
add("indpro", G[0], "Industrial production", "%", 1, "M", "INDPRO", indpro=yoy("INDPRO"))
add("retail", G[0], "Real retail sales", "%", 1, "M", "RRSFS", retail=yoy("RRSFS"))
add("philly", G[0], "Philadelphia factory survey", "", 1, "M", "GACDFSA066MSFRBPHI", philly=load("GACDFSA066MSFRBPHI"))
add("capex", G[0], "Core capital goods orders", "%", 1, "M", "NEWORDER", capex=yoy("NEWORDER"))
add("cpi", G[1], "Consumer prices (CPI)", "%", 1, "M", "CPIAUCNS CPILFENS", cpi=yoy("CPIAUCNS"), cpi_core=yoy("CPILFENS"))
add("pce", G[1], "Core PCE prices", "%", 1, "M", "PCEPILFE PCEPI", pce_core=yoy("PCEPILFE"), pce=yoy("PCEPI"))
add("ppi", G[1], "Producer prices (PPI)", "%", 1, "M", "PPIFIS", ppi=yoy("PPIFIS"))
add("oil", G[1], "Oil (WTI crude)", "$", 0, "D", "DCOILWTICO", oil=load("DCOILWTICO"))
add("breakeven", G[1], "10-year expected inflation", "%", 2, "D", "T10YIE", breakeven=load("T10YIE"))
add("payrolls", G[2], "Payroll change", "k", 0, "M", "PAYEMS", payrolls=diff(load("PAYEMS")))
add("unrate", G[2], "Unemployment rate", "%", 1, "M", "UNRATE", unrate=load("UNRATE"))
add("claims", G[2], "Initial jobless claims", "k", 0, "W", "ICSA", claims=scale(load("ICSA"), .001))
add("openings", G[2], "Job openings per unemployed", "", 2, "M", "JTSJOL UNEMPLOY", openings=ratio("JTSJOL", "UNEMPLOY"))
add("wages", G[2], "Average hourly earnings", "%", 1, "M", "CES0500000003 CPIAUCNS", wages=yoy("CES0500000003"), wages_cpi=yoy("CPIAUCNS"))
add("sahm", G[2], "Sahm recession indicator", "", 2, "M", "SAHMREALTIME", sahm=load("SAHMREALTIME"))
add("sentiment", G[3], "Consumer sentiment", "", 1, "M", "UMCSENT", sentiment=load("UMCSENT"))
add("income", G[3], "Real income", "%", 1, "M", "W875RX1", income=yoy("W875RX1"))
add("spending", G[3], "Real consumer spending", "%", 1, "M", "DPCERA3M086SBEA", spending=yoy("DPCERA3M086SBEA"))
add("saving", G[3], "Personal saving rate", "%", 1, "M", "PSAVERT", saving=load("PSAVERT"))
add("cards", G[3], "Credit card delinquency", "%", 2, "Q", "DRCCLACBS", cards=load("DRCCLACBS"))
add("mortgage", G[3], "30-year mortgage rate", "%", 2, "W", "MORTGAGE30US", mortgage=load("MORTGAGE30US"))
add("starts", G[3], "Housing starts", "k", 0, "M", "HOUST PERMIT", starts=load("HOUST"), permits=load("PERMIT"))
add("newhomes", G[3], "New home sales", "k", 0, "M", "HSN1F", newhomes=load("HSN1F"))
add("homes", G[3], "Home prices", "%", 1, "M", "CSUSHPINSA", homes=yoy("CSUSHPINSA"))
add("fed", G[4], "Fed funds target (upper)", "%", 2, "D", "DFEDTARU", fed=load("DFEDTARU"))
add("y10", G[4], "10-year Treasury yield", "%", 2, "D", "DGS10 DGS2", y10=load("DGS10"), y2=load("DGS2"))
add("curve", G[4], "Yield curve (10y minus 2y)", "pts", 2, "D", "T10Y2Y", curve=load("T10Y2Y"))
add("curve3m", G[4], "Yield curve (10y minus 3m)", "pts", 2, "D", "T10Y3M", curve3m=load("T10Y3M"))
add("real10", G[4], "10-year real yield", "%", 2, "D", "DFII10", real10=load("DFII10"))
add("fedbs", G[4], "Fed balance sheet change", "$B", 0, "W", "WALCL", fedbs=[(b[0], (b[1]-a[1])/1000) for a, b in zip(load("WALCL"), load("WALCL")[13:])])
add("m2", G[4], "Money supply (M2)", "%", 1, "M", "M2SL", m2=yoy("M2SL"))
add("hy", G[5], "High-yield credit spread", "pts", 2, "D", "BAMLH0A0HYM2", hy=load("BAMLH0A0HYM2"))
add("nfci", G[5], "Financial conditions index", "", 2, "W", "NFCI", nfci=load("NFCI"))
add("sloos", G[5], "Banks tightening loan standards", "%", 1, "Q", "DRTSCILM", sloos=load("DRTSCILM"))
add("vix", G[5], "Expected volatility (VIX)", "", 1, "D", "VIXCLS", vix=load("VIXCLS"))
add("spx", G[5], "S&P 500", "", 0, "D", "SP500", spx=load("SP500"))
add("dollar", G[5], "Broad dollar index", "", 1, "D", "DTWEXBGS", dollar=load("DTWEXBGS"))
add("copper", G[6], "Copper price", "$/t", 0, "M", "PCOPPUSDM", copper=load("PCOPPUSDM"))
add("yen", G[6], "Yen per dollar", "", 1, "D", "DEXJPUS", yen=load("DEXJPUS"))
add("ecb", G[6], "ECB deposit rate", "%", 2, "D", "ECBDFR", ecb=load("ECBDFR"))
us = {}                      # US monthly average, to match the monthly foreign yields
for d, v in load("DGS10"): us.setdefault(d[:7]+"-01", []).append(v)
last_month = load("IRLTLT01DEM156N")[-1][0]
gy = dict(g_us=[(d, sum(v)/len(v)) for d, v in sorted(us.items()) if d <= last_month],
          g_uk=load("IRLTLT01GBM156N"), g_ca=load("IRLTLT01CAM156N"), g_de=load("IRLTLT01DEM156N"), g_jp=load("IRLTLT01JPM156N"))

# How each reading is judged. b = the number judged; Calm if ok(b), Stress if bad(b), otherwise Watch.
lo = lambda a, b: (lambda x: x >= a, lambda x: x < b)      # low is bad
hi = lambda a, b: (lambda x: x <= a, lambda x: x > b)      # high is bad
band = lambda a, b, c, d: (lambda x: a <= x <= b, lambda x: x < c or x > d)
V = lambda i: list(S[i]["lines"].values())[0]
def yr(i):
    x = V(i); return (x[-1][1]/at(x, yago(x[-1][0]))[1]-1)*100
def at(x, d): return x[max(0, bisect.bisect_right([a for a, _ in x], d)-1)]
last = lambda i: V(i)[-1][1]
spx_draw = (last("spx")/max(v for _, v in V("spx"))-1)*100
realwage = last("wages")-S["wages"]["lines"]["wages_cpi"][-1][1]
RULE = {  # id: (number judged, (ok, bad), basis text, calm words, stress words)
 "gdp": (last("gdp"), lo(1.5, 0), "", "1.5% or more", "below 0%"),
 "gdpnow": (last("gdpnow"), lo(1.5, 0), "", "1.5% or more", "below 0%"),
 "cfnai": (last("cfnai"), lo(-.35, -.7), "", "-0.35 or more", "below -0.70 (Chicago Fed recession marker)"),
 "indpro": (last("indpro"), lo(1, -1), "", "1% or more", "below -1%"),
 "retail": (last("retail"), lo(1, -1), "", "1% or more", "below -1%"),
 "philly": (avg(V("philly"), 3), lo(0, -10), f"3-month average {avg(V('philly'), 3):+.1f}", "3-month average 0 or more", "below -10"),
 "capex": (last("capex"), lo(3, -3), "", "3% or more", "below -3%"),
 "cpi": (last("cpi"), hi(2.5, 3.5), "", "2.5% or less", "above 3.5%"),
 "pce": (last("pce"), hi(2.5, 3.5), "", "2.5% or less", "above 3.5%"),
 "ppi": (last("ppi"), hi(3, 5), "", "3% or less", "above 5%"),
 "oil": (yr("oil"), hi(15, 40), f"{yr('oil'):+.0f}% in a year", "up 15% or less in a year", "up more than 40%"),
 "breakeven": (last("breakeven"), band(1.8, 2.5, 1.25, 3), "", "1.8% to 2.5%", "below 1.25% or above 3%"),
 "payrolls": (avg(V("payrolls"), 3), lo(50, 0), f"3-month average {avg(V('payrolls'),3):+.0f}k", "3-month average 50k or more", "below 0"),
 "unrate": (last("unrate"), hi(4.5, 5.5), "", "4.5% or less", "above 5.5%"),
 "claims": (avg(V("claims"), 4), hi(250, 300), f"4-week average {avg(V('claims'),4):.0f}k", "4-week average 250k or less", "above 300k"),
 "openings": (last("openings"), band(.9, 1.5, .7, 1.9), "", "0.9 to 1.5", "below 0.7 or above 1.9"),
 "wages": (realwage, lo(.5, -1), f"{realwage:+.1f} pts against CPI", "0.5 pts or more above CPI", "more than 1 pt below CPI"),
 "sahm": (last("sahm"), (lambda x: x < .3, lambda x: x >= .5), "", "below 0.30", "0.50 or more (the Sahm rule)"),
 "sentiment": (last("sentiment"), lo(80, 60), "", "80 or more", "below 60"),
 "income": (last("income"), lo(1.5, 0), "", "1.5% or more", "below 0%"),
 "spending": (last("spending"), lo(1.5, 0), "", "1.5% or more", "below 0%"),
 "saving": (last("saving"), lo(5.5, 3.5), "", "5.5% or more", "below 3.5%"),
 "cards": (last("cards"), hi(3, 4), "", "3% or less", "above 4%"),
 "mortgage": (last("mortgage"), hi(5.5, 7), "", "5.5% or less", "above 7%"),
 "starts": (last("starts"), lo(1400, 1100), "", "1,400k or more", "below 1,100k"),
 "newhomes": (last("newhomes"), lo(600, 450), "", "600k or more", "below 450k"),
 "homes": (last("homes"), band(0, 6, -3, 12), "", "0% to 6%", "below -3% or above 12%"),
 "fed": (last("fed"), hi(3.5, 5), "", "3.5% or less", "above 5%"),
 "y10": (last("y10"), hi(4.25, 5), "", "4.25% or less", "above 5%"),
 "curve": (last("curve"), lo(.25, 0), "", "0.25 pts or more", "below 0 (inverted)"),
 "curve3m": (last("curve3m"), lo(.25, 0), "", "0.25 pts or more", "below 0 (inverted)"),
 "real10": (last("real10"), hi(2, 2.5), "", "2% or less", "above 2.5%"),
 "fedbs": (last("fedbs"), lo(-75, -250), "", "shrinking by less than $75B", "shrinking by more than $250B"),
 "m2": (last("m2"), band(2, 7, 0, 10), "", "2% to 7%", "below 0% or above 10%"),
 "hy": (last("hy"), hi(4, 6), "", "4 pts or less", "above 6 pts"),
 "nfci": (last("nfci"), hi(-.2, 0), "", "-0.20 or less", "above 0 (tighter than average)"),
 "sloos": (last("sloos"), hi(10, 30), "", "10% or less", "above 30%"),
 "vix": (last("vix"), hi(20, 30), "", "20 or less", "above 30"),
 "spx": (spx_draw, lo(-5, -20), f"{spx_draw:+.1f}% from its high", "within 5% of its high", "down more than 20%"),
 "dollar": (yr("dollar"), band(-5, 5, -10, 10), f"{yr('dollar'):+.1f}% in a year", "within 5% of a year ago", "more than 10% either way"),
 "copper": (yr("copper"), lo(0, -15), f"{yr('copper'):+.0f}% in a year", "flat or up in a year", "down more than 15%"),
 "yen": (last("yen"), hi(150, 160), "", "150 or less", "above 160"),
 "ecb": (last("ecb"), hi(2.5, 3.5), "", "2.5% or less", "above 3.5%"),
}
PRICES = {"spx", "oil", "copper", "dollar", "yen", "newhomes", "ecb", "fedbs", "y10", "real10", "m2", "mortgage", "fed", "claims"}            # levels that drift over decades, so an average before recessions means little
DRIVER = dict(claims="claims", unrate="sahm", payrolls="pay", cfnai="cfnai", philly="philly", capex="orders", indpro="ip", income="income", spending="spend", sentiment="sent", starts="permits",
    newhomes="newhome", fed="fed", curve3m="curve", nfci="nfci", sloos="sloos", spx="stocks", oil="oil", cpi="cpi", hy="baa")  # which card shows which part of the risk score
tables, rhist, rweekly, extra = risk.build(); ctables, chist, cbars = corp.build(); drivers = {r["id"]: r for r in tables["drivers"]}
def around_recessions(x):
    m = {}
    for d, v in x: m.setdefault(mi(d), []).append(v)
    m = {k: sum(v)/len(v) for k, v in m.items()}; pre = [[m[s-j] for j in range(1, 7) if s-j in m] for s in risk.STARTS]; pre = [sum(p)/len(p) for p in pre if p]
    return sum(pre)/len(pre) if len(pre) >= 3 else None
latest = []
for i, s in S.items():
    x = V(i); d, v = x[-1]; b, (ok, bad), basis, calm, stress = RULE[i]
    if s["freq"] in "DW":
        t = dt.date.fromisoformat(d); prev = at(x, (t-dt.timedelta(days=30)).isoformat())
    else: prev = x[-2]
    since = [q for q in x if q[0] >= "2006"]
    k = 1000 if s["unit"] == "k" else 1          # series kept in thousands are written out in full, and shown as 181k
    f = lambda q: round(q, s["dec"])*k + 0.0
    second = list(s["lines"].values())[1][-1][1] if len(s["lines"]) > 1 else None
    b = round(b, 2)
    latest.append(dict(id=i, group=s["group"], indicator=s["name"], unit=s["unit"], latest=f(v), previous=f(prev[1]),
        year_ago=f(at(x, yago(d))[1]), signal="Calm" if ok(b) else "Stress" if bad(b) else "Watch", basis=basis,
        second=None if second is None else f(second), high_1y=f(max(q for e, q in x if e >= yago(d))),
        pct_rank=round(100*sum(q < v for _, q in since)/len(since)), rank_since=since[0][0][:4], as_of=d, freq=s["freq"],
        decimals=s["dec"], calm_if=calm, stress_if=stress, fred_series=s["src"],
        before_recessions=None if i in PRICES or (a := around_recessions(x)) is None else f(a), risk_weight=drivers[DRIVER[i]]["weight"] if i in DRIVER else None, risk_color=drivers[DRIVER[i]]["color"] if i in DRIVER else None,
        late=(TODAY-dt.date.fromisoformat(d)).days > MAX_AGE[s["freq"]]))
# Chart history. Monthly and quarterly series are a first month and a list of values; the rest list the days between readings.
hist = []
def push(k, x, times=1):
    ms = [mi(d) for d, _ in x]; step = min((b-a for a, b in zip(ms, ms[1:])), default=1)
    if all(d.endswith("-01") for d, _ in x) and step >= 1:
        step = 3 if all((m-ms[0]) % 3 == 0 for m in ms) else 1; v = dict(zip(ms, (round(q*times, 3) for _, q in x)))
        hist.append(dict(s=k, step=step, m0=ms[0], v=[v.get(m) for m in range(ms[0], ms[-1]+1, step)]))
    else:
        t = [dt.date.fromisoformat(d).toordinal() for d, _ in x]; hist.append(dict(s=k, t0=(dt.date.fromordinal(t[0])-dt.date(1970, 1, 1)).days, dt=[b-a for a, b in zip(t, t[1:])], v=[round(q*times, 3) for _, q in x]))
def thin(x):
    """Month-end readings before 2006 and week-end readings since, to keep the file small."""
    w = {}
    for d, v in x: w[d[:7] if d < "2006" else dt.date.fromisoformat(d).isocalendar()[:2]] = (d, v)
    return sorted(w.values())
for s in S.values():
    for k, x in s["lines"].items(): x = [q for q in x if q[0] >= "1967"]; push(k, thin(x) if s["freq"] in "DW" else x, 1000 if s["unit"] == "k" else 1)
for k, x in gy.items(): push(k, [q for q in x if q[0] >= "1967"])
push("rec", [q for q in load("USREC") if q[0] >= "1966"])
# The Treasury yield curve over time: every maturity from one month to thirty years, and the gaps between a short and a long one. Month-ends before 2006, week-ends since.
YC = dict(zip("1mo 3mo 6mo 1y 2y 3y 5y 7y 10y 20y 30y".split(), "DGS1MO DGS3MO DGS6MO DGS1 DGS2 DGS3 DGS5 DGS7 DGS10 DGS20 DGS30".split())); yc = {k: dict(load(s)) for k, s in YC.items()}
ycdays = [d for d, _ in thin([q for q in load("DGS10") if q[0] >= "1976-06"])]                     # one set of dates for all, so a day's curve lines up
for k in YC: push("yc_"+k, [(d, yc[k][d]) for d in ycdays if d in yc[k]])
for a in ("3mo", "2y", "5y"):
    for b in ("10y", "30y"): push(f"ycs_{a}_{b}", [(d, round(yc[b][d]-yc[a][d], 2)) for d in ycdays if d in yc[a] and d in yc[b]])
for k, x in rhist.items(): push(k, [(iso(m), v) for m, v in sorted(x.items())])
push("m_weekly", thin(sorted(rweekly.items())))
recent = (TODAY-dt.timedelta(days=1150)).isoformat()                                     # weekly for the last three years, month-ends before
for k, x in chist.items():
    w = {}
    for d, v in x:
        if d >= "2004": w[d[:7] if d < recent else dt.date.fromisoformat(d).isocalendar()[:2]] = (d, v)
    push(k, sorted(w.values()))
for k, x in cbars.items(): push(k, x)



names = dict(USA="United States", CHN="China", EMU="Euro area", DEU="Germany", JPN="Japan", IND="India", GBR="United Kingdom", FRA="France", BRA="Brazil", WLD="World")
WB = {}; updated = ""
for code, col in (("NY.GDP.MKTP.KD.ZG", "growth"), ("FP.CPI.TOTL.ZG", "inflation"), ("SL.UEM.TOTL.ZS", "unemployment")):
    top, rows = json.load(open(R / f"wb_{code}.json")); updated = max(updated, top.get("lastupdated", ""))
    for r in rows: WB[r["countryiso3code"], col, int(r["date"])] = r["value"]
Y = max(y for (c, col, y), v in WB.items() if c == "USA" and col == "growth" and v is not None)   # last full year with US growth
def cell(c, col, y):
    v = WB.get((c, col, y)); return None if v is None else round(v, 1) + 0.0
world = [dict(economy=n, **{f"{col}_{y}": cell(c, col, y) for col in ("growth", "inflation", "unemployment") for y in (Y-1, Y)}) for c, n in names.items()]
proj = [(d, v) for d, v in load("FEDTARMD") if int(d[:4]) > TODAY.year] or load("FEDTARMD")[-1:]
fedproj = [dict(horizon="Next", year=int(proj[0][0][:4]), median=proj[0][1]), dict(horizon="Longer run", year=None, median=load("FEDTARMDLR")[-1][1])]
cal = [r for r in csv.DictReader(open(ROOT / "data/calendar.csv")) if r["date"] >= TODAY.isoformat()][:4]

# Plain facts the commentary's rules need beyond the latest table
def ago(i, days): return at(V(i), (dt.date.fromisoformat(V(i)[-1][0])-dt.timedelta(days=days)).isoformat())[1]
fed = V("fed"); moves = [(b[0], b[1]-a[1]) for a, b in zip(fed, fed[1:]) if a[1] != b[1]]
y10 = V("y10"); before = [d for d, v in y10 if v >= y10[-1][1] and d < yago(y10[-1][0])]
facts = dict(built=TODAY.isoformat(), wb_year=Y, payroll_3m=avg(V("payrolls"), 3), real_wage=realwage, spx_draw=spx_draw,
    oil_yoy=yr("oil"), dollar_yoy=yr("dollar"), copper_yoy=yr("copper"), fed_change_6m=last("fed")-ago("fed", 182), fed_last_move=moves[-1],
    y10_change_1y=last("y10")-ago("y10", 365), pce_change_6m=last("pce")-V("pce")[-7][1], ecb_change_1y=last("ecb")-ago("ecb", 365),
    y10_last_as_high=before[-1] if before else None, yields_change_1y={k: x[-1][1]-x[-13][1] for k, x in gy.items()},
    risk=tables["risk"][0], drivers=[{k: r[k] for k in ("id", "indicator", "color", "points", "points_change", "weight")} for r in tables["drivers"]], models=[{k: r[k] for k in ("id", "model", "state", "stage")} for r in tables["models"]], gdp_quarters=extra["quarters"],
    projection_year=fedproj[0]["year"], us_inflation_missing=world[0][f"inflation_{Y}"] is None)
# Written notes (data/notes), kept current by Claude: reads, reasons, events and flags, each with its source
NOTES = ROOT / "data/notes"; nameof = {c["ticker"]: c["name"] for c in corp.COMPANIES}; secof = {c["ticker"]: c["sector"] for c in corp.COMPANIES}
def link(srcs, i):
    i = i[0] if isinstance(i, list) and i else i
    return srcs[i]["url"] if isinstance(i, int) and 0 <= i < len(srcs) and str(srcs[i].get("url", "")).startswith("http") else None
def typeset(x):                                                                           # curly quotes, like the rest of the page; web addresses stay as they are
    if isinstance(x, dict): return {k: v if k in ("url", "src", "ticker", "date") else typeset(v) for k, v in x.items()}
    if isinstance(x, list): return [typeset(v) for v in x]
    return re.sub(r'(^|[\s(\[])"', r"\1“", x).replace('"', "”").replace("'", "’") if isinstance(x, str) else x
def who(e):                                                                               # companies outside the 101 tracked ones are named by their event
    return nameof.get(e.get("ticker")) or (re.split(r" (?:first|second|third|fourth|fiscal|full|results|earnings|reports|Q[1-4])\b", e["title"])[0] if e["type"] == "earnings" else None)
notes, events, flags = [], [], [dict(g, url=None) for g in ctables.pop("gaps")]
for i in corp.SECTORS:
    f = NOTES / f"{i}.json"
    if not f.exists(): continue
    n = typeset(json.load(open(f))); src = n["sources"]; at = lambda xs: [dict(text=x["text"], url=link(src, x.get("src"))) for x in xs]
    notes.append(dict(id=i, written=n["written"], headline=n["headline"], read=n["read"], doing=n["doing"], tailwinds=at(n["tailwinds"]), headwinds=at(n["headwinds"]), watch=at(n["watch"]), sources=src))
    for r in ctables["industries"]:
        if r["sector"] == i and r["name"] in n["cycle"]: c = n["cycle"][r["name"]]; r.update(view=c["stage"], why=c["why"], url=link(src, c.get("src")))
    for r in ctables["companies"]:
        if r["sector"] == i and r["id"] in n["companies"]: c = n["companies"][r["id"]]; r.update(line=c["line"], url=link(src, c.get("src")))
    for e in n["events"]: events.append(dict(date=e["date"], exact=bool(e.get("exact")), ticker=e.get("ticker"), name=who(e), sector=i, type=e["type"], title=e["title"], detail=e.get("detail", ""), options_move=e.get("options_move"), url=link(src, e.get("src")), origin="Checked", outcome=e.get("outcome") or None))
    for g in n["flags"]: flags.append(dict(id=f"n-{i}-{len(flags)}", kind=g["kind"], page=i, weight=g.get("weight", 7), title=g["title"], detail=g["detail"], source="Claude", url=link(src, g.get("src"))))
for r in ctables["industries"]: [r.setdefault(k, None) for k in ("view", "why", "url")]
for r in ctables["companies"]: [r.setdefault(k, None) for k in ("line", "url")]
known = {(e["ticker"], e["type"]) for e in events}; near = lambda e, r: abs((dt.date.fromisoformat(e["date"])-dt.date.fromisoformat(r["next_report"])).days) <= 25
for r in ctables["companies"]:                                                            # a written date beats an estimate; an estimate beats nothing
    mine = [e for e in events if e["ticker"] == r["id"] and e["type"] == "earnings" and e["date"] >= TODAY.isoformat()]
    if mine: r["next_report"] = min(e["date"] for e in mine); r["next_exact"] = min(mine, key=lambda e: e["date"])["exact"]
    else:
        r["next_exact"] = False
        if r["next_report"]: events.append(dict(date=r["next_report"], exact=False, ticker=r["id"], name=r["name"], sector=r["sector"], type="earnings", title=f"{r['name']} results", detail=r["industry"], options_move=None, url=None, origin="Estimate"))
for c in csv.DictReader(open(ROOT / "data/calendar.csv")): events.append(dict(date=c["date"], exact=True, ticker=None, name=None, sector="economy", type="economy", title=c["event"], detail=c["why"], options_move=None, url=None, origin="Checked", outcome=c.get("outcome") or None))
for e in events: e.setdefault("outcome", None); e["past"] = e["date"] < TODAY.isoformat()
events = sorted((e for e in events if (TODAY-dt.timedelta(days=21)).isoformat() <= e["date"] <= (TODAY+dt.timedelta(days=200)).isoformat() and not (e["past"] and e["origin"] == "Estimate")), key=lambda e: (e["date"], e["type"], e["title"]))   # the last three weeks stay, to look back on
events = [dict(id=f"e{j}", **e) for j, e in enumerate(events)]
E_ = typeset(json.load(open(NOTES / "economy.json"))) if (NOTES / "economy.json").exists() else dict(written=None, overview=dict(headline="", parts=[], watch=[]), areas={}, flags=[])
brief = [dict(id="overview", written=E_["written"], headline=E_["overview"]["headline"], parts=E_["overview"]["parts"], watch=E_["overview"]["watch"], text="")] + [dict(id=k, written=E_["written"], headline="", parts=[], watch=[], text=v) for k, v in E_["areas"].items()]
for g in E_["flags"]: flags.append(dict(id=f"n-eco-{len(flags)}", kind=g["kind"], page=g["page"], weight=g.get("weight", 7), title=g["title"], detail=g["detail"], source="Claude", url=g.get("url")))
# Flags the economy pages raise by rule
K = tables["risk"][0]; val = {r["id"]: r for r in latest}
def flag(kind, page, weight, title, detail): flags.append(dict(id=f"r{len(flags)}", kind=kind, page=page, weight=weight, title=title, detail=detail, source="Rule", url=None))
if K["level_no"] >= 2: flag("risk", "risk", 6+K["level_no"], f"Downturn risk is {K['level'].lower()}", f"The score is {K['score']} out of 100. In the 100 past months most like this one, a recession was under way or began within six months {K['chance_6m']}% of the time.")
on = [r["model"] for r in tables["models"] if r["state"] == "Signal"]
if on: flag("risk", "models", 7+min(3, len(on)/2), f"{len(on)} of 12 recession models {'is' if len(on) == 1 else 'are'} signaling", f"Signaling now: {', '.join(on)}. Five or more at once has been the point to take seriously.")
if K["state"] == "raised-down": flag("risk", "portfolio", 10, "Both portfolio keys are on", "Recession risk is raised and the market is below its trend. Since 1978 this is where stocks lost the most. The rule says move to your defensive mix.")
elif K["key_trend"] == "On": flag("turning", "portfolio", 6.5, "The market is below its trend, but recession risk is low", f"The S&P 500’s average this month is {K['trend_gap']}% below its ten-month average, and the last close is {K['close_gap']}% {'above' if K['close_above'] else 'below'} it. Falls without recession risk have usually recovered, so the two-key rule says hold.")
elif K["key_risk"] == "On": flag("risk", "portfolio", 7, "Recession risk is raised, but the market is above its trend", "One of the two portfolio keys is on. Since 1978, selling at this point cost more than it saved. Use the time to cut debt and weak holdings.")
for d in tables["drivers"]:
    if d["color"] != d["color_before"] and d["weight"] >= 2: flag("turning", "risk", 5+(d["color"] == "Red"), f"{d['indicator']} turned {d['color'].lower()}", f"It was {d['color_before'].lower()} a month ago. It makes up {d['weight']}% of the downturn risk score.")
    elif d["next_color"] == "Red" and d["gap"] is not None and d["gap"] <= .1 and d["weight"] >= 3: flag("turning", "risk", 5, f"{d['indicator']}: close to turning red", f"It makes up {d['weight']}% of the downturn risk score and is just short of the level that has made a recession at least twice as likely.")
g1, g2 = val["gdpnow"]["latest"], K["gdp_implied"]
if abs(g1-g2) >= 1.5: flag("disagree", "growth", 6, "Two growth trackers disagree", f"The Atlanta Fed’s estimate for this quarter is {g1:.1f}%, while jobs, income, spending and output so far imply about {g2:.1f}%. The gap is usually trade or inventories, which swing back. If the monthly data starts to fall toward the lower figure, take the slowdown seriously.")
said = [(g["page"], (g["title"]+g["detail"]).lower()) for g in flags if g["source"] == "Claude"]     # a written flag replaces a rule's flag on the same industry
flags = [g for g in flags if g["source"] == "Claude" or not (":" in g["title"] and any(p == g["page"] and g["title"].split(":")[0].lower() in t for p, t in said))]
# Themes: measured from filings, page views and posts (src/trends.py), with Claude's notes on each from data/notes/trends.json
TN = typeset(json.load(open(NOTES / "trends.json"))) if (NOTES / "trends.json").exists() else dict(written=None, read="", picks=[], themes={}, past={}, flags=[], sources=[])
tsrc = TN.get("sources", []); peaks = {k: dict(peak=v.get("peak"), what=v.get("what"), url=link(tsrc, v.get("src"))) for k, v in TN.get("past", {}).items()}
ttables, thist = trends.build(ctables["industries"], latest, peaks)
for k, x in thist.items(): push(k, x)
for r in ttables["themes"]:
    n = TN["themes"].get(r["id"], {}); r.update(read=n.get("read"), view=n.get("view"), confirm=n.get("confirm"), deny=n.get("deny"), plays=n.get("plays", []), watch=n.get("watch", []), pick=r["id"] in TN.get("picks", []),
        evidence=[dict(date=e.get("date", ""), text=e["text"], url=link(tsrc, e.get("src"))) for e in n.get("evidence", [])], written=TN.get("written"),
        names=[dict(name=x["name"], ticker=x.get("ticker", ""), exchange=x.get("exchange", ""), kind=x["kind"], role=x["role"], url=link(tsrc, x.get("src")), cik=x.get("cik"),     # the companies and funds in the theme; ones followed here link to their sector page
                    page="s-"+secof[x["ticker"]] if x.get("ticker") in secof and not x.get("exchange") else None) for x in n.get("names", [])])
if TN.get("read"): brief.append(dict(id="trends", written=TN["written"], headline="", parts=[], watch=[], text=TN["read"]))
for g in TN.get("flags", []): flags.append(dict(id=f"n-tr-{len(flags)}", kind=g["kind"], page="trends", weight=g.get("weight", 7), title=g["title"], detail=g["detail"], source="Claude", url=link(tsrc, g.get("src"))))
# Trade ideas: Claude's ideas, plans and ways to hold them, from data/notes/ideas.json; src/ideas.py adds the tracking, pair ratios and currency versions
IDN = typeset(json.load(open(NOTES / "ideas.json"))) if (NOTES / "ideas.json").exists() else None
itables = tradeideas.build(IDN, chist, ctables["sectors"], corp.ETF) if IDN else {}
if IDN and IDN.get("read"): brief.append(dict(id="ideas", written=IDN["written"], headline="", parts=[], watch=[], text=IDN["read"]))
# AI and cyber risk: two briefings Claude keeps in data/notes/ai.json and cyber.json. Each row has a kind (news, model, incident and so on) that says where on its page it is shown.
wtables = {}
for wid in ("ai", "cyber"):
    if not (NOTES / f"{wid}.json").exists(): continue
    W = typeset(json.load(open(NOTES / f"{wid}.json"))); ws = W.get("sources", [])
    wtables[wid] = [dict(id=f"{wid}{j}", **{k: r.get(k) for k in ("kind", "group", "date", "exact", "when", "who", "title", "detail", "said", "use", "why", "needs", "terms", "tag", "tone")},
        sources=[dict(title=ws[i]["title"], url=ws[i]["url"]) for i in r.get("src", [])]) for j, r in enumerate(W["rows"])]
    brief.append(dict(id=wid, written=W["written"], headline=W["headline"], parts=[], watch=W.get("watch", []), text=W["read"]))
# Six checks on the financial system
stables, shist, sflags = plumbing.build(load, latest); [push(k, x) for k, x in shist.items()]; flags += sflags
# Inflation measured other ways
try: mtables, mhist2 = methods.build(load); [push(k, x) for k, x in mhist2.items()]
except Exception as e: mtables = {}; print(f"::warning::The inflation methods page failed and is left out ({type(e).__name__}: {e})")
# Real estate: tables for the page, and the map's own files under out/re/
try: rtables = realestate.build(push)
except Exception as e: rtables = {}; print(f"::warning::The real estate section failed and is left out ({type(e).__name__}: {e})")
# S&P 500 options, an optional section: see data/sections.json
otables = {}
if spx.on():
    try:
        made = spx.build()
        if made: otables, ohist, oflags = made; [push(k, x) for k, x in ohist.items()]; flags += oflags
        else: print("::warning::The S&P 500 options section has no data, so it is left out of this build")
    except Exception as e: print(f"::warning::The S&P 500 options section failed and is left out ({type(e).__name__}: {e})")
flags += trends.flags(ttables["themes"]); flags.sort(key=lambda g: -g["weight"])
ctables.update(notes=notes, events=events, flags=flags, brief=brief, **itables, **wtables, **ttables, **otables, **stables, **rtables, **mtables)

code = dict(label="Code", value="github.com/ZrowGz/economic-indicators, src/build_data.py and src/risk.py")
fred = [dict(label="Input", value=f"FRED, Federal Reserve Bank of St. Louis (fred.stlouisfed.org), downloaded {TODAY}"), code]
wb = [dict(label="Input", value=f"World Bank World Development Indicators, updated {updated}: NY.GDP.MKTP.KD.ZG, FP.CPI.TOTL.ZG, SL.UEM.TOTL.ZS"), code]
hand = [dict(label="Input", value="data/calendar.csv, kept by hand from the Federal Reserve and BLS calendars")]
spf = [dict(label="Input", value=f"FRED series and the Philadelphia Fed’s Survey of Professional Forecasters, downloaded {TODAY}"), code]
test = [dict(label="Input", value=f"The risk score, with S&P 500 prices and dividends from Robert Shiller’s data, and Treasury yields from FRED, downloaded {TODAY}"), code]
sec = [dict(label="Input", value=f"Quarterly and annual reports filed with the SEC (data.sec.gov), downloaded {TODAY}"), code]
idx = [dict(label="Input", value=f"Nasdaq US industry indexes from FRED and company reports filed with the SEC, downloaded {TODAY}"), code]
pen = [dict(label="Input", value="data/notes, written by Claude from the sources linked beside each item; rule-based flags and estimated dates come from src/corp.py")]
tables = dict(latest=latest, world=world, fedproj=fedproj, calendar=cal, **tables, **ctables)
meta = {n: fred for n in tables} | dict(world=wb, calendar=hand) | {n: spf for n in ("risk", "drivers", "models", "episodes", "bands", "summary", "cycle")} | {n: test for n in ("rules", "states", "falls")} | {n: sec for n in ("companies",)} | {n: idx for n in ("sectors", "industries", "rotation", "stage_record", "linked")} | {n: pen for n in ("notes", "events", "flags", "brief", "ideas", "pairscreen", "ai", "cyber")}
json.dump(dict(tables=tables, meta=meta), open(O / "tables.json", "w"), separators=(",", ":"), allow_nan=False, ensure_ascii=False)
json.dump(dict(series=hist, meta=fred), open(O / "history.json", "w"), separators=(",", ":"), allow_nan=False)
json.dump(facts, open(O / "facts.json", "w"), indent=1)
late = [f'{r["indicator"]} ({r["as_of"]})' for r in latest if r["late"]]
print(f"{len(ctables['companies'])} companies, {len(flags)} flags, {len(events)} events, notes for {len(notes)} of 11 sectors")
old = [n["id"] for n in notes if (TODAY-dt.date.fromisoformat(n["written"][:10])).days > 7]
if old: print("::warning::Written notes are more than a week old for: " + ", ".join(old))
print(f"Downturn risk {facts['risk']['score']} ({facts['risk']['level']}), {facts['risk']['models_on']} of 12 models signaling")
print(f"{len(latest)} indicators, {sum(len(h['v']) for h in hist)} chart points, newest reading {max(r['as_of'] for r in latest)}")
if late: print("::warning::No new data for a while: " + ", ".join(late))
if len(cal) < 2: print("::warning::data/calendar.csv is running out of future dates")
