"""Writes out/index.html (the page's body, used on Claude) and site/index.html (the same page as one self-contained file)."""
import json, pathlib, re, html, shutil
import narrative, corp
SRC = pathlib.Path(__file__).resolve().parent; ROOT = SRC.parent; OUT = ROOT / "out"
TABLES = json.load(open(OUT / "tables.json")); rows = lambda n: TABLES["tables"][n]
L = {r["id"]: r for r in rows("latest")}
F = json.load(open(OUT / "facts.json")); Y = F["wb_year"]
N = narrative.write(L, F); K = rows("risk")[0]
def n(i, f="latest"): return f'<b class="ei-n" data-draw="num" data-id="{i}" data-f="{f}" data-source="latest" data-field="{f}" data-where="id={i}">—</b>'
def w(e, f): return f'<b class="ei-n" data-draw="wnum" data-e="{e}" data-f="{f}" data-source="world" data-field="{f}" data-where="economy={e}">—</b>'
def fp(h): return f'<b class="ei-n" data-draw="fp" data-h="{h}" data-source="fedproj" data-field="median" data-where="horizon={h}">—</b>'
def cell(src, key, val, f, unit=None, dec=0, tag="b"):
    """One number from a table: which table, which row, which column."""
    u = "" if unit is None else f' data-u="{unit}"' + (f' data-dec="{dec}"' if dec else "")
    return f'<{tag} class="ei-n" data-draw="cell"{u} data-source="{src}" data-field="{f}" data-where="{key}={val}">—</{tag}>'
def rk(f, unit="", dec=0): return cell("risk", "id", "now", f, unit, dec, "span")
def strip(cells, cls=""):
    """The dark data strip: small label over a figure. Each cell is (label, figure) or (label, figure, tone)."""
    return f'<dl class="ei-strip {cls}">' + "".join(f'<div{f" data-tone={c[2]}" if len(c) > 2 and c[2] else ""}><dt>{c[0]}</dt><dd>{c[1]}</dd></div>' for c in cells) + "</dl>"
def fill(t):
    t = re.sub(r"\{risk:(\w+)([%]?)\}", lambda m: cell("risk", "id", "now", m[1], m[2], 1 if m[1] in ("gdp_implied", "trend_gap", "close_gap") else 0), t)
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
"philly": ("Factories in the Philadelphia Fed’s region: share growing minus share shrinking", "Among the first reports of each month. Readings below -10 for several months have gone with every recession since 1970, and with some slowdowns that stayed out of recession.", "Moves industrial and small-company stocks. The parts on prices and orders often shift bond yields the same morning.", dict(ref=0)),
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
"income": ("Personal income after inflation, without government benefits, 12-month change", "One of the measures used to date recessions. Spending can outrun income for a while, but not for long.", "Weak real income usually shows up next in retail, travel and restaurant earnings.", dict(ref=0)),
"spending": ("Consumer spending after inflation, 12-month change", "About two-thirds of GDP. It rarely shrinks outside a recession.", "The best single check on whether consumer companies’ sales can keep growing.", dict(ref=0)),
"saving": ("Share of after-tax income that households save", "A low rate means spending relies on running down savings or borrowing, which leaves less cushion if jobs weaken.", "A rebound from low levels would mean slower consumer spending, a risk to discretionary companies.", {}),
"cards": ("Share of bank credit card balances 30 days or more late", "Shows stress among lower-income and younger borrowers first. Direction matters more than level.", "Watch for card lenders, subprime auto and buy-now-pay-later companies.", {}),
"mortgage": ("Freddie Mac average for a new 30-year fixed loan", "High rates freeze the market twice: buyers can’t afford to buy and owners with cheap loans won’t sell.", "Weighs on homebuilders, home improvement and mortgage lenders. It follows the 10-year Treasury yield.", {}),
"starts": ("New homes begun and permits issued, annual pace in thousands", "One of the best early indicators. Permits lead starts, and housing has turned down before most US recessions.", "Drives homebuilders, lumber, appliances and building products.", dict(s=["starts", "permits"], lg=["Starts", "Permits"])),
"newhomes": ("New single-family homes sold, annual pace in thousands", "Reacts to mortgage rates faster than almost anything else, and each sale brings building work and furniture with it.", "Leads homebuilder earnings. Watch it with starts: builders cut back when unsold homes pile up.", {}),
"homes": ("Case-Shiller national index, 12-month change", "Home equity is most families’ main asset. A rise smaller than inflation means homes are losing value in real terms.", "Steady prices protect mortgage bonds and bank loans. Large falls spread to the banks.", dict(ref=0)),
"fed": ("Top of the Federal Reserve’s target range", "Sets the cost of short-term borrowing. Changes take roughly a year or more to work fully through jobs and inflation.", "Higher rates raise the return on cash and lower what investors will pay for future profits.", dict(step=1)),
"y10": ("Yields on 10-year and 2-year Treasuries", "The 10-year sets mortgage and corporate borrowing costs. The 2-year mostly shows where investors expect the Fed to go.", "The benchmark every other asset is priced against. The higher it goes, the more stocks and real estate have to offer to compete.", dict(s=["y10", "y2"], lg=["10-year", "2-year"])),
"curve": ("Gap between 10-year and 2-year Treasury yields", "Below zero is called inverted and has come before most recessions since the 1970s, often by 6 to 24 months. The 2022–2024 inversion did not bring one.", "A steep curve helps banks, which borrow short and lend long. A flat one squeezes them.", dict(ref=0, reft="Inverted below")),
"curve3m": ("Gap between 10-year and 3-month Treasury yields", "The version the New York Fed uses in its recession model. It compares long yields with the Fed’s rate today, not with expectations.", "If this and the 10y–2y gap both go negative, the recession signal is stronger.", dict(ref=0, reft="Inverted below")),
"real10": ("10-year Treasury yield after expected inflation", "The true cost of borrowing for companies and governments. High real yields slow investment and housing.", "The main headwind for gold, growth stocks and unprofitable companies. It is good for new bond buyers, who lock in more buying power.", {}),
"fedbs": ("Change in the Fed’s total assets over 13 weeks, billions of dollars", "Buying bonds adds money to the banking system and selling them drains it. Large, fast changes have come in crises.", "Stocks have tended to do better when it is growing. The link is loose, and mostly comes from 2009–2021.", dict(ref=0)),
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
("growth", "Growth", "Is the economy expanding?", ["gdp","gdpnow","cfnai","indpro","philly","retail","capex"]),
("inflation", "Inflation", "Are prices stable?", ["cpi","pce","ppi","oil","breakeven"]),
("labor", "Labor market", "Do people have work, and is pay keeping up?", ["payrolls","unrate","claims","openings","wages","sahm"]),
("households", "Households and housing", "Can consumers keep spending?", ["sentiment","income","spending","saving","cards","mortgage","starts","newhomes","homes"]),
("rates", "Fed and interest rates", "How expensive is money?", ["fed","y10","curve","curve3m","real10","fedbs","m2"]),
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
    basis = f'<p class="ei-cmp"><span class="ei-basis" data-draw="txt" data-id="{i}" data-f="basis" data-source="latest" data-field="basis" data-where="id={i}">—</span></p>' if r["basis"] else ""
    cells = [(prev, n(i, "previous")), ("Year ago", n(i, "year_ago"))]
    if r["before_recessions"] is not None: cells.append(("Before recessions", n(i, "before_recessions")))
    if r["risk_weight"] is not None: cells.append(("Weight in risk score", cell("latest", "id", i, "risk_weight", "%", 1), r["risk_color"]))
    return f'''<article class="ei-card" id="card-{i}" data-embeddable>
<div class="ei-top"><h3>{html.escape(r["indicator"])}</h3>{chip(i)}</div>
<p class="ei-def">{d}</p>
<div class="ei-big">{n(i)}</div>{basis}
{strip(cells)}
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
LV = [("Low", "Recessions have rarely followed."), ("Guarded", "Some warning signs. Most came to nothing."), ("Elevated", "Several strong indicators are flashing."), ("High", "A recession has usually been close or under way."), ("Severe", "A recession has almost always been under way.")]
BANDS = rows("bands"); lvl = K["level_no"]
def gauge():
    """Five equal steps, with the marker placed by how far the score is through its step."""
    b = BANDS[lvl-1]; pos = 20*(lvl-1) + 20*min(1, max(0, (K["score"]-b["low"])/(b["high"]-b["low"])))
    steps = "".join(f'<li data-lv="{i+1}"{" aria-current=true" if i+1 == lvl else ""}><span>{n}</span><small>{BANDS[i]["low"]}{"+" if i == 4 else f"–{BANDS[i]["high"]-1}"}</small></li>' for i, (n, _) in enumerate(LV))
    return f'<div class="ei-gauge"><i style="left:{pos:.1f}%"></i><ol>{steps}</ol></div>'
def colors(scope, every=False):
    b = "".join(f'<button type="button" class="ei-color" data-color="{c}" data-scope="{scope}" aria-pressed="false"><span class="ei-dot" data-c="{c}"></span>{cell("colors", "color", c, "n", "", 0)} {c.lower()}<small>{cell("colors", "color", c, "weight", "%", 0, "span")} of the weight</small></button>' for c in ("Red", "Amber", "Green"))
    if every: b = f'<button type="button" class="ei-color" data-color="All" data-scope="{scope}" aria-pressed="true">All {cell("colors", "color", "All", "n", "", 0)}<small>sorted by effect</small></button>' + b
    return f'<div class="ei-colors" role="group" aria-label="Show indicators by color">{b}</div>'
def alert(scope, compact=False):
    tone = lambda v, a, b: "Red" if v >= b else "Amber" if v >= a else "Green"
    return f'''<div class="ei-alert{" ei-compact" if compact else ""}" id="alert-{scope}" data-embeddable>
