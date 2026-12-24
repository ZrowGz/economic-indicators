"""Writes out/index.html (the page's body, used on Claude) and site/index.html (the same page as one self-contained file)."""
import json, pathlib, re, html
import narrative
SRC = pathlib.Path(__file__).resolve().parent; ROOT = SRC.parent; OUT = ROOT / "out"
rows = lambda n: json.load(open(OUT / f"{n}.json"))["rows"]
L = {r["id"]: r for r in rows("latest")}
F = json.load(open(OUT / "facts.json")); Y = F["wb_year"]
N = narrative.write(L, F)
def n(i, f="latest"): return f'<b class="ei-n" data-draw="num" data-id="{i}" data-f="{f}" data-source="latest" data-field="{f}" data-where="id={i}">—</b>'
def w(e, f): return f'<b class="ei-n" data-draw="wnum" data-e="{e}" data-f="{f}" data-source="world" data-field="{f}" data-where="economy={e}">—</b>'
def fp(h): return f'<b class="ei-n" data-draw="fp" data-h="{h}" data-source="fedproj" data-field="median" data-where="horizon={h}">—</b>'
def fill(t):
    t = re.sub(r"\{w:([^:}]+):(\w+)\}", lambda m: w(m[1], m[2]), t)
    t = re.sub(r"\{fp:([^}]+)\}", lambda m: fp(m[1]), t)
    return re.sub(r"\{(\w+)(?:\.(\w+))?\}", lambda m: n(m[1], m[2] or "latest"), t)

