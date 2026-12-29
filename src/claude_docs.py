"""Prepares the copy of the dashboard on Claude, after its two data files are uploaded.

python src/claude_docs.py tables=<asset id> history=<asset id>
Writes out/claude/plan.json, which lists each document to write as {"path", "file_path"}.
"""
import datetime as dt, json, pathlib, sys
OUT = pathlib.Path(__file__).resolve().parent.parent / "out"; TO = OUT / "claude"; TO.mkdir(exist_ok=True)
FRED = "https://fred.stlouisfed.org"
INFO = dict(     # dataset: (title, description, link)
    history=("Chart history since 1967", "Every line on the charts. Daily series are thinned to one point a week.", FRED),
    latest=("Latest readings", "The newest value of each indicator, with earlier values and its signal.", FRED),
    risk=("Downturn risk score", "Today’s risk score, the odds that go with it and the two portfolio keys.", None),
    drivers=("Indicators in the risk score", "The 25 weighted indicators behind the score.", FRED),
    models=("Recession models", "The 12 rule-based models and their records.", FRED),
    episodes=("Every model signal", "When each model turned on and off since 1967.", None),
    bands=("What followed each level", "How often a recession followed each risk level since 1978.", None),
    summary=("Combined records", "The record of five or more models firing together.", None),
    cycle=("This cycle against earlier ones", "The current expansion lined up with earlier ones.", None),
    rules=("Two-key rule results", "What the portfolio rule would have returned since 1978.", None),
    states=("Results by case", "Stock returns in each of the four cases.", None),
    falls=("Largest falls", "Falls of 15% or more since 1978, with and without the rule.", None),
    gdpparts=("Parts of GDP", "What each part added to growth in the last five quarters.", FRED),
    shape=("Treasury yields by maturity", "The yield curve now, three months ago and a year ago.", FRED),
    world=("Major economies, World Bank", "Annual growth, inflation and unemployment for the two latest years.", None),
    calendar=("Next release dates", "Upcoming US releases and Fed decisions, kept by hand from published calendars.", None),
    fedproj=("Fed rate projections", "Median federal funds rate projected by Fed officials.", FRED),
    corp=("Company section facts", "The dates and counts the company pages quote.", None),
    sectors=("Company sectors", "Price stage, business condition, growth and margins for 11 sectors.", FRED),
    industries=("Industries", "The same for 53 industries, with Claude’s view of each.", FRED),
    companies=("Leading companies", "Quarterly results of 105 companies from their SEC filings.", "https://www.sec.gov/edgar"),
    rotation=("Sector rotation", "Each sector’s strength against the market over the last months.", FRED),
    stage_record=("Record of each stage", "What followed each price and business stage.", None),
    options=("What options markets expect", "Implied volatility against what markets have done.", FRED),
    forecasts=("Forecasts for next year", "Economists, Fed officials and the bond market side by side.", "https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters"),
    linked=("Industries and what usually moves them", "How each industry has moved with its usual driver.", FRED),
    notes=("Sector write-ups", "Claude’s reads, tailwinds, headwinds and sources.", None),
    events=("Calendar", "Company results, drug decisions, dividends and policy dates.", None),
    flags=("Flags", "Risks, possible opportunities and turning points, by rule and by Claude.", None),
    brief=("Claude’s read", "The overview and one read for each page.", None),
    ai=("AI briefing", "Models, news, the AI 2027 comparison, what is coming and project ideas, kept by Claude with sources.", None),
    cyber=("Cyber risk briefing", "Incidents, how attacks are changing, quantum risk and the state of encryption, kept by Claude with sources.", None),
    pairscreen=("Sector pairs found by rule", "Sectors that fit the long and short rules, with the ratio that makes both sides swing alike.", FRED),
    ideas=("Trade ideas", "Claude’s trade ideas, each with its test and what would prove it wrong. Not financial advice.", None),
    trends=("Trend section facts", "The dates and counts the trend pages quote.", None),
    themes=("Themes", "Each theme’s stage, attention, filings and Claude’s notes.", "https://efts.sec.gov/LATEST/search-index"),
    past_themes=("Past themes", "Earlier themes run through the same rules.", None),
    ipo_industries=("IPO filings by industry", "S-1 and F-1 documents in the last 90 days against a year earlier.", "https://www.sec.gov/edgar/search/"),
    ipo_filings=("Companies behind the IPO filings", "Each company that filed an S-1 or F-1 in the last 90 days, in the industries shown, with its latest document.", "https://www.sec.gov/edgar/search/"),
    ipo_filers=("New IPO filers", "First filings by companies that aren’t listed yet.", "https://www.sec.gov/edgar/search/"),
    spx=("S&P 500 options, summary", "What index options price now, in a few numbers.", "https://www.cboe.com/tradable_products/vix/vix_historical_data/"),
    spx_gauges=("S&P 500 options gauges", "Each measure against its own past five years.", "https://www.cboe.com/us/options/market_statistics/daily/"),
    spx_term=("Implied volatility by horizon", "From one day to one year, now and earlier.", "https://www.cboe.com/tradable_products/vix/vix_historical_data/"),
    spx_tests=("What followed unusual option readings", "The S&P 500 after each state, against all days.", None),
    infl_alt=("Inflation with method changes undone", "Today’s CPI with housing counted the pre-1983 way and the pre-1999 formula: an estimate.", FRED),
    infl_methods=("Inflation by measure", "Each official measure and the two estimates: latest rate, average since 2000 and purchasing power.", FRED),
    realestate=("Real estate, summary", "The national housing market this month: temperature, prices, supply and payments.", "https://www.realtor.com/research/data/"),
    re_check=("What followed each temperature", "Price changes in the 12 months after each reading, in the 200 largest metro areas.", "https://www.realtor.com/research/data/"),
    re_states=("Real estate by state", "Each state’s market temperature, asking prices, supply, speed of sale and affordability.", "https://www.realtor.com/research/data/"),
    vol_tenors=("Implied volatility by horizon", "The S&P 500 volatility index at each horizon from one day to one year, with changes, rank and the move priced.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_moves=("The move priced by days to expiry", "One standard deviation for 1 to 10 days and for 250 to 400 days.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_short=("Short-dated options, summary", "One-day and nine-day implied volatility and how the one-day price has compared with the next day’s move.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_days=("Priced against actual, day by day", "The one-day move priced each evening and the next day’s change, last 90 days.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_dow=("Priced against actual, by weekday", "Average priced and delivered one-day moves for each day of the week.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_long=("Long-dated options, summary", "One-year implied volatility, its gap to one month, and how it has compared with the following year.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_long_tests=("Where one-year volatility went next", "Change over six months by starting level.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vol_skew=("Tails and skew, summary", "Cboe’s left-tail and spot volatility indexes, the SKEW index and the correlation gap, with ranks.", "https://www.cboe.com/us/indices/indicesproducts/"),
    vx=("VIX futures", "Each monthly contract: settlement, changes, volume and open interest.", "https://www.cboe.com/us/futures/market_statistics/historical_data/"),
    vx_info=("VIX futures, summary", "The front two contracts against the VIX and the shape of the curve.", "https://www.cboe.com/us/futures/market_statistics/historical_data/"),
    stress=("Financial stress, summary", "How many of the six areas are calm, on watch or under stress.", None),
    stress_checks=("Financial stress checks", "Each check, its latest reading, its status and where Watch and Stress begin.", FRED))
ids = dict(a.split("=", 1) for a in sys.argv[1:]); assert set(ids) == {"tables", "history"}, "need tables=<id> and history=<id>"
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"); plan = []
def put(path, name, data): f = TO / name; f.write_text(json.dumps(data, ensure_ascii=False)); plan.append(dict(path=path, file_path=str(f)))
have = set(json.load(open(OUT / "tables.json"))["tables"]) | {"history"}
for n, (title, desc, link) in INFO.items():
    if n not in have: continue                                        # an optional section that is switched off
    f = "history" if n == "history" else "tables"
    d = dict(title=title, description=desc, source=dict(kind="file", url=f"/_blob/{ids[f]}", name=f"{f}.json", format="json"), updated=dict(at=now, by="Claude"), schedule="Weekday mornings and evenings, by a scheduled task", staleAfterHours=120)
    put(f"datasets/{n}", f"{n}.json", d | (dict(link=link) if link else {}))
for n in ("page.css", "page.js", "index.html"): put(f"files/{n}", f"file-{n}.json", dict(text=(OUT / n).read_text()))
(TO / "plan.json").write_text(json.dumps(plan, indent=1))
print("\n".join(f"{p['path']}  {pathlib.Path(p['file_path']).stat().st_size//1024} KB" for p in plan))
