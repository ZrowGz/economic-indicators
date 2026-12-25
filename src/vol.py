"""Implied volatility of the S&P 500 by horizon, for two kinds of trade: a few days out, and about a year out.

Everything here comes from index histories that Cboe publishes for download, and from its history files for VIX futures. There are no
option-by-option quotes in it, so it shows the level of implied volatility at each horizon and how that changes, not the smile across strikes.

build(C, px, ranks) is called by spx.py with the index closes it has already read.
"""
import csv, datetime as dt, math, pathlib, statistics as st

ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "raw"; TODAY = dt.date.today()
EXTRA = ["VSTN", "VSTF", "LTV", "SPOTVOL", "COR10D", "COR90D"]                         # index histories beyond those spx.py already reads
TEN = [("VIX1D", "1 day", 1), ("VIX9D", "9 days", 9), ("VIX", "1 month", 30), ("VIX3M", "3 months", 93), ("VIX6M", "6 months", 183), ("VIX1Y", "1 year", 365)]
YEAR = lambda days: 1/252 if days == 1 else days/365                                            # one day is a trading day; longer horizons run on the calendar

# ---------------------------------------------------------------- VIX futures
def third_friday(y, m): d = dt.date(y, m, 1); d += dt.timedelta(days=(4-d.weekday()) % 7); return d+dt.timedelta(days=14)
def vx_expiries(n=11, today=None):
    """Final settlement dates of the monthly VIX futures: the Wednesday 30 days before the third Friday of the following month."""
    t = today or TODAY; y, m = t.year, t.month; out = []
    for _ in range(n):
        ny, nm = (y+1, 1) if m == 12 else (y, m+1); e = third_friday(ny, nm)-dt.timedelta(days=30)
        if e >= t: out.append(e)
        y, m = ny, nm
    return out
def vx_fetch(grab):
    ok = 0
    for f in RAW.glob("vx_*.csv"): f.unlink()
    for e in vx_expiries():
        try: t = grab(f"https://cdn.cboe.com/data/us/futures/market_statistics/historical_data/VX/VX_{e}.csv"); assert t.startswith("Trade Date"); (RAW / f"vx_{e}.csv").write_text(t); ok += 1
        except Exception: pass                                                                  # the furthest months are not listed yet
    return ok
def vx_read():
    out = {}
    for f in sorted(RAW.glob("vx_*.csv")):
        rows = [r for r in csv.DictReader(open(f)) if r.get("Settle") not in (None, "", "0", "0.0000")]
        if rows: out[f.stem[3:]] = rows
    return out