# id: (what it measures, for the economy, for markets, {options})
C = {
"gdp": ("Inflation-adjusted output, annualized change from the quarter before", "The broadest score for the economy. About 2% is close to its long-run pace, and two or more negative quarters usually go with a recession.", "Strong growth lifts profits, but when inflation is high it also keeps rates up. It is published late, so prices have usually moved already.", dict(type="bar", ref=0)),
"gdpnow": ("Atlanta Fed’s running estimate of growth for the quarter in progress", "Turns each new data release into a GDP forecast. It is most reliable late in the quarter and can swing by a point or more before then.", "A fast drop often pulls bond yields down, because investors start to doubt further rate increases.", dict(type="bar", ref=0)),
"cfnai": ("Chicago Fed index of 85 monthly indicators, 3-month average; 0 is trend growth", "Below -0.70 after an expansion has signaled a rising chance of recession. Well above zero for long periods points to building inflation.", "One number for “is growth above or below trend?” Cyclical stocks tend to do better while it is rising.", dict(ref=-.7, reft="Recession marker")),
"indpro": ("Output of factories, mines and utilities, 12-month change", "Factories feel a turn in demand early. A fall over 12 months has gone with most recessions, though also with some slowdowns that stayed mild.", "Matters most for industrials, materials, energy and transport companies.", dict(ref=0)),
"retail": ("Store and online sales after inflation, 12-month change", "Consumer spending is about two-thirds of US GDP. Taking inflation out shows whether people are buying more or only paying more.", "Weak real sales hurt retailers and other discretionary companies first, while staples hold up better.", dict(ref=0)),
"capex": ("Orders for business equipment, excluding aircraft and defense, 12-month change", "Shows whether companies are confident enough to invest. Orders lead equipment spending in GDP by a few months.", "Strength supports industrial and technology hardware earnings. Orders are not adjusted for inflation, so part of any rise is higher prices.", dict(ref=0)),
"cpi": ("What households pay, 12-month change", "Core leaves out food and energy to show the underlying trend. A wide gap between the two means energy or food is doing the pushing. October 2026 has no reading because no October 2025 index was published.", "A hotter number than expected usually lifts yields and the dollar and hits long-duration growth stocks hardest.", dict(s=["cpi", "cpi_core"], lg=["All items", "Core"], ref=2)),
"pce": ("The Fed’s preferred inflation gauge, 12-month change", "The Fed’s target is 2% on total PCE, and it watches core to judge where that is heading. Moving away from 2% means rates stay higher for longer.", "The number most directly tied to the next Fed decision, and so to short-term yields.", dict(s=["pce_core", "pce"], lg=["Core", "All items"], ref=2, reft="Fed target")),
"ppi": ("What producers receive for goods and services, 12-month change", "Costs here can reach consumer prices in later months, or shrink company margins if firms absorb them.", "Running well above CPI is a warning for profit margins, mainly at companies with little pricing power.", dict(ref=2)),
"oil": ("US benchmark crude, dollars per barrel", "Works like a tax on consumers and importers. Large, fast rises have come before several US recessions.", "Helps energy producers and exporters. Hurts airlines, transport and consumer stocks, and pushes up near-term inflation expectations.", {}),
"breakeven": ("Average inflation over 10 years implied by Treasury prices", "Shows whether investors trust the Fed to bring inflation back. Staying near 2% to 2.5% means they do.", "A break above 2.5% would push long yields up and favor inflation-protected bonds and commodities.", dict(ref=2)),
"payrolls": ("Jobs added or lost in the month, excluding farms", "The 3-month average matters more than one month, since early figures are often revised by tens of thousands.", "Usually the biggest scheduled market mover of the month. Weak jobs with high inflation is hard for the Fed, and for stocks.", dict(type="bar", ref=0)),
"unrate": ("Share of the labor force looking for work", "It lags the economy, but once it starts rising it has rarely stopped at a small increase. It can also fall because people leave the labor force.", "Low unemployment gives the Fed room to raise rates. A quick rise is what usually turns it toward cuts.", {}),
"claims": ("New unemployment benefit applications each week", "The fastest official sign of layoffs. A steady climb above 300,000 has gone with past recessions.", "A jump tends to lower Treasury yields and widen credit spreads within days.", {}),
"openings": ("Job openings for each unemployed person", "Around 1 is balanced. Above 1.5, employers compete for workers and wages speed up. Below 0.7, people struggle to find work.", "A tighter market supports consumer spending but squeezes labor-heavy companies.", dict(ref=1, reft="Balanced")),
"wages": ("Average private-sector hourly pay against consumer prices, 12-month change", "When pay trails prices, households lose buying power. Pay growth near 3% to 3.5% is roughly what 2% inflation allows for.", "Slower pay growth eases margin and services-inflation worries, but it weakens consumer demand.", dict(s=["wages", "wages_cpi"], lg=["Hourly pay", "CPI"])),
"sahm": ("Rise in 3-month average unemployment from its 12-month low, in points", "At 0.50 or more the US has usually already been in recession. The 2024 trigger was a false alarm.", "Crossing 0.50 tends to bring forward expectations of rate cuts.", dict(ref=.5, reft="Recession signal")),
"sentiment": ("University of Michigan survey, 1966 = 100", "Shows how people feel, mostly about prices. Spending has often held up through poor readings, so check it against real retail sales.", "Very low readings have often come before better stock returns, because a lot of gloom was already priced in.", {}),
"saving": ("Share of after-tax income that households save", "A low rate means spending relies on running down savings or borrowing, which leaves less cushion if jobs weaken.", "A rebound from low levels would mean slower consumer spending, a risk to discretionary companies.", {}),
"cards": ("Share of bank credit card balances 30 days or more late", "Shows stress among lower-income and younger borrowers first. Direction matters more than level.", "Watch for card lenders, subprime auto and buy-now-pay-later companies.", {}),
"mortgage": ("Freddie Mac average for a new 30-year fixed loan", "High rates freeze the market twice: buyers can’t afford to buy and owners with cheap loans won’t sell.", "Weighs on homebuilders, home improvement and mortgage lenders. It follows the 10-year Treasury yield.", {}),
"starts": ("New homes begun and permits issued, annual pace in thousands", "One of the best early indicators. Permits lead starts, and housing has turned down before most US recessions.", "Drives homebuilders, lumber, appliances and building products.", dict(s=["starts", "permits"], lg=["Starts", "Permits"])),
"homes": ("Case-Shiller national index, 12-month change", "Home equity is most families’ main asset. A rise smaller than inflation means homes are losing value in real terms.", "Steady prices protect mortgage bonds and bank loans. Large falls spread to the banks.", dict(ref=0)),
"fed": ("Top of the Federal Reserve’s target range", "Sets the cost of short-term borrowing. Changes take roughly a year or more to work fully through jobs and inflation.", "Higher rates raise the return on cash and lower what investors will pay for future profits.", dict(step=1)),
"y10": ("Yields on 10-year and 2-year Treasuries", "The 10-year sets mortgage and corporate borrowing costs. The 2-year mostly shows where investors expect the Fed to go.", "The benchmark every other asset is priced against. The higher it goes, the more stocks and real estate have to offer to compete.", dict(s=["y10", "y2"], lg=["10-year", "2-year"])),
"curve": ("Gap between 10-year and 2-year Treasury yields", "Below zero is called inverted and has come before most recessions since the 1970s, often by 6 to 24 months. The 2022–2024 inversion did not bring one.", "A steep curve helps banks, which borrow short and lend long. A flat one squeezes them.", dict(ref=0, reft="Inverted below")),
"curve3m": ("Gap between 10-year and 3-month Treasury yields", "The version the New York Fed uses in its recession model. It compares long yields with the Fed’s rate today, not with expectations.", "If this and the 10y–2y gap both go negative, the recession signal is stronger.", dict(ref=0, reft="Inverted below")),
"real10": ("10-year Treasury yield after expected inflation", "The true cost of borrowing for companies and governments. High real yields slow investment and housing.", "The main headwind for gold, growth stocks and unprofitable companies. It is good for new bond buyers, who lock in more buying power.", {}),
"m2": ("Cash, deposits and money funds, 12-month change", "Surged before the 2021–2022 inflation and shrank before it cooled, but the link was weak for decades before that.", "Faster money growth is loosely tied to stronger prices for risk assets.", dict(ref=0)),
"hy": ("Extra yield on junk bonds over Treasuries; FRED offers three years of history", "Rises when lenders expect more defaults. Above 6 points, weaker companies struggle to refinance.", "Often moves before stocks do. Tight spreads mean little reward for taking credit risk.", {}),
"nfci": ("Chicago Fed index of 105 measures; 0 is average, above 0 is tight", "Shows whether the Fed’s rate moves are actually reaching borrowers. Loose conditions work against rate increases.", "Loose conditions support risk assets, and also give the Fed a reason to do more.", dict(ref=0, reft="Tighter above")),
"sloos": ("Net share of banks tightening business loans to larger firms", "Tighter lending standards tend to slow hiring and investment two to four quarters later.", "Leads high-yield defaults. It matters most for small companies that rely on banks.", dict(ref=0)),
"vix": ("Stock swings the options market expects over the next 30 days", "Not an economic measure, but long spells above 30 hurt confidence and shut companies out of funding.", "Below 20 is calm. Spikes above 30 have often been closer to the end of a sell-off than the start.", dict(ref=20)),
"spx": ("Index level at the close", "A leading indicator in its own right. Falling wealth makes higher-income households spend less.", "A fall of 10% is a correction and 20% a bear market. Falls outside recessions have tended to be shorter and shallower.", {}),
"dollar": ("Fed index against major trading partners, January 2006 = 100", "A stronger dollar lowers import prices and hurts exporters. It also tightens conditions for countries that borrow in dollars.", "Headwind for US multinationals, commodities and emerging markets.", {}),
"copper": ("Global benchmark, dollars per metric ton", "Used in building, power and electronics, so it follows world industry and China in particular.", "Supports miners and exporters such as Chile and Australia. Supply trouble can lift it even when demand is weak.", {}),
"yen": ("Japanese yen needed to buy one US dollar", "A weak yen raises Japan’s import costs and pushes the Bank of Japan toward higher rates.", "Investors borrow cheaply in yen to buy other assets. A sudden rise in the yen forces them to sell, as in August 2024.", {}),
"ecb": ("European Central Bank’s main policy rate", "Sets borrowing costs across the euro area.", "The gap with the Fed’s rate is a main driver of the euro against the dollar.", dict(step=1)),
}
G = [(a, b, q, *N[a], ids) for a, b, q, ids in [
("growth", "Growth", "Is the economy expanding?", ["gdp","gdpnow","cfnai","indpro","retail","capex"]),
("inflation", "Inflation", "Are prices stable?", ["cpi","pce","ppi","oil","breakeven"]),
("labor", "Labor market", "Do people have work, and is pay keeping up?", ["payrolls","unrate","claims","openings","wages","sahm"]),
("households", "Households and housing", "Can consumers keep spending?", ["sentiment","saving","cards","mortgage","starts","homes"]),
("rates", "Fed and interest rates", "How expensive is money?", ["fed","y10","curve","curve3m","real10","m2"]),
("markets", "Credit and markets", "Are investors and lenders worried?", ["hy","nfci","sloos","vix","spx","dollar"]),
("world", "World", "What is happening outside the US?", ["copper","yen","ecb"])]]
def opt(i): return C[i][3]
def chart(i, mini=False):
    o = opt(i); s = ",".join(o.get("s", [i])[:1] if mini else o.get("s", [i]))
    a = f' data-ref="{o["ref"]}"' if "ref" in o and not mini else ""
    if "reft" in o and not mini: a += f' data-reft="{o["reft"]}"'
    if "type" in o: a += ' data-type="bar"'
    if "step" in o: a += ' data-step="1"'
    return f'<div class="ei-chart{" ei-mini" if mini else ""}" data-draw="chart" data-id="{i}" data-s="{s}"{a} data-source="history"></div>'
