"""Recession risk: 25 weighted indicators, 12 rule-based models, and a test of what acting on them would have done.

Every figure for a past month uses only data that had been published by then, and a model refitted each January on
outcomes that were already known. The data itself is today's revised version, which flatters all such tests a little.
"""
import bisect, csv, json, math
from series import *

REC = {m: int(v) for m, v in monthly("USREC").items()}; END = max(REC); S0 = mi("1967-07")
STARTS = [m for m in range(S0, END+1) if REC.get(m) and not REC.get(m-1)]
ENDS = {s: next(m for m in range(s, END+2) if not REC.get(m)) for s in STARTS}          # first month after the recession
def within(m, h):
    """Was a recession under way at m, or did one start within h months? None if it is too soon to know."""
    return None if m+h > END else int(any(REC.get(m+i, 0) for i in range(h+1)))

# ---------------------------------------------------------------- inputs
g10, bills = monthly("DGS10"), monthly("DTB3"); curve = {m: g10[m]-bill_yield(bills[m]) for m in g10 if m in bills}
funds = monthly("DFF"); baa = monthly("BAA10YM"); baa.update({m: v for m, v in monthly("BAA10Y").items() if m > max(baa)})
stocks = monthly("SPASTT01USM661N"); sp = monthly("SP500"); k = stocks[max(m for m in stocks if m in sp)]/sp[max(m for m in stocks if m in sp)]
stocks.update({m: v*k for m, v in sp.items() if m > max(stocks)})
claims, contd = monthly("ICSA"), monthly("CCSA"); u3 = mean(monthly("UNRATE"), 3)
sahm = {m: v-min(u3[m-i] for i in range(1, 13)) for m, v in u3.items() if all(m-i in u3 for i in range(1, 13))}
permits3, newhome3 = mean(monthly("PERMIT"), 3), mean(monthly("HSN1F"), 3)
oil = monthly("WTISPLC"); shock = {m: max(0, math.log(v/max(oil[m-i] for i in range(1, 37)))*100) for m, v in oil.items() if m-36 in oil}
sent = monthly("UMCSENT", "1959")
for m in range(min(sent)+1, max(sent)): sent.setdefault(m, sent[m-1])                     # quarterly before 1978
spf = hold(forecasters()); phil3 = mean(monthly("GACDFSA066MSFRBPHI"), 3)
rise = lambda x, n: {m: (x[m]/w-1)*100 for m, w in window(x, n, min).items()}            # % above the low of the last n months
fall = lambda x, n: {m: (x[m]/w-1)*100 for m, w in window(x, n, max).items()}            # % below the high of the last n months
gdp, gdi = monthly("GDPC1"), monthly("A261RX1Q020SBEA"); output = {m: (gdp[m]+gdi[m])/2 for m in gdi if m in gdp}

