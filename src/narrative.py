"""Chooses the page's commentary from the numbers, so the words follow the data at every rebuild.

{id} / {id.field} are drawn from latest.json, {fp:Next} from fedproj.json and {w:Economy:field} from world.json.
Sentences avoid stating a direction unless a rule here has checked it.
"""
import datetime as dt
MONTHS = "January February March April May June July August September October November December".split()

def quarter(d): return ["first", "second", "third", "fourth"][(int(d[5:7])-1)//3]
def month(d): return f"{MONTHS[int(d[5:7])-1]} {d[:4]}"
def pick(*pairs):
    """First text whose test is true; the last pair is the default."""
    return next(text for test, text in pairs if test)

def write(L, F):
    def v(i, f="latest"):          # the rules below read counts in thousands
        x = L[i][f]; return x/1000 if L[i]["unit"] == "k" and f in ("latest", "previous", "year_ago") else x
    gdp, now, cf = v("gdp"), v("gdpnow"), v("cfnai")
    newer = v("gdpnow", "as_of") > v("gdp", "as_of")      # is GDPNow about a quarter GDP hasn't covered yet?
    q, nq = quarter(v("gdp", "as_of")), quarter(v("gdpnow", "as_of"))
    core, up = v("pce"), v("pce") - v("pce", "year_ago")
    fed = F["fed_change_6m"]; raising, cutting = fed > 0, fed < 0
    pay3, sahm, un = F["payroll_3m"], v("sahm"), v("unrate")
    real, hy, vix = F["real_wage"], v("hy"), v("vix")
    curve, y10, r10 = v("curve"), v("y10"), v("real10")
    high_infl = core >= 2.7
    out = {}

    # Growth
    head = pick(
        (not newer, pick((gdp < 0, "The economy shrank last quarter"), (gdp < 1.5, "Growth is slow"), (gdp < 3, "Growth is steady"), (True, "Growth is strong"))),
        (now < 0, f"The {nq} quarter may be shrinking"),
        (gdp >= 2.5 and now < 1.5, f"Strong {q} quarter, much softer start to the {nq}"),
        (gdp < 1 and now < 1, "Growth is weak"),
        (now - gdp <= -1, "Growth looks to be slowing"), (now - gdp >= 1, "Growth looks to be picking up"),
        (now >= 2.5, "Growth is running strong"), (True, "Growth is steady"))
    text = f"GDP growth was {{gdp}} (annual rate) in the {q} quarter, against {{gdp.previous}} the quarter before."
    if newer: text += f" The Atlanta Fed’s estimate for the {nq} quarter is {{gdpnow}}."
    text += " Over 12 months, business equipment orders changed by {capex} and industrial production by {indpro}. The national activity index, at {cfnai}, " + pick(
        (cf < -.7, "is in the range that has signaled recession."), (cf < -.35, "is below trend."), (cf <= .2, "is close to trend."), (True, "is above trend."))
    weak = (now if newer else gdp) < 1.5
    mk = pick((weak and high_infl, "Weak growth would normally pull yields down, but high inflation limits how far the Fed can help. That combination puts profit forecasts at risk."),
              (weak, "Weak growth puts profit forecasts at risk, but it also brings yields down and gives the Fed room to cut."),
              (high_infl, "Solid growth supports profits, but with inflation this high it also strengthens the case for higher rates."),
              (True, "Solid growth without an inflation problem has been the best mix for stocks and corporate credit."))
    out["growth"] = (head, text, mk)

    # Inflation
    level = pick((core >= 3, "Well above target"), (core >= 2.5, "Above target"), (core >= 2.2, "Close to target"), (True, "At or below target"))
    drift = pick((up >= .3, "core is higher than a year ago"), (up <= -.3, "core has eased over the past year"), (True, "core has barely moved in a year"))
    head = f"{level}, {'but' if (up <= -.3) == (core >= 2.5) and abs(up) >= .3 else 'and'} {drift}"
    text = "Consumer prices are up {cpi} in a year and the Fed’s core measure is up {pce}, against {pce.year_ago} a year ago. Oil is {oil} a barrel, compared with {oil.year_ago} a year earlier. " + pick(
        (v("ppi") > v("cpi") + .5, "Producer prices, at {ppi}, are rising faster than consumer prices, which points to more cost pressure ahead."),
        (v("ppi") < v("cpi") - .5, "Producer prices, at {ppi}, are rising more slowly than consumer prices, which points to less cost pressure ahead."),
        (True, "Producer prices, at {ppi}, are rising about as fast as consumer prices.")) + " Investors expect inflation to average {breakeven} over ten years."
    be = v("breakeven")
    mk = pick((be > 2.5, "Investors now expect inflation to stay above target. That pushes long-term yields up and tends to hurt stocks and bonds together."),
              (be < 1.6, "Investors expect inflation to fall short of target, which usually reflects worries about growth. That helps government bonds most."),
              (high_infl, "Bond investors are trusting the Fed to fix this. If expected inflation climbed above 2.5%, long-term yields would have further to rise, and stocks and bonds could fall together."),
              (True, "Expected inflation in the normal range lets the Fed focus on growth, which is good for both stocks and bonds."))
    out["inflation"] = (head, text, mk)

    # Labor
    cl = v("claims"); hiring = pick((pay3 < 0, "jobs are being lost"), (pay3 < 75, "little hiring"), (pay3 < 175, "steady hiring"), (True, "strong hiring"))
    wage = "shrinking real pay" if real < 0 else "pay ahead of prices"
    head = pick((sahm >= .5, "Unemployment is rising at a pace seen in recessions"),
                (cl >= 300, f"Layoffs are high, with {'jobs being lost' if pay3 < 0 else hiring}"),
                (cl < 250 and pay3 < 0, f"Few layoffs, but employers are cutting jobs overall"),
                (cl < 250 and pay3 < 75, f"Few layoffs, but {hiring} and {wage}"),
                (cl < 250, f"Few layoffs, {hiring} and {wage}"),
                (pay3 < 0, "Layoffs are picking up and jobs are being lost"), (True, f"Layoffs are picking up, with {hiring} and {wage}"))
    text = "Unemployment is {unrate}, compared with {unrate.year_ago} a year ago, and {claims} people filed new jobless claims in the latest week. Payrolls changed by {payrolls} in the latest month. Hourly pay is up {wages} against {wages.second} for prices, so the average worker is " + ("losing" if real < 0 else "gaining") + " buying power."
    mk = pick((sahm >= .5 or cl >= 300, "Rising joblessness usually brings Fed cuts and lower bond yields, and hurts stocks and credit first."),
              (high_infl, "Low layoffs give the Fed cover to keep rates high. The first sign of change would be a rise in weekly claims, which would help bonds and hurt stocks and credit."),
              (True, "A stable job market supports spending and profits. The first sign of change would be a rise in weekly claims."))
    out["labor"] = (head, text, mk)

    # Households
    s, m = v("sentiment"), v("mortgage")
    strain = (s < 60) + (m > 6.5) + (v("starts") < 1250) + (v("saving") < 4.5) + (v("cards") > 3.25)
    head = pick((strain >= 4, "Households are under strain"), (strain >= 2, "Consumers and housing are feeling the pressure"), (strain == 1, "Mostly healthy, with one weak spot"), (True, "Households are in good shape"))
    text = "Consumer sentiment is {sentiment}, " + pick((v("sentiment", "pct_rank") <= 10, "among its lowest readings since 2006. "), (v("sentiment", "pct_rank") >= 80, "high by the standards of the years since 2006. "), (True, "compared with {sentiment.year_ago} a year ago. "))
    text += "The average 30-year mortgage costs {mortgage}, and builders are starting homes at an annual pace of {starts}, compared with {starts.year_ago} a year ago. Households save {saving} of their income. "
    d = v("cards") - v("cards", "year_ago")
    text += "Late credit card payments, at {cards}, are " + pick((d <= -.05, "lower than a year ago."), (d >= .05, "higher than a year ago."), (True, "about where they were a year ago."))
    mk = pick((m > 6.5, "Housing usually feels high rates first. Builders, home improvement and big-ticket retail are the most exposed."),
              (m > 5.5, "Mortgage rates are still a drag, but a smaller one. Builders and home improvement tend to respond quickly to any further fall."),
              (True, "Affordable mortgages support builders, home improvement and big-ticket retail.")) + (" Rising late payments are a warning for card lenders." if d >= .15 else "")
    out["households"] = (head, text, mk)

    # Rates
    fedword = pick((raising, "The Fed is raising rates"), (cutting, "The Fed is cutting rates"), (True, "The Fed is on hold"))
    head = fedword + pick((y10 >= 5, " and the 10-year is above 5%"), (curve < 0, " and the yield curve is inverted"), (y10 >= 4.25 and cutting, " but long-term yields remain high"), (y10 >= 4.25, " and long-term yields are high"), (True, " and long-term yields are moderate"))
    when, size = F["fed_last_move"]
    text = f"The Fed last {'raised' if size > 0 else 'cut'} rates in {month(when)}, taking the top of its range to {{fed}}. Its officials’ median projection is {{fp:Next}} for the end of {F['projection_year']} and {{fp:Longer run}} in the longer run. The 10-year Treasury yields {{y10}}"
    b = F["y10_last_as_high"]
    old = b and int(v("y10", "as_of")[:4]) - int(b[:4]) >= 5
    text += f". Before the past year, it had last been that high in {month(b)}." if old else ", compared with {y10.year_ago} a year ago."
    text += " After expected inflation, the real yield is {real10}."
    mk = pick((r10 >= 2, "Cash and high-quality bonds compete strongly with stocks at these yields. "), (r10 >= 1, "Bonds offer a fair return after inflation, without crowding out stocks. "), (True, "Low real yields push investors toward stocks, credit and real estate. "))
    mk += "The gap between 10-year and 2-year yields is {curve}" + pick((curve < 0, ", an inversion that has come before most recessions."), (curve < .3 and raising, ", so one or two more Fed increases without a rise in long yields would invert the curve."), (curve < .3, ", which is close to inverted."), (True, ", a normal upward slope."))
    out["rates"] = (head, text, mk)

    # Markets
    calm = hy < 4 and vix < 20
    stress = hy > 6 or vix > 30
    head = pick((stress, "Markets are showing real stress"), (calm and (r10 > 2.5 or core > 3), "Markets are calmer than the rate picture suggests"), (calm, "Markets are calm"), (True, "Markets are uneasy but not in distress"))
    dd = F["spx_draw"]
    text = "The extra yield on junk bonds is {hy}, compared with {hy.year_ago} a year ago. The VIX is {vix}, and its high over the past year was {vix.high_1y}. The S&P 500 is at {spx}, " + pick((dd > -1, "at or near its record high."), (dd > -10, "a little below its high."), (dd > -20, "in correction territory, more than 10% below its high."), (True, "in a bear market, more than 20% below its high.")) + " Broad financial conditions are " + ("looser" if v("nfci") < 0 else "tighter") + " than average, at {nfci}."
    mk = pick((stress, "Wide spreads and high volatility have often been better times to buy than to sell, but only once credit stops getting worse. Watch spreads first."),
              (calm and high_infl, "Risk is being priced for a mild outcome, so there is little room for a disappointment in profits or inflation. Watch credit spreads first."),
              (calm, "Calm conditions can last a long time, but they leave little reward for extra risk. Watch credit spreads first."),
              (True, "Credit spreads are the best guide to whether this turns into something worse."))
    out["markets"] = (head, text, mk)

    # World
    ys = list(F["yields_change_1y"].values()); n_up = sum(x > .1 for x in ys); n_dn = sum(x < -.1 for x in ys); ecb = F["ecb_change_1y"]
    head = pick((n_up >= 4, "Long-term yields are rising across major economies"), (n_dn >= 4, "Long-term yields are falling across major economies"), (True, "Major economies are moving in different directions"))
    Y = F["wb_year"]
    text = f"The US economy grew {{w:United States:growth_{Y}}} in {Y}, against {{w:Euro area:growth_{Y}}} in the euro area, {{w:China:growth_{Y}}} in China and {{w:India:growth_{Y}}} in India. The European Central Bank’s rate is {{ecb}}, " + pick((ecb > 0, "up from {ecb.year_ago} a year ago."), (ecb < 0, "down from {ecb.year_ago} a year ago."), (True, "the same as a year ago.")) + " The dollar buys {yen} yen, and copper costs {copper} a ton."
    mk = pick((n_up >= 4, "Higher yields abroad give investors a reason to keep money at home, which can push US yields up too."), (n_dn >= 4, "Lower yields abroad send investors toward US bonds, which helps hold US yields down."), (True, "When economies diverge, currencies usually move more than stocks or bonds."))
    if v("yen") > 150: mk += " The weak yen is the main thing to watch: a sharp reversal could force selling across markets."
    out["world"] = (head, text, mk)

    # Downturn risk, and what to do about it
    R, D = F["risk"], F["drivers"]; lv = R["level_no"]
    names = lambda ds: (lambda q: q[0] if len(q) == 1 else ", ".join(q[:-1]) + " and " + q[-1])([d["indicator"] if d["indicator"].startswith("Fed") else d["indicator"][0].lower() + d["indicator"][1:] for d in ds])
    warm = [d for d in D if d["color"] != "Green"]; reds = [d for d in warm if d["color"] == "Red"]; cool = sorted((d for d in D if d["color"] == "Green"), key=lambda d: d["points"]-d["weight"]*.2)
    step = R["score"] - R["three_months_ago"]
    head = ["Low risk of a downturn right now", "Some warning signs, but no clear downturn", "Warning signs are building", "A downturn looks close, or may have begun", "The economy looks like it is in a downturn"][lv-1]
    text = "The risk score is {risk:score} out of 100, " + pick((abs(step) <= 1, "about the same as three months ago. "), (step > 0, "up from {risk:three_months_ago} three months ago. "), (True, "down from {risk:three_months_ago} three months ago. "))
    text += "In the 100 past months most like this one, a recession was under way or began within six months {risk:chance_6m%} of the time. "
    if warm: text += f"The {'main warnings come' if len(warm) > 1 else 'only warning comes'} from {names((reds + [d for d in warm if d not in reds])[:4])}. "
    if cool: text += f"The strongest reassurance comes from {names(cool[:3])}."
    on = R["models_on"]; early = [m["model"].lower() for m in F["models"] if m["state"] == "Signal"]
    mhead = pick((on == 0, "None of the 12 recession models is signaling"), (on == 1, f"One of the 12 recession models is signaling: {''.join(early)}"), (True, f"{on} of the 12 recession models are signaling"))
    out["risk"] = (head, text, mhead)
    case = R["state"]
    out["portfolio"] = ({"calm-up": "Nothing to change: stay invested", "calm-down": "Prices are soft, but there’s no recession case for selling", "raised-up": "Prepare, but don’t sell yet", "raised-down": "Both keys are on: time to be defensive"}[case],
        {"calm-up": "Recession risk is low and the market is above its trend. Keep your normal mix.",
         "calm-down": "The S&P 500’s average this month is below its ten-month average, but recession risk is low at {risk:score}. Since 1978, stocks have done well after months like this. The rule says hold your normal mix.",
         "raised-up": "Recession risk is raised at {risk:score}, but the market is still above its trend. Since 1978, selling at this point has cost more than it saved. Use the time to reduce debt and your weakest holdings.",
         "raised-down": "Recession risk is raised at {risk:score} and the market is below its trend. Since 1978 this is where most of the damage has been done. Move to your defensive mix until either key turns off."}[case]
        + pick((R["close_gap"] < 1.5, " The trend key is close to turning, so check it again at the end of the month."), (True, "")))

    # Overview
    soft = (now if newer else gdp) < 1 and pay3 < 0
    A = pick((sahm >= .5 or cf < -.7, "The economy is showing recession signals"), (soft, "Growth and jobs are both weakening"), (gdp >= 1.5 and pay3 >= 0 and sahm < .3, "Growth and jobs are holding up"), (True, "The economy is sending mixed signals"))
    good = A.startswith("Growth and jobs are holding")
    B = pick((high_infl and raising, "inflation has the Fed raising rates"), (high_infl and cutting, "the Fed is cutting rates even though inflation is high"), (high_infl, "inflation is keeping rates high"),
             (raising, "the Fed is raising rates"), (cutting, "the Fed is cutting rates"), (True, "inflation is close to target"))
    bad = high_infl or raising
    lead = f"{A}, {'but' if good and bad else 'and'} {B}"
    text = "Unemployment is {unrate}, and GDP growth was {gdp} in the latest quarter. Core inflation is {pce}, against the Fed’s 2% target, and the top of the Fed’s rate range is {fed}. " + pick(
        (sahm >= .5 or cf < -.7, "Signals like these have usually meant a recession was close or already under way."),
        (high_infl and r10 >= 2, "Money is expensive, and that usually shows up in housing and consumer confidence first. This is typical late in an economic cycle, with less room for error."),
        (high_infl, "Inflation is the main limit on how much the Fed can support growth."),
        (soft, "The Fed has room to respond, and how quickly it does will matter most for markets."),
        (True, "This is close to the balance the Fed aims for, and has generally been kind to stocks and bonds."))
    mix = f"{'Slowing' if weak and gdp >= 1.5 else 'Weak' if weak else 'Solid'} growth, {'high' if high_infl else 'contained'} inflation and a Fed that is {'raising rates' if raising else 'cutting rates' if cutting else 'on hold'}. These are tendencies from past cycles, and any one cycle can differ."
    oil = F["oil_yoy"]
    assets = [
        ("Stocks", pick((weak and high_infl, "Slower growth threatens profits while high real yields limit what investors will pay for them."), (weak, "Profits are at risk, though lower rates soften the blow."), (r10 >= 2, "Profits are supported by growth, but high real yields limit what investors will pay for them."), (True, "Growth supports profits and real yields are not a big obstacle.")) + (" Companies with strong cash flow and pricing power tend to hold up better than unprofitable growth." if r10 >= 2 or weak else " Cyclical and smaller companies tend to do well in this mix."),
         "Core inflation turning down, or profit forecasts being cut" if high_infl else "Inflation picking up again, or profit forecasts being cut"),
        ("Government bonds", pick((raising, "Long bonds struggle while the Fed is raising rates. Shorter maturities carry much less price risk."), (cutting, "Falling policy rates help, most of all at shorter maturities. Long bonds do best if growth is also weak."), (True, "With the Fed on hold, most of the return comes from the yield itself.")) + (" Real yields are high, which rewards buyers who hold on." if r10 >= 2 else ""),
         "Weekly jobless claims rising, or expected inflation passing 2.5%"),
        ("Corporate credit", pick((hy < 4, "Spreads are modest, so there is limited reward for owning the weakest borrowers."), (hy < 6, "Spreads offer some reward for risk, but lenders are getting more careful."), (True, "Spreads are wide enough to signal rising defaults. Quality matters most here.")) + (" Refinancing at these rates is the main risk." if y10 >= 4.25 else ""),
         "Junk bond spreads moving above 5 points" if hy < 5 else "Junk bond spreads falling back below 5 points"),
        ("US dollar", pick((raising, "Rising US rates support it. A strong dollar hurts exporters, commodities priced in dollars and emerging markets."), (cutting, "Falling US rates usually weigh on it, which helps exporters, commodities and emerging markets."), (True, "With the Fed on hold, it depends mostly on what other central banks do.")),
         "Other central banks moving faster than the Fed"),
        ("Commodities and gold", pick((high_infl, "Oil and copper help as protection against inflation."), (weak, "Weak growth usually holds back oil and copper."), (True, "Oil and copper follow world growth here more than inflation.")) + (" Gold normally suffers when real yields are this high, so strength points to other buyers such as central banks." if r10 >= 2 else " Lower real yields are usually good for gold."),
         "Oil falling back, or global industry slowing" if oil > 0 else "A supply shock, or global industry picking up"),
        ("Housing and rate-sensitive sectors", pick((m > 6.5, "Builders, real estate, utilities and small companies with floating-rate debt take the most direct hit from rates at this level."), (m > 5.5, "Still held back by borrowing costs, but quick to respond when rates fall."), (True, "Borrowing costs are low enough to help builders, real estate and small companies.")),
         "Mortgage rates back under 6%" if m > 6 else "Mortgage rates rising above 6.5%")]
    out["overview"] = (lead, text, mix, assets)
    return out
