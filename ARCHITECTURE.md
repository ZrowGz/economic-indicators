# How this project fits together

For anyone, person or model, picking the project up cold. The README says what the dashboard is; this says how it is built and what has bitten before.

## The flow

```
data sources ──▶ src/fetch.py ──▶ raw/ (not kept) ──▶ src/build_data.py ──▶ out/tables.json, out/history.json
                                                         ▲      ▲                      │
        data/notes/*.json (written by Claude) ───────────┘      │                      ▼
        data/trends/series.json (saved by the build) ───────────┘            src/build_page.py ──▶ out/index.html, page.js, page.css
                                                                                       │
                                                                 site/index.html (one self-contained file for GitHub Pages)
```

- `python build.py` runs fetch, build_data and build_page. `--offline` reuses `raw/`.
- Python is standard library only. D3 v7 is vendored. Nothing to install.
- **Two kinds of content.** Numbers, stages and rule-based text are recomputed at every build. Judgment (reads, company notes, theme notes, confirmed dates, news-based flags) lives in `data/notes/` and is kept by a scheduled Claude session that follows `UPDATE.md`.

## Where things are decided

| Question | File |
|---|---|
| Which indicators, their Calm/Watch/Stress cut-offs | `src/build_data.py` |
| Risk score, the 12 recession models, the portfolio test | `src/risk.py` |
| Rule-based headlines and commentary | `src/narrative.py` |
| Sectors, industries, cycle stages, options, forecasts, rule-based flags | `src/corp.py` |
| Turning SEC filings into quarterly figures | `src/company.py` |
| Themes: fetching measures, stage rules, IPO pipeline | `src/trends.py` |
| Financial stress checks (and Treasury auction results) | `src/stress.py` |
| Inflation by other methods (an estimate; the weights and the 0.28 are constants at the top of the file) | `src/methods.py` |
| Real estate: listings by state, county and metro; state series; the map’s files | `src/realestate.py` |
| S&P 500 options (optional section, switched in `data/sections.json`) | `src/spx.py` |
| Options by horizon: short-dated, long-dated, the curve over time, VIX futures | `src/vol.py` (called by `spx.py`) |
| Page text and layout | `src/build_page.py` |
| Drawing: economy pages, company pages, trend pages | `src/page.js`, `src/corp.js`, `src/trends.js` |

`build_data.py` merges everything into `tables` (name → rows) and `hist` (chart lines). Every table becomes a data set on the page with the same name.

## The page

- One HTML page with sections (`<section class="ei-page" id="...">`). Navigation is two rows: sections on top, their pages below. `show(id)` in `page.js` switches pages.
- **History, back-tests and method start closed.** `FOLD` in `build_page.py` lists the headings that are folded and the one-line summary shown beside each; `fold()` wraps everything from that heading to the next in `<details class="ei-fold">`. A folded part has no width until it is opened, so `page.js` redraws what is inside on opening. Add a heading to `FOLD` when a new section is history or method.
- **Trade ideas** are Claude’s judgment, kept in `data/notes/ideas.json` and shown under What to do and in one line on the overview. `src/ideas.py` follows each idea on a series the site has (an industry or sector index, the S&P 500, the 10-year yield, or the yen against six currencies from FRED), marks which of its levels (add, trim, target, stop, end date) a daily close has reached, sizes the two sides of a pair by how much each swung over the 126 trading days before entry, and lists sector pairs by cycle stage in the `pairscreen` table. There are no fund, share or option prices here, so levels are percent moves and the card turns them into prices from the entry price the reader types in. For the currency idea it also gives each side's CME contract size, how the two currencies have swung and moved together, and the card works out contracts or shares for a chosen exposure or loss at the stop. The not-financial-advice notice is part of the page and of the overview line; keep it wherever ideas are shown.
- **AI and cyber risk** are two briefings in `data/notes/ai.json` and `cyber.json`. Each becomes one table whose rows carry a `kind`; `src/watch.js` has one table layout per kind and draws every part of both pages from `<div data-draw="wsec" data-set data-kind>`. To add a part, add a kind to `W_COLS` (or leave it out for cards), a `WS(...)` line in `build_page.py` and the kind to `tests/test_notes.py`.
- **Each sector names a main fund** (`ETF` in `corp.py`), shown beside the sector's name. It is a pointer for the reader; the charts use Nasdaq's sector indexes.
- **Static text is in the HTML. Anything that depends on data is drawn into an element with `data-draw="name"`** by a function registered with `dash.draw('name', fn)`. Don't write data-dependent text into the HTML, and don't let two draw functions write the same element.
- `dash` is provided by Claude's dashboard runtime on claude.ai. On GitHub Pages, `src/standalone.js` stands in for it, so the same page code runs in both places. A new draw function that depends on width must be added to the resize list in `standalone.js`.
- Visit counting (`src/track.js`) is added by `build_page.py` to `site/index.html` only, when `data/site.json` has a website id. It watches which `.ei-page` is visible and listens for clicks, so page code doesn't call it. It labels events from the menu text, `h2` headings and `.ei-card` `h3` titles; keep those meaningful.
- Loader functions passed to `dash.loader` are run in isolation on Claude: they can't use anything defined outside themselves.
- Nested values (lists, objects) inside a row can arrive as JSON text on Claude. Read them with `J(value)`.
- Charts follow the range buttons (1Y to All) through `plot()` in `page.js`. No chart has two y-axes; use small multiples.
- Colors come from the host's tokens (`--color-ok`, `--color-warn`, `--color-bad`, and the `--k-*` set for the dark strips). Status colors are never used as series colors.