FAMILY = dict(rates="Interest rates", credit="Credit", jobs="Jobs", housing="Housing", business="Business activity", consumer="Consumers", prices="Prices", markets="Stock market", forecast="Forecasters")
# id: (family, name, unit, decimals, readings, months until published, sign (+1: higher is riskier), FRED series, what it is, why it matters)
C = {
"curve": ("rates", "Yield curve", "pts", 2, window(curve, 12, min), 0, -1, "DGS10 DTB3", "The lowest monthly gap between 10-year and 3-month Treasury yields in the past year. Below zero is an inverted curve.", "Inversion makes lending unprofitable for banks and shows investors expect rate cuts. It has given the longest warning of any indicator here, usually a year or more."),
"fed": ("rates", "Fed tightening", "pts", 2, change(funds, 24), 0, 1, "DFF", "How much the Fed’s policy rate has risen over two years.", "Most recessions followed a long run of rate increases. The effect builds slowly, so the change over two years says more than the last meeting."),
"baa": ("credit", "Corporate bond stress", "pts", 2, {m: baa[m]-w for m, w in window(baa, 12, min).items()}, 0, 1, "BAA10YM BAA10Y", "How far the extra yield on medium-grade corporate bonds has risen from its low of the past year.", "When lenders demand more to lend to ordinary companies, investment and hiring get cut within months."),
"nfci": ("credit", "Financial conditions", "", 2, monthly("NFCI"), 0, 1, "NFCI", "Chicago Fed index of 105 measures of money, debt and stock market stress. Above 0 is tighter than average.", "Shows whether borrowing is getting harder across the whole system, not in one market."),
"sloos": ("credit", "Bank lending standards", "%", 1, later(hold(monthly("DRTSCILM")), 1), 0, 1, "DRTSCILM", "Net share of banks making business loans harder to get.", "Small and mid-sized firms depend on banks. Tighter loans slow hiring two to four quarters later."),
"claims": ("jobs", "New jobless claims", "%", 0, rise(claims, 12), 0, 1, "ICSA", "How far weekly claims, averaged over the month, are above their low of the past year.", "The fastest hard evidence of layoffs. It rises before unemployment does, and it is never far wrong."),
"contd": ("jobs", "People staying on benefits", "%", 0, growth(contd, 12), 0, 1, "CCSA", "Change over a year in the number of people receiving unemployment benefits.", "Shows how hard it is to find a new job. It climbs when hiring stops, even before layoffs jump."),
"sahm": ("jobs", "Rise in unemployment", "pts", 2, sahm, 1, 1, "UNRATE", "Three-month average unemployment compared with its low of the past year. 0.50 is the Sahm rule.", "Unemployment feeds on itself: lost pay means lost spending, which costs more jobs."),
"pay": ("jobs", "Payroll growth", "%", 1, growth(monthly("PAYEMS"), 3, True), 1, -1, "PAYEMS", "Growth in jobs over three months, as an annual rate.", "Paychecks fund most consumer spending. This confirms a downturn more than it warns of one."),
"hours": ("jobs", "Factory working hours", "hrs", 2, change(monthly("AWHMAN"), 12), 1, -1, "AWHMAN", "Change over a year in the average factory work week.", "Employers cut hours before they cut people, so this turns early."),
"temp": ("jobs", "Temporary workers", "%", 1, growth(monthly("TEMPHELPS"), 12), 1, -1, "TEMPHELPS", "Change over a year in temporary help jobs.", "Temps are the easiest staff to let go, so they go first."),
"permits": ("housing", "Building permits", "%", 0, fall(permits3, 24), 1, -1, "PERMIT", "How far permits for new homes (three-month average) are below their two-year high.", "Housing is a small part of GDP but swings the most. It has turned down before most recessions."),
"newhome": ("housing", "New home sales", "%", 0, growth(newhome3, 12), 1, -1, "HSN1F", "Change over a year in new home sales (three-month average).", "Each sale brings building work, furniture and appliances with it. It reacts quickly to mortgage rates."),
"philly": ("business", "Factory survey", "", 1, phil3, 0, -1, "GACDFSA066MSFRBPHI", "Philadelphia Fed survey of factory activity, three-month average. Below 0 means more firms are shrinking than growing.", "One of the first reports each month, and it is not revised much."),
"cfnai": ("business", "National activity index", "", 2, monthly("CFNAIMA3"), 1, -1, "CFNAIMA3", "Chicago Fed index of 85 monthly indicators, three-month average. 0 is trend growth.", "The broadest single check on whether growth is above or below normal."),
"ip": ("business", "Industrial production", "%", 1, growth(monthly("INDPRO"), 6, True), 1, -1, "INDPRO", "Growth in factory, mine and utility output over six months, as an annual rate.", "One of the measures used to date recessions officially."),
"sales": ("business", "Business sales", "%", 1, growth(monthly("CMRMTSPL"), 6, True), 2, -1, "CMRMTSPL", "Growth in manufacturing and trade sales after inflation over six months, as an annual rate.", "Covers the whole chain from factory to shop. Another of the official dating measures."),
"orders": ("business", "Equipment orders", "%", 1, growth(mean(monthly("NEWORDER"), 3), 12), 1, -1, "NEWORDER", "Change over a year in core capital goods orders (three-month average).", "Shows whether companies are still investing."),
"income": ("consumer", "Real income", "%", 1, growth(monthly("W875RX1"), 6, True), 1, -1, "W875RX1", "Growth in personal income after inflation, without government benefits, over six months at an annual rate.", "What households earn for themselves decides how long they can keep spending."),
"spend": ("consumer", "Real consumer spending", "%", 1, growth(monthly("DPCERA3M086SBEA"), 6, True), 1, -1, "DPCERA3M086SBEA", "Growth in consumer spending after inflation over six months, as an annual rate.", "About two-thirds of GDP. It rarely falls outside a recession, so a fall matters."),
"sent": ("consumer", "Consumer sentiment", "%", 0, growth(sent, 12), 0, -1, "UMCSENT", "Change over a year in the University of Michigan index.", "A sharp drop often comes before households cut back. The change matters more than the level."),
"oil": ("prices", "Oil shock", "%", 0, window(shock, 12, sum), 0, 1, "WTISPLC", "How far oil has pushed above its previous three-year high, added up over the past year. 0 means no shock.", "Economist James Hamilton found that new highs in oil, not ordinary rises, tend to come before US recessions."),
"cpi": ("prices", "Inflation", "%", 1, growth(monthly("CPIAUCNS"), 12), 1, 1, "CPIAUCNS", "Consumer prices over 12 months.", "High inflation eats into pay and stops the Fed from helping."),
"stocks": ("markets", "Stocks below their high", "%", 0, fall(stocks, 12), 0, -1, "SPASTT01USM661N SP500", "How far US share prices (monthly average) are below their high of the past year.", "Investors react early, but often to nothing: many falls have not been followed by a recession."),
"spf": ("forecast", "Professional forecasters", "%", 0, spf, 0, 1, "", "Average chance that forecasters give to GDP falling next quarter, from the Philadelphia Fed’s survey.", "Sums up what experts see. They are good at recognizing a recession and poor at predicting one."),
}
X = {i: {m+c[5]: v*c[6] for m, v in c[4].items()} for i, c in C.items()}                  # by the month it was known; higher = riskier
def known(x, m): return next((x[m-i] for i in range(5) if m-i in x), None)

# ---------------------------------------------------------------- the score
def fit(xs, ys, ridge=1.0):
    """Logistic curve from a reading to the chance of recession, with the most extreme 1% of readings pulled in."""
    n = len(xs); s = sorted(xs); lo, hi = s[int(.01*n)], s[min(n-1, int(.99*n))]; c = [min(max(x, lo), hi) for x in xs]
    mu = sum(c)/n; sd = (sum((x-mu)**2 for x in c)/n)**.5 or 1; z = [(x-mu)/sd for x in c]; p = sum(ys)/n; a, b = math.log((p+.01)/(1.01-p)), 0.0
    for _ in range(25):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for zi, yi in zip(z, ys):
            q = 1/(1+math.exp(-(a+b*zi))); w = q*(1-q); e = yi-q; g0 += e; g1 += e*zi; h00 += w; h01 += w*zi; h11 += w*zi*zi
        g1 -= ridge*b; h11 += ridge; h00 += 1e-6; det = h00*h11-h01*h01; da, db = (h11*g0-h01*g1)/det, (h00*g1-h01*g0)/det; a += da; b += db
        if abs(da)+abs(db) < 1e-6: break
    return dict(lo=lo, hi=hi, mu=mu, sd=sd, a=a, b=max(b, 0.0), base=p)