<div class="ei-alert-top"><div class="ei-score" data-lv="{lvl}"><span class="ei-cap">Downturn risk</span><div><strong>{rk("score")}</strong><em>{K["level"]}</em></div><span class="ei-cap">Score out of 100</span></div>{gauge()}</div>
{strip([("Recession now", rk("chance_now", "%"), tone(K["chance_now"], 10, 40)), ("Within 6 months", rk("chance_6m", "%"), tone(K["chance_6m"], 15, 40)), ("Within 12 months", rk("chance_12m", "%"), tone(K["chance_12m"], 25, 50)), ("Models signaling", f'{rk("models_on")}<small> of {rk("models")}</small>', tone(K["models_on"], 3, 5)), ("3 months ago", rk("three_months_ago")), ("5-year high", rk("high_5y"))], "hero")}
<p class="ei-cap ei-note">Recession odds: how often one was under way, or began in time, in the 100 past months most like this one</p>
</div>'''
RT = N["risk"]; PT = N["portfolio"]
READ = lambda k: f'<div class="ei-read" data-draw="brief" data-key="{k}" data-source="brief"></div>'
th = lambda f, t, c="": f'<th scope="col"{f' class="{c}"' if c else ""}{f' data-field="{f}"' if f else ""}>{t}</th>'
BOARD = f'''<div class="ei-scroll"><table class="ei-t ei-all ei-board" data-source="sectors" data-row-key="id"><thead><tr>{th("", "Sector")}{th("stage", "Shares")}{th("m3", "3 months", "r")}{th("m12", "12 months", "r")}{th("off_high", "From high", "r")}{th("business", "Business")}{th("growth", "Sales growth", "r")}{th("", "Margin vs own past")}{th("", "Next results")}</tr></thead><tbody data-draw="board"></tbody></table></div>'''
def driver_list(scope): return f'<div class="ei-drivers" data-draw="drivers" data-scope="{scope}" data-source="drivers"></div>'

SEC = [("overview", "Overview", []), ("economy", "Economy", [("risk", "Downturn risk"), ("models", "Recession models"), ("stress", "Financial stress")]+[q for g in G for q in ([(g[0], g[1])]+([("inflalt", "Inflation by other methods")] if g[0] == "inflation" and "infl_alt" in TABLES["tables"] else [])+([("yieldcurve", "Yield curve over time")] if g[0] == "rates" else []))]),
       ("companies-all", "Companies", [("companies", "At a glance"), ("cycles", "Cycles"), ("calendar", "Calendar")]+[("s-"+i, n) for i, (n, _) in corp.SECTORS.items()]),
       ("trends-all", "Trends", [("trends", "Radar"), ("themes", "Themes"), ("pipeline", "New listings"), ("themecheck", "Track record")]),
       *([("realestate", "Real estate", [])] if "realestate" in TABLES["tables"] else []),
       *([("spx-all", "Options", [("spx", "At a glance"), *([("spx0", "Short-dated"), ("spxlong", "Long-dated"), ("spxcurve", "The curve over time")] if "vol_short" in TABLES["tables"] else []), ("spxmore", "Skew and put/call"), ("spxtests", "What followed")])] if "spx" in TABLES["tables"] else []), *([("ai-cyber", "AI and cyber", [(i, n) for i, n in (("ai", "AI"), ("cyber", "Cyber risk")) if i in TABLES["tables"]])] if "ai" in TABLES["tables"] or "cyber" in TABLES["tables"] else []),
       ("todo", "What to do", [("portfolio", "The two-key rule"), ("ideas", "Trade ideas")]) if "ideas" in TABLES["tables"] else ("portfolio", "What to do", [])]
first = {"economy": "risk", "companies-all": "companies", "trends-all": "trends", "spx-all": "spx", "todo": "portfolio", "ai-cyber": "ai" if "ai" in TABLES["tables"] else "cyber"}
tab = lambda a, b: f'<button type="button" class="ei-tab" data-go="{a}" aria-pressed="false">{b}</button>'
nav = '<div class="ei-tabs ei-main">'+"".join(f'<button type="button" class="ei-tab" data-section="{i}" data-go="{first.get(i, i)}" aria-pressed="{"true" if i == "overview" else "false"}">{n}</button>' for i, n, _ in SEC)+"</div>"
nav += "".join(f'<div class="ei-tabs ei-sub-tabs" data-of="{i}" hidden>{"".join(tab(a, b) for a, b in ps)}</div>' for i, _, ps in SEC if ps)
late_start = [(r["rank_since"], r["indicator"]) for r in L.values() if int(r["rank_since"]) > 2008]
since = ", ".join(f"{y} for {html.escape(n)}" for y, n in late_start)

ov = f'''<section class="ei-page" id="overview">
{alert("ov", True)}
<p class="ei-stressline" data-draw="stressline" data-source="stress"></p>{'<p class="ei-stressline" data-draw="reline" data-source="realestate"></p>' if 'realestate' in TABLES['tables'] else ''}
{'<div class="ei-idealine" data-draw="idealine" data-source="ideas"></div>' if 'ideas' in TABLES['tables'] else ''}
<h2 id="h-scorehist">The Risk Score Over Time</h2>
<p class="ei-p">Each bar is one month, colored by its risk level; gray bands are recessions. Select a month to see every indicator that went into the score then, and how many points each added.</p>
<div class="ei-card" data-draw="scorehist" data-source="history bands drivers"></div>
<p class="ei-src ei-gap">Each month’s score uses a model fitted only on what was known by then. The readings are today’s revised figures, not the first ones published, so this is close to what the score would have said at the time, not exact.</p>
<h2 id="h-flags">Worth noticing</h2>
<p class="ei-p">Everything that is turning, looks risky or doesn’t add up, ranked by how much it matters. Each line is one finding: select it for the detail, or use the button to go to its page.</p>
<div data-draw="flags" data-scope="all" data-view="list" data-source="flags"></div>
<div class="ei-read ei-big-read" id="claudes-read" data-draw="brief" data-key="overview" data-source="brief"></div>
<h2 id="h-behind">What’s behind the risk score</h2>
<p class="ei-p">Each of the 25 indicators is green, amber or red for recession risk, and counts in proportion to how well it has warned in the past. Choose a color to see what’s in it.</p>
{colors("ov")}{driver_list("ov")}
<p class="ei-links"><button type="button" class="ei-open" data-go="risk">See the full breakdown</button><button type="button" class="ei-open" data-go="portfolio">See what to do about it</button></p>
<h2 id="h-key">Key numbers</h2>
<p class="ei-p"><strong>{lead}.</strong> {fill(ovtext)}</p>
<div class="ei-grid ei-tiles">{"".join(tile(i, t) for i, t in [("gdp","Real GDP growth"),("unrate","Unemployment"),("pce","Core PCE inflation"),("fed","Fed funds (upper)"),("y10","10-year Treasury"),("hy","Junk bond spread"),("spx","S&amp;P 500"),("oil","Oil (WTI)")])}</div>
<h2 id="h-sectors">Company sectors</h2>
{BOARD}
<h2 id="h-areas">The economy by area</h2>
<p class="ei-p">Calm, Watch and Stress describe pressure on growth or prices today. That is a wider question than recession risk: high inflation is Stress here even when a recession looks unlikely.</p>
<div class="ei-areas">{"".join(f'<div class="ei-area"><div><h3>{g[1]}</h3><p>{g[3]}</p></div><div class="ei-counts">{counts(g[1])}</div><button type="button" class="ei-open" data-go="{g[0]}" aria-label="Open {g[1]}">Open</button></div>' for g in G)}</div>
<h2 id="h-next">Next dates</h2>
<div class="ei-scroll"><table class="ei-t" data-source="calendar" data-row-key="event"><thead><tr><th scope="col" data-field="date">Date</th><th scope="col" data-field="event">Event</th><th scope="col" data-field="why">Why it matters</th></tr></thead><tbody data-draw="cal"></tbody></table></div>
<h2 id="h-all">Every reading</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="latest" data-row-key="id"><thead><tr><th scope="col" data-field="indicator">Indicator</th><th scope="col" data-field="signal">Signal</th><th scope="col" class="r" data-field="latest">Latest</th><th scope="col" class="r" data-field="previous">Previous*</th><th scope="col" class="r" data-field="year_ago">Year ago</th><th scope="col" class="r" data-field="pct_rank">Percentile†</th><th scope="col" data-field="as_of">As of</th></tr></thead><tbody data-draw="all"></tbody></table></div>
<p class="ei-src">* A month earlier for daily and weekly series. † Share of readings since 2006 that were lower, or since the series starts on FRED if later: {since}.</p>
<details class="ei-det"><summary>How the Calm, Watch and Stress signals are set</summary>
<p class="ei-p">A few cut-offs are established (the Sahm rule at 0.50, the Chicago Fed’s -0.70, an inverted yield curve). The rest are judgment calls based on past ranges, so treat them as prompts to look closer. The commentary is also chosen by fixed rules from the same numbers each time the page is rebuilt. Anything between the two columns is Watch.</p>
<div class="ei-scroll"><table class="ei-t" data-source="latest" data-row-key="id"><thead><tr><th scope="col" data-field="indicator">Indicator</th><th scope="col" data-field="calm_if">Calm</th><th scope="col" data-field="stress_if">Stress</th></tr></thead><tbody data-draw="rules"></tbody></table></div></details>
</section>'''

# ---- Downturn risk
FAM = [("Interest rates", "Set the price of all other borrowing. They act first and slowest, which is why they carry the most weight for a warning."),
 ("Credit", "When lenders pull back, even healthy companies cut spending. Credit turns slowdowns into recessions."),
 ("Jobs", "Pay funds most consumer spending. Job losses feed on themselves, so this group decides how deep a downturn gets."),
 ("Housing", "A small share of GDP, but it swings the most and has led most recessions."),
 ("Business activity", "Factories, orders and sales. A smaller share of the economy than they were, but quick to turn when demand drops."),
 ("Consumers", "About two-thirds of GDP, but spending holds up until late, so it warns less than its size suggests."),
 ("Prices", "High inflation and oil shocks cut real pay and stop the Fed from helping."),
 ("Stock market", "Fast but jumpy. Many falls came to nothing, so it gets a modest weight."),
 ("Forecasters", "Good at recognizing a recession, poor at predicting one.")]
fams = {r["family"] for r in rows("drivers")}
famrows = "".join(f'<tr><th scope="row">{f}</th><td class="ei-barcell"><span class="ei-wbar" data-draw="wbar" data-key="{f}" data-source="families" data-field="weight" data-where="family={f}"></span></td><td class="r">{cell("families", "family", f, "weight", "%", 1)}</td><td>{t}</td></tr>' for f, t in FAM if f in fams)
risk_page = f'''<section class="ei-page" id="risk" data-long hidden>
<h2 class="ei-lead">{RT[0]}</h2><p class="ei-p">{fill(RT[1])}</p>
{alert("risk")}
{READ("risk")}
<h2 id="h-score">The score since 1978</h2>
<p class="ei-p">Each past point uses only what had been published by then, though with today’s revised figures. It rose before or around the start of all six recessions, but it gave no warning before the pandemic in 2020, and it stayed high through 2022 and 2023 without a recession.</p>
<div class="ei-card"><div class="ei-chart ei-tall" data-draw="chart" data-id="score" data-s="score" data-name="Downturn risk score" data-dec="0" data-levels="1" data-source="history"></div></div>
<h2 id="h-drivers">What’s behind it</h2>
<p class="ei-p">The bar shows how much each indicator can add to the score (its weight). The filled part is how much it adds now. Select one for its chart, its history and the reading at which its color changes.</p>
{colors("risk", True)}{driver_list("risk")}
<div class="ei-two"><div><h2 id="h-moves">What moved in the past month</h2><div class="ei-scroll"><table class="ei-t ei-fit" data-source="drivers" data-row-key="id"><thead><tr><th scope="col" data-field="indicator">Indicator</th><th scope="col" class="r" data-field="month_ago">Month ago</th><th scope="col" class="r" data-field="reading">Now</th><th scope="col" class="r" data-field="points_change">Score</th><th scope="col" data-field="move">Direction</th></tr></thead><tbody data-draw="moves"></tbody></table></div></div>
<div><h2 id="h-trip">Closest to turning</h2><div class="ei-scroll"><table class="ei-t ei-fit" data-source="drivers" data-row-key="id"><thead><tr><th scope="col" data-field="indicator">Indicator</th><th scope="col" class="r" data-field="reading">Now</th><th scope="col">Next color at</th><th scope="col" class="r" data-field="if_red">Adds if red</th></tr></thead><tbody data-draw="trip"></tbody></table></div></div></div>
<h2 id="h-bands">What followed each level</h2>
<p class="ei-p">Share of past months at each level when a recession was under way or began within the period, 1978 to now. There were only six recessions in that time, so read these as rough odds.</p>
<div class="ei-scroll"><table class="ei-t ei-fit" data-source="bands" data-row-key="level"><thead><tr><th scope="col" data-field="level">Level</th><th scope="col">Score</th><th scope="col" class="r" data-field="share">Share of months</th><th scope="col" class="r" data-field="within_6m">Within 6 months</th><th scope="col" class="r" data-field="within_12m">Within 12 months</th></tr></thead><tbody data-draw="bands"></tbody></table></div>
<h2 id="h-weights">How much each group counts</h2>
<p class="ei-p">Weights come from the record since 1967: the better an indicator’s readings before recessions stood out from calm times, the more it counts. A group counts as much as its best member plus a little for each that agrees, so six job series can’t outvote the yield curve.</p>
<div class="ei-scroll"><table class="ei-t"><thead><tr><th scope="col">Group</th><th scope="col"></th><th scope="col" class="r">Weight</th><th scope="col">Why it matters to the economy</th></tr></thead><tbody>{famrows}</tbody></table></div>
<details class="ei-det"><summary>How the score is worked out, and its limits</summary>
<p class="ei-p">For each indicator, a logistic curve turns its reading into a chance of recession within six months. The score is the weighted average of those chances. The curves and weights are refitted every January using only outcomes known by then. An indicator is amber when its reading makes a recession more likely than average, and red when it makes it at least twice as likely.</p>
<p class="ei-p">The three chances at the top answer a simpler question: in the 100 past months with the most similar score, how often did a recession follow? Tested this way, the score ranked recession periods above calm ones {rk("test_6m")} times out of 100 (50 would be a coin toss).</p>
<p class="ei-p">Two things make past results look better than they would have been. The data has since been revised, and I chose the list of indicators knowing which recessions happened. No score like this can see a pandemic, a war or a bank run coming.</p></details>
</section>'''.replace("and I chose the list of indicators knowing", "and the list of indicators was chosen knowing")

# ---- Recession models
MODELS = rows("models")
def stage_card(n, name, text):
    return f'<div class="ei-stage"><span class="ei-cap">{n}. {name}</span><strong>{cell("stages", "stage", name, "on", "", 0, "span")}<small> of {cell("stages", "stage", name, "n", "", 0, "span")} signaling</small></strong><p>{text}</p></div>'
LANE = '<div class="ei-lg ei-lanekey"><span><i class="ei-key" data-k="early"></i>Signal before a recession</span><span><i class="ei-key" data-k="late"></i>Signal after it began</span><span><i class="ei-key" data-k="false"></i>False alarm</span><span><i class="ei-key" data-k="rec"></i>Recession</span></div>'
def model_card(m):
    i = m["id"]; c = lambda f, u="", d=0: cell("models", "id", i, f, u, d, "span"); state = {"Signal": "Red", "Close": "Amber", "Clear": "Green"}[m["state"]]
    src = " ".join(f'<a href="https://fred.stlouisfed.org/series/{s}" target="_blank" rel="noopener">{s}</a>' for s in m["fred_series"].split())
    src = f"FRED {src}" if src else "Philadelphia Fed, Survey of Professional Forecasters" if i == "spf" else "13 series used in the risk score"
    return f'''<article class="ei-card" id="model-{i}" data-embeddable><div class="ei-top"><h3>{m["model"]}</h3><span class="ei-state" data-tone="{state}">{m["state"]}</span></div>
{strip([("Now", c("reading", m["unit"], m["decimals"]), state), ("Signals when", f'<span class="ei-word">{m["trigger_words"]}</span>'), ("Recessions caught", f'{c("caught")}<small> of {c("of")}</small>'), ("False alarms", c("false_alarms"), "Amber" if m["false_alarms"] > 1 else ""), ("Typical lead", c("lead", "mo", 0)), ("Range", f'{c("lead_min", "mo", 0)}<small> to </small>{c("lead_max", "mo", 0)}')], "six")}
<div class="ei-chart" data-draw="chart" data-id="m_{i}" data-s="m_{i}" data-name="{m["model"]}" data-unit="{m["unit"]}" data-dec="{m["decimals"]}" data-ref="{m["trigger"]}" data-lane="{i}" data-source="history episodes"></div>
<dl class="ei-why"><dt>How it’s built</dt><dd>{m["how"]}</dd><dt>How to read it</dt><dd>{m["read"]}</dd></dl><p class="ei-src">Since {m["since"]} · {src}</p></article>'''
def stage(n, name): return f'<h2 id="h-stage{n}">{n}. {name}</h2><div class="ei-grid ei-wide">{"".join(model_card(m) for m in MODELS if m["stage"] == name)}</div>'
cyc_card = lambda kind, title, text, leg, src: f'<article class="ei-card" id="cycle-{kind}" data-embeddable><h3>{title}</h3><p class="ei-def">{text}</p>{leg}<div class="ei-chart ei-tall" data-draw="cycle" data-kind="{kind}" data-source="cycle"></div>{src}</article>'
CL = '<div class="ei-lg"><span><i class="ei-sw" data-i="0"></i>Now</span><span><i class="ei-sw ei-avg"></i>Average of earlier ones</span><span><i class="ei-key" data-k="range"></i>Highest and lowest</span></div>'
models_page = f'''<section class="ei-page" id="models" data-long hidden>
<h2 class="ei-lead">{RT[2]}</h2>
<p class="ei-p">These 12 models are a second opinion on the risk score. Each follows one simple rule, is right or wrong on its own, and is grouped by when it has usually fired. Recessions tend to light them up from left to right. The rules are simple and round, but they were set knowing the history, so their records flatter them.</p>
<div class="ei-stages">{stage_card(1, "Early warning", "Usually fire 2 to 14 months before a recession. Easily fooled, so treat them as a reason to prepare.")}{stage_card(2, "Turning point", "Usually fire within a month or so of the start. Several at once is serious.")}{stage_card(3, "Confirmation", "Fire 2 to 3 months after the start, and are rarely wrong. The official announcement usually comes much later.")}</div>
<h2 id="h-map">Every signal since 1967</h2>
<p class="ei-p">Look for a column of bars around each gray band. Five or more of the 12 fired together around {cell("summary", "id", "count", "caught", "", 0)} of the {cell("summary", "id", "count", "of", "", 0)} recessions since 1972. False alarms: {cell("summary", "id", "count", "false_alarms", "", 0)}.</p>
{LANE}<div class="ei-card"><div class="ei-chart ei-lanes" data-draw="lanes" data-source="episodes models"></div></div>
<h3 class="ei-sub3">Models signaling at once</h3><div class="ei-card"><div class="ei-chart" data-draw="chart" data-id="count" data-s="count" data-name="Models signaling" data-dec="0" data-ref="5" data-reft="Five or more" data-step="1" data-source="history"></div></div>
<p class="ei-src ei-gap">In each chart below, the line is the model’s reading and the strip under it shows when it signaled. Lead is counted from when the data was published: +5 mo means five months before the recession began, -2 mo means two months after.</p>
{stage(1, "Early warning")}{stage(2, "Turning point")}{stage(3, "Confirmation")}
<h2 id="h-cycle">Where we are in the cycle</h2>
<div class="ei-grid ei-wide">{cyc_card("expansion", "This expansion against earlier ones", "Business cycle index added up month by month from the end of the last recession. Steeper is faster growth. The first year is inflated by the rebound from the 2020 shutdowns.", CL, f'<p class="ei-src">Months since the recession ended. This one is {rk("expansion_months")} months old; earlier ones since 1970 averaged {rk("expansion_average")}.</p>')}{cyc_card("approach", "Is this how recessions begin?", "The risk score over the 24 months before each recession since 1980 and the 12 months after it began, against the past 24 months.", CL, '<p class="ei-src">0 is the month a recession began, or today for the current line.</p>')}</div>
</section>'''

# ---- What to do
ST = K["state"]
def st(i, f, u="%"): return cell("states", "id", i, f, u, 1 if f in ("ret", "swing") else 0, "span")
def quad(i, title, head, items):
    return f'''<article class="ei-quad" id="state-{i}"{' aria-current="true"' if i == ST else ''}><p class="ei-cap">{head}{'<b class="ei-here">You are here</b>' if i == ST else ''}</p><h3>{title}</h3><ul>{"".join(f"<li>{x}</li>" for x in items)}</ul>
{strip([("S&amp;P 500 a year", st(i, "ret")), ("Swings a year", st(i, "swing")), ("Recession in 6 mo", st(i, "recession")), ("Share of time", st(i, "share"))])}</article>'''
quads = quad("calm-up", "Stay invested", "Risk low, prices rising", ["Keep your normal mix and rebalance on schedule.", "Put new money in as usual.", "Use the calm to decide what you’d cut first in a downturn, and write it down."]) + \
 quad("calm-down", "Hold through it", "Risk low, prices falling", ["Don’t sell because prices fell. Falls without recession risk have usually recovered fastest.", "If stocks have slipped below your target share, top them up.", "Check the risk score weekly. If it reaches Guarded while prices are still falling, go defensive."]) + \
 quad("raised-up", "Prepare, but don’t sell", "Risk raised, prices rising", ["Stay in stocks. This has been the best-paying box of the four, and leaving early has cost the most.", "Pay down margin and floating-rate debt. Trim positions that have grown too large.", "Shift toward companies with low debt and steady profits. Set aside a year of planned withdrawals in cash."]) + \
 quad("raised-down", "Go defensive", "Risk raised, prices falling", ["Cut stocks by the share you decided in advance. Half was the better trade-off in the test below.", "Move it to Treasury bills or short-term Treasuries. Add longer Treasuries only if inflation is falling.", "Sell the weakest first: high debt, no profits, most tied to the cycle. Go back in when either key turns off."])
key = lambda name, on, now, words: f'<div class="ei-keybox" data-on="{on}"><span class="ei-cap">{name}</span><strong>{on}</strong><div>{now}</div><p>{words}</p></div>'
mixes = "".join(f'<button type="button" data-mix="{m}" aria-pressed="{"true" if m == "60 / 40" else "false"}">{m}</button>' for m in ("All stocks", "80 / 20", "60 / 40", "40 / 60"))
portfolio_page = f'''<section class="ei-page" id="portfolio" data-long hidden>
<h2 class="ei-lead">{PT[0]}</h2><p class="ei-p">{fill(PT[1])}</p>
{READ("portfolio")}
<h2 id="h-keys">Two keys, and both must turn</h2>
<p class="ei-p">Recession risk alone is a poor reason to sell, and so is a falling market. Together they have marked the times when stocks lost the most.</p>
<div class="ei-keys">{key("Key 1: recession risk", K["key_risk"], f'Score {rk("score")}, turns on at 20', "On when the downturn risk score is Guarded or above.")}{key("Key 2: market trend", K["key_trend"], f'{rk("trend_gap", "%", 1)} {"below" if K["key_trend"] == "On" else "above"} its 10-month average', f'On when the S&amp;P 500’s average for the month is below its average for the past ten months. The latest close is {rk("close_gap", "%", 1)} {"above" if K["close_above"] else "below"} that average{", so this key is close to turning" if K["close_gap"] < 1.5 else ""}.')}</div>
<h2 id="h-grid">What to do in each case</h2>
<div class="ei-quads">{quads}</div>
<p class="ei-src ei-gap">Figures are for the months in each case since 1978: the S&amp;P 500’s yearly return with dividends, how much it swung, and how often a recession was under way or began within six months.</p>
<h2 id="h-test">What the two-key rule would have done</h2>
<div class="ei-mix"><span>Your normal mix (stocks / bonds)</span><div class="ei-range" role="group" aria-label="Normal mix">{mixes}</div></div>
<div class="ei-scroll"><table class="ei-t ei-fit" data-source="rules" data-row-key="id"><thead><tr><th scope="col" data-field="rule">When both keys are on</th><th scope="col" class="r" data-field="defensive">Stocks held</th><th scope="col" class="r" data-field="cagr">Return a year</th><th scope="col" class="r" data-field="swing">Swings a year</th><th scope="col" class="r" data-field="worst">Worst fall</th><th scope="col" class="r" data-field="per_risk">Return for risk</th><th scope="col" class="r" data-field="turns">Trades</th></tr></thead><tbody data-draw="rulebook"></tbody></table></div>
<p class="ei-p ei-gap"><strong>In short:</strong> since 1978 the rule gave up a little return and avoided about a third to a half of the worst fall. It didn’t beat holding on. Its value is a smaller loss at the worst moment, which matters most if you are near or in retirement, or if a large loss would make you sell at the bottom.</p>
<div class="ei-card ei-gap"><h3>Growth of $1 in stocks, each way</h3><div class="ei-lg"><span><i class="ei-sw" data-i="0"></i>Hold</span><span><i class="ei-sw" data-i="1"></i>Cut half</span><span><i class="ei-sw" data-i="2"></i>Cut all</span></div><div class="ei-chart ei-tall" data-draw="chart" data-id="eq" data-s="eq_hold,eq_half,eq_all" data-name="Growth of $1" data-unit="$" data-dec="2" data-log="1" data-source="history"></div></div>
<h3 class="ei-sub3">The five biggest falls</h3>
<div class="ei-scroll"><table class="ei-t ei-fit" data-source="falls" data-row-key="peak"><thead><tr><th scope="col" data-field="peak">From</th><th scope="col" data-field="low">To</th><th scope="col" data-field="recession">Recession</th><th scope="col" class="r" data-field="hold">Hold</th><th scope="col" class="r" data-field="half">Cut half</th><th scope="col" class="r" data-field="all">Cut all</th></tr></thead><tbody data-draw="falls"></tbody></table></div>
<p class="ei-p ei-gap">It worked in the slow declines of 2000 and 2008. It did nothing in the sudden ones of 1987 and 2020, which were over before a monthly rule could react.</p>
<details class="ei-det"><summary>How it was tested</summary><p class="ei-p">Signals use the risk score as it would have stood at the time, and trades happen at the next month’s average price with a cost of 0.2% of the amount traded. Money taken out of stocks earns the Treasury bill rate. Dividends are included; taxes are not, and selling in a taxable account would lower the rule’s result. The cut-offs (a score of 20 and ten months) are round numbers, but they were picked knowing the history, so expect less in future than the table shows.</p></details>
<h2 id="h-assets">What today’s mix has usually meant</h2>
<p class="ei-p">{mix}</p>
{table("", ["Asset", "Typical effect now", "What would change it"], assets)}
<h2 id="h-paths">Four ways it could go from here</h2>
{table("", ["Path", "You would see", "Tends to help", "Tends to hurt"], paths)}
</section>'''

# ---- Companies
CI = rows("corp")[0]
flags_ = lambda scope, n=99: f'<div data-draw="flags" data-scope="{scope}" data-max="{n}" data-source="flags"></div>'
company_pages = f'''<section class="ei-page" id="companies" hidden>
<h2 class="ei-lead">US companies at a glance</h2>
{READ("companies")}
<h2 id="h-cflags">Flags</h2><div data-draw="flags" data-scope="companies" data-view="list" data-source="flags"></div>
<h2 id="h-board">Sectors</h2>
<p class="ei-p">“Shares” is where prices are in their cycle. The small clock shows where the share price is in its cycle: the top is a peak, the bottom a trough, and the needle moves clockwise. “Business” is what the leading companies’ sales and margins are doing. When the two disagree, it’s worth a closer look.</p>
{BOARD}
<h2 id="h-rotation">Who is leading, and who is fading</h2>
<p class="ei-p">Each dot is a sector. Right means it has been beating the market, up means its lead is growing. Sectors often move clockwise: they gain, lead, fade and fall behind. The tail shows the last four months, smoothed. Select one to open it.</p>
<div class="ei-card"><div class="ei-chart ei-tall" data-draw="rotation" data-source="rotation"></div></div>
<h2 id="h-options">What options markets expect</h2>
<p class="ei-p">Option prices show how large a move traders are paying to protect against. They say nothing about direction. “Rank” compares today with the past five years: 0 is the calmest, 100 the most nervous.</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="options" data-row-key="id"><thead><tr>{th("name", "Options on")}{th("month_move", "Expected move in a month", "r")}{th("implied", "Yearly swing priced", "r")}{th("actual_3m", "Actual, last 3 months", "r")}{th("month_ago", "Priced a month ago", "r")}{th("rank", "Rank", "r")}{th("view", "Mood")}</tr></thead><tbody data-draw="options"></tbody></table></div>
<h2 id="h-forecasts">What economists, the Fed and markets expect for {CI["forecast_year"]}</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="forecasts" data-row-key="id"><thead><tr>{th("what", "")}{th("latest", "Now", "r")}{th("economists", "Economists", "r")}{th("fed", "Fed officials", "r")}{th("market", "Bond market", "r")}</tr></thead><tbody data-draw="forecasts"></tbody></table></div>
<p class="ei-src ei-gap">Economists: middle forecast in the Philadelphia Fed’s survey, {CI["survey"]}, averaged over the year (inflation is fourth quarter on fourth quarter; the rate is the 3-month Treasury bill). Fed: middle projection for the end of the year. Bond market: the one-year rate a year from now, and ten-year inflation, implied by Treasury yields.</p>
</section>
<section class="ei-page" id="cycles" hidden>
<h2 class="ei-lead">Where every industry is in its cycle</h2>
<p class="ei-p">Two cycles run side by side. Share prices move first and often wrongly; business results move later and tell you what is really happening. A dot marks an industry that changed stage this month.</p>
<p class="ei-p"><strong>Reading the dials.</strong> Each sector and industry has a small clock for its share price. The top is a peak and the bottom a trough, and the needle moves clockwise: up the left side as prices recover and rise, down the right side as they turn and fall. The faint mark shows where the needle was three months ago. The half-circle meter beside it shows where profit margins sit against their own past ten years.</p>
<h2 id="h-wheel">The cycle clock</h2>
<p class="ei-p">Every sector (dark, named) and industry (blue) on one clock. Dots near the edge are moving strongly; dots near the middle are close to a flat trend and could go either way. Watch the top right for industries that have just turned down, and the bottom left for ones turning up. Select a dot to open its sector.</p>
<div class="ei-card"><div class="ei-chart ei-tall" data-draw="wheel" data-source="industries sectors"></div></div>
<h2 id="h-stages">Share prices</h2><div class="ei-stagegrid" data-draw="stages" data-source="industries"></div><p class="ei-src ei-gap">The figure is the change over three months.</p>
<h2 id="h-biz">Business results</h2><div class="ei-stagegrid six" data-draw="bizstages" data-source="industries"></div><p class="ei-src ei-gap">The figure is sales growth on a year ago. Only industries whose leading companies are tracked here.</p>
<h2 id="h-record">Does the stage tell you what happens next?</h2>
<p class="ei-p">Mostly not, and it’s better to know that. These are the results a year later for every industry since 2004 (prices) and 2012 (business). Price stages have been close to a coin toss. The one that has held up in both halves is <strong>peak profits</strong>: industries whose margins were near the top of their own range went on to lag the market more often than not.</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="stage_record" data-row-key="id"><thead><tr>{th("stage", "Stage")}{th("kind", "Cycle")}{th("beat", "Beat the market", "r")}{th("beat_early", "Before 2019", "r")}{th("beat_late", "Since 2019", "r")}{th("typical", "Typical gap", "r")}{th("bad", "Worst tenth", "r")}{th("cases", "Months tested", "r")}</tr></thead><tbody data-draw="record"></tbody></table></div>
<p class="ei-src ei-gap">“Beat the market” is how often the industry did better than the US market over the next 12 months. “Typical gap” is the middle result against the market. “Worst tenth” is the return that a tenth of cases fell short of. Months overlap and industries move together, so there are far fewer independent cases than the count suggests. The companies are today’s leaders, which flatters the past.</p>
</section>
<section class="ei-page" id="calendar" hidden>
<h2 class="ei-lead">What’s coming up</h2>
<p class="ei-p">Company results, drug decisions, economic reports and other dated events for the next six months, and the last three weeks to look back on. “Expected” dates are estimated from past years or from company guidance, and can move.</p>
<div class="ei-mix"><div class="ei-range" role="group" aria-label="Dates">{"".join(f'<button type="button" data-when="{k}" aria-pressed="{"true" if k == "ahead" else "false"}">{t}</button>' for k, t in (("ahead", "All upcoming"), ("last", "Last week"), ("this", "This week"), ("next", "Next week"), ("two", "Next 2 weeks"), ("month", "Next month"), ("quarter", "Next quarter"), ("custom", "Custom")))}</div></div>
<div class="ei-mix ei-dates" id="cal-custom" hidden><label>From <input type="date" id="cal-from"></label><label>To <input type="date" id="cal-to"></label></div>
<div class="ei-mix"><div class="ei-range" role="group" aria-label="Kind of event">{"".join(f'<button type="button" data-cal="{k}" aria-pressed="{"true" if k == "all" else "false"}">{t}</button>' for k, t in (("all", "Everything"), ("earnings", "Results"), ("medicine", "FDA and trials"), ("economy", "Economy"), ("dividend", "Dividends"), ("other", "Other")))}</div></div>
<p class="ei-src" id="cal-note"></p>
<div data-draw="events" data-scope="all" data-source="events"></div>
</section>'''+"".join(f'''<section class="ei-page" id="s-{i}" hidden><div data-draw="sectorhead" data-key="{i}" data-source="sectors notes"></div>
<h2 id="h-flags-{i}">Flags</h2>{flags_(i, 6)}<div class="ei-sector" data-draw="sector" data-key="{i}" data-source="industries companies notes history"></div>
<h2 id="h-events-{i}">Coming up</h2><div data-draw="events" data-scope="{i}" data-source="events"></div></section>''' for i in corp.SECTORS)

# ---- Trends
trend_pages = f'''<section class="ei-page" id="trends" hidden>
<h2 class="ei-lead">What is starting to get talked about</h2>
<p class="ei-p">The aim is to notice a theme while the people who know the field are discussing it and before everyone else is. Each theme is measured the same way: how much companies say about it in their filings, how much the public looks it up, and whether funds and IPOs are being launched on it. <span data-draw="trendinfo" data-source="trends"></span></p>
{READ("trends")}
<h2 id="h-tflags">Flags</h2>{flags_("trends", 6)}
<h2 id="h-tmap">Loud or early?</h2>
<p class="ei-p">Each dot is a theme. Up means companies mention it in more filings than a year ago. Right means the public is paying more attention than usual. The top left is where early themes sit: businesses are talking, the crowd isn’t. Select a dot to open the theme.</p>
<div class="ei-card"><div class="ei-chart ei-tall" data-draw="thememap" data-source="themes"></div></div>
<h2 id="h-ttable">Every theme</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="themes" data-row-key="id"><thead><tr>{th("name", "Theme")}{th("view", "Claude’s view")}{th("stage", "By the numbers")}{th("crowd", "Public attention")}{th("filings_yoy", "Company filings", "r")}{th("heat", "Fund and IPO filings", "r")}{th("heat_yoy", "On a year ago", "r")}{th("price_12m", "Price, 12 months", "r")}{th("price_name", "Measured by")}</tr></thead><tbody data-draw="themes"></tbody></table></div>
<p class="ei-src ei-gap">“Claude’s view” is a judgment from reading the news and filings, with the evidence on each theme’s card. “By the numbers” is set by rule from the measures. The attention measure is new and rough: so far it only sees Wikipedia, which misses themes that investors follow and the public doesn’t look up. Where the two disagree, go by the view and its evidence for now. Public attention runs from 0 to 100: where the last three months sit against the theme’s own past three years. Company filings: annual, quarterly and current reports that use the theme’s phrase in the last three months, against the same months a year earlier. Fund and IPO filings: fund registrations and IPO documents that use it in the last six months.</p>
</section>
<section class="ei-page" id="themes" hidden>
<h2 class="ei-lead">Themes, one by one</h2>
<p class="ei-p">Open a theme for its evidence, what would confirm or end it, and its charts. The list changes: Claude adds themes as they appear and drops ones that have gone nowhere. Tell Claude about a hunch and it is added that day, so its record starts from when you had it.</p>
<div class="ei-mix"><div class="ei-range" role="group" aria-label="Stage">{"".join(f'<button type="button" data-stage="{k}" aria-pressed="{"true" if k == "All" else "false"}">{k}</button>' for k in ("All", "Early", "Building", "Crowded", "Fading", "Quiet"))}</div></div>
<div class="ei-grid ei-wide" data-draw="themecards" data-source="themes history"></div>
</section>
<section class="ei-page" id="pipeline" hidden>
<h2 class="ei-lead">Who is coming to market</h2>
<p class="ei-p">Companies must file with the SEC before they can sell shares to the public, so these documents show what is about to be listed before the marketing starts. A rush of listings in one industry is a sign of heat: owners sell when buyers are keen. <span data-draw="ipoinfo" data-source="trends"></span></p>
<h2 id="h-ipoind">Which industries are filing</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="ipo_industries" data-row-key="id"><thead><tr>{th("industry", "Industry")}{th("now", "Last 90 days", "r")}{th("before", "A year earlier", "r")}{th("change", "Change", "r")}</tr></thead><tbody data-draw="ipoind"></tbody></table></div>
<p class="ei-src ei-gap">Counts are S-1 and F-1 documents, including amended ones, so a single listing can count several times. Blank-check companies are shells that raise money to buy a business later.</p>
<h2 id="h-ipofilers">First filings by companies that aren’t listed yet</h2>
<p class="ei-p">From the last 45 days, newest first. Some are small or will never list; the filing itself has the details. Drafts that companies file in confidence aren’t public and don’t appear here.</p>
<div data-draw="ipofilers" data-source="ipo_filers"></div>
</section>
<section class="ei-page" id="themecheck" hidden>
<h2 class="ei-lead">How past themes played out</h2>
<p class="ei-p">For themes that have run their course, this is the order in which things peaked: public attention, IPO documents that used the word, company reports that mentioned it, and the price. It is a handful of famous cases, picked knowing how they ended, so read it as a sanity check and not as proof.</p>
<p class="ei-p"><strong>What it shows.</strong> For the metaverse, NFTs, SPACs and blockchain, public attention peaked in the same month as the price or up to four months after it. So a peak in attention has been a sign that the top is in, not a warning ahead of it. For the metaverse, NFTs and SPACs, company reports peaked 4 to 20 months after the price, which makes them useless for timing a top; their value is at the start of a theme. Generative AI is the exception so far: attention peaked six months before chip stocks did. Cannabis doesn’t fit either, probably because its Wikipedia articles are a poor gauge.</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="past_themes" data-row-key="id"><thead><tr>{th("name", "Theme")}{th("attention_peak", "Public attention peaked")}{th("ipo_peak", "IPO documents peaked")}{th("filings_peak", "Company reports peaked")}{th("price_peak", "Price peaked")}{th("what", "What peaked")}</tr></thead><tbody data-draw="pastthemes"></tbody></table></div>
<p class="ei-src ei-gap">Peaks are the highest three-month stretch since 2016. Attention is the theme’s share of all Wikipedia page views. From here on, every theme’s stage is saved as it changes, so this page can later show how the readings made in real time turned out.</p>
</section>'''

# ---- Financial stress
def och(series, name, unit="", dec=1, extra=""): return f'<div class="ei-chart" data-draw="chart" data-id="{series.split(",")[0]}" data-s="{series}" data-name="{name}" data-unit="{unit}" data-dec="{dec}" data-freq="D"{extra} data-source="history"></div>'
def ocard(title, sub, chart, note, lg=None): return f'<article class="ei-card"><div class="ei-top"><h3>{title}</h3></div><p class="ei-def">{sub}</p>{legend(lg) if lg else ""}{chart}<p class="ei-gap">{note}</p></article>'
have_z = {s["s"] for s in json.load(open(OUT / "history.json"))["series"]}; zcard = lambda s, *a, **k: ocard(*a, **k) if s in have_z else ""
stress_page = f'''<section class="ei-page" id="stress" hidden>
<p class="ei-q">Is the financial system under strain?</p>
<h2 class="ei-lead">Six checks on the financial system</h2>
<div data-draw="stresshead" data-source="stress stress_checks"></div>
<p class="ei-p ei-gap">Recessions build slowly; financial accidents don’t. These six areas are where trouble has shown first: lenders demanding more from weak borrowers, money leaving banks, weak demand for government debt, cash getting scarce overnight, a jump in the price of protection, and rising unemployment. A reading is on Watch when it is worse than four in five of its own past readings, and on Stress when worse than nineteen in twenty. The three that the rest of the dashboard already follows keep the cut-offs used there.</p>
<div class="ei-scroll"><table class="ei-t ei-all ei-stress" data-source="stress_checks" data-row-key="id"><thead><tr>{th("measure", "Check")}{th("value", "Latest", "r")}{th("status", "Status")}{th("calm_at", "Calm")}{th("stress_at", "Stress")}{th("as_of", "As of")}</tr></thead><tbody data-draw="stressrows"></tbody></table></div>
<p class="ei-src ei-gap">These are for monitoring. A Stress reading says something unusual is happening, not that a crisis has begun.</p>
<h2 id="h-zcharts">The plumbing, charted</h2>
<div class="ei-grid ei-wide">
{zcard("z_bankfall", "Bank shares, from their 52-week high", "Nasdaq Bank Index, percent below its highest close of the past year", och("z_bankfall", "Bank shares from high", "%", 0), "Banks are where a credit problem shows in share prices first. In 2023 the index fell by a third in two months.")}
{zcard("z_deposits", "Deposits at smaller banks", "Change over 13 weeks, percent", och("z_deposits", "Deposits, 13-week change", "%", 1, ' data-ref="0"'), "Smaller banks rely on deposits more than large ones. A fall means savers are moving their money.")}
{zcard("z_window", "Emergency borrowing from the Fed", "Discount window loans, billions of dollars", och("z_window", "Discount window loans", "", 1), "Normally close to nothing. It jumped in 2008, 2020 and March 2023.")}
{zcard("z_repo", "Overnight repo rate against the Fed’s rate", "SOFR minus the rate on bank reserves, hundredths of a point", och("z_repo", "SOFR minus IORB", "", 0, ' data-ref="0"'), "Below zero, cash is plentiful. Persistent readings above zero mean lenders can charge more than the Fed pays, a sign that cash is getting scarce.")}
{zcard("z_repotail", "What the most stretched borrowers pay extra", "Costliest 1% of repo loans minus the typical rate, hundredths of a point", och("z_repotail", "Repo tail", "", 0), "Spikes at quarter-ends are normal. A spread that stays wide is not.")}
{zcard("z_fedrepo", "Cash borrowed from the Fed’s repo window", "Five-day average, billions of dollars", och("z_fedrepo", "Fed repo lending", "", 1), "The Fed’s standing offer to lend cash against Treasuries. Regular use means the private market isn’t providing it.")}
{zcard("z_cover", "Demand at Treasury auctions", "Bids for each dollar sold, average of the last eight note and bond sales", och("z_cover", "Bid-to-cover", "", 2), "The government must sell more debt each year. Falling demand shows here before it shows in yields.")}
{zcard("z_dealers", "Share left with dealers", "Part of the last eight note and bond sales taken by dealers, percent", och("z_dealers", "Dealer share", "%", 1), "Dealers are obliged to bid. The more they end up holding, the fewer real buyers turned up.")}
</div>
</section>'''
# ---- Inflation by other methods
def mcard(s, title, sub, name, note, lg, extra=""): return zcard(s.split(",")[0], title, sub, och(s, name, "%", 1, extra+' data-freq="M"').replace(' data-freq="D"', ""), note, lg)
A_ = lambda url, t: f'<a href="{url}" target="_blank" rel="noopener">{t}</a>'
method_page = "" if "infl_alt" not in TABLES["tables"] else f'''<section class="ei-page" id="inflalt" data-long hidden>
<p class="ei-q">What would inflation be if it were still measured the old way?</p>
<h2 class="ei-lead">Inflation by other methods</h2>
<div data-draw="inflalt" data-source="infl_alt"></div>
<p class="ei-p ei-gap">The way the Consumer Price Index is calculated has changed many times. Two changes account for nearly all of the argument about it: in 1983 the cost of owning a home stopped being measured by house prices and mortgage rates and became “owners’ equivalent rent”, what the home would rent for; and in 1999 the formula for averaging prices within a category was changed to one that allows for shoppers switching to cheaper items. This page puts both back.</p>
<p class="ei-p">Nobody outside the Bureau of Labor Statistics can truly recompute the index the old way, because that needs the individual price records. So the housing line here is <b>an estimate built from public data</b>, and the formula line adds the BLS’s own measured effect. Treat both as a good approximation, not as an official figure.</p>
<div class="ei-grid ei-wide">
{mcard("im_cpi,im_house,im_both", "Inflation with two method changes undone", "12-month change, percent", "Inflation", "With housing counted the old way, inflation swings much more: mortgage rates and house prices enter directly. It ran far above the reported figure in 2022 and below it when rates were falling.", ["CPI as reported", "Housing the pre-1983 way", "…and the pre-1999 formula"], ' data-ref="0"')}
{mcard("ip_cpi,ip_house,ip_both,ip_chained", "What $100 of January 2000 buys", "Dollars of purchasing power left", "Purchasing power", "The longer the period, the more the method matters: a few tenths of a point a year compounds.", ["CPI as reported", "Housing the pre-1983 way", "…and the pre-1999 formula", "Chained CPI, the newest method"]).replace('data-unit="%"', 'data-unit="$"')}
</div>
<h2 id="h-ledger">Backing Out Each Change</h2>
<p class="ei-p">Starting from the reported figure and undoing one change at a time, newest first.</p>
<div class="ei-scroll"><table class="ei-t ei-all ei-ledger" data-source="infl_alt"><thead><tr>{th("", "Step")}{th("", "Effect, points", "r")}{th("", "12-month inflation", "r")}{th("", "How it is known")}</tr></thead><tbody data-draw="inflledger"></tbody></table></div>
<p class="ei-src ei-gap">Other changes are too small to move the total or have no published estimate: quality adjustment of electronics and appliances added about 0.005 points a year by the BLS’s count; updating the basket’s weights every year instead of every two (2023) and the handling of generic drugs (1995) have no measured effect on the total that we could find.</p>
<h2 id="h-official">The Official Measures Side by Side</h2>
<p class="ei-p">These are all published by the government and differ in method or in whose spending they follow.</p>
<div class="ei-grid ei-wide">
{mcard("im_cpi,im_chained,im_pce", "Three methods", "12-month change, percent", "Inflation", "Chained CPI and the PCE index allow the basket to shift as prices change, so they run a few tenths below the CPI in most years.", ["CPI", "Chained CPI", "PCE price index"], ' data-ref="2"')}
{mcard("im_cpi,im_older,im_noshelter", "Different households, and no shelter", "12-month change, percent", "Inflation", "Take shelter out and what is left is measured from prices on shelves and bills, with little modeling.", ["CPI", "Households 62 and older", "CPI without shelter"], ' data-ref="2"')}
</div>
<div class="ei-scroll ei-gap"><table class="ei-t ei-all" data-source="infl_methods" data-row-key="id"><thead><tr>{th("measure", "Measure")}{th("now", "12-month change", "r")}{th("year_ago", "A year earlier", "r")}{th("yearly", "Average a year since 2000", "r")}{th("worth", "$100 of January 2000 buys", "r")}{th("as_of", "As of")}</tr></thead><tbody data-draw="inflmethods"></tbody></table></div>
<h2 id="h-backcast">What the Statisticians’ Own Back-Cast Shows</h2>
<p class="ei-p">The BLS publishes a research series that does the reverse of this page: it recalculates history from 1978 with <i>today’s</i> methods. Over December 1977 to December 1998 the CPI as published rose 163.9%, and the recalculated series rose 141.2%: 4.73% a year against 4.28%, a gap of 0.45 points a year. Most of the gap in 1978 to 1982, about 0.86 points a year, came from the housing change, because mortgage rates were soaring. The formula changes took off about 0.3 to 0.4 points a year. That is the official size of the effect of the method changes, and it is the same order as the estimate above. {A_("https://www.bls.gov/cpi/research-series/r-cpi-u-rs-home.htm", "BLS research series")} · {A_("https://www.bls.gov/opub/ted/1999/Jun/wk4/art03.htm", "BLS summary of the 1999 study")}</p>
<h2 id="h-addon">Why Not Simply Add a Fixed Number?</h2>
<div data-draw="infladdon" data-source="infl_alt"></div>
<p class="ei-src ei-gap">House prices: {A_("https://fred.stlouisfed.org/series/HPIPONM226S", "FHFA purchase-only index")}. Mortgage rates: {A_("https://fred.stlouisfed.org/series/MORTGAGE30US", "Freddie Mac")}. Price indexes: BLS and BEA by way of {A_("https://fred.stlouisfed.org", "FRED")}. Weights for the pre-1983 homeownership component and the size of the formula change: BLS, {A_("https://www.bls.gov/opub/mlr/2008/08/art1full.pdf", "“Addressing misconceptions about the Consumer Price Index” (2008)")}. A fuller academic rebuild that also adds interest on car loans and credit cards: {A_("https://www.nber.org/papers/w32163", "Bolhuis, Cramer, Schulz and Summers (2024)")}, which found a peak near 18% in late 2022.</p>
</section>'''
# ---- Real estate (present only when the listing files were downloaded)
def rcard(s, title, sub, name, unit, dec, note, extra="", lg=None): return zcard(s.split(",")[0], title, sub, och(s, name, unit, dec, extra+' data-freq="M"').replace(' data-freq="D"', ""), note, lg)
RSRC = '<p class="ei-src ei-gap">Listings: <a href="https://www.realtor.com/research/data/" target="_blank" rel="noopener">Realtor.com residential listings data</a>, monthly since July 2016. State house prices: <a href="https://www.fhfa.gov/data/hpi" target="_blank" rel="noopener">FHFA</a>. Everything else: <a href="https://fred.stlouisfed.org" target="_blank" rel="noopener">FRED</a> (Census Bureau, BLS, Federal Reserve, Freddie Mac, BIS). Map shapes: Census Bureau, by way of us-atlas.</p>'
re_pages = "" if "realestate" not in TABLES["tables"] else f'''<section class="ei-page" id="realestate" data-long hidden>
<p class="ei-q">Where is the housing market hot, where is it cold, and which way is it moving?</p>
<h2 class="ei-lead">Real estate</h2>
<div data-draw="rehead" data-source="realestate"></div>
<h2 id="h-remap">The Market, Mapped</h2>
<p class="ei-p">Red areas favor sellers and blue ones favor buyers. Select a state to see its counties and metro areas, then a county or metro for its own figures. Drag the slider, or press play, to watch the market change month by month. Everything below the map follows what is selected.</p>
<div class="ei-card ei-mapcard" data-draw="remap" data-source="realestate"></div>
<div id="re-area"></div>
<div id="re-national">
<h2 id="h-reprice">Prices and Payments, Nationwide</h2>
<div class="ei-grid ei-wide">
{rcard("rn_hpi", "House prices, change over a year", "FHFA index of repeat sales, percent", "House prices", "%", 1, "The index follows the same homes from sale to sale, so it is not moved by the mix of what sells. Since 1976 prices have been lower than a year before in one quarter of 1982 and then from late 2007 to mid-2012.", ' data-ref="0"')}
{rcard("rn_real", "House prices after inflation", "Index, 2010 = 100", "Real house prices", "", 0, "What a home buys in other goods. The 2006 peak was not passed until late 2021.")}
{rcard("rn_m30,rn_m15", "Mortgage rates", "Freddie Mac survey, percent", "Mortgage rates", "%", 2, "The rate sets what a buyer can pay. Each point adds about 10% to the payment on the same loan.", "", ["30-year", "15-year"])}
{rcard("rn_spread", "Mortgage rate above the 10-year Treasury yield", "Percentage points", "Mortgage spread", "", 2, "Normally near 1.7 points. A wide gap means lenders and investors want more for holding mortgages, and that rates could fall without the Fed moving.", ' data-ref="1.7"')}
{rcard("rn_pay", "Mortgage payment on the median new home, share of income", "20% down at the quarter’s 30-year rate, against median household income, percent", "Payment share", "%", 1, "Lenders treat about 30% of income as the limit. The share was above that through most of the 1980s, in 2005 to 2007, and again from 2022.", ' data-ref="30"')}
{rcard("rn_pti", "Price of the median new home, in years of income", "Median sale price of new homes divided by median household income", "Price to income", "", 1, "Half the time since 1984 it has been below 4.5. Higher needs lower rates or rising incomes to hold.")}
{rcard("rn_ptr", "House prices against rents", "FHFA house price index divided by the CPI for rent, 2000 = 100", "Price to rent", "", 0, "When prices outrun rents, owning yields less than renting out. For a landlord, a falling line means better rental yields on new purchases.", ' data-ref="100"')}
{rcard("rn_rent,rn_oer", "Rents, change over a year", "Consumer price index for rent, percent", "Rents", "%", 1, "This measure covers all leases, so it trails rents on new leases by about a year.", ' data-ref="0"', ["Rent", "Owners’ equivalent rent"])}
</div>
<h2 id="h-resupply">Supply and Building</h2>
<div class="ei-grid ei-wide">
{rcard("re_act", "Homes for sale", "Active listings nationwide", "Homes for sale", "", 0, "Supply fell from 1.24 million in mid-2019 to 350,000 in early 2022 and has been rebuilding since.")}
{rcard("re_inv", "Homes for sale, against normal", "Percent above or below the same month in 2017 to 2019", "Supply against normal", "%", 0, "Zero is the pre-2020 normal for the time of year.", ' data-ref="0"')}
{rcard("rn_supply", "Months of supply, new homes", "How long the unsold new homes would last at the current pace of sales", "Months of supply", "", 1, "About six months is balanced. Above eight, builders cut prices and starts.", ' data-ref="6"')}
{rcard("rn_s1,rn_s5", "Homes started", "Thousands a year", "Housing starts", "k", 0, "Single-family starts follow mortgage rates; apartment starts follow rents and the cost of construction loans.", "", ["Single-family", "Apartments (5 or more units)"])}
{rcard("rn_under,rn_done", "Homes under construction and completed", "Thousands", "Under construction", "k", 0, "Homes under construction are supply that will arrive within a year or two.", "", ["Under construction", "Completed, yearly rate"])}
{rcard("rn_rvac,rn_hvac", "Vacancy rates", "Percent of homes standing empty", "Vacancy", "%", 1, "A rising rental vacancy rate comes before softer rents.", "", ["Rental", "Owner-occupied"])}
{rcard("rn_own", "Homeownership rate", "Percent of households that own their home", "Homeownership", "%", 1, "It peaked at 69% in 2004 on easy credit and fell to 63% by 2016.")}
{rcard("rn_lumber,rn_build", "Building costs and spending, change over a year", "Percent", "Lumber and spending", "%", 1, "Lumber is the most volatile input to a house. Spending shows how much work is under way.", ' data-ref="0"', ["Lumber prices", "Residential construction spending"])}
</div>
<h2 id="h-recredit">Credit and Commercial Property</h2>
<div class="ei-grid ei-wide">
{rcard("rn_delinq,rn_cre_delinq", "Late payments on property loans", "Percent of bank loans past due", "Delinquency", "%", 2, "Late payments on home loans peaked at 11.5% in 2010, and on commercial property at 12% in 1991. Both start to rise a year or more before the losses show.", "", ["Home mortgages", "Commercial property"])}
{rcard("rn_service", "Mortgage payments, share of household income", "All households, percent of after-tax income", "Debt service", "%", 1, "Most owners locked in low rates in 2020 and 2021, which is why this stays low while new buyers are stretched.")}
{rcard("rn_equity", "Owners’ equity in their homes", "Percent of the value of household real estate", "Equity", "%", 0, "High equity means few owners owe more than the home is worth, so falling prices force fewer sales than in 2008.")}
{rcard("rn_cre", "Commercial property prices, change over a year", "Percent", "Commercial prices", "%", 1, "Offices, shops, warehouses and apartment blocks together.", ' data-ref="0"')}
{rcard("rn_cre_std", "Banks tightening on construction loans", "Net percent of banks tightening standards for construction and land loans", "Lending standards", "%", 0, "Above zero, more banks are tightening than easing. Tight lending cuts new building a year or two later.", ' data-ref="0"')}
{rcard("rn_build_non", "Nonresidential construction spending, change over a year", "Percent", "Nonresidential building", "%", 1, "Factories, offices, shops, power and roads.", ' data-ref="0"')}
</div>
</div>
<h2 id="h-rehow">How to Read This</h2>
<p class="ei-p"><b>Market temperature</b> runs from -100 to +100. It averages four things for each area, each compared with that area’s own normal for the same month in 2017 to 2019: how many homes are for sale, how long they take to sell, how many have had a price cut, and how fast the asking price per square foot is rising. Fewer homes, faster sales, fewer cuts and rising prices all read as hotter. Zero means the market is about as it was before 2020.</p>
<p class="ei-p">The listings figures are asking prices and homes advertised for sale, not completed sales. They lead sale prices by a month or two, but they miss private sales and most new construction. County figures for places with few listings jump around; the map shows those places faintly for that reason.</p>
<h3 class="ei-subhead">Does the Temperature Say Anything About What Comes Next?</h3>
<p class="ei-p">A test on the 200 largest metro areas: every month since 2017 was sorted by its temperature, and the change in asking price per square foot over the following 12 months was recorded. Part of the temperature is the past year’s price change, and prices have momentum, so some of this is to be expected. Ten years is also a short record with one boom in it.</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="re_check" data-row-key="id"><thead><tr>{th("reading", "Temperature")}{th("range", "Reading")}{th("cases", "Metro-months", "r")}{th("median", "Median price change, next 12 months", "r")}{th("low", "Worst tenth", "r")}{th("high", "Best tenth", "r")}{th("fell", "Share where prices fell", "r")}</tr></thead><tbody data-draw="recheck"></tbody></table></div>
{RSRC}
</section>'''
spx_pages = "" if "spx" not in TABLES["tables"] else f'''<section class="ei-page" id="spx" hidden>
<div data-draw="spxhead" data-source="spx spx_gauges"></div>
<h2 id="h-oterm">The price of protection, from one day to one year</h2>
<p class="ei-p">Each point is the yearly swing in the S&P 500 that options of that length are pricing. The line normally slopes up, because the far future is less certain. When the near end rises above the far end, traders fear the coming days more than the coming year.</p>
<div class="ei-card">{legend(["Now", "A week ago", "A month ago", "A year ago"])}<div class="ei-chart ei-tall" data-draw="spxterm" data-source="spx_term"></div></div>
<h2 id="h-ogauges">Eight gauges</h2>
<p class="ei-p">Each needle shows where today’s reading sits in its own past five years: far left is the lowest, far right the highest. The ends are marked because extremes are what matter. Whether an extreme has meant anything is tested on the What followed page.</p>
<div class="ei-grid ei-wide" data-draw="spxgauges" data-source="spx_gauges history"></div>
</section>
<section class="ei-page" id="spxmore" hidden>
<h2 class="ei-lead">Skew, put/call and the calm underneath</h2>
<div data-draw="volskew" data-source="vol_skew"></div>
<p class="ei-p">These show how traders are positioned, not just how much movement they expect. <span data-draw="spxoi" data-source="spx"></span></p>
<div class="ei-grid ei-wide">
{zcard("v_ltv", "The left tail against ordinary movement", "Cboe’s Left Tail Volatility and Spot Volatility indexes, from short-dated options", och("v_spot,v_ltv", "Volatility"), "Spot volatility is the day-to-day movement being priced with jumps taken out. Left-tail volatility is the part of option prices that pays for a sudden large fall within a week. When the tail rises faster than spot, the put side of the short-dated smile is steepening.", ["Spot", "Left tail"])}
{zcard("v_tail", "How steep the left side is", "Left-tail volatility divided by spot volatility", och("v_tail", "Tail for each point of spot", dec=2), "High when crash protection is dear against ordinary options. It tends to be highest in quiet markets, because spot volatility falls further than the price of protection does.")}
{zcard("v_corgap", "Falling together against rising together", "Cboe’s three-month implied correlation from low-strike options (90 delta) minus high-strike ones (10 delta), in points", och("v_corgap", "Correlation gap"), "Options price stocks as moving together more in a fall than in a rise. A wide gap means index puts are expensive against puts on single stocks, which is the index’s own skew.")}
{ocard("Implied volatility at four horizons", "Cboe indexes for 9 days, 1 month, 3 months and 1 year", och("o_vix9d,o_vix,o_vix3m,o_vix1y", "Implied volatility"), "When the lines cross, with short above long, the market is under stress. When they fan out with short at the bottom, it expects calm now and trouble later.", ["9 days", "1 month", "3 months", "1 year"])}
{ocard("What options price against what happened", "The VIX, and the S&P 500’s actual swings over the past month, annualized", och("o_vix,o_rv", "Volatility"), "Options usually price more movement than arrives; the gap is what sellers of protection earn. When actual movement runs above the VIX, the market is betting on calm returning.", ["Priced by options (VIX)", "Actual, last month"])}
{ocard("Tail risk: the SKEW index", "100 means far-below-market puts cost no more than other options", och("o_skew", "SKEW", dec=0), "A high reading means big holders are paying up for crash protection. It tends to be high when markets are calm and near highs, so it is a poor timing tool on its own.")}
{ocard("S&P 500 put/call ratio", "Puts traded for each call in index options: each day and the 10-day average", och("o_pcraw,o_pcspx", "Put/call ratio", dec=2), "Index options are mostly a hedging tool for institutions, so a high ratio means more hedging, not necessarily more fear.", ["Each day", "10-day average"])}
{ocard("Stock put/call ratio", "Puts for each call in options on single stocks, 10-day average", och("o_pcequity", "Put/call ratio", dec=2), "This is the public’s side of the market. Very low readings mean heavy call buying, which has gone with optimism; very high ones with caution.")}
{ocard("Open puts for each open call", "S&P 500 index options, all contracts still open", och("o_oi", "Open interest ratio", dec=2), "Volume shows today’s trading; open interest shows the positions people are still holding.")}
{ocard("Volatility of volatility", "The VVIX: expected movement in the VIX itself", och("o_vvix", "VVIX", dec=0), "It rises when traders buy options on the VIX to guard against a sudden jump in fear.")}
{ocard("How much stocks are expected to move together", "Cboe’s one-month implied correlation index", och("o_corr", "Implied correlation", dec=0), "When this is low, single stocks can swing a lot while the index looks calm. A jump means one worry has taken over the whole market.")}
</div>
<h2 id="h-omissing">What isn’t here</h2>
<p class="ei-p">The smile for each expiry, open interest by strike and dealer positioning all need option-by-option quotes. No free source of those may be shown on a public page: Cboe’s delayed quotes refuse scripts, and broker and exchange feeds are licensed for personal use only. What is here are Cboe’s published indexes, which measure the tails at one week (left tail), one month (SKEW) and three months (correlation by delta). Cboe consulted in October 2026 on redefining SKEW as the gap between 25-delta put and call volatility; if that is adopted, its history will be restated from 2013.</p>
</section>
<section class="ei-page" id="spxtests" hidden>
<h2 class="ei-lead">What followed unusual readings</h2>
<p class="ei-p">For each state, this is what the S&P 500 did over the next month and the next three months, against what it did after all days in the same years. A state counted only when it could be seen on the day: “very high” means in the top tenth of the five years before. States that are true today are listed first.</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="spx_tests" data-row-key="id"><thead><tr>{th("state", "State")}{th("days", "How often", "r")}{th("since", "Since", "r")}{th("m1", "Next month, typical", "r")}{th("m1_up", "Months that rose", "r")}{th("m1_worst", "Worst tenth", "r")}{th("m3", "Next 3 months, typical", "r")}</tr></thead><tbody data-draw="spxtests"></tbody></table></div>
<p class="ei-src ei-gap">“Typical” is the middle result. “Worst tenth” is the one-month change that a tenth of cases fell short of. Days in the same spell overlap, so the number of spells is the fairer count of independent cases. The S&P 500 rose in most months over these years, which is why most rows are positive.</p>
<h2 id="h-oread">How to read it</h2>
<p class="ei-p">Fear has paid: after near-term stress or a very high VIX, the next month and quarter were better than usual, though the bad cases were also worse. Calm has paid less: the quietest readings were followed by smaller gains. None of these is a signal by itself, and the differences are small against the spread of outcomes.</p>
</section>'''

MOVES = lambda k: f'<div class="ei-scroll"><table class="ei-t ei-all" data-source="vol_moves" data-row-key="id"><thead><tr>{th("days", "Days to expiry")}{th("vol", "Implied volatility", "r")}{th("move_pct", "One standard deviation", "r")}{th("move_pts", "In S&amp;P 500 points", "r")}{th("low", "Range", "r")}</tr></thead><tbody data-draw="volmoves{k}"></tbody></table></div>'
VOLSRC = '<p class="ei-src ei-gap">Source: <a href="https://www.cboe.com/us/indices/indicesproducts/" target="_blank" rel="noopener">Cboe index histories</a> (VIX1D, VIX9D, VIX, VIX3M, VIX6M, VIX1Y and the near-term components VSTN and VSTF) and Cboe’s VIX futures history files. These measure implied volatility across all strikes at each horizon. They are not quotes for single options, so they show the level of the curve and not the smile across strikes.</p>'
vol_pages = "" if "spx" not in TABLES["tables"] or "vol_short" not in TABLES["tables"] else f'''<section class="ei-page" id="spx0" hidden>
<p class="ei-q">What is priced for the next few days, and has that price been right?</p>
<h2 class="ei-lead">Short-dated: zero to ten days</h2>
<div data-draw="volshort" data-source="vol_short"></div>
<h2 id="h-v0moves">The Move Priced, by Days to Expiry</h2>
<p class="ei-p">One standard deviation either way, from the last close. The index ends outside that range about one time in three. Days are calendar days; volatility between the published horizons is read off a straight line in total variance.</p>
{MOVES("short")}
<h2 id="h-v0right">Was the Price Right?</h2>
<p class="ei-p">Each bar is one day’s change in the S&amp;P 500. The gray band is the move that one-day options had priced the evening before. Orange bars went outside it.</p>
<div class="ei-card">{legend(["Inside the priced move", "Larger than priced"])}<div class="ei-chart" data-draw="voldays" data-source="vol_days"></div></div>
<div class="ei-scroll ei-gap"><table class="ei-t ei-all" data-source="vol_dow" data-row-key="id"><thead><tr>{th("day", "Day of the move")}{th("days", "Days", "r")}{th("implied", "Priced, average", "r")}{th("actual", "Delivered", "r")}{th("ratio", "Delivered as a share of priced", "r")}{th("beyond", "Days larger than priced", "r")}</tr></thead><tbody data-draw="voldow"></tbody></table></div>
<p class="ei-src ei-gap">Every day since the one-day index began in May 2022. “Delivered” is the close-to-close move in the same units as the priced one. A share below 100% means sellers of one-day options were paid more than the movement cost them; above 100%, buyers were. Monday’s priced move covers the weekend, which is why it looks expensive.</p>
<div class="ei-grid ei-wide">
{ocard("The front of the curve against one month", "One-day and nine-day volatility divided by the VIX", och("v_r1,v_r9", "Ratio to the VIX", dec=2, extra=' data-ref="1"'), "Below 1 is normal. A jump above 1 means the next session or the next week is priced as riskier than the month, usually ahead of a data release, a Fed decision or an election.", ["1 day", "9 days"])}
{ocard("The two nearest weekly expiries", "Cboe’s near-term and next-term components of the nine-day index", och("v_near,v_next", "Implied volatility"), "These are the two expiries on either side of nine days. When the nearer one is higher, the risk is in the coming days and fades after.", ["Nearest weekly expiry", "The one after"])}
</div>
{VOLSRC}
</section>
<section class="ei-page" id="spxlong" data-long hidden>
<p class="ei-q">What does a year of exposure cost, and how does that price behave?</p>
<h2 class="ei-lead">Long-dated: about a year out</h2>
<div data-draw="vollong" data-source="vol_long"></div>
<h2 id="h-vlmoves">The Move Priced, 250 to 400 Days Out</h2>
{MOVES("long")}
<p class="ei-src ei-gap">* Beyond one year the last forward volatility (months 7 to 12) is carried on, because Cboe publishes no longer index.</p>
<div class="ei-grid ei-wide">
{ocard("Priced for the year against what the year delivered", "One-year implied volatility, and the S&amp;P 500’s actual volatility over the following 12 months, both dated at the start", och("v_1y,v_ahead", "Volatility"), "The gap is what a buyer of one-year options overpaid, or underpaid, for movement. The delivered line stops a year ago because the latest year is not over.", ["Priced for the year ahead", "What the year delivered"])}
{ocard("One year above one month", "VIX1Y minus the VIX, in points", och("v_gap1y", "Gap", extra=' data-ref="0"'), "Wide and positive in calm markets, when near-term options are cheap. Below zero only in panics, and that is when long-dated options have been cheapest against short-dated ones.")}
{ocard("Volatility priced for months 7 to 12", "Forward volatility between the six-month and one-year indexes", och("v_fwd", "Forward volatility"), "What the second half of the year costs once the first half is taken out. It is the steadiest number on the curve and the one a year-long position is really exposed to after six months.")}
{ocard("One year and six months", "Cboe indexes", och("o_vix1y,o_vix6m", "Implied volatility"), "A one-year option becomes a six-month option. If the curve stays as it is, the gap between the lines is what that passage of time does to its implied volatility.", ["1 year", "6 months"])}
</div>
<h2 id="h-vlnext">Where One-Year Volatility Went Next</h2>
<p class="ei-p">The change in one-year implied volatility over the following six months, by where it started in its own past five years. This is the mean reversion a long-dated position is exposed to through its vega.</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="vol_long_tests" data-row-key="id"><thead><tr>{th("state", "Starting level")}{th("days", "Days", "r")}{th("change", "Typical change, 6 months", "r")}{th("rose", "Times it rose", "r")}{th("worst", "Middle 80% of cases", "r")}{th("spx", "S&amp;P 500, typical", "r")}</tr></thead><tbody data-draw="vollongtests"></tbody></table></div>
{VOLSRC}
</section>
<section class="ei-page" id="spxcurve" hidden>
<p class="ei-q">How is the whole curve moving?</p>
<h2 class="ei-lead">The curve over time</h2>
<p class="ei-p">Each point is one of Cboe’s volatility indexes for the S&amp;P 500: VIX1D, VIX9D, the VIX itself, VIX3M, VIX6M and VIX1Y. Up the side is implied volatility in percent a year; along the bottom is the time to expiry. Each index is worked out from the prices of options at every strike for that expiry, weighted the way a variance swap is, so it is not the volatility of one strike, one delta or the at-the-money option, and it sits a little above at-the-money volatility because puts cost more.</p>
<p class="ei-p">The orange line is implied volatility from one day to one year on the chosen day. The blue lines are the days before it, darkest most recent, so a rising curve shows as lines stacking upward. Drag the slider or press play; the dashed line is the latest day.</p>
<div class="ei-card" data-draw="volcurve" data-source="history"></div>
<h2 id="h-vheat">A Year at a Glance</h2>
<p class="ei-p">One row for each horizon, one column for each trading day, each row shaded from its own low of the year (light) to its high (dark). Dark columns are days when implied volatility jumped; how far up the rows the dark reaches shows how far out the curve the fear went. Select a day to see its curve above.</p>
<div class="ei-card"><div class="ei-chart" data-draw="volheat" data-source="history"></div></div>
<h2 id="h-vten">Every Horizon</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="vol_tenors" data-row-key="id"><thead><tr>{th("horizon", "Horizon")}{th("now", "Implied volatility", "r")}{th("day_change", "Day", "r")}{th("week_change", "Week", "r")}{th("month_change", "Month", "r")}{th("rank", "Higher than, past 5 yrs", "r")}{th("low_1y", "Range, past year", "r")}{th("move_pct", "Move priced", "r")}{th("move_pts", "Points", "r")}{th("forward", "Forward from the horizon before", "r")}</tr></thead><tbody data-draw="voltenors"></tbody></table></div>
<p class="ei-src ei-gap">“Forward” is the volatility priced for the stretch between one horizon and the next. A forward well above its neighbors marks where an event is priced.</p>
<h2 id="h-vx">VIX Futures</h2>
<div data-draw="vxhead" data-source="vx_info"></div>
<div class="ei-card">{legend(["Now", "A week ago", "A month ago"])}<div class="ei-chart ei-tall" data-draw="vxcurve" data-source="vx vx_info"></div></div>
<div class="ei-scroll ei-gap"><table class="ei-t ei-all" data-source="vx" data-row-key="id"><thead><tr>{th("label", "Contract")}{th("expiry", "Expires")}{th("days", "Days", "r")}{th("settle", "Settlement", "r")}{th("day_change", "Day", "r")}{th("week_ago", "A week ago", "r")}{th("month_ago", "A month ago", "r")}{th("volume", "Volume", "r")}{th("open_interest", "Open interest", "r")}</tr></thead><tbody data-draw="vxrows"></tbody></table></div>
{VOLSRC}
</section>'''

# ---- extra cards for the area pages
Q = F["gdp_quarters"]; ql = lambda d: f"Q{(int(d[5:7])-1)//3+1} {d[:4]}"
growth_extra = f'''<article class="ei-card" id="card-implied" data-embeddable><div class="ei-top"><h3>GDP from monthly data</h3></div><p class="ei-def">Growth implied by the business cycle index, against the official figure</p><div class="ei-big">{rk("gdp_implied", "%", 1)}</div>
{strip([("For", f'<span class="ei-word">{ql(K["gdp_implied_quarter"])}</span>'), ("Months of data", f'{rk("gdp_implied_months")}<small> of 3</small>'), ("Explains", f'{rk("gdp_fit", "%")}<small> of swings</small>')])}
<div class="ei-lg"><span><i class="ei-sw" data-i="0"></i>Official</span><span><i class="ei-sw" data-i="1"></i>Implied</span></div><div class="ei-chart" data-draw="chart" data-id="implied" data-s="gdp_actual,gdp_implied" data-name="GDP growth" data-unit="%" data-dec="1" data-freq="Q" data-type="bar" data-ref="0" data-source="history"></div>
<dl class="ei-why"><dt>Economy</dt><dd>Jobs, income, spending and output are reported monthly, so they give an early read on GDP. Trade and inventories, which often drive surprises, are missing.</dd><dt>Markets</dt><dd>When this and GDPNow disagree, the gap is usually trade or inventories. Those tend to reverse.</dd></dl><p class="ei-src">Fitted on 1985 to now, without 2020</p></article>
<article class="ei-card" id="card-breadth" data-embeddable><div class="ei-top"><h3>How much of GDP is shrinking</h3></div><p class="ei-def">Share of GDP’s ten parts that subtracted from growth</p><div class="ei-chart" data-draw="chart" data-id="gdp_breadth" data-s="gdp_breadth" data-name="Parts of GDP shrinking" data-unit="%" data-dec="0" data-freq="Q" data-ref="50" data-reft="Half" data-source="history"></div>
<dl class="ei-why"><dt>Economy</dt><dd>In a recession most parts shrink together. When only one or two do, a weak headline is usually noise.</dd><dt>Markets</dt><dd>Broad growth supports most sectors. Narrow growth means profits depend on a few.</dd></dl><p class="ei-src">BEA figures from FRED</p></article>'''
growth_table = f'''<h2 id="h-parts">What GDP growth was made of</h2><p class="ei-p">Percentage points each part added or took away, at an annual rate. Services, equipment and software tend to last. Inventories and trade tend to reverse.</p>
<div class="ei-scroll"><table class="ei-t ei-all ei-heat" data-source="gdpparts" data-row-key="part"><thead><tr><th scope="col" data-field="part">Part</th>{"".join(f'<th scope="col" class="r" data-field="q{j}">{ql(d)}</th>' for j, d in enumerate(Q))}</tr></thead><tbody data-draw="gdpparts"></tbody></table></div>'''
rates_extra = f'''<article class="ei-card" id="card-shape" data-embeddable><div class="ei-top"><h3>The yield curve today</h3></div><p class="ei-def">Treasury yields from 3 months to 30 years</p><div class="ei-lg"><span><i class="ei-sw" data-i="0"></i>Now</span><span><i class="ei-sw" data-i="1"></i>3 months ago</span><span><i class="ei-sw" data-i="2"></i>Year ago</span></div><div class="ei-chart" data-draw="shape" data-source="shape"></div>
<dl class="ei-why"><dt>Economy</dt><dd>Sloping up to the right is normal. Flat means investors expect growth to slow. Sloping down is an inversion, the oldest recession warning.</dd><dt>Markets</dt><dd>If the whole line moves up, borrowing costs more for everyone. If only the right side does, investors are asking for more to lend long term, often over inflation or government debt.</dd></dl><p class="ei-src">FRED, daily Treasury yields</p></article>'''
world_lei = f'''<article class="ei-card" id="card-worldlei" data-embeddable><div class="ei-top"><h3>Global leading indicators</h3></div><p class="ei-def">Share of 17 large economies whose OECD leading indicator is higher than three months ago</p><div class="ei-big">{rk("world_now", "%")}</div><div class="ei-chart" data-draw="chart" data-id="world_lei" data-s="world_lei" data-name="Economies improving" data-unit="%" data-dec="0" data-ref="50" data-reft="Half" data-source="history"></div>
<dl class="ei-why"><dt>Economy</dt><dd>Above half, more economies are gaining speed than losing it. The US rarely slows alone for long.</dd><dt>Markets</dt><dd>Broad improvement helps commodities, exporters and emerging markets.</dd></dl><p class="ei-src">OECD series from FRED</p></article>'''
extra = dict(growth=(growth_extra, growth_table), rates=(rates_extra, ""))

def world_extra():
    return f'''<article class="ei-card" id="card-yields" data-embeddable><div class="ei-top"><h3>10-year government yields</h3></div><p class="ei-def">Monthly average, percent</p>{legend(["US","UK","Canada","Germany","Japan"])}<div class="ei-chart" data-draw="chart" data-id="yields" data-s="g_us,g_uk,g_ca,g_de,g_jp" data-source="history"></div><dl class="ei-why"><dt>Economy</dt><dd>When yields rise everywhere at once, the cause is usually global: inflation, heavy government borrowing or central banks tightening together.</dd><dt>Markets</dt><dd>Japan matters most. Its investors own large amounts of foreign bonds, and higher yields at home can bring that money back.</dd></dl><p class="ei-src">FRED {" ".join(f'<a href="https://fred.stlouisfed.org/series/{s}" target="_blank" rel="noopener">{s}</a>' for s in ["DGS10","IRLTLT01GBM156N","IRLTLT01CAM156N","IRLTLT01DEM156N","IRLTLT01JPM156N"])}</p></article>'''
missing = f"The World Bank has no {Y} inflation figure for the US yet." if F["us_inflation_missing"] else ""
wt = f'''<h2 id="h-econ">Major economies compared</h2><p class="ei-p">Annual figures, percent. For the euro area and World rows, inflation is the median across member countries, so it differs from the published euro area rate. {missing}</p>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="world" data-row-key="economy"><thead><tr><th scope="col" data-field="economy">Economy</th><th scope="col" class="r" data-field="growth_{Y-1}">Growth {Y-1}</th><th scope="col" class="r" data-field="growth_{Y}">Growth {Y}</th><th scope="col" class="r" data-field="inflation_{Y-1}">Inflation {Y-1}</th><th scope="col" class="r" data-field="inflation_{Y}">Inflation {Y}</th><th scope="col" class="r" data-field="unemployment_{Y}">Unemployment {Y}</th></tr></thead><tbody data-draw="world"></tbody></table></div>'''
pages = "".join(f'''<section class="ei-page" id="{a}" hidden><p class="ei-q">{q}</p><h2 class="ei-lead">{h}</h2><div class="ei-now"><p class="ei-p">{fill(t)}</p><p class="ei-p"><strong>For markets.</strong> {fill(m)}</p></div>{READ(a)}<div class="ei-counts">{counts(b)}</div><div class="ei-grid">{(world_extra()+world_lei if a=="world" else "")+"".join(card(i) for i in ids)+extra.get(a, ("", ""))[0]}</div>{wt if a=="world" else extra.get(a, ("", ""))[1]}</section>''' for a, b, q, h, t, m, ids in G)
import datetime as dt
D = dt.date.fromisoformat(F["built"]); built = f"{D:%B} {D.day}, {D.year}"
css = (SRC/"page.css").read_text(); js = (SRC/"page.js").read_text().replace("// @@CORP@@", (SRC/"corp.js").read_text()+((SRC/"ideas.js").read_text() if "ideas" in TABLES["tables"] else "")+(SRC/"curve.js").read_text()+((SRC/"watch.js").read_text() if "ai" in TABLES["tables"] or "cyber" in TABLES["tables"] else "")+(SRC/"stress.js").read_text()+(SRC/"trends.js").read_text()+((SRC/"spx.js").read_text()+(SRC/"vol.js").read_text() if "spx" in TABLES["tables"] else "")+((SRC/"realestate.js").read_text() if "realestate" in TABLES["tables"] else ""))
# The Treasury yield curve over time, drawn by src/curve.js from the yc_ series in the chart history
yc_page = f'''<section class="ei-page" id="yieldcurve" data-long hidden>
<p class="ei-q">Which end of the curve is moving?</p>
<h2 class="ei-lead">The yield curve over time</h2>
<p class="ei-p">The orange line is what the Treasury pays to borrow for each length of time on the chosen date. The blue lines are the dates before it, darkest most recent. A line that slopes down to the right is an inverted curve. Drag the slider or press play to watch it invert and return, and add or remove maturities with the buttons. The dashed line is the latest date.</p>
<div class="ei-card" data-draw="yccurve" data-source="history"></div>
<h2 id="h-ycmoves">Which End Moved</h2>
<p class="ei-p">A curve can steepen two ways, and they mean different things. When short rates fall, the Fed is cutting or expected to, which has often come just before a recession. When long rates rise, lenders want more pay for inflation or for the amount of debt being sold. Pick a short and a long maturity to see which it has been.</p>
<div data-draw="ycmoves" data-source="history"></div>
<div class="ei-grid ei-wide">
<article class="ei-card"><div class="ei-top"><h3>The gap between the two</h3></div><p class="ei-def">Percentage points. Below zero is inverted</p><div class="ei-chart ei-tall" data-draw="chart" data-yc="gap" data-id="ycs" data-s="ycs_2y_10y" data-name="10 years less 2 years" data-unit=" pts" data-dec="2" data-ref="0" data-freq="D" data-source="history"></div></article>
<article class="ei-card"><div class="ei-top"><h3>The two yields</h3></div><div class="ei-lg"><span><i class="ei-sw" data-i="0"></i><b data-yc="la">2 years</b></span><span><i class="ei-sw" data-i="1"></i><b data-yc="lb">10 years</b></span></div><div class="ei-chart ei-tall" data-draw="chart" data-yc="two" data-id="yc2" data-s="yc_2y,yc_10y" data-name="Treasury yields" data-unit="%" data-dec="2" data-freq="D" data-source="history"></div></article>
</div>
<p class="ei-src ei-gap">Daily Treasury yields at constant maturity from the Federal Reserve, shown at week-ends since 2006 and month-ends before. The 20-year has no readings from 1987 to 1993, the 30-year none from 2002 to 2006, and the 1-month starts in 2001. The charts follow the period buttons at the top.</p>
</section>'''
# Trade ideas: Claude's, kept in data/notes/ideas.json. The notice at the top stays with the page wherever the ideas are shown.
ideas_page = f'''<section class="ei-page" id="ideas" hidden>
<h2 class="ei-lead">Trade ideas</h2>
<p class="ei-nfa"><strong>Not financial advice.</strong> These ideas are written by Claude, an AI, from the public data on this site. They are for discussion, they can be wrong, and they take no account of your money, taxes, costs or other holdings. Shorting and options can lose more than you put in. Check everything yourself before you trade.</p>
{READ("ideas")}
<div class="ei-mix"><span>Show</span><div class="ei-range" role="group" aria-label="Horizon"><button type="button" data-idea="all" aria-pressed="true">All</button><button type="button" data-idea="short" aria-pressed="false">Short term</button><button type="button" data-idea="long" aria-pressed="false">Long term</button><button type="button" data-idea="pair" aria-pressed="false">Pairs</button></div></div>
<div class="ei-ideas" data-draw="ideas" data-source="ideas"></div>
<h2 id="h-pairscreen">Sector pairs the rule finds</h2>
<p class="ei-p">A screen to start from, not a list of ideas. The long side is a sector whose shares are turning up or rising while its business is steady or improving. The short side is one whose shares are stretched or turning down while its profits are at a peak or weakening. The ratio makes both sides swing by the same amount. Be warned by this site’s own record: on the Cycles page, price stages alone have been close to a coin toss, and only peak profits has usually come before lagging the market. A pair needs a reason beyond the stages.</p>
<div data-draw="pairscreen" data-source="pairscreen"></div>
<p class="ei-src ei-gap">“3-month gap” is the long side’s three-month change less the short side’s. “Move together” runs from 1 (the two always move alike, so the pair is well hedged) through 0 to -1. Futures are CME E-mini Select Sector contracts, with dollars per index point.</p>
<h2 id="h-ideasclosed">Closed ideas</h2>
<p class="ei-p">Every idea stays here after it ends, with how it turned out, right or wrong.</p>
<div data-draw="ideasclosed" data-source="ideas"></div>
<details class="ei-det"><summary>How these are chosen, measured and kept</summary><p class="ei-p">Each idea starts from something on this site: a flag, a cycle stage, an option price or a forecast, and the buttons under it open those pages. Each has a plan with levels to add, trim, take profit and get out, a time limit, and several ways to put it on. This site has no prices for funds, shares or options, so the levels are set on what each idea follows: an industry or sector index, an exchange rate, a yield, or for a pair the gain on one side less the gain on the other. Enter your own entry price and size on a card and it works out prices and dollar amounts. Options are described by expiry and by how far the strike is from the price, not by cost. The site marks a level as reached on the first daily close beyond it. Claude reviews the list each weekday morning and evening, closes an idea when its stop, target or time limit is reached or its reason has gone, and says how it turned out.</p></details>
</section>''' if "ideas" in TABLES["tables"] else ""
# AI and cyber risk: Claude's briefings from data/notes/ai.json and cyber.json, drawn by src/watch.js. The markup is kept short because the copy on Claude has a size limit.
WS = lambda s, k, g="": f'<div data-draw="wsec" data-set="{s}" data-kind="{k}"{f" data-group={chr(34)}{g}{chr(34)}" if g else ""} data-source="{s}"></div>'
ai_page = f'''<section class="ei-page" id="ai" hidden>
<p class="ei-q">Artificial intelligence</p><div data-draw="whead" data-set="ai" data-source="brief"></div>
<h2 id="h-ainews">News</h2>{WS("ai", "news")}
<h2 id="h-aimodels">The models</h2>
<p class="ei-p">What anyone can use, what is held back, and what is only known from reports. Entries about unreleased models say where the report comes from; treat them as unconfirmed.</p>
<h3 class="ei-sub3">Public</h3>{WS("ai", "model", "public")}<h3 class="ei-sub3">Restricted to vetted users</h3>{WS("ai", "model", "restricted")}<h3 class="ei-sub3">Internal and unreleased, from reports</h3>{WS("ai", "model", "internal")}<h3 class="ei-sub3">Open weights: models you can download and run</h3>{WS("ai", "model", "open")}
<h2 id="h-aiworld">Other countries</h2>{WS("ai", "country")}
<h2 id="h-ai2027">Our timeline against AI 2027</h2>
<p class="ei-p">AI 2027 is a scenario published in April 2025 by a group of forecasters. It walks month by month from unreliable assistants to AI that does AI research better than people by late 2027. It is a story built to be checked, so this table checks it.</p>
{WS("ai", "timeline")}
<h2 id="h-ainext">Coming up</h2>{WS("ai", "coming")}
<h2 id="h-aiprojects">Things you could build</h2>
<p class="ei-p">Small projects for personal use that the current models make practical. The list changes as the models do.</p>
{WS("ai", "project")}
</section>''' if "ai" in TABLES["tables"] else ""
cyber_page = f'''<section class="ei-page" id="cyber" hidden>
<p class="ei-q">Cyber risk</p><div data-draw="whead" data-set="cyber" data-source="brief"></div>
<h2 id="h-cyinc">Incidents and outages</h2>
<p class="ei-p">Attacks and unexplained failures at companies and agencies that matter to markets. The fourth column says what is known about the cause: a confirmed attack, a fault with no attack found, or no cause given.</p>
{WS("cyber", "incident")}
<h2 id="h-cyhow">How attacks are changing</h2>{WS("cyber", "threat")}
<h2 id="h-cyq">Quantum risk</h2>{WS("cyber", "quantum")}<h3 class="ei-sub3">The machine thought necessary keeps shrinking</h3><p class="ei-p">These are published designs and estimates. None has been built.</p>{WS("cyber", "estimate")}<h3 class="ei-sub3">Deadlines for moving to quantum-safe methods</h3>{WS("cyber", "deadline")}
<h2 id="h-cycrypto">Encryption: what is broken, and why</h2>
<p class="ei-p">Broken means a practical attack exists. Weak means an attack is within reach of a well-funded attacker. Holding means no practical attack is publicly known.</p>
{WS("cyber", "crypto")}
<h2 id="h-cynext">Coming up</h2>{WS("cyber", "coming")}
<p class="ei-links"><button type="button" class="ei-open" data-go="s-tech">Cybersecurity companies are on the Technology page</button></p>
</section>''' if "cyber" in TABLES["tables"] else ""
SETS = {n: n.replace("_", " ").capitalize() for n in TABLES["tables"]}
loaders = "\n".join(f"dash.loader('{n}', {{description: '{d}, from the shared data file.', fn: ({{answer}}) => ({{data: answer.tables.{n}, columns: Object.keys(answer.tables.{n}[0] ?? {{}}), meta: answer.meta.{n}}})}});" for n, d in SETS.items())
js = loaders + "\n" + js
out = f'''<meta name="dash-one-writer"><meta name="dash-form" content="dashboard">
<link rel="stylesheet" href="page.css">
<div class="ei">
<header><h1>US economy and markets</h1><p class="ei-sub">How the economy and its companies are doing, what is changing, and what to do about it. Updated {built}.</p></header>
<div class="ei-bar"><nav aria-label="Pages">{nav}</nav><div class="ei-range" role="group" aria-label="Chart period"><button type="button" data-y="1" aria-pressed="false">1Y</button><button type="button" data-y="3" aria-pressed="true">3Y</button><button type="button" data-y="10" aria-pressed="false">10Y</button><button type="button" data-y="25" aria-pressed="false">25Y</button><button type="button" data-y="99" aria-pressed="false">All</button></div></div>
{ov}{risk_page}{models_page}{stress_page}{method_page}{yc_page}{portfolio_page}{ideas_page}{ai_page}{cyber_page}{pages}{company_pages}{re_pages}{trend_pages}{spx_pages}{vol_pages}
<footer class="ei-src ei-foot">Shaded bands are US recessions dated by the NBER. Daily series are drawn weekly, or monthly before 2006; headline numbers use the latest day. ISM surveys are left out because their data is licensed and not on FRED. Company figures come from SEC filings and industry share prices from Nasdaq’s US indexes on FRED, to {dt.date.fromisoformat(CI["prices_to"]):%B %-d}.</footer>
</div>
<script src="page.js"></script>'''
# History, back-tests and method start closed, so what is new comes first. Each opens from its heading; the line beside it says what is inside.
FOLD = {"h-scorehist": "Every month since 1978, and what drove each one",
        "h-score": "It rose before all six recessions, missed 2020 and gave a false alarm in 2022 and 2023",
        "h-bands": "How often a recession followed each level since 1978",
        "h-weights": "Where each indicator’s weight comes from",
        "h-map": "All 12 models over sixty years, false alarms included",
        "h-test": "Since 1978: a little less return, and a third to a half less of the worst fall",
        "h-record": "Mostly not. Results a year later for every industry since 2004",
        "h-v0right": "How often the index moved more than one-day options had priced",
        "h-vlnext": "Six months later, by where one-year volatility started"}
def fold(page):
    for hid, hint in FOLD.items():
        m = re.search(rf'<h2 id="{hid}">.*?</h2>', page)
        if not m: continue                                                # a section that is switched off
        end = min(i for i in (page.find("<h2", m.end()), page.find("</section>", m.end())) if i > 0); inner = page[m.end():end]
        assert inner.count("<div") == inner.count("</div") and "<section" not in inner, f"{hid} can’t be folded: it doesn’t end where the next heading starts"
        page = page[:m.start()]+f'<details class="ei-fold"><summary>{m.group(0)}<span>{hint}</span></summary>{inner}</details>'+page[end:]
    return page
out = fold(out)
for n, t in (("index.html", out), ("page.css", css), ("page.js", js)): (OUT / n).write_text(t)
ids = [i for g in G for i in g[6]]; assert sorted(ids) == sorted(L) == sorted(C), set(L) ^ set(ids)

# The standalone page: the same body, a small stand-in for Claude's `dash` object, D3 and the data, all in one file
SMALL = set("a an the and but or nor for so yet of in on at to by as is are be vs per from with into than if".split())
def title(text):
    """Title case, the same rule as tc() in page.js: small joining words stay lower unless first, last or after a colon; words with capitals inside are left alone."""
    w = text.split(" "); out_ = []
    for k, word in enumerate(w):
        core = re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", word); prev = w[k-1] if k else ""
        if k and k < len(w)-1 and core.lower() in SMALL and not re.search(r"[:.?!]$", prev): out_.append(word.replace(core, core.lower())); continue
        if re.search(r"[A-Z]", core[1:]) or "&" in word: out_.append(word); continue
        def up(m): rest = re.sub(r"[^A-Za-z].*$", "", word[m.end(1):]); return m.group(0) if m.start() and rest.lower() in SMALL and m.group(1) not in "(“" else m.group(1)+m.group(2).upper()
        out_.append(re.sub(r"(^|[-/(“\"‘])([a-z])", up, word))
    return " ".join(out_)
out = re.sub(r"(<h[12][^>]*>)([^<]+)(</h[12]>)", lambda m: m.group(1)+title(m.group(2))+m.group(3), out)
out = re.sub(r'(<button type="button" class="ei-tab"[^>]*>)([^<]+)(</button>)', lambda m: m.group(1)+title(m.group(2))+m.group(3), out)
# The copy on Claude has no map files, so its real estate page carries the summary and a table of states and points to the website for the rest
SITE_URL = (json.load(open(ROOT / "data/site.json")).get("url") if (ROOT / "data/site.json").exists() else None) or ""
RE_SHORT = f'''<h2 id="h-restates">Every State, Hottest First</h2>
<div class="ei-scroll"><table class="ei-t ei-all" data-source="re_states" data-row-key="id"><thead><tr>{th("state", "State")}{th("temp", "Temperature", "r")}{th("price", "Asking price", "r")}{th("ppsf_change", "Price/sq ft, 1 yr", "r")}{th("listings_vs_normal", "Supply vs normal", "r")}{th("days", "Days", "r")}{th("cuts", "Price cuts", "r")}{th("payment_share", "Payment, share of income", "r")}</tr></thead><tbody data-draw="restates"></tbody></table></div>
<p class="ei-p ei-gap">The map with its slider, every county and metro area, and the national charts on prices, building and credit are on {f'<a href="{SITE_URL}#realestate" target="_blank" rel="noopener">the website copy of this dashboard</a>' if SITE_URL else "the website copy of this dashboard"}.</p>
'''
claude = re.sub(r'<div id="re-national">.*?</div>\n</div>\n(<h2 id="h-rehow">)', lambda m: RE_SHORT+m.group(1), out, flags=re.S)
# A document on Claude may hold 256 KB, and every double quote costs two bytes there. Attribute values without an apostrophe are given single quotes instead; the parsed page is identical.
def tokens(text):
    import html.parser as hp
    out = []; P = type("P", (hp.HTMLParser,), dict(handle_starttag=lambda s, t, a: out.append((t, tuple(a))), handle_endtag=lambda s, t: out.append(("/", t)), handle_data=lambda s, d: out.append(d)))
    P(convert_charrefs=True).feed(text); return out
head_, sep_, tail_ = claude.partition("<script"); top_, cut_, rest_ = head_.partition('<div class="ei">')          # the meta and link lines at the top stay as they are
slim = re.sub(r"<[^<>]+>", lambda m: re.sub(r'=\"([^\"\']*)\"', r"='\1'", m.group(0)), cut_+rest_)
if cut_ and tokens(slim) == tokens(cut_+rest_): claude = top_+slim+sep_+tail_
else: print("::warning::The page could not be slimmed for Claude; it is written as it is")
(OUT / "index.html").write_text(claude); print(f"the copy for Claude: {len(json.dumps(dict(text=claude), ensure_ascii=False).encode())//1024} KB of 256 as a document")
body = out.split("<script", 1)[0].replace('<link rel="stylesheet" href="page.css">', f"<style>{css}</style>")
files = dict(tables=json.load(open(OUT / "tables.json")), history=json.load(open(OUT / "history.json")))
safe = lambda t: t.replace("</", "<\\/")
SITE = ROOT / "site"; SITE.mkdir(exist_ok=True)
# Visit counting for the website only (never the copy on Claude), through Umami: see src/track.js. The id is public by design; clear it in data/site.json to turn counting off.
CFG = json.load(open(ROOT / "data/site.json")) if (ROOT / "data/site.json").exists() else {}; AID = CFG.get("umami_website_id", ""); DOMAINS = CFG.get("domains", "")
assert not AID or re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", AID), "data/site.json: the website id should look like 1a2b3c4d-1a2b-1a2b-1a2b-1a2b3c4d5e6f"
assert re.fullmatch(r"[\w.,-]*", DOMAINS), "data/site.json: domains is a list of host names with commas between them"
COUNTER = f'<script defer src="https://cloud.umami.is/script.js" data-website-id="{AID}" data-auto-track="false"{f' data-domains="{DOMAINS}"' if DOMAINS else ""}></script>' if AID else ""
TRACK = f'<script>{(SRC/"track.js").read_text()}</script>' if AID else ""
# The real estate map's files sit beside the page and are loaded only when the map is opened
MAPLIB = ""
if "realestate" in TABLES["tables"] and (OUT / "re" / "states.json").exists():
    shutil.rmtree(SITE / "re", ignore_errors=True); shutil.copytree(OUT / "re", SITE / "re"); MAPLIB = f'<script>{(ROOT/"vendor/topojson-client.min.js").read_text()}</script><script>window.EI_RE="re/";</script>'
(SITE / "index.html").write_text(f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>US Economy and Markets</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M1 12l4-5 3 3 6-8' fill='none' stroke='%23257de0' stroke-width='2'/%3E%3C/svg%3E">
<style>{(SRC/"site.css").read_text()}</style>{COUNTER}</head><body><main id="dash-root">{body}</main>
<script>{(ROOT/"vendor/d3.min.js").read_text()}</script>
<script>window.FILES={safe(json.dumps(files, separators=(",", ":"), ensure_ascii=False))};</script>
{MAPLIB}<script>{(SRC/"standalone.js").read_text()}</script>
<script>(() => {{{js}}})();</script>{TRACK}</body></html>''')
print(f"out/index.html {len(out)//1024} KB, site/index.html {(SITE/'index.html').stat().st_size//1024} KB")
print("Visit counting on the website:", "on" if AID else "off (no website id in data/site.json)")
print("Headline:", lead)
