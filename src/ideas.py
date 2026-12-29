"""Trade ideas: turns data/notes/ideas.json into the rows the page draws.

Claude writes each idea, its plan (where to add, trim, take profit and get out) and the ways to hold it. This module adds what can be measured from the
data already here: where the thing an idea follows stood when it was opened and where it stands now, which plan levels have been reached and when, the
ratio between the two sides of a pair, the yen against currencies other than the dollar, and a screen of sector pairs found by rule.
There are no fund, stock or option prices here (see ARCHITECTURE.md), so levels are given on the index, rate or yield an idea follows and as percentages;
the page turns those into prices from the reader's own entry price.
"""
import math
from series import load
# CME E-mini Select Sector futures: sector -> (symbol, dollars per index point)
FUTURES = dict(tech=("XAK", 100), comm=("XAZ", 250), disc=("XAY", 100), staples=("XAP", 100), health=("XAV", 100), fin=("XAF", 250), ind=("XAI", 100), energy=("XAE", 100), materials=("XAB", 100), util=("XAU", 100), re=("XAR", 250))
# yen per one unit of another currency, from the Federal Reserve's daily rates: yen per dollar, times or divided by that currency's dollar rate
FX = dict(USD=(None, 1), EUR=("DEXUSEU", 1), GBP=("DEXUSUK", 1), AUD=("DEXUSAL", 1), CHF=("DEXSZUS", -1), CAD=("DEXCAUS", -1))
# CME currency futures, quoted in dollars for one unit of the currency: (symbol, units in a contract, micro symbol, units in a micro contract), and the fund that holds the currency
FXFUT = dict(JPY=("6J", 12_500_000, "MJY", 1_250_000, "FXY"), EUR=("6E", 125_000, "M6E", 12_500, "FXE"), GBP=("6B", 62_500, "M6B", 6_250, "FXB"), AUD=("6A", 100_000, "M6A", 10_000, "FXA"), CHF=("6S", 125_000, "MSF", 12_500, "FXF"), CAD=("6C", 100_000, "MCD", 10_000, "FXC"))
FRED_IDS = ["DEXJPUS", "DGS10", "SP500"]+[s for s, _ in FX.values() if s]
LONG_STAGES, LONG_BIZ = {"Turning up", "Rising"}, {"Recovering", "Improving", "Steady"}             # the screen's rule: a rising price with a business that isn't at its peak,
SHORT_STAGES, SHORT_BIZ = {"Turning down", "Hot"}, {"Peak profits", "Weakening"}                    # against a stretched or falling price with a business at its peak or slipping
DAYS = 126                                                                                          # six months of trading days, for how much each side moves

def yen(ccy):
    j = dict(load("DEXJPUS")); s, power = FX[ccy]
    if not s: return sorted(j.items())
    o = dict(load(s)); return [(d, round(j[d]*o[d]**power, 4)) for d in sorted(j) if d in o]
def dollars(ccy):
    """Dollars for one unit of a currency, by day."""
    if ccy == "JPY": return [(d, 1/v) for d, v in sorted(dict(load("DEXJPUS")).items())]
    s, power = FX[ccy]; return [(d, v**power) for d, v in sorted(dict(load(s)).items())]
def leg(ccy, other=None):
    """What a futures or fund position in a currency is worth and how it moves against the dollar: for sizing the two sides of a currency trade today."""
    x = dollars(ccy); sym, size, micro, msize, fund = FXFUT[ccy]; r = dict(ccy=ccy, usd=round(x[-1][1], 7 if ccy == "JPY" else 5), on=x[-1][0], swing=round(sd(swings(x, x[-1][0]))*math.sqrt(252)*100, 1), future=sym, size=size, micro=micro, micro_size=msize, fund=fund)
    if other:                                                                                      # how closely the two currencies have moved together against the dollar
        a, b = dict(x), dict(dollars(other)); days = [d for d in sorted(a) if d in b][-DAYS-1:]; p = [a[k]/a[j]-1 for j, k in zip(days, days[1:])]; q = [b[k]/b[j]-1 for j, k in zip(days, days[1:])]
        mp, mq = sum(p)/len(p), sum(q)/len(q); r["together"] = round(sum((u-mp)*(v-mq) for u, v in zip(p, q))/math.sqrt(sum((u-mp)**2 for u in p)*sum((v-mq)**2 for v in q)), 2)
    return r