def chance(f, x): return 1/(1+math.exp(-(f["a"]+f["b"]*((min(max(x, f["lo"]), f["hi"])-f["mu"])/f["sd"]))))
def reading_at(f, p):                                                                    # the reading at which the chance is p
    if f["b"] < .05: return None
    x = f["mu"]+f["sd"]*(math.log(p/(1-p))-f["a"])/f["b"]; return x if f["lo"] <= x <= f["hi"] else None
def ranking(bad, ok):
    """Chance that a reading before a recession looks worse than a calm one: 0.5 is a coin toss, 1.0 is perfect."""
    s = sorted(ok); return sum((bisect.bisect_left(s, v)+bisect.bisect_right(s, v))/2 for v in bad)/len(bad)/len(s) if bad and ok else .5
def train(h, upto):
    out = {}
    for i, x in X.items():
        ms = [m for m in x if S0 <= m and m+h <= upto and m+h <= END]; ys = [within(m, h) for m in ms]
        if len(ms) < 96 or sum(ys) < 4: continue
        warn = [x[m] for m, y in zip(ms, ys) if y and not (h and REC.get(m))]            # ahead of time: judged on months before the start only
        a = ranking(warn, [x[m] for m, y in zip(ms, ys) if not y]); out[i] = dict(fit([x[m] for m in ms], ys), auc=a, skill=max(0, 2*a-1))
    return out
def weights(model, ids):
    """In proportion to skill. A group counts as much as its best member plus a little for each that agrees, so eight job series can't outvote the rest."""
    fam = collections.defaultdict(list)
    for i in ids: fam[C[i][0]].append(i)
    W = {}
    for ks in fam.values():
        sk = [model[i]["skill"] for i in ks]; top = max(sk)*(1+.25*(sum(s > 0 for s in sk)-1)**.5) if max(sk) > 0 else 0
        for i, s in zip(ks, sk): W[i] = top*s/sum(sk) if top else 0
    t = sum(W.values()); return {i: w/t for i, w in W.items()}
FIRST = mi("1978-01")
SCORE_PARTS = {}                                                                         # for the six-month score: what each indicator added in each month, and the reading it had then
def walk(h):
    out, model = {}, None
    for m in range(FIRST, NOW+1):
        if m % 12 == 0: model = train(h, m-12)
        ids = [i for i in model if known(X[i], m) is not None]; w = weights(model, ids)
        part = {i: 100*w[i]*chance(model[i], known(X[i], m)) for i in ids}; out[m] = sum(part.values())
        if h == 6: SCORE_PARTS[m] = {i: (p, known(X[i], m)*C[i][6]) for i, p in part.items()}
    return out, model
LEVELS = [(0, "Low"), (20, "Guarded"), (28, "Elevated"), (38, "High"), (50, "Severe")]
def level(s): return max(i for i, (a, _) in enumerate(LEVELS) if round(s) >= a)
def raised(s): return level(s) >= 1

# ---------------------------------------------------------------- the models
def scaled(x):
    """Divided by its usual size, with the most extreme 2% each way left out of the measure."""
    v = sorted(x.values()); a, b = v[int(.02*len(v))], v[int(.98*len(v))-1]; c = [min(max(q, a), b) for q in v]; mu = sum(c)/len(c)
    sd = (sum((q-mu)**2 for q in c)/len(c))**.5; return {m: q/sd for m, q in x.items()}, mu/sd
SIX = "PAYEMS CE16OV W875RX1 DPCERA3M086SBEA CMRMTSPL INDPRO".split()
six = {s: scaled(growth(monthly(s), 1))[0] for s in SIX}; cycle_raw = {}
for m in range(mi("1967-02"), NOW):
    a = [min(max(six[s][m], -6), 6) for s in SIX if m in six[s]]
    if len(a) >= 4: cycle_raw[m] = sum(a)/len(a)
LEAD = [(claims, 1, 0), (contd, 1, 0), (mean(monthly("AWHMAN"), 3), -1, 1), (permits3, -1, 1), (newhome3, -1, 1), (stocks, -1, 0), (baa, 1, 0), (curve, -1, 0), (phil3, -1, 0),
        (mean(sent, 3), -1, 0), (monthly("M2REAL"), -1, 1), (monthly("TEMPHELPS"), -1, 1), (mean(monthly("NEWORDER"), 3), -1, 1)]
breadth = {}
for m in range(mi("1967-01"), NOW+1):
    a = [(x[m-l]-x[m-l-6])*s > 0 for x, s, l in LEAD if m-l in x and m-l-6 in x]
    if len(a) >= 8: breadth[m] = 100*sum(a)/len(a)

