"""Runs the commentary rules through very different economies: python tests/test_narrative.py [-v]"""
import copy, json, pathlib, re, sys, itertools
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "src"))
import narrative
L0 = {r["id"]: r for r in json.load(open(ROOT / "out/tables.json"))["tables"]["latest"]}; F0 = json.load(open(ROOT / "out/facts.json"))
K = lambda i: 1000 if L0[i]["unit"] == "k" else 1
def world(vals=(), prev=(), **facts):
    L, F = copy.deepcopy(L0), dict(F0, **facts)
    for k, v in dict(vals).items(): L[k]["latest"] = v*K(k)
    for k, v in dict(prev).items(): L[k]["year_ago"] = v*K(k)
    return narrative.write(L, F)
cases = {
 "today": world(),
 "recession": world(dict(gdp=-3, gdpnow=-2, cfnai=-1.2, pce=1.9, cpi=1.5, ppi=.2, oil=45, breakeven=1.4, unrate=7, claims=450, sahm=1.2, sentiment=58, mortgage=5, starts=800, cards=4.5, saving=7, fed=2, y10=2.5, curve=1.2, real10=.8, hy=8, vix=42, nfci=.6, yen=110, wages=3), dict(pce=3, cards=3), payroll_3m=-350, real_wage=1.5, spx_draw=-31, fed_change_6m=-1.5, fed_last_move=["2027-06-10", -.5], y10_last_as_high="2026-12-01", ecb_change_1y=-1, oil_yoy=-40, yields_change_1y=dict(a=-1, b=-1, c=-1, d=-1, e=0)),
 "soft landing": world(dict(gdp=2.4, gdpnow=2.2, cfnai=0, pce=2.2, cpi=2.3, ppi=2.2, oil=65, breakeven=2.2, claims=220, sentiment=82, mortgage=5.4, starts=1450, saving=6, cards=2.5, fed=3.25, y10=3.9, curve=.6, real10=1.6, hy=3, vix=14, spx=9000, yen=140), dict(pce=2.6), payroll_3m=140, real_wage=1, spx_draw=-.2, fed_change_6m=0, ecb_change_1y=0, y10_last_as_high="2026-12-01", oil_yoy=2, yields_change_1y=dict(a=.2, b=-.2, c=0, d=0, e=.3)),
 "cutting into inflation": world(dict(gdp=.6, gdpnow=.4, pce=3.2, curve=-.3, y10=4.4), dict(pce=3.8), payroll_3m=-20, fed_change_6m=-.5, fed_last_move=["2027-09-16", -.25], y10_last_as_high="2026-12-01"),
 "no GDPNow yet": world(dict(gdp=3.4)),
}
L = copy.deepcopy(L0); L["gdpnow"]["as_of"] = L["gdp"]["as_of"]; cases["no GDPNow yet"] = narrative.write(L, F0)
n = 0
def check(out):
    texts = [t for k, g in out.items() for t in (g[:3] if k == "overview" else g)] + [c for r in out["overview"][3] for c in r]
    for t in texts:
        assert t and not re.search(r"\bNone\b(?! of)|\bnan\b|  |\{\{|\}\}|\.\.", t), t
        for i, f in re.findall(r"(?<![:\w]){(\w+)(?:\.(\w+))?}", t): assert i in L0 and (not f or f in L0[i]), t
        for f in re.findall(r"{risk:(\w+)%?}", t): assert f in F0["risk"], t
for name, out in cases.items():
    check(out)
    print(f"{name}: " + " | ".join(out[k][0] for k in ("overview", "growth", "inflation", "labor", "households", "rates", "markets", "world")))
    if "-v" in sys.argv: print("\n".join("   " + " // ".join(map(str, g[1:3])) for g in out.values()), "\n")
grid = dict(gdp=(-2, .5, 2, 4), gdpnow=(-1, 1, 3), pce=(1.8, 2.4, 3.4), claims=(180, 270, 350), sahm=(0, .6), y10=(3, 4.5, 5.2), curve=(-.5, .1, 1), hy=(3, 5, 8))
for combo in itertools.product(*grid.values()):
    for pay, fed in ((-100, -.5), (50, 0), (200, .5)):
        LL = {k: dict(r) for k, r in L0.items()}
        for k, v in zip(grid, combo): LL[k]["latest"] = v*K(k)
        check(narrative.write(LL, dict(F0, payroll_3m=pay, fed_change_6m=fed))); n += 1
for level in range(1, 6):                                          # every risk level, with none, one and many indicators flashing
    for case in ("calm-up", "calm-down", "raised-up", "raised-down"):
        for hot in (0, 1, 3, 25):
            D = [dict(d, color="Red" if j < hot//2 else "Amber" if j < hot else "Green") for j, d in enumerate(F0["drivers"])]
            for on in (0, 1, 7):
                M = [dict(m, state="Signal" if j < on else "Clear") for j, m in enumerate(F0["models"])]
                out = narrative.write(L0, dict(F0, drivers=D, models=M, risk=dict(F0["risk"], level_no=level, state=case, models_on=on, score=level*18, close_gap=level)))
                check(out); n += 1
        if "-v" in sys.argv and case == "raised-down": print(level, " | ".join(out["risk"]), "|", out["portfolio"][0])
print(n, "combinations checked")
