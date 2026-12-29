"""Downloads every input into raw/. Exits with an error naming any series that could not be fetched."""
import concurrent.futures as cf, gzip, json, pathlib, re, shutil, sys, time, urllib.request
import company, corp, ideas, stress, realestate, methods
ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "raw"
EXTRA = """USREC FEDTARMD FEDTARMDLR IRLTLT01DEM156N IRLTLT01GBM156N IRLTLT01JPM156N IRLTLT01CAM156N
  DTB3 DGS1MO DGS1 DGS3 DGS5 DGS6MO DGS7 DGS20 DGS30 DGS3MO DGS2 DFF GS10 TB3MS BAA DBAA BAA10Y BAA10YM NASDAQCOM SPASTT01USM661N
  CCSA AWHMAN TEMPHELPS CE16OV PERMIT HSN1F W875RX1 DPCERA3M086SBEA CMRMTSPL CFNAI M2REAL WTISPLC GDPC1 A261RX1Q020SBEA
  DDURRY2Q224SBEA DNDGRY2Q224SBEA DSERRY2Q224SBEA A009RY2Q224SBEA Y033RY2Q224SBEA Y001RY2Q224SBEA A011RY2Q224SBEA
  A014RY2Q224SBEA A020RY2Q224SBEA A021RY2Q224SBEA A822RY2Q224SBEA""".split()
CLI = "USA CAN MEX BRA GBR DEU FRA ITA ESP TUR ZAF CHN IND JPN KOR IDN AUS".split()      # OECD leading indicators, by country
EXTRA += [f"{c}LOLITOAASTSAM" for c in CLI]
OTHER = {   # not on FRED. A copy in data/ stands in if one of these can't be reached
    "spf_recess.xlsx": ("https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/survey-of-professional-forecasters/data-files/files/Mean_RECESS_Level.xlsx", lambda b: b[:2] == b"PK"),
    **{f"spf_{k}.xlsx": (f"https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/survey-of-professional-forecasters/data-files/files/Median_{k}.xlsx", lambda b: b[:2] == b"PK") for k in corp.SPF},
    "shiller.csv": ("https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv", lambda b: b.startswith(b"Date,SP500,Dividend")),
}
WB = ("NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG", "SL.UEM.TOTL.ZS")
ECONOMIES = "USA;CHN;EMU;DEU;JPN;IND;GBR;FRA;BRA;WLD"

def fred_ids():
    """The FRED ids named in build_data.py's add(...) lines, so a new indicator is declared in one place."""
    src = (ROOT / "src/build_data.py").read_text(); ids = []
    for m in re.finditer(r'^add\("\w+", G\[\d\], "[^"]*", "[^"]*", \d, "\w", "([^"]+)"', src, re.M): ids += m[1].split()
    return list(dict.fromkeys(ids + EXTRA + corp.FRED_IDS + ideas.FRED_IDS + stress.FRED_IDS + realestate.NATIONAL + methods.FRED_IDS))

# Keep urllib's own User-Agent: FRED drops connections from made-up ones.
def get(job):
    name, url, ok = job; err = None
    for wait in (0, 3, 10, 20):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(url, timeout=30) as r: body = r.read()
            if not ok(body): raise ValueError("unexpected answer: " + repr(body[:80]))
            (RAW / name).write_bytes(body); return None
        except Exception as e: err = e
    return f"{name}: {err}"

def is_csv(b): return b.startswith(b"observation_date,") and b.count(b"\n") > 3
def is_wb(b): d = json.loads(b); return len(d) == 2 and len(d[1]) > 10

def sec(c):
    """One company's reported figures and earnings dates from SEC filings, cut down to what the page needs."""
    def ask(url):
        for wait in (0, 1, 4, 10):
            time.sleep(wait)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "economic-indicators-dashboard/1.0", "Accept-Encoding": "gzip"})
                with urllib.request.urlopen(req, timeout=45) as r: b = r.read()
                return json.loads(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)
            except Exception as e: err = e
        raise err
    try:
        ciks = [int(c["cik"])] + ([int(c["old_cik"])] if c["old_cik"] else [])
        docs = [ask(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{k:010d}.json") for k in ciks]
        reps = sorted({d for k in ciks for d in company.reports(ask(f"https://data.sec.gov/submissions/CIK{k:010d}.json"))}, reverse=True)
        data = company.extract(docs)
        if len(data["revenue"]) < 4 or not reps: raise ValueError("no usable figures")
        return c["ticker"], dict(data={k: v for k, v in data.items() if k in ("revenue", "operating", "net", "inventory", "capex")}, reports=reps[:12]), None
    except Exception as e: return c["ticker"], None, str(e)
def companies():
    saved = json.load(gzip.open(ROOT / "data/fallback/companies.json.gz", "rt")) if (ROOT / "data/fallback/companies.json.gz").exists() else {}
    with cf.ThreadPoolExecutor(6) as ex: got = list(ex.map(sec, corp.COMPANIES))
    out, old, gone = {}, [], []
    for t, d, e in got:
        if d: out[t] = d
        elif t in saved: out[t] = saved[t]; old.append(t)
        else: gone.append(f"{t}: {e}")
    (RAW / "companies.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"{len(got)-len(old)-len(gone)} of {len(got)} companies downloaded")
    if old: print("::warning::Using saved SEC figures for " + ", ".join(old))
    if gone: sys.exit("No SEC figures for:\n  " + "\n  ".join(gone))

def main():
    RAW.mkdir(exist_ok=True); year = time.gmtime().tm_year
    jobs = [(f"{s}.csv", f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}&cosd=1945-01-01", is_csv) for s in fred_ids()]
    jobs += [(f"wb_{i}.json", f"https://api.worldbank.org/v2/country/{ECONOMIES}/indicator/{i}?format=json&per_page=500&date={year-4}:{year}", is_wb) for i in WB]
    other = [(n, u, ok) for n, (u, ok) in OTHER.items()]
    with cf.ThreadPoolExecutor(8) as ex: results = list(ex.map(get, jobs + other))
    bad = [e for e in results[:len(jobs)] if e]
    for (name, *_), e in zip(other, results[len(jobs):]):
        if e: shutil.copy(ROOT / "data/fallback" / name, RAW / name); print(f"::warning::Using the saved copy of {e}")
    print(f"{len(jobs)-len(bad)} of {len(jobs)} inputs downloaded")
    if bad: sys.exit("Could not download:\n  " + "\n  ".join(bad))
if __name__ == "__main__": main(); companies()
