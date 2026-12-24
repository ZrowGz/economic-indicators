"""Prepares the documents for the copy of the dashboard on Claude, after its data files are uploaded.

python src/claude_docs.py latest=<asset id> history=<id> world=<id> calendar=<id> fedproj=<id>
Writes out/claude/<name>.json for datasets/<name>, and out/claude/index.json for files/index.html.
"""
import datetime as dt, json, pathlib, sys
OUT = pathlib.Path(__file__).resolve().parent.parent / "out"; TO = OUT / "claude"; TO.mkdir(exist_ok=True)
FRED = "https://fred.stlouisfed.org"
INFO = dict(
    latest=("Latest readings", "The newest value of each indicator from FRED, with its previous and year-ago values and its signal.", FRED),
    history=("Indicator history since 2006", "FRED series behind the charts, with daily series thinned to one point a week.", FRED),
    world=("Major economies, World Bank", "Annual growth, inflation and unemployment for the two latest years.", None),
    calendar=("Next release dates", "Upcoming US releases and Fed decisions, kept by hand from published calendars.", None),
    fedproj=("Fed rate projections", "Median federal funds rate projected by Fed officials, from FRED.", FRED))
ids = dict(a.split("=", 1) for a in sys.argv[1:]); assert set(ids) == set(INFO), f"need an id for each of {', '.join(INFO)}"
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
for n, (title, desc, link) in INFO.items():
    d = dict(title=title, description=desc, source=dict(kind="file", url=f"/_blob/{ids[n]}", name=f"{n}.json", format="json"),
             updated=dict(at=now, by="Claude"), schedule="Weekdays, by a scheduled task", staleAfterHours=120)
    if link: d["link"] = link
    (TO / f"{n}.json").write_text(json.dumps(d))
(TO / "index.json").write_text(json.dumps(dict(text=(OUT / "index.html").read_text())))
print("wrote", TO)