def legend(lg): return '<div class="ei-lg">' + "".join(f'<span><i class="ei-sw" data-i="{k}"></i>{t}</span>' for k, t in enumerate(lg)) + "</div>"
def chip(i): return f'<span class="ei-chip" data-draw="chip" data-id="{i}" data-source="latest" data-field="signal" data-where="id={i}">—</span>'
def links(i): return " ".join(f'<a href="https://fred.stlouisfed.org/series/{s}" target="_blank" rel="noopener">{s}</a>' for s in L[i]["fred_series"].split())
def asof(i): return f'<span data-draw="asof" data-id="{i}" data-source="latest" data-field="as_of" data-where="id={i}">—</span>'
def card(i):
    d, e, m, o = C[i]; r = L[i]
    prev = "Month ago" if r["freq"] in "DW" else "Previous"
    basis = f' <span class="ei-basis" data-draw="txt" data-id="{i}" data-f="basis" data-source="latest" data-field="basis" data-where="id={i}">—</span>' if r["basis"] else ""
    return f'''<article class="ei-card" id="card-{i}" data-embeddable>
<div class="ei-top"><h3>{html.escape(r["indicator"])}</h3>{chip(i)}</div>
<p class="ei-def">{d}</p>
<div class="ei-big">{n(i)}</div>
<p class="ei-cmp"><span>{prev} {n(i,"previous")}</span><span>Year ago {n(i,"year_ago")}</span>{basis}</p>
{legend(o["lg"]) if "lg" in o else ""}{chart(i)}
<dl class="ei-why"><dt>Economy</dt><dd>{e}</dd><dt>Markets</dt><dd>{m}</dd></dl>
<p class="ei-src">{asof(i)} · FRED {links(i)}{" · No newer data for a while" if r["late"] else ""}</p></article>'''
def tile(i, name):
    return f'''<article class="ei-card ei-tile" id="tile-{i}" data-embeddable><div class="ei-top"><h3>{name}</h3>{chip(i)}</div><div class="ei-big">{n(i)}</div><p class="ei-cmp"><span>Year ago {n(i,"year_ago")}</span></p>{chart(i, True)}<p class="ei-src">{asof(i)}</p></article>'''
