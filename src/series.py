"""Reading and reshaping the raw downloads. Months are whole numbers: year*12 + month - 1."""
import csv, collections, datetime as dt, json, math, pathlib, re, xml.etree.ElementTree as ET, zipfile
ROOT = pathlib.Path(__file__).resolve().parent.parent; R = ROOT / "raw"; O = ROOT / "out"
TODAY = dt.datetime.now(dt.timezone.utc).date()

def load(s):
    rows = list(csv.reader(open(R / f"{s}.csv")))[1:]
    return [(r[0], float(r[1])) for r in rows if r[1] not in ("", ".")]
def mi(d): return int(d[:4])*12 + int(d[5:7]) - 1
def iso(m): return f"{m//12}-{m%12+1:02d}-01"
NOW = TODAY.year*12 + TODAY.month - 1

def monthly(s, since="1945"):
    """Monthly averages (a monthly series is unchanged). A month or two never published, such as October 2025, is read off a straight line."""
    g = collections.defaultdict(list)
    for d, v in load(s) if isinstance(s, str) else s:
        if d >= since: g[mi(d)].append(v)
    x = {m: sum(v)/len(v) for m, v in g.items()}; ms = sorted(x)
    if ms and len(ms) > .9*(ms[-1]-ms[0]+1):
        for a, b in zip(ms, ms[1:]):
            if 1 < b-a <= 3: x.update({m: x[a]+(x[b]-x[a])*(m-a)/(b-a) for m in range(a+1, b)})
    return {m: x[m] for m in sorted(x)}
def later(x, k): return {m+k: v for m, v in x.items()}
def growth(x, n, annual=False): return {m: (v/x[m-n]-1)*100*(12/n if annual else 1) for m, v in x.items() if m-n in x}
def change(x, n): return {m: v-x[m-n] for m, v in x.items() if m-n in x}
def mean(x, n): return {m: sum(x[m-i] for i in range(n))/n for m in x if all(m-i in x for i in range(n))}
def window(x, n, f): return {m: f([x[m-i] for i in range(n)]) for m in x if all(m-i in x for i in range(n))}
def hold(q, n=3): return {m+i: v for m, v in q.items() for i in range(n)}      # a quarterly reading stands for its three months
def bill_yield(v): return 365*v/(360-.91*v)                                   # T-bill discount rate to bond-equivalent yield

def rows_of(name):
    """The first sheet of an Excel file as a list of {column: value}, read with the standard library."""
    z = zipfile.ZipFile(R / name); ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    shared = ["".join(t.text or "" for t in s.iter(ns+"t")) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in z.namelist() else []
    head, out = None, []
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(ns+"row"):
        cells = {}
        for c in row:
            v, t = c.find(ns+"v"), c.find(f"{ns}is/{ns}t"); x = shared[int(v.text)] if c.get("t") == "s" and v is not None else v.text if v is not None else t.text if t is not None else None
            cells[re.match("[A-Z]+", c.get("r"))[0]] = x
        if head is None: head = cells; continue
        r = {}
        for k, name_ in head.items():
            try: r[name_] = float(cells.get(k))
            except (TypeError, ValueError): r[name_] = None
        if r.get("YEAR"): out.append(r)
    return out
def forecasters():
    """Survey of Professional Forecasters: average chance (%) that real GDP falls next quarter, by the month it is published."""
    out = {int(r["YEAR"])*12 + (int(r["QUARTER"])-1)*3 + 1: r["RECESS2"] for r in rows_of("spf_recess.xlsx") if r.get("RECESS2") is not None}      # published mid-quarter
    if len(out) < 200: raise ValueError(f"forecaster survey: only {len(out)} quarters read")
    return out
