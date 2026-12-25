"""Six checks on the financial system: credit, banks, the Treasury market, short-term funding, volatility and jobs.

Three of them (junk bond spreads, the VIX, unemployment) are indicators the dashboard already follows. This adds the plumbing:
bank shares and deposits, borrowing from the Fed, repo rates against the Fed's own rate, and demand at Treasury auctions.

python src/stress.py           fetch new Treasury auction results into raw/ (the build on GitHub also saves them to data/treasury/auctions.csv)

A reading is on Watch when it is worse than four in five of its own past readings, and on Stress when worse than nineteen in twenty.
"""
import bisect, csv, datetime as dt, json, os, pathlib, sys, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "raw"; SAVED = ROOT / "data/treasury/auctions.csv"; NEW = RAW / "auctions_new.csv"
FRED_IDS = ["SOFR", "IORB", "SOFR99", "RPONTSYD", "WLCFLPCL", "DPSSCBW027SBOG", "NASDAQBANK"]
COLS = ["date", "type", "term", "bid_to_cover", "dealer_share", "indirect_share", "high_yield"]; TODAY = dt.date.today()

# ---------------------------------------------------------------- Treasury auctions
def auctions():
    rows = {}
    for f in (SAVED, NEW):
        if f.exists():
            for r in csv.DictReader(open(f)): rows[(r["date"], r["type"], r["term"])] = r
    return [rows[k] for k in sorted(rows)]
def fetch(save=False):
    have = auctions(); since = max((r["date"] for r in have), default="2004-12-31"); num = lambda v: None if v in (None, "", "null") else float(v); out = {(r["date"], r["type"], r["term"]): r for r in have}; got = 0
    q = dict(fields="auction_date,security_type,security_term,bid_to_cover_ratio,primary_dealer_accepted,indirect_bidder_accepted,total_accepted,high_yield", filter=f"auction_date:gt:{since},security_type:in:(Note,Bond)", sort="auction_date")
    try:
        page = 1
        while page:
            url = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?"+urllib.parse.urlencode(q)+f"&page%5Bsize%5D=5000&page%5Bnumber%5D={page}"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "economic-indicators-dashboard/1.0"}), timeout=60) as r: j = json.loads(r.read())
            for a in j["data"]:
                btc, tot, pd_, ind = num(a.get("bid_to_cover_ratio")), num(a.get("total_accepted")), num(a.get("primary_dealer_accepted")), num(a.get("indirect_bidder_accepted"))
                if not btc or not tot or a["auction_date"] > TODAY.isoformat(): continue                       # announced but not yet held
                out[(a["auction_date"], a["security_type"], a["security_term"])] = dict(date=a["auction_date"], type=a["security_type"], term=a["security_term"], bid_to_cover=round(btc, 3), dealer_share="" if pd_ is None else round(100*pd_/tot, 2), indirect_share="" if ind is None else round(100*ind/tot, 2), high_yield=a.get("high_yield") if a.get("high_yield") not in (None, "null") else ""); got += 1
            page = page+1 if j.get("meta", {}).get("total-pages", 1) > page else 0
    except Exception as e: print(f"::warning::Treasury auction results could not be downloaded ({type(e).__name__}: {str(e)[:80]})"); return
    f = SAVED if save else NEW; f.parent.mkdir(parents=True, exist_ok=True); w = csv.DictWriter(open(f, "w", newline=""), COLS); w.writeheader(); [w.writerow(out[k]) for k in sorted(out)]
    print(f"Treasury auctions: {got} new results, {len(out)} on file, to {max(k[0] for k in out) if out else 'none'}")

# ---------------------------------------------------------------- readings
def thin(x):
    recent = (TODAY-dt.timedelta(days=400)).isoformat(); w = {}
    for d, v in x: w[d if d >= recent else dt.date.fromisoformat(d).isocalendar()[:2] if d >= "2012" else d[:7]] = (d, round(v, 3))
    return sorted(w.values())