def cnt(g, k): return f'<b data-draw="cnt" data-g="{g}" data-f="{k}" data-source="signals" data-field="{k}" data-where="group={g}">—</b>'
def counts(g): return "".join(f'<span class="ei-chip" data-k="{k}">{cnt(g,k.lower())} {k.lower()}</span>' for k in ("Calm","Watch","Stress"))
def table(cap, heads, rows, cls=""):
    return f'<div class="ei-scroll"><table class="ei-t {cls}"><thead><tr>' + "".join(f'<th scope="col">{h}</th>' for h in heads) + "</tr></thead><tbody>" + "".join("<tr>" + f'<th scope="row">{r[0]}</th>' + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>" for r in rows) + "</tbody></table></div>"

lead, ovtext, mix, assets = N["overview"]
paths = [
("Soft landing", "Core PCE falls toward 2.5% while unemployment stays under 4.5%", "Stocks broadly, bonds, small companies", "Cash, the dollar"),
("Overheating", "GDPNow runs above 2.5%, core inflation keeps rising, oil stays high", "Commodities, energy, short-term and inflation-protected bonds", "Long bonds, expensive growth stocks"),
("Stagflation", "Payrolls turn negative while core PCE stays above 3%", "Cash, gold, energy, staples", "Stocks and long bonds together, consumer discretionary"),
("Recession", "Claims pass 300,000, Sahm indicator reaches 0.50, junk spreads pass 6 points", "Long government bonds, defensive stocks", "Credit, cyclicals, commodities, banks"),
]
late_start = [(r["rank_since"], r["indicator"]) for r in L.values() if int(r["rank_since"]) > 2008]
since = ", ".join(f"{y} for {html.escape(n)}" for y, n in late_start)
allnav = [("overview", "Overview")] + [(g[0], g[1]) for g in G]
nav = "".join(f'<button type="button" class="ei-tab" data-go="{a}" aria-pressed="{"true" if a=="overview" else "false"}">{b}</button>' for a, b in allnav)
ov = f'''<section class="ei-page" id="overview">
<h2 class="ei-lead">{lead}</h2>
<p class="ei-p">{fill(ovtext)}</p>
<div class="ei-counts" id="signal-counts"><span>Across all indicators</span>{counts("All")}</div>
<div class="ei-grid ei-tiles">{"".join(tile(i, t) for i, t in [("gdp","Real GDP growth"),("unrate","Unemployment"),("pce","Core PCE inflation"),("fed","Fed funds (upper)"),("y10","10-year Treasury"),("hy","Junk bond spread"),("spx","S&amp;P 500"),("oil","Oil (WTI)")])}</div>
<h2 id="h-areas">The seven areas</h2>
<div class="ei-areas">{"".join(f'<div class="ei-area"><div><h3>{g[1]}</h3><p>{g[3]}</p></div><div class="ei-counts">{counts(g[1])}</div><button type="button" class="ei-open" data-go="{g[0]}" aria-label="Open {g[1]}">Open</button></div>' for g in G)}</div>
<h2 id="h-assets">What this mix has usually meant for markets</h2>
<p class="ei-p">{mix}</p>
{table("", ["Asset", "Typical effect now", "What would change it"], assets)}
<h2 id="h-paths">Four ways it could go from here</h2>
{table("", ["Path", "You would see", "Tends to help", "Tends to hurt"], paths)}
<h2 id="h-next">Next dates</h2>
<div class="ei-scroll"><table class="ei-t" data-source="calendar" data-row-key="event"><thead><tr><th scope="col" data-field="date">Date</th><th scope="col" data-field="event">Event</th><th scope="col" data-field="why">Why it matters now</th></tr></thead><tbody data-draw="cal"></tbody></table></div>
<h2 id="h-all">Every reading</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="latest" data-row-key="id"><thead><tr><th scope="col" data-field="indicator">Indicator</th><th scope="col" data-field="signal">Signal</th><th scope="col" class="r" data-field="latest">Latest</th><th scope="col" class="r" data-field="previous">Previous*</th><th scope="col" class="r" data-field="year_ago">Year ago</th><th scope="col" class="r" data-field="pct_rank">Percentile†</th><th scope="col" data-field="as_of">As of</th></tr></thead><tbody data-draw="all"></tbody></table></div>
<p class="ei-src">* A month earlier for daily and weekly series. † Share of readings since 2006 that were lower, or since the series starts on FRED if later: {since}.</p>
<details class="ei-det"><summary>How the signals are set</summary>
<p class="ei-p">Calm, Watch and Stress show how much pressure a reading puts on growth or asset prices. A few cut-offs are established (the Sahm rule at 0.50, the Chicago Fed’s -0.70, an inverted yield curve). The rest are judgment calls based on past ranges, so treat them as prompts to look closer. The commentary is also chosen by fixed rules from the same numbers each time the page is rebuilt. Anything between the two columns is Watch.</p>
<div class="ei-scroll"><table class="ei-t" data-source="latest" data-row-key="id"><thead><tr><th scope="col" data-field="indicator">Indicator</th><th scope="col" data-field="calm_if">Calm</th><th scope="col" data-field="stress_if">Stress</th></tr></thead><tbody data-draw="rules"></tbody></table></div></details>
</section>'''
def world_extra():
    return f'''<article class="ei-card" id="card-yields" data-embeddable><div class="ei-top"><h3>10-year government yields</h3></div><p class="ei-def">Monthly average, percent</p>{legend(["US","UK","Canada","Germany","Japan"])}<div class="ei-chart" data-draw="chart" data-id="yields" data-s="g_us,g_uk,g_ca,g_de,g_jp" data-source="history"></div><dl class="ei-why"><dt>Economy</dt><dd>When yields rise everywhere at once, the cause is usually global: inflation, heavy government borrowing or central banks tightening together.</dd><dt>Markets</dt><dd>Japan matters most. Its investors own large amounts of foreign bonds, and higher yields at home can bring that money back.</dd></dl><p class="ei-src">FRED {" ".join(f'<a href="https://fred.stlouisfed.org/series/{s}" target="_blank" rel="noopener">{s}</a>' for s in ["DGS10","IRLTLT01GBM156N","IRLTLT01CAM156N","IRLTLT01DEM156N","IRLTLT01JPM156N"])}</p></article>'''
missing = f"The World Bank has no {Y} inflation figure for the US yet." if F["us_inflation_missing"] else ""
wt = f'''<h2 id="h-econ">Major economies compared</h2><p class="ei-p">Annual figures, percent. For the euro area and World rows, inflation is the median across member countries, so it differs from the published euro area rate. {missing}</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="world" data-row-key="economy"><thead><tr><th scope="col" data-field="economy">Economy</th><th scope="col" class="r" data-field="growth_{Y-1}">Growth {Y-1}</th><th scope="col" class="r" data-field="growth_{Y}">Growth {Y}</th><th scope="col" class="r" data-field="inflation_{Y-1}">Inflation {Y-1}</th><th scope="col" class="r" data-field="inflation_{Y}">Inflation {Y}</th><th scope="col" class="r" data-field="unemployment_{Y}">Unemployment {Y}</th></tr></thead><tbody data-draw="world"></tbody></table></div>'''
pages = "".join(f'''<section class="ei-page" id="{a}" hidden><p class="ei-q">{q}</p><h2 class="ei-lead">{h}</h2><div class="ei-now"><p class="ei-p">{fill(t)}</p><p class="ei-p"><strong>For markets.</strong> {fill(m)}</p></div><div class="ei-counts">{counts(b)}</div><div class="ei-grid">{(world_extra() if a=="world" else "")+"".join(card(i) for i in ids)}</div>{wt if a=="world" else ""}</section>''' for a, b, q, h, t, m, ids in G)
import datetime as dt
D = dt.date.fromisoformat(F["built"]); built = f"{D:%B} {D.day}, {D.year}"
css = (SRC/"page.css").read_text(); js = (SRC/"page.js").read_text()
out = f'''<meta name="dash-one-writer"><meta name="dash-form" content="dashboard">
<style>{css}</style>
<div class="ei">
<header><h1>US economic indicators</h1><p class="ei-sub">What each number says about the economy and what it tends to mean for markets. Updated {built}.</p></header>
<div class="ei-bar"><nav class="ei-tabs" aria-label="Areas">{nav}</nav><div class="ei-range" role="group" aria-label="Chart period"><button type="button" data-y="1" aria-pressed="false">1Y</button><button type="button" data-y="3" aria-pressed="true">3Y</button><button type="button" data-y="10" aria-pressed="false">10Y</button><button type="button" data-y="99" aria-pressed="false">Since 2006</button></div></div>
{ov}{pages}
<footer class="ei-src ei-foot">Shaded bands are US recessions dated by the NBER. Daily series are drawn weekly; headline numbers use the latest day. ISM surveys are left out because their data is licensed and not on FRED.</footer>
</div>
<script>{js}</script>'''
(OUT / "index.html").write_text(out)
ids = [i for g in G for i in g[6]]; assert sorted(ids) == sorted(L) == sorted(C), set(L) ^ set(ids)

# The standalone page: the same body, a small stand-in for Claude's `dash` object, D3 and the data, all in one file
body, _ = out.split("<script>", 1)
data = {n: rows(n) for n in ("latest", "world", "fedproj", "calendar")}
hist = {}
for r in rows("history"): hist.setdefault(r["s"], []).append([r["d"], r["v"]])
data["history"] = hist
safe = lambda t: t.replace("</", "<\\/")
SITE = ROOT / "site"; SITE.mkdir(exist_ok=True)
(SITE / "index.html").write_text(f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>US economic indicators</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M1 12l4-5 3 3 6-8' fill='none' stroke='%23257de0' stroke-width='2'/%3E%3C/svg%3E">
<style>{(SRC/"site.css").read_text()}</style></head><body><main id="dash-root">{body}</main>
<script>{(ROOT/"vendor/d3.min.js").read_text()}</script>
<script>window.DATA={safe(json.dumps(data, separators=(",", ":"), ensure_ascii=False))};</script>
<script>{(SRC/"standalone.js").read_text()}</script>
<script>(() => {{{js}}})();</script></body></html>''')
print(f"out/index.html {len(out)//1024} KB, site/index.html {(SITE/'index.html').stat().st_size//1024} KB")
print("Headline:", lead)
