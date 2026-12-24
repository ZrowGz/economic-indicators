"""Downloads every input into raw/. Exits with an error naming any series that could not be fetched."""
import concurrent.futures as cf, json, pathlib, re, sys, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "raw"
EXTRA = "USREC FEDTARMD FEDTARMDLR IRLTLT01DEM156N IRLTLT01GBM156N IRLTLT01JPM156N IRLTLT01CAM156N".split()
WB = ("NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG", "SL.UEM.TOTL.ZS")
ECONOMIES = "USA;CHN;EMU;DEU;JPN;IND;GBR;FRA;BRA;WLD"

def fred_ids():
    """The FRED ids named in build_data.py's add(...) lines, so a new indicator is declared in one place."""
    src = (ROOT / "src/build_data.py").read_text(); ids = []
    for m in re.finditer(r'^add\("\w+", G\[\d\], "[^"]*", "[^"]*", \d, "\w", "([^"]+)"', src, re.M): ids += m[1].split()
    return list(dict.fromkeys(ids + EXTRA))

# Keep urllib's own User-Agent: FRED drops connections from made-up ones.
def get(job):
    name, url, ok = job; err = None
    for wait in (0, 3, 10):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(url, timeout=30) as r: body = r.read()
            if not ok(body): raise ValueError("unexpected answer: " + repr(body[:80]))
            (RAW / name).write_bytes(body); return None
        except Exception as e: err = e
    return f"{name}: {err}"

def is_csv(b): return b.startswith(b"observation_date,") and b.count(b"\n") > 3
def is_wb(b): d = json.loads(b); return len(d) == 2 and len(d[1]) > 10

def main():
    RAW.mkdir(exist_ok=True); year = time.gmtime().tm_year
    jobs = [(f"{s}.csv", f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}&cosd=2005-01-01", is_csv) for s in fred_ids()]
    jobs += [(f"wb_{i}.json", f"https://api.worldbank.org/v2/country/{ECONOMIES}/indicator/{i}?format=json&per_page=500&date={year-4}:{year}", is_wb) for i in WB]
    with cf.ThreadPoolExecutor(6) as ex: bad = [e for e in ex.map(get, jobs) if e]
    print(f"{len(jobs)-len(bad)} of {len(jobs)} inputs downloaded")
    if bad: sys.exit("Could not download:\n  " + "\n  ".join(bad))
if __name__ == "__main__": main()
