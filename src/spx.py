"""S&P 500 index options: what they price, across horizons, and how unusual that is.

This section is optional. Turn it off by setting "spx_options" to false in data/sections.json; nothing else depends on it.

python src/spx.py           download Cboe's index histories into raw/ and any new days of put/call statistics
python src/spx.py --save    also write the new put/call days into data/options/putcall.csv (the build on GitHub does this)

Sources, all published by Cboe for download: index histories (VIX family, SKEW, VVIX, implied correlation, SPX) and the daily
market statistics (put/call ratios, volume, open interest). Option-by-option quotes are not used: Cboe blocks automated reading of those.
"""
import bisect, csv, datetime as dt, io, json, math, os, pathlib, statistics as st, sys, time, urllib.request
import vol

ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "raw"; PC = ROOT / "data/options/putcall.csv"; NEW = RAW / "putcall_new.csv"
UA = {"User-Agent": "economic-indicators-dashboard/1.0"}; TODAY = dt.date.today()
INDEXES = ["SPX", "VIX", "VIX1D", "VIX9D", "VIX3M", "VIX6M", "VIX1Y", "VVIX", "SKEW", "COR1M", "DSPX"]+vol.EXTRA
TERM = [("VIX1D", "1 day", 1), ("VIX9D", "9 days", 9), ("VIX", "1 month", 30), ("VIX3M", "3 months", 93), ("VIX6M", "6 months", 183), ("VIX1Y", "1 year", 365)]
COLS = ["date", "total", "index", "equity", "vix", "spx", "spx_call_vol", "spx_put_vol", "spx_call_oi", "spx_put_oi"]
def on(): f = ROOT / "data/sections.json"; return bool(json.load(open(f)).get("spx_options")) if f.exists() else False