## The copy on Claude

The same page is published as a Claude artifact made from the Dashboard type. Its content is database documents, not a file:

- `files/index.html`, `files/page.js`, `files/page.css`: the page. **A document can't exceed 256 KB**; `index.html` is around 210 KB, so move bulk into data, not markup.
- `datasets/<name>`: one small document per table, pointing at an uploaded copy of `tables.json` or `history.json`. `src/claude_docs.py` writes them all into `out/claude/plan.json`; its `INFO` must have an entry for every table or the page shows a missing data set.
- The artifact is public, so every write must state that (`shared_live: "public"`, plus the artifact's title where a tool asks).
- Refresh order: upload the two files, run `claude_docs.py` with the new ids, write every document in the plan, then delete the two old uploads.

## Automation

- `.github/workflows/update.yml` builds on every push and on a timer (about 4:50 a.m., 9:50 a.m. and 5:20 p.m. New York time; each time is listed twice for summer and winter, and a first job skips the wrong one). It fetches new trend measures, builds, runs the tests, saves `data/trends/series.json` back to the repository, and deploys to Pages.
- A scheduled Claude session updates `data/notes/` on weekday mornings and evenings, pushes, and refreshes the Claude copy. Its routine may edit only `data/notes/` and `data/calendar.csv`, which is why the theme list lives at `data/notes/themes.json`.
- The trend fetch is allowed to fail without stopping the build. Everything in `src/fetch.py` is required: a failed download stops the build so a broken page never replaces a good one.

## Sources that work, and ones that don't

- **Work without a key:** FRED's CSV endpoint (plain `urllib` user agent; made-up browser agents get dropped), the Philadelphia Fed's survey files, the World Bank, SEC `data.sec.gov` (company facts and submissions) and SEC full-text search at `efts.sec.gov/LATEST/search-index`, ClinicalTrials.gov, Wikimedia page views, GDELT.
- **Treasury auctions:** `api.fiscaldata.treasury.gov` (official, no key). In late 2026 its results ran about ten weeks behind, so the page marks them out of date when older than 45 days.
- **Realtor.com listings:** monthly CSV files for the country, states, metros and counties on `econdata.s3-us-west-2.amazonaws.com` (credit “Realtor.com Economic Research”). The county file is 105 MB, so the workflow keeps `raw/re/` in a cache and files are downloaded again only when a day old. Redfin’s files are for non-commercial use only and are not used. `data/realestate/cbsa_counties.csv` (which counties make up each metro) comes from Realtor.com’s county “hotness” file; rebuild it when metro definitions change.
- **The map** is the one part of the site that is not inside `index.html`: `site/re/geo.json` (shapes), `states.json` and one file per state under `st/` are fetched when the map is opened. The copy on Claude has no such files, so it shows the summary and a table of states and links to the website.
- **Cboe:** index history files (`cdn.cboe.com/api/global/us_indices/daily_prices/<SYMBOL>_History.csv`, which redirect) and daily market statistics (`cdn.cboe.com/data/us/options/market_statistics/daily/<date>_daily_options`) download fine with a plain user agent.
- **Blocked for automated use; don't disguise requests to get around it:** Cboe's delayed quotes, Nasdaq's API, and SEC filing documents under `www.sec.gov/Archives` unless the user agent declares a contact address (needs the owner's say-so).
- So there are no single-stock prices, valuations or option chains here. Industry prices are Nasdaq US Benchmark indexes on FRED; option-implied moves are the Cboe volatility indexes on FRED.
- SEC full-text search is slow (about a second a request) and limited to 10 requests a second. `trends.py` keeps every month it has fetched and saves as it goes.

## Tests

`tests/test_narrative.py` (commentary over thousands of combinations of readings), `test_risk.py` and `test_corp.py` (sums, ranges, and no look-ahead: delete later data and nothing earlier may change), `test_notes.py` (form and sources of the written notes; it also runs `test_trends.py`), `test_trends.py` (theme list, stage rules, no look-ahead).

## House rules

- No secrets in code or in anything written to `out/` or `site/`. Keys are read from environment variables: `.env` locally, repository secrets on GitHub.
- Plain words on the page. Every claim that isn't computed here carries a link to its source.
- No analysts’ ratings or price targets anywhere. Trade ideas carry their own levels, as percent moves on a series the site tracks.
- When a test of an idea shows it doesn't work, the page says so (see "Does the stage tell you what happens next?" and the Track record page).
- Honest labels: "expected" for estimated dates, "Found by rule" against "Claude's judgment" for flags, "By the numbers" against "Claude's view" for themes.