def at(x, day): return next(((d, v) for d, v in reversed(x) if d <= day), None)
def swings(x, end, n=DAYS):
    """Daily percent changes over the n trading days up to a date."""
    p = [v for d, v in x if d <= end][-n-1:]; return [b/a-1 for a, b in zip(p, p[1:])]
def sd(r): m = sum(r)/len(r); return math.sqrt(sum((q-m)**2 for q in r)/(len(r)-1))
def ratio(lng, sht, end):
    """Dollars of the short side for each dollar of the long side, so both sides swing by the same amount. Uses only days up to `end`."""
    dl, ds = dict(lng), dict(sht); days = [d for d in sorted(dl) if d in ds and d <= end][-DAYS-1:]
    a = [dl[q]/dl[p]-1 for p, q in zip(days, days[1:])]; b = [ds[q]/ds[p]-1 for p, q in zip(days, days[1:])]
    if len(a) < 60: return None
    ma, mb = sum(a)/len(a), sum(b)/len(b); cov = sum((p-ma)*(q-mb) for p, q in zip(a, b))/(len(a)-1)
    return dict(short_per_long=round(sd(a)/sd(b), 2), together=round(cov/(sd(a)*sd(b)), 2), days=len(a))
def follow(chist, key):
    """The series an idea is measured on, and what to call it: an industry or sector index, a FRED series, or the yen against a currency."""
    if key.startswith("fred:"): return load(key[5:]), dict(DGS10="10-year Treasury yield", SP500="S&P 500").get(key[5:], key[5:]), "%" if key[5:] == "DGS10" else ""
    if key.startswith("yen:"): return yen(key[4:]), f"Yen per {dict(USD='dollar', EUR='euro', GBP='pound', AUD='Australian dollar', CHF='Swiss franc', CAD='Canadian dollar')[key[4:]]}", ""
    return chist[f"x_{key}"], f"{key} index" if len(key) > 4 else None, ""
def track(x, plan, direction, start, end=None):
    """Where the followed series stood at the start and stands now, each plan level in the series' own units, and the first day each was reached.
    Levels are percent moves in the idea's favor, or (basis "level") readings of the series itself."""
    a = at(x, start); path = [(d, v) for d, v in x if d > start and (not end or d <= end)]
    if not a: return None
    v0 = a[1]; level = plan.get("basis") == "level"; per = plan.get("per_point")
    gain = (lambda v: direction*(v-v0)*(per or 1)) if level else (lambda v: direction*(v/v0-1)*100)
    mark = {k: (plan[k] if level else round(v0*(1+direction*plan[k]/100), 4)) for k in ("add", "trim", "target", "stop") if plan.get(k) is not None}
    good = lambda k, v: direction*(v-mark[k]) >= 0                                                     # at or beyond a level, in the idea's favor
    hit = {k: next((d for d, v in path if (good(k, v) if k in ("trim", "target") else not good(k, v) or v == mark[k])), None) for k in mark}
    now = path[-1] if path else a
    out = dict(start=v0, start_on=a[0], now=now[1], now_on=now[0], move=round((now[1]/v0-1)*100, 2) if not level else round(now[1]-v0, 2), gain=round(gain(now[1]), 2) if path else None, levels=mark, reached=hit, in_percent=not level or bool(per))
    first = min((d, k) for k, d in hit.items() if d and k in ("stop", "target")) if any(hit.get(k) for k in ("stop", "target")) else None
    out["status"] = ("Stop reached" if first[1] == "stop" else "Target reached") if first else "Trim level reached" if hit.get("trim") else "In the add zone" if hit.get("add") and "add" in mark and not good("add", now[1]) else "Open"
    out["status_on"] = first[0] if first else hit.get("trim") if out["status"].startswith("Trim") else None
    return out
def spread(lng, sht, h, start):
    """A pair as one series: 100 at the start, moved by the long side's change less h times the short side's."""
    dl, ds = dict(lng), dict(sht); a, b = at(lng, start), at(sht, start)
    return [(d, round(100+100*((dl[d]/a[1]-1)-h*(ds[d]/b[1]-1)), 3)) for d in sorted(dl) if d in ds and d >= max(a[0], b[0])]

