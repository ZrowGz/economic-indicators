"""Inflation measured other ways: the official alternatives, and an estimate of today's CPI with two past method changes undone.

Nobody outside the Bureau of Labor Statistics can recompute the CPI with its old methods, because that takes the price records themselves.
What can be done from published data:
  - compare the official measures that use different methods (chained CPI, the PCE index, the CPI for older households, the CPI without shelter);
  - put housing back the way it was counted before 1983, as house prices and mortgage interest instead of owners' equivalent rent, which is
    an estimate built here from FHFA house prices and Freddie Mac mortgage rates with the December 1982 weights;
  - add back the BLS's own estimate of what the 1999 change of averaging formula took off (0.28 points a year).
"""
import collections

FRED_IDS = ["CPIAUCNS", "CUUR0000SEHC", "HPIPONM226S", "MORTGAGE30US", "SUUR0000SA0", "PCEPI", "CPIEALL", "CWUR0000SA0", "CUUR0000SA0L2", "MEHOINUSA646N"]
W_PRICE, W_INTEREST = 9.9, 9.8          # share of the CPI in December 1982: home purchase, and mortgage interest
FORMULA = 0.28                          # points a year the geometric mean formula took off, by the BLS's estimate (Greenlees and McClelland, 2008)
START = "2000-01"