def weekly_index():
    """Six weekly series (claims, benefits, stocks, credit spread, financial conditions, yield curve), averaged and smoothed over eight weeks."""
    def wk(d): t = dt.date.fromisoformat(d); return (t.toordinal()+(5-t.weekday()) % 7)//7
    def weeks(rows):
        o = collections.defaultdict(list)
        for d, v in rows: o[wk(d)].append(v)
        x, last, out = {w: sum(v)/len(v) for w, v in o.items()}, None, {}
        for w in range(min(x), max(x)+1):
            last = w if w in x else last
            if w-last <= 6: out[w] = x[last]
        return out
    b = {wk(d[:8]+"15"): v for d, v in load("BAA")}; daily = load("DBAA"); cut = wk(daily[0][0])
    bond = weeks([((dt.date.fromordinal(w*7)).isoformat(), v) for w, v in b.items() if w < cut]+daily)
    t10, t3 = weeks(load("DGS10")), weeks(load("DTB3")); spread = {w: v-t10[w] for w, v in bond.items() if w in t10}
    yl = lambda x: {w: 100*math.log(v/x[w-52]) for w, v in x.items() if w-52 in x}
    neg = lambda x: {w: -v for w, v in x.items()}
    parts = [(neg(yl(mean(weeks(load("ICSA")), 4))), 0), (neg(yl(mean(weeks(load("CCSA")), 4))), 0), (yl(weeks(load("NASDAQCOM"))), 0),
             (neg({w: v-spread[w-52] for w, v in spread.items() if w-52 in spread}), 0), (neg(weeks(load("NFCI"))), 1), ({w: v-bill_yield(t3[w]) for w, v in t10.items() if w in t3}, 1)]
    Z = []
    for x, center in parts:
        z, mu = scaled(x); Z.append({w: min(max(q-(mu if center else 0), -3), 3) for w, q in z.items()})
    raw = {}
    for w in range(wk("1971-02-13"), max(Z[0])+1):
        a = [q for q in (z.get(w, z.get(w-1)) for z in Z) if q is not None]
        if len(a) >= 5: raw[w] = sum(a)/len(a)
    s = mean(raw, 8); return {dt.date.fromordinal(w*7+6).isoformat(): v for w, v in s.items()}   # weeks ending Saturday
weekly = weekly_index(); weekly_m = {}
for d, v in weekly.items(): weekly_m[mi(d)] = v
out2 = growth(output, 6, True)
flag = lambda x, f: {m: f(v) for m, v in x.items() if m >= S0}