def build(notes, chist, sectors, etf):
    rows = []; src = notes.get("sources", []); last = chist["x_market"][-1][0]
    for status, ideas in (("open", notes["ideas"]), ("closed", notes.get("closed", []))):
        for r in ideas:
            plan = r.get("plan") or {}; legs = r.get("legs", []); direction = plan.get("dir") or (-1 if r["side"] == "short" else 1); waiting = bool(r.get("trigger")); t = pair = None; versus = []; unit = ""; name = None
            for g in legs:
                if g.get("follow") in FUTURES: g["future"] = dict(symbol=FUTURES[g["follow"]][0], per_point=FUTURES[g["follow"]][1])
            if r.get("kind") == "pair":
                lng, sht = (next(g for g in legs if g["side"] == s) for s in ("long", "short")); xl, xs = chist[f"x_{lng['follow']}"], chist[f"x_{sht['follow']}"]
                pair = ratio(xl, xs, r["opened"]); name = "The pair"
                if pair and not waiting: t = track(spread(xl, xs, pair["short_per_long"], r["opened"]), plan, 1, r["opened"], r.get("closed"))
                for g, x in ((lng, xl), (sht, xs)): a = at(x, r["opened"]); g["start"] = a[1]; g["now"] = x[-1][1]; g["move"] = round((x[-1][1]/a[1]-1)*100, 2)
            elif r.get("follow"):
                x, name, unit = follow(chist, r["follow"]); name = name or next((s["name"] for s in sectors if s["id"] == r["follow"]), r["follow"])+" index"
                if not waiting: t = track(x, plan, direction, r["opened"], r.get("closed"))
                base = next((w.get("rate") for w in r.get("versus", []) if w["ccy"] == "JPY"), None)
                for v in (w for w in r.get("versus", []) if w["ccy"] != "JPY"):                        # the same plan against other currencies
                    fx = yen(v["ccy"]); versus.append(dict(ccy=v["ccy"], name=v["name"], pair=v["pair"], fund=v.get("fund"), note=v.get("note"), rate=v.get("rate"), carry=None if base is None or v.get("rate") is None else round(v["rate"]-base, 2),
                        swing=round(sd(swings(fx, r["opened"]))*math.sqrt(252)*100, 1), track=None if waiting else track(fx, plan, direction, r["opened"], r.get("closed")), leg=leg(v["ccy"], "JPY") if v["ccy"] != "USD" else None))
            rows.append(dict(id=r["id"], status=status, kind=r.get("kind", "single"), name=r["name"], side=r["side"], horizon=r["horizon"], title=r["title"], trade=r.get("trade"), trigger=r.get("trigger"), why=r["why"], test=r.get("test"), confirm=r["confirm"], wrong=r["wrong"], risk=r["risk"],
                opened=r["opened"], review=r.get("review"), closed=r.get("closed"), result=r.get("result"), outcome=r.get("outcome"), pages=r.get("pages", []), legs=legs, pair=pair, plan=plan, follows=name, unit=unit, track=t, versus=versus, yen=leg("JPY") if versus else None, ways=r.get("ways", []),
                sources=[dict(title=src[i]["title"], url=src[i]["url"]) for i in r.get("src", [])], written=notes["written"]))
    # Sector pairs found by rule, with the ratio that makes both sides swing alike
    by = {s["id"]: s for s in sectors}; longs = [s for s in sectors if s["stage"] in LONG_STAGES and s["business"] in LONG_BIZ]; shorts = [s for s in sectors if s["stage"] in SHORT_STAGES and s["business"] in SHORT_BIZ]; screen = []
    for a in longs:
        for b in shorts:
            q = ratio(chist[f"x_{a['id']}"], chist[f"x_{b['id']}"], last)
            if q: screen.append(dict(id=f"{a['id']}-{b['id']}", long=a["name"], short=b["name"], long_fund=etf.get(a["id"]), short_fund=etf.get(b["id"]), long_future=FUTURES[a["id"]][0], short_future=FUTURES[b["id"]][0], long_per_point=FUTURES[a["id"]][1], short_per_point=FUTURES[b["id"]][1],
                long_stage=a["stage"], long_business=a["business"], short_stage=b["stage"], short_business=b["business"], gap_3m=round(a["m3"]-b["m3"], 1), ratio=q["short_per_long"], together=q["together"], as_of=last))
    screen.sort(key=lambda r: -r["gap_3m"])
    return dict(ideas=rows, pairscreen=screen)