# ---------------------------------------------------------------- the pages' numbers
def build(C, px, ranks):
    ds = sorted(d for d in C["VIX"] if d in px); day = ds[-1]; spot = px[day]; tables, hist = {}, {}
    def at(s, n=0): return C[s].get(ds[-1-n]) if len(ds) > n else None
    def thin(x, keep=420):
        ks = sorted(x); recent = set(ks[-keep:]); w = {}
        for d in ks: w[d if d in recent else dt.date.fromisoformat(d).isocalendar()[:2] if d >= "2012" else d[:7]] = (d, round(x[d], 3))
        return sorted(w.values())
    q = lambda v, p: sorted(v)[int(p*(len(v)-1))]
    # ---- every horizon: level, change, where it sits in its past, the move it implies, and the forward volatility between horizons
    rows = []; prev = None
    for s, name, n in TEN:
        v = at(s)
        if v is None: continue
        x = C[s]; yr = [x[d] for d in ds[-252:] if d in x]; r = ranks(x).get(day); t = YEAR(n); fwd = None
        if prev and v*v*n > prev[0]**2*prev[1]: fwd = math.sqrt((v*v*n-prev[0]**2*prev[1])/(n-prev[1]))
        rows.append(dict(id=s, horizon=name, days=n, now=v, day_change=None if at(s, 1) is None else round(v-at(s, 1), 2), week_change=None if at(s, 5) is None else round(v-at(s, 5), 2), month_change=None if at(s, 21) is None else round(v-at(s, 21), 2),
                         rank=r, low_1y=min(yr), high_1y=max(yr), move_pct=round(v*math.sqrt(t), 2), move_pts=round(spot*v*math.sqrt(t)/100), forward=None if fwd is None else round(fwd, 1), forward_from=prev[2] if prev else None, as_of=day))
        prev = (v, n, name)
    tables["vol_tenors"] = rows
    # ---- the move priced for any number of days: total variance read off a straight line between the neighbouring horizons
    pts = [(n, at(s)**2*n/365) for s, _, n in TEN if at(s) is not None]
    def vol_at(d):
        for (a, wa), (b, wb) in zip(pts, pts[1:]):
            if a <= d <= b: return math.sqrt((wa+(wb-wa)*(d-a)/(b-a))*365/d)
        (a, wa), (b, wb) = pts[-2], pts[-1]; return math.sqrt(max(1e-9, wb+(wb-wa)/(b-a)*(d-b))*365/d)                 # beyond a year: the last forward volatility carried on
    moves = []
    for d, kind in [(1, "short"), (2, "short"), (3, "short"), (5, "short"), (7, "short"), (10, "short"), (250, "long"), (300, "long"), (365, "long"), (400, "long")]:
        v = vol_at(d); m = v*math.sqrt(d/365) if d > 1 else at("VIX1D")*math.sqrt(1/252)
        moves.append(dict(id=f"d{d}", days=d, kind=kind, vol=round(v if d > 1 else at("VIX1D"), 1), move_pct=round(m, 2), move_pts=round(spot*m/100), low=round(spot*(1-m/100)), high=round(spot*(1+m/100)), beyond=d > 365))
    tables["vol_moves"] = moves
    # ---- a few days out. Did the one-day index get the next day's move right?
    v1, wd = C["VIX1D"], ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]; cases = []
    for a, b in zip(ds, ds[1:]):
        if a in v1 and v1[a] > 0: cases.append((b, v1[a]/math.sqrt(252), 100*(px[b]/px[a]-1)))
    z = [abs(r)/s for _, s, r in cases]; days = [dict(id=d, date=d, implied=round(s, 2), actual=round(r, 2)) for d, s, r in cases[-90:]]
    dow = []
    for k, name in enumerate(wd):
        c = [(s, r) for d, s, r in cases if dt.date.fromisoformat(d).weekday() == k]
        if len(c) >= 30: dow.append(dict(id=name, order=k, day=name, days=len(c), implied=round(sum(s for s, _ in c)/len(c), 2), actual=round(sum(abs(r) for _, r in c)/len(c)/math.sqrt(2/math.pi), 2), beyond=round(100*sum(abs(r) > s for s, r in c)/len(c)), ratio=round(math.sqrt(sum(r*r for _, r in c)/sum(s*s for s, _ in c)), 2)))
    r1 = {d: v1[d]/C["VIX"][d] for d in v1 if d in C["VIX"]}; r9 = {d: C["VIX9D"][d]/C["VIX"][d] for d in C["VIX9D"] if d in C["VIX"]}
    recent = cases[-250:]
    short = dict(id="now", as_of=day, vix1d=at("VIX1D"), vix9d=at("VIX9D"), vix=at("VIX"), near=at("VSTN"), next=at("VSTF"), ratio1=round(r1[day], 2) if day in r1 else None, ratio1_rank=ranks(r1).get(day), ratio9=round(r9[day], 2) if day in r9 else None, ratio9_rank=ranks(r9).get(day),
                 rank1=ranks(v1).get(day), rank9=ranks(C["VIX9D"]).get(day), move_pct=moves[0]["move_pct"], move_pts=moves[0]["move_pts"], low=moves[0]["low"], high=moves[0]["high"], spx=round(spot, 2),
                 tested=len(cases), since=cases[0][0], beyond=round(100*sum(v > 1 for v in z)/len(z), 1), beyond2=round(100*sum(v > 2 for v in z)/len(z), 1), ratio=round(math.sqrt(sum(r*r for _, _, r in cases)/sum(s*s for _, s, _ in cases)), 2),
                 ratio_year=round(math.sqrt(sum(r*r for _, _, r in recent)/sum(s*s for _, s, _ in recent)), 2), beyond_year=round(100*sum(abs(r) > s for _, s, r in recent)/len(recent), 1), biggest=round(max(z), 1), biggest_day=cases[z.index(max(z))][0])
    tables.update(vol_short=[short], vol_days=days, vol_dow=dow)
    # ---- about a year out
    y1, y6 = C["VIX1Y"], C["VIX6M"]; lr = {b: math.log(px[b]/px[a]) for a, b in zip(sorted(px), sorted(px)[1:])}; pds = sorted(lr); ahead = {}
    run = sum(lr[d]**2 for d in pds[:252])
    for i in range(len(pds)-252):                                                              # what the index actually did over the following year, dated at its start
        ahead[pds[i-1] if i else sorted(px)[0]] = 100*math.sqrt(run); run += lr[pds[i+252]]**2-lr[pds[i]]**2
    gap = {d: y1[d]-ahead[d] for d in y1 if d in ahead}; g = sorted(gap.values())
    both = [(C["VIX"][b]-C["VIX"][a], y1[b]-y1[a]) for a, b in zip(ds[-505:], ds[-504:]) if a in y1 and b in y1]; beta = sum(x*y for x, y in both)/sum(x*x for x, _ in both)
    big = [(x, y) for x, y in both if abs(x) >= 2]; fw = {d: math.sqrt((y1[d]**2*365-y6[d]**2*183)/182) for d in y1 if d in y6 and y1[d]**2*365 > y6[d]**2*183}
    spread = {d: y1[d]-C["VIX"][d] for d in y1 if d in C["VIX"]}; rk = ranks(y1); yd = sorted(y1); pos = {d: i for i, d in enumerate(yd)}; tests = []
    for i, (name, lo, hi) in enumerate((("Lowest fifth of its past five years", 0, 20), ("Middle", 20, 80), ("Highest fifth", 80, 101))):
        c = [d for d in yd if d in rk and lo <= rk[d] < hi and pos[d]+126 < len(yd)]
        if len(c) >= 40:
            ch = [y1[yd[pos[d]+126]]-y1[d] for d in c]; sp = [100*(px[yd[pos[d]+126]]/px[d]-1) for d in c if d in px and yd[pos[d]+126] in px]
            tests.append(dict(id=f"b{i}", order=i, state=name, days=len(c), change=round(st.median(ch), 1), rose=round(100*sum(v > 0 for v in ch)/len(ch)), worst=round(q(ch, .1), 1), best=round(q(ch, .9), 1), spx=round(st.median(sp), 1), now=lo <= rk.get(day, -1) < hi))
    long = dict(id="now", as_of=day, vix1y=at("VIX1Y"), rank=rk.get(day), vix6m=at("VIX6M"), vix=at("VIX"), spread=round(spread[day], 1), spread_rank=ranks(spread).get(day), forward=round(fw[day], 1) if day in fw else None, move_pct=round(at("VIX1Y"), 1), move_pts=round(spot*at("VIX1Y")/100),
                low=round(spot*(1-at("VIX1Y")/100)), high=round(spot*(1+at("VIX1Y")/100)), beta=round(beta, 2), beta_big=round(sum(x*y for x, y in big)/sum(x*x for x, _ in big), 2) if len(big) >= 10 else None, big_days=len(big),
                low_1y=min(y1[d] for d in ds[-252:] if d in y1), high_1y=max(y1[d] for d in ds[-252:] if d in y1), since=yd[0][:4], gap_days=len(g), gap_median=round(g[len(g)//2], 1), gap_positive=round(100*sum(v > 0 for v in g)/len(g)), gap_worst=round(q(g, .05), 1),
                roll=round(at("VIX1Y")-at("VIX6M"), 2))
    tables.update(vol_long=[long], vol_long_tests=tests)
    # ---- VIX futures: the market's own forecast of where the VIX will be
    vx = vx_read(); fut = []
    for e, rs in vx.items():
        if rs[-1]["Trade Date"] < ds[-6]: continue
        s = lambda k: float(rs[-1-k]["Settle"]) if len(rs) > k else None; num = lambda k: int(float(rs[-1].get(k) or 0))
        fut.append(dict(id=e, expiry=e, label=dt.date.fromisoformat(e).strftime("%b %Y"), days=(dt.date.fromisoformat(e)-dt.date.fromisoformat(rs[-1]["Trade Date"])).days, settle=s(0), day_change=None if s(1) is None else round(s(0)-s(1), 2), week_ago=s(5), month_ago=s(21), volume=num("Total Volume"), open_interest=num("Open Interest"), as_of=rs[-1]["Trade Date"]))
    if len(fut) >= 3:
        f1, f2 = fut[0], fut[1]; v = at("VIX"); far = fut[-1]
        tables["vx"] = fut; tables["vx_info"] = [dict(id="now", as_of=f1["as_of"], vix=v, front=f1["settle"], front_label=f1["label"], front_days=f1["days"], second=f2["settle"], second_label=f2["label"], premium=round(100*(f1["settle"]/v-1), 1), roll=round(100*(f2["settle"]/f1["settle"]-1), 1),
                                                 far=far["settle"], far_label=far["label"], shape="upward" if f2["settle"] > f1["settle"] > v else "downward" if f2["settle"] < f1["settle"] < v else "mixed", contracts=len(fut), open_interest=sum(f["open_interest"] for f in fut))]
    # ---- chart lines
    for s, k in (("VSTN", "v_near"), ("VSTF", "v_next"), ("LTV", "v_ltv"), ("SPOTVOL", "v_spot")):
        if C.get(s): hist[k] = thin(C[s])
    hist.update(v_r1=thin(r1), v_r9=thin(r9), v_gap1y=thin(spread), v_fwd=thin(fw), v_ahead=thin(ahead, 1), v_1y=thin(y1))
    # ---- the tails: what is paid for a sudden fall, against ordinary movement
    if C.get("LTV") and C.get("SPOTVOL") and day in C["LTV"] and day in C["SPOTVOL"]:
        tail = {d: C["LTV"][d]/C["SPOTVOL"][d] for d in C["LTV"] if C["SPOTVOL"].get(d)}; hist["v_tail"] = thin(tail); sk = C.get("SKEW", {}); c10, c90 = C.get("COR10D", {}), C.get("COR90D", {})
        cg = {d: c90[d]-c10[d] for d in c90 if d in c10}; hist["v_corgap"] = thin(cg)
        tables["vol_skew"] = [dict(id="now", as_of=day, ltv=C["LTV"][day], spot=C["SPOTVOL"][day], tail=round(tail[day], 2), tail_rank=ranks(tail).get(day), tail_month=round(tail[ds[-22]], 2) if ds[-22] in tail else None, ltv_rank=ranks(C["LTV"]).get(day), spot_rank=ranks(C["SPOTVOL"]).get(day),
                                   skew=sk.get(day), skew_rank=ranks(sk).get(day) if sk else None, skew_since=min(sk)[:4] if sk else None, cor10=c10.get(day), cor90=c90.get(day), corgap=round(cg[day], 1) if day in cg else None, corgap_rank=ranks(cg).get(day))]
    return tables, {k: x for k, x in hist.items() if x}
