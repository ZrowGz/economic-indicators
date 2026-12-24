# US economic indicators

A dashboard of 38 indicators in seven areas: growth, inflation, labor, households and housing, the Fed and interest rates, credit and markets, and the world. Each has a chart and a note on what it means for the economy and for markets.

It rebuilds itself on weekdays from [FRED](https://fred.stlouisfed.org) and the [World Bank](https://data.worldbank.org). No API keys, packages or servers are needed. The numbers, signals and commentary all come from the data at each rebuild.

## See it

- **Latest build:** open the newest run under **Actions → Update dashboard** and download `economic-indicators` at the bottom of the page. It is one HTML file that opens in any browser.
- **As a website:** go to **Settings → Pages** and set **Source** to **GitHub Actions**, then run the workflow again. GitHub needs a paid plan to do this from a private repository. The website itself is public even when the repository is private, on every plan except Enterprise.
- **On your computer:** run `python build.py` (Python 3.12 or later), then open `site/index.html`. Add `--offline` to reuse the last download.

## How it works

| File | Does |
|---|---|
| `src/fetch.py` | Downloads every series into `raw/`. Stops with an error if one fails, so a broken build never replaces a good one. |
| `src/build_data.py` | The list of indicators, their calculations and the Calm, Watch and Stress cut-offs. |
| `src/narrative.py` | The rules that choose the headlines and commentary. |
| `src/build_page.py` | Card explanations and page layout. Writes `site/index.html`. |
| `src/page.js`, `src/page.css` | Charts and styles. |
| `src/standalone.js`, `src/site.css` | What the page needs to run outside Claude. |
| `src/claude_docs.py` | Prepares the copy of the dashboard on Claude. |
| `tests/test_narrative.py` | Runs the commentary rules through thousands of combinations of readings. |

**To add an indicator:** add an `add(...)` line and a `RULE` in `build_data.py`, then its text in `C` and its id in `G` in `build_page.py`. The download list follows by itself.

## What needs a person

- **`data/calendar.csv`** lists upcoming releases by hand. Fed meetings are in for 2027, but jobs and CPI dates only for January. Past dates drop off, and the build warns when few are left.
- **Late series:** the build warns, and the card says so, when a series has had no new data for unusually long.

## Secrets

The project uses none. If you add a data source that needs a key, read it from an environment variable: keep it in `.env` on your computer (ignored by git) and under **Settings → Secrets and variables → Actions** on GitHub. Never put it in the code or in anything written to `out/` or `site/`, since the page is published.

## Data terms

Some FRED series belong to other companies, including the S&P 500, VIX, ICE BofA high-yield spread, Case-Shiller home prices and University of Michigan sentiment. Check their terms on FRED before publishing the page.

D3 is included under its ISC license (`vendor/d3-LICENSE`).