# id: (stage, name, unit, decimals, chart readings, signal by month known, near-trigger test, trigger, trigger in words, months before a recession that count, sources, how it is built, how to read it)
M = {
"curve": (0, "Yield curve", "pts", 2, curve, flag(window(curve, 12, min), lambda v: v < 0), lambda: curve[max(curve)] < .5, 0, "Below 0 at any time in the past year", 24, "DGS10 DTB3",
  "The gap between 10-year and 3-month Treasury yields, averaged over each month. The same pair the New York Fed uses in its recession model.",
  "The earliest warning here, and the hardest to time: recessions have started anywhere from six months to two and a half years after the first inversion. The 2022–2024 inversion was not followed by a recession."),
"breadth": (0, "Leading indicator breadth", "%", 0, mean(breadth, 3), flag(mean(breadth, 3), lambda v: v >= 75), lambda: mean(breadth, 3)[max(mean(breadth, 3))] >= 60, 75, "75% or more getting worse", 15, "",
  "The share of 13 leading series that look worse than six months earlier, averaged over three months. It counts direction only, not size.",
  "One weak series means little. When three-quarters of them turn down together, something broad is happening."),
"housing": (0, "Housing", "%", 0, fall(permits3, 24), flag(X["permits"], lambda v: v >= 20), lambda: X["permits"][max(X["permits"])] >= 12, -20, "Permits 20% or more below their two-year high", 18, "PERMIT",
  "Permits for new homes, three-month average, compared with their highest level in two years.",
  "Housing led the 1973, 1980 and 2008 recessions. It missed 2001, when the trouble was in business investment, and 2020. It gave false alarms when only housing was weak."),
"weekly": (0, "Weekly leading index", "", 2, None, flag(weekly_m, lambda v: v < -.3), lambda: weekly_m[max(weekly_m)] < 0, -.3, "Below -0.30", 15, "ICSA CCSA NASDAQCOM DBAA NFCI DGS10",
  "Six weekly series on jobs, credit, stocks and interest rates, each scaled to its usual size, averaged, then smoothed over eight weeks. 0 is a neutral reading.",
  "The most up-to-date of the models. Use it to see whether things are getting better or worse between the big monthly reports."),
"claims": (1, "Jobless claims", "%", 0, rise(claims, 12), flag(X["claims"], lambda v: v >= 25), lambda: X["claims"][max(X["claims"])] >= 15, 25, "25% or more above the past year’s low", 12, "ICSA",
  "New claims for unemployment benefits, averaged over the month, compared with their low of the past year.",
  "Layoffs turn a slowdown into a recession. This is the one to watch if other models are flashing and you want proof."),
"factory": (1, "Factory survey", "", 1, phil3, flag(phil3, lambda v: v < -10), lambda: phil3[max(phil3)] < 0, -10, "Below -10", 12, "GACDFSA066MSFRBPHI",
  "The Philadelphia Fed’s survey of factories in its region, three-month average.",
  "It reacts early, but factories are now a small part of the economy, so they can shrink without a recession, as in 2022 and 2023."),
"credit": (1, "Corporate bond stress", "pts", 2, C["baa"][4], flag(C["baa"][4], lambda v: v >= 1), lambda: C["baa"][4][max(C["baa"][4])] >= .6, 1, "1 point or more above the past year’s low", 12, "BAA10YM BAA10Y",
  "The extra yield on Baa-rated corporate bonds over 10-year Treasuries, compared with its low of the past year.",
  "Credit usually moves with the start of a recession, not long before. A signal here means the damage has reached company funding."),
"spf": (1, "Professional forecasters", "%", 0, spf, flag(spf, lambda v: v >= 40), lambda: spf[max(spf)] >= 30, 40, "40% or more", 12, "",
  "The average chance that forecasters give to GDP falling next quarter, from the Philadelphia Fed’s quarterly survey, which began in 1968.",
  "Useful because it is never revised: this is exactly what people thought at the time. It was wrong in 2022 and 2023."),
"cycle": (2, "Business cycle index", "", 2, mean(cycle_raw, 5), flag(later(mean(cycle_raw, 5), 1), lambda v: v < 0), lambda: mean(cycle_raw, 5)[max(cycle_raw)] < .15, 0, "Below 0", 6, " ".join(SIX),
  "Six monthly measures that the official recession-dating committee follows: payrolls, household employment, real income, real spending, real business sales and industrial output. Each month’s growth is scaled to its usual size, and the average is smoothed over five months.",
  "The best answer to “are we in a recession now?”. It doesn’t predict; it confirms, about two months after the start. The committee itself usually takes most of a year."),
"cfnai": (2, "National activity index", "", 2, monthly("CFNAIMA3"), flag(X["cfnai"], lambda v: v > .7), lambda: X["cfnai"][max(X["cfnai"])] > .35, -.7, "Below -0.70", 6, "CFNAIMA3",
  "The Chicago Fed’s index of 85 monthly indicators, three-month average, with the Chicago Fed’s own recession marker.",
  "A broader check on the business cycle index, built by someone else in a different way."),
"sahm": (2, "Sahm rule", "pts", 2, sahm, flag(X["sahm"], lambda v: v >= .5), lambda: X["sahm"][max(X["sahm"])] >= .3, .5, "0.50 or more", 6, "UNRATE",
  "Three-month average unemployment compared with its low of the past 12 months. Devised by economist Claudia Sahm.",
  "Simple and well known. It called a recession in 2024 that didn’t happen, because more people were looking for work, not because jobs were lost."),
"gdp": (2, "GDP and GDI", "%", 1, out2, flag(later(hold(out2), 4), lambda v: v < .5), lambda: out2[max(out2)] < 1.25, .5, "Below 0.5%", 9, "GDPC1 A261RX1Q020SBEA",
  "The economy measured two ways, by what is produced (GDP) and what is earned (GDI), averaged, as growth over two quarters at an annual rate.",
  "GDP alone is noisy and can fall without a recession, as in early 2022. Averaging the two is steadier. It arrives late."),
}
STAGES = ["Early warning", "Turning point", "Confirmation"]
def record(sig, before, open_ok=True):
    """Matches runs of signals to recessions. Runs less than four months apart count as one."""
    runs = []
    for m in sorted(m for m in sig if sig[m]):
        if runs and m-runs[-1][1] <= 3: runs[-1][1] = m
        else: runs.append([m, m])
    hit, ep = {}, []
    for a, b in runs:
        mine = [s for s in STARTS if a < ENDS[s]+6 and b >= s-before]
        fresh = [s for s in mine if s not in hit]
        for s in fresh:                                                                   # a signal still on from the recession before says nothing about timing
            hit[s] = None if any(ENDS[q] > a for q in STARTS if q < s) else s-a
        live = b >= max(sig) and not mine
        ep.append(dict(start=iso(a), end=iso(b+1), kind="open" if live else "false" if not mine else "early" if a < mine[0] else "late"))
    covered = [s for s in STARTS if s-3 >= min(sig)]; got = [hit[s] for s in covered if s in hit]; lead = sorted(v for v in got if v is not None); n = len(lead)
    return dict(caught=len(got), of=len(covered), false_alarms=sum(e["kind"] == "false" for e in ep), lead=round((lead[(n-1)//2]+lead[n//2])/2+.01) if n else None, lead_min=lead[0] if n else None, lead_max=lead[-1] if n else None, since=min(sig)//12), ep

# ---------------------------------------------------------------- what acting on it would have done
def playbook(score):
    """Two keys: the risk score at Guarded or above, and the S&P 500's monthly average below its ten-month average. Both on = cut stocks."""
    P, D, d = {}, {}, None
    for r in csv.DictReader(open(R / "shiller.csv")):
        if r["SP500"]: P[mi(r["Date"])] = float(r["SP500"]); d = float(r["Dividend"]) if r["Dividend"] else d; D[mi(r["Date"])] = d
    P.update({m: v for m, v in sp.items() if m >= max(P)}); y = monthly("GS10"); avg10 = mean(P, 10)
    down = {m: P[m] < a for m, a in avg10.items()}; both = lambda m: raised(score[m]) and down[m]
    stock = lambda m: (P[m+1]+D.get(m, d)/12)/P[m]-1
    def bond(m): a, b = y[m]/100, y[m+1]/100; n = 2*(10-1/12); return a/b*(1-(1+b/2)**-n)+(1+b/2)**-n-1+a/12
    bill = lambda m: funds[m]/1200 if m not in bills else bill_yield(bills[m])/1200
    last = min(max(y), max(P))-1; months = range(FIRST+1, last+1)
    def run(share, mix, active=lambda m: False, keep=1.0, cost=.002):
        v, top, worst, rs, prev, path, turns = 1.0, 1.0, 0.0, [], None, {FIRST+1: 1.0}, 0
        for m in months:                                                                  # signal at the end of month m-1, traded at month m's average price
            on = active(m-1); s = share*(keep if on else 1); b = mix; r = s*stock(m)+b*bond(m)+(1-s-b)*bill(m)
            if prev is not None and on != prev: r -= cost*share*(1-keep); turns += 1
            prev = on; v *= 1+r; rs.append(r-bill(m)); top = max(top, v); worst = min(worst, v/top-1); path[m+1] = v
        n = len(rs); mu = sum(rs)/n; sd = (sum((q-mu)**2 for q in rs)/n)**.5
        return dict(cagr=round((v**(12/n)-1)*100, 1), swing=round(sd*12**.5*100, 1), worst=round(worst*100), per_risk=round(mu/sd*12**.5, 2), turns=turns, grew_to=round(v, 1)), path
    rows, paths = [], {}
    for name, s, b in (("All stocks", 1, 0), ("80 / 20", .8, .2), ("60 / 40", .6, .4), ("40 / 60", .4, .6)):
        for rule, act, keep in (("Hold", lambda m: False, 1), ("Cut half", both, .5), ("Cut all", both, 0)):
            res, path = run(s, b, act, keep); rows.append(dict(id=f"{name}|{rule}", mix=name, rule=rule, stocks=round(s*100), defensive=round(s*keep*100), **res))
            if s == 1: paths[rule] = path
    # the same rule using one key at a time
    for rule, act in (("Risk score only", lambda m: raised(score[m])), ("Trend only", lambda m: down[m])):
        res, _ = run(1, 0, act, 0); rows.append(dict(id=f"All stocks|{rule}", mix="All stocks", rule=rule, stocks=100, defensive=0, **res))
    states = []
    for sid, risk_on, down_on in (("calm-up", False, False), ("calm-down", False, True), ("raised-up", True, False), ("raised-down", True, True)):
        ms = [m for m in months if raised(score[m-1]) == risk_on and down[m-1] == down_on]
        if not ms: continue
        rs = [stock(m) for m in ms]; n = len(rs); mu = sum(rs)/n
        g = 1.0
        for r in rs: g *= 1+r
        out = [w for w in (within(m-1, 6) for m in ms) if w is not None]
        states.append(dict(id=sid, share=round(100*n/len(months)), ret=round((g**(12/n)-1)*100, 1), swing=round((sum((r-mu)**2 for r in rs)/n)**.5*12**.5*100, 1), recession=round(100*sum(out)/len(out))))
    falls, m, top = [], FIRST+1, None                                                      # falls of 15% or more in the all-stocks portfolio
    hold_, cut, half = paths["Hold"], paths["Cut all"], paths["Cut half"]; ms = sorted(hold_); i = 0
    while i < len(ms):
        j = i
        while j+1 < len(ms) and hold_[ms[j+1]] < hold_[ms[i]]: j += 1
        low = min(ms[i:j+1], key=lambda q: hold_[q])
        if hold_[low]/hold_[ms[i]]-1 <= -.15:
            f = lambda p: round((p[low]/p[ms[i]]-1)*100); falls.append(dict(peak=iso(ms[i]), low=iso(low), hold=f(hold_), half=f(half), all=f(cut), recession="Yes" if any(REC.get(q) for q in range(ms[i], low+1)) else "No"))
        i = max(j, i)+1
    t = max(m for m in avg10); key = dict(price=P[t], avg=avg10[t], gap=(P[t]/avg10[t]-1)*100, down=bool(down[t]), since=iso(FIRST+1), until=iso(last+1))
    return rows, states, falls, paths, key, {m: both(m) for m in score if m in down}

def compare(x, marks, before, after, own):
    """The spread of earlier episodes lined up on a common month, and the current one."""
    out = []
    for o in range(-before, after+1):
        v = sorted(x[s+o]-(x[s] if own else 0) for s in marks if s+o in x and s in x)
        if len(v) >= 3: out.append((o, v[0], sum(v)/len(v), v[-1]))
    return out

def build():
    walks = {h: walk(h) for h in (0, 6, 12)}; S, model = walks[6]; now = S[NOW]; lv = level(now)
    ids = [i for i in model if known(X[i], NOW) is not None]; w = weights(model, ids); base = {i: model[i]["base"] for i in ids}
    w0 = weights(walks[0][1], ids); w12 = weights(walks[12][1], ids)
    def color(i, p): return "Red" if p >= 2*base[i] else "Amber" if p >= base[i] else "Green"
    rows = []
    for i in ids:
        fam, name, unit, dec, x, lag, sign, src, what, why = C[i]; f = model[i]; cur, old = known(X[i], NOW), known(X[i], NOW-1); p, q = chance(f, cur), chance(f, old)
        y3 = known(X[i], NOW-3); am, rd = reading_at(f, base[i]), reading_at(f, min(.95, 2*base[i])); r = lambda v: None if v is None else round(v*sign, dec)+0.0
        pre = [known(X[i], s-j) for s in STARTS for j in range(1, 7) if known(X[i], s-j) is not None]; calm = [v for m, v in X[i].items() if within(m, 12) == 0]
        c, c0 = color(i, p), color(i, q); d = w[i]*(p-q)*100
        nxt = rd if c == "Amber" else am if c == "Green" else None
        rows.append(dict(id=i, family=FAMILY[fam], indicator=name, unit=unit, decimals=dec, color=c, reading=r(cur), month_ago=r(old), three_months_ago=r(y3), amber_at=r(am), red_at=r(rd), higher_is_worse=sign > 0,
            weight=round(100*w[i], 1), points=round(100*w[i]*p, 1), points_change=round(d, 1), move="Worse" if d >= .1 else "Better" if d <= -.1 else "Same", color_before=c0,
            weight_now=round(100*w0.get(i, 0), 1), weight_12m=round(100*w12.get(i, 0), 1), chance=round(100*p), ranking=round(100*f["auc"]), before_recessions=r(sum(pre)/len(pre)) if pre else None, in_calm=r(sum(calm)/len(calm)),
            as_of=iso(max(m for m in x if m <= NOW)), fred_series=src, about=what, why=why, since=min(m for m in X[i] if m >= S0)//12,
            gap=None if nxt is None else round(abs(nxt-cur)/f["sd"], 2), next_color=None if nxt is None else "Red" if c == "Amber" else "Amber",
            if_red=None if c == "Red" else round(100*w[i]*(2*base[i]-p), 1)))
    rows.sort(key=lambda r: -r["points"])
    models, episodes, mhist, sigs = [], [], {}, {}
    for i, (stage, name, unit, dec, x, sig, near, trig, words, before, src, how, read) in M.items():
        st, ep = record(sig, before); t = max(sig); on = bool(sig[t]); sigs[i] = sig; val = weekly_m[max(weekly_m)] if i == "weekly" else x[max(x)]
        mhist[i] = weekly if i == "weekly" else {m: v for m, v in x.items() if m >= mi("1967-01") and m <= NOW}
        models.append(dict(id=i, stage=STAGES[stage], stage_no=stage+1, model=name, unit=unit, decimals=dec, reading=round(val, dec)+0.0, state="Signal" if on else "Close" if near() else "Clear", trigger=trig, trigger_words=words,
            as_of=max(weekly) if i == "weekly" else iso(max(m for m in x if m <= NOW)), last_signal=max((e["end"] for e in ep), default=None), fred_series=src, how=how, read=read, **st))
        episodes += [dict(id=f"{i}-{e['start'][:7]}", model=i, **e) for e in ep]
    count = {}
    for m in range(mi("1972-01"), NOW+1): count[m] = sum(bool(next((s[m-j] for j in range(4) if m-j in s), False)) for s in sigs.values())
    st, ep = record({m: v >= 5 for m, v in count.items()}, 12); st6, eps = record({m: level(v) >= 2 for m, v in S.items()}, 12)
    summary = [dict(id="count", **st), dict(id="score", **st6)]
    bands = []
    for n, (a, name) in enumerate(LEVELS):
        b = LEVELS[n+1][0] if n < 4 else 101; ms = [m for m, v in S.items() if level(v) == n]
        f = lambda h: (lambda z: round(100*sum(z)/len(z)))([y for y in (within(m, h) for m in ms) if y is not None])
        bands.append(dict(level=name, low=a, high=min(b, 100), months=len(ms), share=round(100*len(ms)/len(S)), within_6m=f(6), within_12m=f(12)))
    def similar(h, n=100):
        """How often a recession was under way or began within h months, in the n past months whose score was closest to today's."""
        w = walks[h][0]; past = sorted((m for m in w if within(m, h) is not None), key=lambda m: abs(w[m]-w[NOW]))[:n]; return round(100*sum(within(m, h) for m in past)/len(past))
    test = {h: round(100*ranking([v for m, v in walks[h][0].items() if within(m, h)], [v for m, v in walks[h][0].items() if within(m, h) == 0])) for h in walks}
    rules, states, falls, paths, key, both = playbook(S)
    troughs = [ENDS[s]-1 for s in STARTS]; cum, t = {}, 0.0
    for m in sorted(cycle_raw): t += cycle_raw[m]; cum[m] = t
    cur_t = troughs[-1]; age = max(cum)-cur_t; cyc = [dict(chart="expansion", month=o, low=round(a, 1), average=round(b, 1), high=round(c, 1), current=round(cum[cur_t+o]-cum[cur_t], 1) if cur_t+o in cum else None) for o, a, b, c in compare(cum, troughs[:-1], 0, max(96, age+6), True)]
    cyc += [dict(chart="approach", month=o, low=round(a, 1), average=round(b, 1), high=round(c, 1), current=round(S[NOW+o], 1) if o <= 0 else None) for o, a, b, c in compare(S, [s for s in STARTS if s-24 in S], 24, 12, False)]
    exp_len = [STARTS[n+1]-ENDS[STARTS[n]]+1 for n in range(len(STARTS)-1)]
    # GDP: parts, breadth and what the monthly data imply
    PARTS = [("Services", ["DSER"]), ("Durable goods", ["DDUR"]), ("Nondurable goods", ["DNDG"]), ("Equipment", ["Y033"]), ("Software and research", ["Y001"]), ("Business buildings", ["A009"]), ("Homebuilding", ["A011"]), ("Inventories", ["A014"]), ("Trade balance", ["A020", "A021"]), ("Government", ["A822"])]
    part = {n: {m: sum(monthly(f"{c}RY2Q224SBEA")[m] for c in cs) for m in monthly(f"{cs[0]}RY2Q224SBEA")} for n, cs in PARTS}; qs = sorted(part["Services"])[-5:]
    gparts = [dict(part=n, **{f"q{j}": round(x[q], 2)+0.0 for j, q in enumerate(qs)}) for n, x in part.items()]
    official = monthly("A191RL1Q225SBEA"); gparts.append(dict(part="GDP growth", **{f"q{j}": official[q] for j, q in enumerate(qs)}))
    gbreadth = {m: 100*sum(x[m] < 0 for x in part.values())/len(part) for m in part["Services"]}
    gg = {m: v for m, v in growth(monthly("GDPC1"), 3, False).items()}; gg = {m: ((1+v/100)**4-1)*100 for m, v in gg.items()}
    cq = {m: sum(cycle_raw[m+j] for j in range(3) if m+j in cycle_raw)/sum(m+j in cycle_raw for j in range(3)) for m in range(mi("1967-04"), NOW+1, 3) if m in cycle_raw}
    pts = [(cq[m], gg[m]) for m in cq if m in gg and m >= mi("1985-01") and not mi("2020-01") <= m <= mi("2021-04")]; n = len(pts); mx, my = sum(a for a, _ in pts)/n, sum(b for _, b in pts)/n
    sxy, sxx, syy = sum((a-mx)*(b-my) for a, b in pts), sum((a-mx)**2 for a, _ in pts), sum((b-my)**2 for _, b in pts); slope = sxy/sxx
    implied = {m: my+slope*(v-mx) for m, v in cq.items() if m >= mi("1985-01")}; qnow = max(cq); have = sum(qnow+j in cycle_raw for j in range(3))
    world = {}
    for m in range(mi("1996-01"), NOW+1):
        a = [x[m]-x[m-3] > 0 for x in CLI_ if m in x and m-3 in x]
        if len(a) >= 14: world[m] = 100*sum(a)/len(a)
    shape = []
    for lab, yrs, s in (("3m", .25, "DGS3MO"), ("6m", .5, "DGS6MO"), ("1y", 1, "DGS1"), ("2y", 2, "DGS2"), ("3y", 3, "DGS3"), ("5y", 5, "DGS5"), ("7y", 7, "DGS7"), ("10y", 10, "DGS10"), ("20y", 20, "DGS20"), ("30y", 30, "DGS30")):
        x = load(s); d = [a for a, _ in x]; at = lambda n: x[bisect.bisect_right(d, (dt.date.fromisoformat(d[-1])-dt.timedelta(days=n)).isoformat())-1][1]
        shape.append(dict(maturity=lab, now=at(0), three_months=at(91), year=at(365), as_of=d[-1]))
    monthly_hist = {"score": S, "score_now": walks[0][0], "score_12m": walks[12][0], "count": count, "gdp_breadth": {m: v for m, v in gbreadth.items() if m >= S0}, "gdp_actual": {m: v for m, v in gg.items() if m >= mi("1985-01")}, "gdp_implied": implied, "world_lei": world,
        "eq_hold": paths["Hold"], "eq_half": paths["Cut half"], "eq_all": paths["Cut all"], **{f"r_{i}": {m: v for m, v in C[i][4].items() if mi("1967-01") <= m <= NOW} for i in ids}, **{f"m_{i}": x for i, x in mhist.items() if i != "weekly"},
        **{f"sp_{i}": {m: round(P[i][0], 2) for m, P in SCORE_PARTS.items() if i in P} for i in C}, **{f"sv_{i}": {m: round(P[i][1], 3) for m, P in SCORE_PARTS.items() if i in P} for i in C}}
    sp_last = load("SP500")[-1]
    risk = dict(id="now", score=round(now), level=LEVELS[lv][1], level_no=lv+1, next_level_at=LEVELS[min(lv+1, 4)][0], month_ago=round(S[NOW-1]), three_months_ago=round(S[NOW-3]), year_ago=round(S[NOW-12]),
        chance_now=similar(0), chance_6m=similar(6), chance_12m=similar(12), high_5y=round(max(v for m, v in S.items() if m > NOW-60)), to_next=max(0, LEVELS[min(lv+1, 4)][0]-round(now)), models_on=count[NOW], models=len(M), test_now=test[0], test_6m=test[6], test_12m=test[12], built=TODAY.isoformat(),
        key_risk="On" if raised(now) else "Off", key_trend="On" if key["down"] else "Off", trend_gap=round(abs(key["gap"]), 1), last_close=round(sp_last[1]), last_close_on=sp_last[0], close_gap=round(abs(sp_last[1]/key["avg"]-1)*100, 1), close_above=sp_last[1] >= key["avg"], trend_price=round(key["price"]), trend_avg=round(key["avg"]), state=("raised" if raised(now) else "calm")+("-down" if key["down"] else "-up"),
        expansion_months=NOW-1-cur_t, expansion_average=round(sum(exp_len)/len(exp_len)), gdp_implied=round(implied[qnow], 1), gdp_implied_quarter=iso(qnow), gdp_implied_months=have, gdp_fit=round(100*sxy*sxy/sxx/syy), world_now=round(world[max(world)]), world_as_of=iso(max(world)))
    return dict(risk=[risk], drivers=rows, models=models, episodes=episodes, bands=bands, cycle=cyc, rules=rules, states=states, falls=falls, gdpparts=gparts, shape=shape, summary=summary), monthly_hist, weekly, dict(quarters=[iso(q) for q in qs], both=[iso(m) for m, v in both.items() if v])
from fetch import CLI
CLI_ = [monthly(f"{c}LOLITOAASTSAM") for c in CLI]
if __name__ == "__main__":
    import time; t = time.time(); d, h, wkly, extra = build(); print("seconds", round(time.time()-t, 1))
    for n in ("risk", "bands", "summary", "states", "falls", "rules", "gdpparts", "shape"): print(n); [print("  ", r) for r in d[n]]
    print("drivers"); [print(f"  {r['indicator']:27}{r['color']:6} {r['reading']}{r['unit']} was {r['month_ago']} amber {r['amber_at']} red {r['red_at']} w {r['weight']} (now {r['weight_now']}, 12m {r['weight_12m']}) pts {r['points']} ({r['points_change']:+}) rank {r['ranking']} pre {r['before_recessions']} calm {r['in_calm']} {r['as_of']} gap {r['gap']}") for r in d["drivers"]]
    print("models"); [print("  ", {k: v for k, v in r.items() if k not in ("how", "read", "fred_series")}) for r in d["models"]]
    print([e for e in d["episodes"] if e["kind"] in ("false", "open")]); print([c for c in d["cycle"] if c["month"] % 12 == 0]); print(extra)