def build(load, latest):
    """load(id) gives a FRED series as (date, value) pairs. latest is the table of indicators the dashboard already judges."""
    L = {r["id"]: r for r in latest}; rows, hist = [], {}
    def old(i, area, name, what):                                                           # an indicator judged elsewhere on the dashboard
        r = L[i]; show = lambda v: f"{v:,.{r['decimals']}f}{'%' if r['unit'] == '%' else ' '+r['unit'] if r['unit'] else ''}"
        rows.append(dict(id=i, area=area, measure=name, value=r["latest"], shown=show(r["latest"]), before=r["previous"], before_shown=show(r["previous"]), before_word="A month ago" if r["freq"] in ("D", "W") else "Month before", status=r["signal"], stale=False, calm_at=r["calm_if"], stress_at=r["stress_if"], what=what, as_of=r["as_of"], series=None, card="card-"+i))
    def new(i, area, name, unit, dec, x, worse, what, floor=None, ago=5, fmt=None, years=None):
        """x: (date, value) pairs. worse: 1 if higher is worse, -1 if lower is. floor: a level the reading must pass before it can count at all."""
        if len(x) < 60: return
        past = [q for d, q in x if not years or d >= (TODAY-dt.timedelta(days=365*years)).isoformat()]      # for markets whose structure has changed, only recent years are a fair yardstick
        v = sorted(q*worse for q in past); q80, q95 = v[int(.8*(len(v)-1))]*worse, v[int(.95*(len(v)-1))]*worse; cur = x[-1][1]; bad = lambda t: cur*worse > t*worse and (floor is None or cur*worse >= floor*worse)
        w80, w95 = (max(q80*worse, floor*worse)*worse, max(q95*worse, floor*worse)*worse) if floor is not None else (q80, q95)
        stale = (TODAY-dt.date.fromisoformat(x[-1][0])).days > 45                                # too old to judge today by: shown, dated and left out of the count
        f = fmt or (lambda t: f"{t:,.{dec}f}{unit}"); side = "above" if worse > 0 else "below"; calm = "or less" if worse > 0 else "or higher"
        rows.append(dict(id=i, area=area, measure=name, value=round(cur, dec+1), shown=f(cur), before=round(x[-1-ago][1], dec+1), before_shown=f(x[-1-ago][1]), before_word="A week ago" if ago == 5 else "A month ago" if ago in (4, 21) else "Earlier", status=None if stale else "Stress" if bad(q95) else "Watch" if bad(q80) else "Calm", stale=stale,
                         calm_at=f"{f(w80)} {calm}", stress_at=f"{side} {f(w95)}", what=what, as_of=x[-1][0], series="z_"+i, card=None)); hist["z_"+i] = thin(x)
    old("hy", "Credit", "Junk bond spread", "The extra yield investors demand to lend to weaker companies. It widens when they expect defaults.")
    # banks
    bank = load("NASDAQBANK"); hi = []; top = 0
    for k, (d, v) in enumerate(bank): top = max(q for _, q in bank[max(0, k-251):k+1]); hi.append((d, 100*(v/top-1)))
    new("bankfall", "Banks", "Bank shares, from their 52-week high", "%", 0, hi, -1, "The Nasdaq Bank Index, mostly regional and community banks. Investors sell banks first when they fear loan losses or a run.")
    dep = load("DPSSCBW027SBOG"); new("deposits", "Banks", "Deposits at smaller banks, 13-week change", "%", 1, [(d, 100*(v/dep[k-13][1]-1)) for k, (d, v) in enumerate(dep) if k >= 13], -1, "Money leaving smaller banks is what a run looks like in the weekly data. It fell fastest in March 2023.", ago=4)
    new("window", "Banks", "Banks’ emergency borrowing from the Fed", " bn", 1, [(d, v/1000) for d, v in load("WLCFLPCL")], 1, "Loans from the Fed’s discount window, in billions of dollars. Banks avoid it unless they need cash quickly.", floor=10, ago=4, fmt=lambda t: f"${t:,.1f} bn")
    # Treasury market
    A = [a for a in auctions() if a["bid_to_cover"]]
    if len(A) > 100:
        avg = lambda k, n=8: [(A[j]["date"], sum(float(a[k]) for a in A[j-n+1:j+1])/n) for j in range(n-1, len(A)) if all(a[k] != "" for a in A[j-n+1:j+1])]
        new("cover", "Treasury market", "Bids for each dollar sold at auction", "", 2, avg("bid_to_cover"), -1, "The average over the last eight sales of Treasury notes and bonds, judged against the past ten years. A falling figure means buyers are less eager to fund the government.", ago=4, years=10)
        new("dealers", "Treasury market", "Share left with dealers at auction", "%", 1, avg("dealer_share"), 1, "The part of the last eight note and bond sales that banks’ dealing desks had to take because other buyers didn’t, judged against the past ten years. High means weak demand.", ago=4, years=10)
    # short-term funding
    sofr, iorb, tail = dict(load("SOFR")), dict(load("IORB")), dict(load("SOFR99"))
    new("repo", "Short-term funding", "Overnight repo rate against the Fed’s rate", " bp", 0, [(d, 100*(sofr[d]-iorb[d])) for d in sorted(sofr) if d in iorb], 1, "SOFR, the rate on overnight loans backed by Treasuries, minus the rate the Fed pays banks on reserves, in hundredths of a point. When cash is scarce, repo rates climb above the Fed’s rate.")
    new("repotail", "Short-term funding", "What the most stretched borrowers pay extra", " bp", 0, [(d, 100*(tail[d]-sofr[d])) for d in sorted(sofr) if d in tail], 1, "The rate paid by the costliest 1% of overnight repo loans, minus the typical rate. It widens when some borrowers are struggling to find cash.")
    rp = load("RPONTSYD"); five = [(d, sum(q for _, q in rp[max(0, k-4):k+1])/len(rp[max(0, k-4):k+1])) for k, (d, v) in enumerate(rp)]
    new("fedrepo", "Short-term funding", "Cash borrowed from the Fed’s repo window", " bn", 1, five, 1, "Five-day average, in billions of dollars. The Fed lends against Treasuries to anyone short of cash overnight; steady use means private lenders have pulled back.", floor=5, fmt=lambda t: f"${t:,.1f} bn")
    old("vix", "Volatility", "Expected volatility (VIX)", "The swing in the S&P 500 that options are pricing. It jumps when investors rush to protect themselves.")
    old("unrate", "Jobs", "Unemployment rate", "Rising unemployment turns financial stress into loan losses, and loan losses into more stress.")
    old("sahm", "Jobs", "Rise in unemployment from its low", "The Sahm indicator: the three-month average rate against its low of the past year. Half a point has marked the start of every recession since 1970.")
    order = ["Credit", "Banks", "Treasury market", "Short-term funding", "Volatility", "Jobs"]; rank = {"Calm": 0, "Watch": 1, "Stress": 2}
    areas = {a: max((r["status"] for r in rows if r["area"] == a and r["status"]), key=rank.get, default=None) for a in order}
    for r in rows: r["area_no"] = order.index(r["area"])+1; r["area_status"] = areas[r["area"]]
    rows.sort(key=lambda r: r["area_no"]); have = [a for a in order if areas[a]]
    info = dict(id="now", areas=len(have), calm=sum(areas[a] == "Calm" for a in have), watch=sum(areas[a] == "Watch" for a in have), stress=sum(areas[a] == "Stress" for a in have), on_watch=", ".join(a for a in have if areas[a] == "Watch"), in_stress=", ".join(a for a in have if areas[a] == "Stress"), missing=", ".join(a for a in order if not areas[a]))
    flags = [dict(id="s-"+r["id"], kind="risk", page="stress", weight=8.2, source="Rule", url=None, title=f"Financial stress: {r['measure'][0].lower()+r['measure'][1:]}", detail=f"The reading is {r['shown']}, worse than nineteen in twenty of its past readings. {r['what']}") for r in rows if r["status"] == "Stress" and r["series"]]
    return dict(stress=[info], stress_checks=rows), hist, flags

if __name__ == "__main__": fetch("--save" in sys.argv or bool(os.environ.get("GITHUB_ACTIONS")))