# ---------------------------------------------------------------- fetching
def grab(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read().decode("utf-8", "replace")
def old_ratios():
    """Cboe's archive files, November 2006 to October 2019."""
    days = {}
    for key, name in (("total", "totalpc"), ("index", "indexpc"), ("equity", "equitypc"), ("vix", "vixpc"), ("spx", "spxpc")):
        rows = list(csv.reader(io.StringIO(grab(f"https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/{name}.csv")))); h = next(i for i, r in enumerate(rows) if r and r[0].strip().upper() == "DATE")
        head = [c.strip().upper() for c in rows[h]]; ratio = next(i for i, c in enumerate(head) if "RATIO" in c); call = next((i for i, c in enumerate(head) if "CALL" in c and "RATIO" not in c), None); put = next((i for i, c in enumerate(head) if "PUT VOL" in c or c in ("PUT", "PUTS")), None)
        for r in rows[h+1:]:
            try: m, d, y = map(int, r[0].strip().split("/")); day = days.setdefault(dt.date(y, m, d).isoformat(), {}); day[key] = float(r[ratio])
            except (ValueError, IndexError): continue
            if key == "spx" and call is not None and put is not None: day["spx_call_vol"], day["spx_put_vol"] = int(float(r[call])), int(float(r[put]))
    return days
def one_day(d):
    """One day of Cboe's market statistics, or None for a holiday."""
    try: j = json.loads(grab(f"https://cdn.cboe.com/data/us/options/market_statistics/daily/{d}_daily_options", 25))
    except Exception: return None
    val = {r["name"].upper(): r["value"] for r in j.get("ratios", [])}; pick = lambda start: next((float(v) for k, v in val.items() if k.startswith(start) and v not in ("", None)), None)
    out = dict(total=pick("TOTAL"), index=pick("INDEX"), equity=pick("EQUITY"), vix=pick("CBOE VOLATILITY INDEX"), spx=pick("SPX"))
    grp = next((v for k, v in j.items() if k.upper().startswith("SPX")), None)
    for row in grp or []:
        k = "vol" if row["name"].upper() == "VOLUME" else "oi" if "OPEN" in row["name"].upper() else None
        if k: out[f"spx_call_{k}"], out[f"spx_put_{k}"] = row.get("call"), row.get("put")
    return out if out["spx"] is not None or out["total"] is not None else None
def ratios():
    """Every day on file: the saved CSV plus days fetched since."""
    days = {}
    for f in (PC, NEW):
        if f.exists():
            for r in csv.DictReader(open(f)): days[r["date"]] = {k: (float(v) if "." in v else int(v)) for k, v in r.items() if k != "date" and v != ""}
    return days
def write(f, days): f.parent.mkdir(parents=True, exist_ok=True); w = csv.writer(open(f, "w", newline="")); w.writerow(COLS); [w.writerow([d]+["" if days[d].get(k) is None else days[d][k] for k in COLS[1:]]) for d in sorted(days)]
def fetch(save=False, budget=240):
    RAW.mkdir(exist_ok=True); ok = 0
    for s in INDEXES:
        try: t = grab(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{s}_History.csv"); assert t[:4].upper() == "DATE"; (RAW / f"cboe_{s}.csv").write_text(t); ok += 1
        except Exception as e: print(f"::warning::Cboe {s} history could not be downloaded ({type(e).__name__})")
    try: print(f"Cboe: {vol.vx_fetch(grab)} VIX futures histories")
    except Exception as e: print(f"::warning::VIX futures histories could not be downloaded ({type(e).__name__})")
    keep = ROOT / "data/options/skew_1990.csv"; got = RAW / "cboe_SKEW.csv"                  # Cboe has proposed redefining SKEW and restating it from 2013 only: keep the history as first published
    if save and got.exists() and not keep.exists() and got.read_text().split("\n")[1][6:10] < "1995": keep.write_text(got.read_text())
    days = ratios(); before = len(days)
    if not any(d < "2019" for d in days):
        try: days.update({d: v for d, v in old_ratios().items() if d not in days})
        except Exception as e: print(f"::warning::Cboe's put/call archive could not be read ({type(e).__name__})")
    d = max(dt.date(2019, 10, 7), dt.date.fromisoformat(max((k for k in days if k >= "2019-10-07"), default="2019-10-04"))+dt.timedelta(days=1)); stop = time.time()+budget; asked = 0
    while d <= TODAY and time.time() < stop:
        if d.weekday() < 5:
            r = one_day(d.isoformat()); asked += 1; time.sleep(.12)
            if r: days[d.isoformat()] = r
        d += dt.timedelta(days=1)
    write(PC if save else NEW, days if save else {k: v for k, v in days.items()})
    print(f"Cboe: {ok} of {len(INDEXES)} index histories, {len(days)-before} new days of put/call statistics ({asked} asked), to {max(days, default='none')}")

# ---------------------------------------------------------------- reading
def closes(s):
    f = RAW / f"cboe_{s}.csv"
    if not f.exists(): return {}
    out = {}
    for r in list(csv.reader(open(f)))[1:]:
        try: m, d, y = map(int, r[0].split("/")); out[dt.date(y, m, d).isoformat()] = float(r[-1])
        except (ValueError, IndexError): continue
    return out
def ranks(x, window=1260, least=500):
    """For each day, the share of the window before it that was at or below that day's value, 0 to 100. Uses nothing later."""
    ds = sorted(x); w = []; out = {}
    for i, d in enumerate(ds):
        if len(w) >= least: out[d] = round(100*bisect.bisect_right(w, x[d])/len(w))
        bisect.insort(w, x[d])
        if len(w) > window: w.pop(bisect.bisect_left(w, x[ds[i-window]]))
    return out
def mean_of(x, n):
    ds = sorted(x); out = {}; run = 0
    for i, d in enumerate(ds):
        run += x[d]
        if i >= n: run -= x[ds[i-n]]
        if i >= n-1: out[d] = run/n
    return out
def realized(px, n=21):
    ds = sorted(px); r = [math.log(px[b]/px[a]) for a, b in zip(ds, ds[1:])]; return {ds[i+1]: 100*math.sqrt(252)*st.pstdev(r[i-n+1:i+1]) for i in range(n-1, len(r))}
def ahead(px, n):
    ds = sorted(px); return {ds[i]: 100*(px[ds[i+n]]/px[ds[i]]-1) for i in range(len(ds)-n)}
def thin(x, since="1990"):
    """Every day for the last 400 days, week-ends back to 2012, month-ends before."""
    recent = (TODAY-dt.timedelta(days=400)).isoformat(); w = {}
    for d in sorted(x):
        if d >= since: w[d if d >= recent else dt.date.fromisoformat(d).isocalendar()[:2] if d >= "2012" else d[:7]] = (d, round(x[d], 3))
    return sorted(w.values())
WORD = lambda r: "very low" if r <= 10 else "low" if r <= 30 else "high" if r >= 70 and r < 90 else "very high" if r >= 90 else "about usual"

def build():
    """Tables and chart lines, or None when the data isn't there."""
    C = {s: closes(s) for s in INDEXES}; px, vix = C["SPX"], C["VIX"]
    if len(px) < 3000 or len(vix) < 3000: return None
    P = ratios(); pc = {k: {d: v[k] for d, v in P.items() if v.get(k) is not None} for k in ("spx", "equity", "total", "vix")}
    slope = {d: vix[d]/C["VIX3M"][d] for d in vix if d in C["VIX3M"]}; rv = realized(px); vrp = {d: vix[d]-rv[d] for d in vix if d in rv}
    pc10, eq10 = mean_of(pc["spx"], 10), mean_of(pc["equity"], 10); oi = {d: v["spx_put_oi"]/v["spx_call_oi"] for d, v in P.items() if v.get("spx_put_oi") and v.get("spx_call_oi")}
    M = dict(vix=vix, term=slope, skew=C["SKEW"], pcspx=pc10, pcequity=eq10, vvix=C["VVIX"], vrp=vrp, corr=C["COR1M"]); R = {k: ranks(x) for k, x in M.items()}
    last = lambda x: max(x) if x else None; ago = lambda x, n: x[sorted(x)[-1-n]] if len(x) > n else None
    TEXT = dict(
        vix=("Implied volatility, 1 month", "The VIX: the yearly swing in the S&P 500 that one-month options price. Divide by 3.5 for a rough one-month move.", "", 1,
             {"low": "Options are cheap. That says traders expect quiet, and it is when protection costs least.", "mid": "Options are priced about as usual.", "high": "Options are expensive: traders are paying up for protection. Peaks in fear have more often come near lows than highs."}),
        term=("Near against far", "The VIX divided by its three-month version. Below 1 is normal: the far future is less certain. Above 1 means traders fear the next few weeks most.", "", 2,
              {"low": "Near-term options are unusually cheap against later ones. The market sees calm now and trouble later.", "mid": "The usual upward slope.", "high": "Near-term fear is unusually strong against later months. Above 1.00 is the classic sign of stress."}),
        skew=("Tail risk (SKEW)", "Cboe's SKEW index: how much more far-below-market puts cost than the rest. 100 is no extra cost. It measures demand for crash protection.", "", 0,
              {"low": "Little is being paid for crash protection.", "mid": "Crash protection costs about what it usually does.", "high": "Crash protection is unusually expensive against ordinary options. This often happens in calm markets, when the index is high and big holders hedge."}),
        pcspx=("S&P 500 put/call ratio", "Puts traded for each call in S&P 500 index options, averaged over ten days. Index options are mostly used by institutions to hedge. The ratio has drifted lower over the past three years, so weigh it against recent months more than against old levels.", "", 2,
               {"low": "Few puts for each call: institutions are hedging less than usual.", "mid": "Hedging is about usual.", "high": "Heavy put trading: institutions are hedging more than usual."}),
        pcequity=("Stock put/call ratio", "Puts traded for each call in options on single stocks, averaged over ten days. These are used more by the public, mostly to bet on rises.", "", 2,
                  {"low": "Call buying dominates: the public is betting on rises. Extremes here have gone with optimism.", "mid": "About the usual mix.", "high": "Unusually many puts in single stocks: the public is cautious or hedging."}),
        vvix=("Volatility of volatility (VVIX)", "How much the VIX itself is expected to move, from options on the VIX.", "", 0,
              {"low": "Traders expect the VIX to stay put.", "mid": "About usual.", "high": "Traders are paying up for options on the VIX, a hedge against a sudden jump in fear."}),
        vrp=("Implied minus actual", "The VIX minus how much the S&P 500 actually swung over the last month. Usually positive: sellers of options demand a margin.", " pts", 1,
             {"low": "Options price less movement than the market has just delivered. That is rare, and it means the market expects things to calm down.", "mid": "The usual margin over recent movement.", "high": "Options price much more movement than the market has shown: protection is expensive against what has been happening."}),
        corr=("Implied correlation", "How much the largest stocks are expected to move together over the next month, from Cboe's index. Low means stock-by-stock news dominates.", "", 1,
              {"low": "Stocks are expected to go their own ways. Index volatility stays low while single stocks swing, which can hide risk.", "mid": "About usual.", "high": "Stocks are expected to move together: the market is trading on one big worry."}))
    gauges = []
    for k, (name, what, unit, dec, reads) in TEXT.items():
        x = M[k]
        if not x or last(x) not in R[k]: continue
        d = last(x); r = R[k][d]; gauges.append(dict(id=k, name=name, what=what, unit=unit, decimals=dec, value=round(x[d], 3), rank=r, word=WORD(r), read=reads["low" if r <= 30 else "high" if r >= 70 else "mid"], month_ago=round(ago(x, 21), 3) if ago(x, 21) is not None else None, year_ago=round(ago(x, 252), 3) if ago(x, 252) is not None else None, as_of=d, series="o_"+k))
    if len(gauges) < 4: return None
    G = {g["id"]: g for g in gauges}; day = last(vix); ds = sorted(vix)
    at = lambda s, n: C[s].get(ds[-1-n]) if len(ds) > n else None
    term = [dict(id=s, horizon=name, days=n, now=at(s, 0), week_ago=at(s, 5), month_ago=at(s, 21), year_ago=at(s, 252)) for s, name, n in TERM if C[s]]
    # what followed each unusual state, judged only with what was known on the day
    f1, f3 = ahead(px, 21), ahead(px, 63); tests = []
    def test(i, text, rule, x, now):
        days = [d for d in sorted(x) if d in f1 and rule(d)]; base = [d for d in sorted(x) if d in f1]
        if len(days) < 40: return
        runs = sum(1 for a, b in zip([None]+days, days) if a is None or (dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days > 30)
        q = lambda v, p: sorted(v)[int(p*(len(v)-1))]; a = [f1[d] for d in days]; b = [f1[d] for d in base]; c = [f3[d] for d in days if d in f3]; e = [f3[d] for d in base if d in f3]
        tests.append(dict(id=i, state=text, on_now=bool(now), days=len(days), episodes=runs, since=base[0][:4], m1=round(st.median(a), 1), m1_all=round(st.median(b), 1), m1_up=round(100*sum(v > 0 for v in a)/len(a)), m1_up_all=round(100*sum(v > 0 for v in b)/len(b)), m1_worst=round(q(a, .1), 1), m1_worst_all=round(q(b, .1), 1),
                          m3=round(st.median(c), 1) if c else None, m3_all=round(st.median(e), 1) if e else None, m3_up=round(100*sum(v > 0 for v in c)/len(c)) if c else None, m3_up_all=round(100*sum(v > 0 for v in e)/len(e)) if e else None))
    hi = lambda k: (lambda d: R[k].get(d, 50) >= 90); lo = lambda k: (lambda d: R[k].get(d, 50) <= 10); cur = lambda k, f: f(last(M[k])) if M[k] else False
    test("inverted", "Near-term fear above three-month (VIX above VIX3M)", lambda d: slope[d] > 1, slope, cur("term", lambda d: slope[d] > 1))
    test("steep", "Near-term options very cheap against three-month", lo("term"), {d: v for d, v in slope.items() if d in R["term"]}, cur("term", lo("term")))
    test("vixhigh", "VIX very high for its last five years", hi("vix"), {d: v for d, v in vix.items() if d in R["vix"]}, cur("vix", hi("vix")))
    test("vixlow", "VIX very low for its last five years", lo("vix"), {d: v for d, v in vix.items() if d in R["vix"]}, cur("vix", lo("vix")))
    test("skewhigh", "Crash protection very expensive (SKEW)", hi("skew"), {d: v for d, v in C["SKEW"].items() if d in R["skew"]}, cur("skew", hi("skew")))
    test("pchigh", "Very heavy put trading in S&P 500 options", hi("pcspx"), {d: v for d, v in pc10.items() if d in R["pcspx"]}, cur("pcspx", hi("pcspx")))
    test("pclow", "Very light put trading in S&P 500 options", lo("pcspx"), {d: v for d, v in pc10.items() if d in R["pcspx"]}, cur("pcspx", lo("pcspx")))
    test("eqhigh", "The public buying many puts on stocks", hi("pcequity"), {d: v for d, v in eq10.items() if d in R["pcequity"]}, cur("pcequity", hi("pcequity")))
    test("eqlow", "The public buying mostly calls on stocks", lo("pcequity"), {d: v for d, v in eq10.items() if d in R["pcequity"]}, cur("pcequity", lo("pcequity")))
    test("vvixhigh", "Volatility of volatility very high (VVIX)", hi("vvix"), {d: v for d, v in C["VVIX"].items() if d in R["vvix"]}, cur("vvix", hi("vvix")))
    test("below", "Options pricing less movement than the last month delivered", lambda d: vrp[d] < 0, vrp, cur("vrp", lambda d: vrp[d] < 0))
    test("corrlow", "Stocks expected to move very little together", lo("corr"), {d: v for d, v in C["COR1M"].items() if d in R["corr"]}, cur("corr", lo("corr")))
    # a plain summary of the picture
    v, t = G["vix"], G.get("term"); level = "calm" if v["rank"] <= 30 else "nervous" if v["rank"] >= 70 else "an ordinary amount of movement"
    far = at("VIX1Y", 0); shape = "" if not t or not far else " and a rougher year" if far-v["value"] >= 5 else " and much the same further out" if abs(far-v["value"]) < 2 else ""
    head = ("Options price near-term stress" if t and t["value"] > 1 else f"Options price a calm month{shape}" if level == "calm" else f"Options price a nervous month{shape if shape.strip().startswith('and much') else ''}" if level == "nervous" else "Options price an ordinary month"+shape)
    parts = [f"One-month options price a yearly swing of {v['value']:.1f}% in the S&P 500, or about {v['value']/math.sqrt(12):.1f}% up or down over the next month. That is {v['word']} for the past five years."]
    if far and at("VIX1D", 0): parts.append(f"The price of protection rises with the horizon: {at('VIX1D', 0):.0f} for one day, {v['value']:.0f} for a month and {far:.0f} for a year." if far > v["value"] > at("VIX1D", 0) else f"Protection costs {at('VIX1D', 0):.0f} for one day, {v['value']:.0f} for a month and {far:.0f} for a year.")
    odd = [g for g in gauges if g["id"] != "vix" and (g["rank"] >= 90 or g["rank"] <= 10)]
    if odd: parts.append("Unusual now: " + "; ".join(f"{g['name'][0].lower()+g['name'][1:] if g['name'][1].islower() else g['name']} is {g['word']} ({g['value']:.{g['decimals']}f}{g['unit']})" for g in odd) + ".")
    onnow = [r for r in tests if r["on_now"]]
    info = dict(id="now", as_of=day, headline=head, summary=" ".join(parts), month_move=round(v["value"]/math.sqrt(12), 1), vix=v["value"], put_call_to=last(pc["spx"]), states_on=len(onnow), spx=px[last(px)], spx_as_of=last(px),
                put_oi=P[last(oi)].get("spx_put_oi") if oi else None, call_oi=P[last(oi)].get("spx_call_oi") if oi else None, oi_ratio=round(oi[last(oi)], 2) if oi else None, oi_rank=ranks(oi, 1260, 250).get(last(oi)) if oi else None)
    hist = {"o_"+k: thin(x) for k, x in M.items()} | {f"o_{s.lower()}": thin(C[s]) for s in ("VIX1D", "VIX9D", "VIX3M", "VIX6M", "VIX1Y", "DSPX") if C[s]} | dict(o_rv=thin(rv), o_pcraw=thin(pc["spx"], "2019"), o_oi=thin(oi) if oi else [])
    flags = []
    if t and t["value"] > 1: flags.append(dict(kind="risk", weight=7.4, title="Options price more fear for this month than for the next three", detail=f"The VIX is {v['value']:.1f} against {at('VIX3M', 0):.1f} for three months. Near-term protection normally costs less, so this is the options market's sign of stress. Look at what followed on the Options pages before reading it as a sell signal."))
    for r in onnow:                                                    # a state that is true today and has been followed by clearly different months
        worse, better, tail = r["m1"]-r["m1_all"] <= -.7, r["m1"]-r["m1_all"] >= 1, r["m1_worst"]-r["m1_worst_all"] <= -2
        if r["id"] != "inverted" and (worse or better or tail) and len(flags) < 2:
            flags.append(dict(kind="opportunity" if better and not tail else "risk", weight=5.9 if tail else 5.6, title=r["state"] if r["state"].startswith("Options") else "Options: "+r["state"][0].lower()+r["state"][1:], detail=f"True on {r['days']} days in {r['episodes']} spells since {r['since']}. Over the next month the S&P 500 typically changed {r['m1']:+.1f}%, against {r['m1_all']:+.1f}% after all days"
                + (f", and the worst tenth of cases lost {abs(r['m1_worst']):.1f}% or more, against {abs(r['m1_worst_all']):.1f}%" if tail else "") + ". The difference is small against the spread of outcomes, so treat it as background, not a signal."))
    try: vt, vh = vol.build(C, px, ranks); hist.update(vh)
    except Exception as e: vt = {}; print(f"::warning::The short- and long-dated options pages failed and are left out ({type(e).__name__}: {e})")
    return dict(spx=[info], spx_gauges=gauges, spx_term=term, spx_tests=tests, **vt), {k: x for k, x in hist.items() if x}, [dict(g, id=f"o{i}", page="spx", source="Rule", url=None) for i, g in enumerate(flags)]

if __name__ == "__main__":
    if on(): fetch("--save" in sys.argv or bool(os.environ.get("GITHUB_ACTIONS")))
    else: print("The S&P 500 options section is switched off in data/sections.json")
