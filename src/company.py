"""Turns SEC company filings (XBRL) into clean quarterly figures. Fourth quarters and cash-flow quarters are worked out by subtraction, because companies report them only as totals."""
import datetime as dt
D = dt.date.fromisoformat
TAGS = dict(
    revenue=["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenuesNetOfInterestExpense", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "RegulatedAndUnregulatedOperatingRevenue", "RealEstateRevenueNet", "SalesRevenueGoodsNet"],
    operating=["OperatingIncomeLoss"],
    pretax=["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments", "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"],
    net=["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"],
    eps=["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "IncomeLossFromContinuingOperationsPerDilutedShare", "EarningsPerShareBasic"],
    gross=["GrossProfit"],
    capex=["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    cash_ops=["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    buybacks=["PaymentsForRepurchaseOfCommonStock"],
    dividend=["CommonStockDividendsPerShareDeclared", "CommonStockDividendsPerShareCashPaid"])
STOCK = dict(inventory=["InventoryNet", "InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings"], shares=["CommonStockSharesOutstanding"])

def values(f): return max(f["units"].values(), key=len)
def flow(f):
    """{quarter end: value} for one tag. Later filings win, so restated figures replace the originals."""
    spans, q = {}, {}
    for u in values(f):
        if "start" in u: spans[u["start"], u["end"]] = max(spans.get((u["start"], u["end"]), ("", 0)), (u["filed"], u["val"]))
    spans = {(D(a), D(b)): v for (a, b), (_, v) in spans.items()}
    for (a, b), v in spans.items():
        if 70 <= (b-a).days <= 105: q[b] = v
    for (a, b), v in sorted(spans.items(), key=lambda x: x[0][1]-x[0][0]):               # a longer total less the total to the quarter before it, same start
        if b in q or not 160 <= (b-a).days <= 380: continue
        short = [(e, w) for (s, e), w in spans.items() if s == a and 70 <= (b-e).days <= 105]
        if short: q[b] = v-max(short)[1]
        elif (b-a).days > 340:
            parts = sorted(e for e in q if a < e < b)
            if len(parts) == 3 and (b-parts[-1]).days <= 105: q[b] = v-sum(q[e] for e in parts)
    return dict(sorted(q.items()))
def flows(facts, tags):
    """Companies change tags over the years. Start from the one that is most up to date (the larger figure if two are), then go back in time with others only where they agree."""
    found = [q for t in tags if t in facts and (q := flow(facts[t]))]
    if not found: return {}
    last = max(max(q) for q in found); fresh = [q for q in found if (last-max(q)).days < 45]; out = dict(max(fresh, key=lambda q: abs(q[max(q)])))
    for q in sorted((q for q in found), key=lambda q: -len(q)):
        both = [e for e in q if e in out]
        if both and sum(abs(q[e]-out[e]) <= .03*abs(out[e] or 1) for e in both) < .8*len(both): continue
        for e, v in q.items():
            if not any(abs((e-o).days) < 20 for o in out): out[e] = v
    return dict(sorted(out.items()))
def levels(facts, tags):
    out = {}
    for tag in tags:
        f = facts.get(tag)
        if not f: continue
        best = {}
        for u in values(f): best[u["end"]] = max(best.get(u["end"], ("", 0)), (u["filed"], u["val"]))
        for e, (_, v) in best.items(): out.setdefault(D(e), v)
    return dict(sorted(out.items()))
def extract(docs, since="2009-01-01"):
    """Figures from one company, or from a company and the one it took over from (Exxon re-registered in 2026)."""
    f = {}
    for doc in docs:
        for tag, v in doc["facts"].get("us-gaap", {}).items():
            if tag in f: [f[tag]["units"].setdefault(u, []).extend(x) for u, x in v["units"].items()]
            else: f[tag] = {"units": {u: list(x) for u, x in v["units"].items()}}
    r = {k: flows(f, t) for k, t in TAGS.items()} | {k: levels(f, t) for k, t in STOCK.items()}
    return {k: {d.isoformat(): v for d, v in x.items() if d.isoformat() >= since} for k, x in r.items()}
def reports(sub):
    """Dates of earnings releases (8-K item 2.02), newest first."""
    r = sub["filings"]["recent"]; ds = [d for d, f, i in zip(r["filingDate"], r["form"], r["items"]) if f == "8-K" and "2.02" in i]
    out = []
    for d in ds:
        if not out or (D(out[-1])-D(d)).days > 45: out.append(d)
        else: out[-1] = d if len(out) > 1 and abs((D(out[-2])-D(d)).days-91) < abs((D(out[-2])-D(out[-1])).days-91) else out[-1]
    return out