def build(load):
    def monthly(s):
        g = collections.defaultdict(list)
        for d, v in load(s): g[d[:7]].append(v)
        return {k: sum(v)/len(v) for k, v in g.items()}
    def back(k, n=12): t = int(k[:4])*12+int(k[5:7])-1-n; return f"{t//12}-{t%12+1:02d}"
    def yoy(x, k): return 100*(x[k]/x[back(k)]-1) if k in x and back(k) in x and x[back(k)] else None
    def avg(x, k, n=12): ks = [back(k, i) for i in range(n)]; return sum(x[q] for q in ks)/n if all(q in x for q in ks) else None
    cpi, oer, hp, rate = monthly("CPIAUCNS"), monthly("CUUR0000SEHC"), monthly("HPIPONM226S"), monthly("MORTGAGE30US")
    official = dict(cpi=cpi, chained=monthly("SUUR0000SA0"), pce=monthly("PCEPI"), older=monthly("CPIEALL"), workers=monthly("CWUR0000SA0"), noshelter=monthly("CUUR0000SA0L2"))
    # the last month every part of the estimate has: house prices arrive two months after the CPI
    months = [k for k in sorted(cpi) if k >= "1992-01"]; house, both, parts = {}, {}, {}
    for k in months:
        c, o, h, a, b = yoy(cpi, k), yoy(oer, k), yoy(hp, k), avg(rate, k), avg(rate, back(k))
        if None in (c, o, h, a, b): continue
        interest = 100*((1+h/100)*(a/b)-1)                                                  # mortgage interest cost: the price of the house times the rate on the loan
        house[k] = c+W_PRICE/100*(h-o)+W_INTEREST/100*(interest-o); both[k] = house[k]+(FORMULA if k >= "2000-01" else 0)
        parts[k] = dict(cpi=c, oer=o, prices=h, interest=interest, d_price=W_PRICE/100*(h-o), d_interest=W_INTEREST/100*(interest-o))
    last = max(house); hist = {}
    day = lambda k: k+"-01"
    for name, x in official.items(): hist["im_"+name] = [(day(k), round(yoy(x, k), 2)) for k in sorted(x) if k >= "1990-01" and yoy(x, k) is not None]
    hist["im_house"] = [(day(k), round(v, 2)) for k, v in sorted(house.items())]; hist["im_both"] = [(day(k), round(v, 2)) for k, v in sorted(both.items())]
    # what $100 of January 2000 buys: official indexes directly; the two estimates by compounding their 12-month rates month by month
    def worth(x, end): return 100*x[START]/x[end] if START in x and end in x else None
    def compound(r):
        lvl, out = 1.0, {}
        for k in sorted(r):
            if k < START: continue
            if k > START: lvl *= (1+r[k]/100)**(1/12)
            out[k] = 100/lvl
        return out
    ph, pb = compound(house), compound(both)
    for name in ("cpi", "chained", "pce"): hist["ip_"+name] = [(day(k), round(100*official[name][START]/official[name][k], 1)) for k in sorted(official[name]) if k >= START]
    hist["ip_house"] = [(day(k), round(v, 1)) for k, v in sorted(ph.items())]; hist["ip_both"] = [(day(k), round(v, 1)) for k, v in sorted(pb.items())]
    def row(i, name, what, now, ago, w, as_of, kind): return dict(id=i, measure=name, what=what, now=None if now is None else round(now, 1), year_ago=None if ago is None else round(ago, 1), worth=None if w is None else round(w, 1),
                                                                 yearly=None if w is None else round(100*((100/w)**(12/max(1, (int(as_of[:4])-2000)*12+int(as_of[5:7])-1))-1), 2), as_of=day(as_of), kind=kind)
    rows = []
    names = dict(cpi=("CPI, as reported", "The headline index for all urban households."), chained=("Chained CPI", "Lets the basket change as shoppers switch between goods. The newest method; used for tax brackets since 2018."),
                 pce=("PCE price index", "The Fed’s target measure. Covers spending made on households’ behalf, such as employer health insurance, and reweights every month."),
                 older=("CPI for households 62 and older", "An experimental index with more weight on medical care and housing."), workers=("CPI for wage earners", "Used to set Social Security increases."),
                 noshelter=("CPI without shelter", "Leaves out rent and owners’ equivalent rent, the parts measured most indirectly."))
    for i, (name, what) in names.items():
        x = official[i]; e = max(x); rows.append(row(i, name, what, yoy(x, e), yoy(x, back(e)), worth(x, e), e, "Official"))
    rows.append(row("house", "CPI with housing counted the pre-1983 way", "Our estimate: house prices and mortgage interest in place of owners’ equivalent rent.", house[last], house.get(back(last)), ph[last], last, "Estimate"))
    rows.append(row("both", "…and with the pre-1999 averaging formula too", "The estimate above plus 0.28 points a year, the BLS’s figure for what the formula change took off.", both[last], both.get(back(last)), pb[last], last, "Estimate"))
    p = parts[last]; peak = max(house, key=house.get); gap = sorted(house[k]-parts[k]["cpi"] for k in house)
    inc = dict((int(d[:4]), v) for d, v in load("MEHOINUSA646N")); y0, y1 = min(inc), max(inc); c0, c1 = cpi[f"{y0}-06"], cpi[f"{y1}-06"]
    info = dict(id="now", as_of=day(last), cpi=round(p["cpi"], 1), house=round(house[last], 1), both=round(both[last], 1), oer=round(p["oer"], 1), prices=round(p["prices"], 1), interest=round(p["interest"], 1),
                d_price=round(p["d_price"], 2), d_interest=round(p["d_interest"], 2), formula=FORMULA, peak=round(house[peak], 1), peak_month=day(peak), peak_cpi=round(parts[peak]["cpi"], 1),
                low=round(min(house.values()), 1), low_month=day(min(house, key=house.get)), gap_median=round(gap[len(gap)//2], 2), higher_share=round(100*sum(g > 0 for g in gap)/len(gap)),
                worth_cpi=round(worth(cpi, last), 1), worth_house=round(ph[last], 1), worth_both=round(pb[last], 1), w_price=W_PRICE, w_interest=W_INTEREST,
                income_first=y0, income_last=y1, income_times=round(inc[y1]/inc[y0], 1), cpi_times=round(c1/c0, 1), add7_times=round(c1/c0*1.07**(y1-y0)), add7_real=round(100*(inc[y1]/inc[y0]/(c1/c0*1.07**(y1-y0))-1)))
    return dict(infl_methods=rows, infl_alt=[info]), hist
