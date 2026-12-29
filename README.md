# US economy and markets

A dashboard that answers four questions: how is the economy doing, how are its companies doing, how close does a downturn look, and what should a portfolio do about it?

**Live page:** https://zrowgz.github.io/economic-indicators/

- **Overview:** the downturn risk score, the most important flags, a written read of the whole picture, and the key numbers.
- **Companies:** 11 sectors, 53 industries and 105 leading companies. Where each is in its price and business cycle, what is helping and hurting, what options markets and economists expect, and a six-month calendar of results, drug decisions, dividends and policy dates.
- **Trends:** about 40 themes, from obesity drugs to oil reserves, each measured the same way: how much companies say about it in SEC filings, how much the public looks it up, and whether funds and IPOs are being launched on it. Each theme lists the companies and funds in it, small ones built on it first, with links to their SEC filings. IPO filings by industry, where selecting an industry shows every company behind its count, and a list of companies that have just filed for the first time. Past themes replayed through the same rules.
- **Financial Stress:** six checks on the plumbing of the financial system (credit, banks, the Treasury market, short-term funding, volatility, jobs), each with its latest reading and the levels at which it counts as Watch or Stress.
- **The Risk Score Over Time:** every month since 1978, colored by level; select a month to see what each indicator added to the score then.
- **Inflation by Other Methods:** today’s CPI with housing counted the pre-1983 way and the pre-1999 averaging formula (an estimate, with each step shown), the official alternatives side by side, and what each does to purchasing power.
- **The Yield Curve Over Time:** Treasury yields from one month to thirty years on any date since 1976, with a slider and play button, the dates before it fading behind, and a table that says whether the curve steepened because short rates fell or long rates rose.
- **Real Estate:** a map of the housing market by state, county and metro area with a month-by-month slider, each area’s own figures below it, and national charts on prices, payments, building, credit and commercial property.
- **Options (optional):** what S&P 500 options price from one day to one year, crash-protection cost, put/call ratios and open interest, each against its own past five years, with a test of what followed unusual readings. Separate pages for short-dated trades (the move priced for 1 to 10 days, and whether the one-day price has been right) and long-dated ones (250 to 400 days, priced against delivered, where one-year volatility went next), the whole curve replayed day by day, and VIX futures. Switch it off by setting `spx_options` to `false` in `data/sections.json`.
- **Flags:** anything that is turning, looks risky or doesn't add up, found by rule or by Claude and marked as such.
- **Downturn risk:** 25 indicators weighted by how well each has warned of recessions, each opening to its own history.
- **Recession models:** 12 simple rules in three stages (early warning, turning point, confirmation) with their records since 1967, false alarms included.
- **AI and cyber:** two briefings kept by Claude. **AI:** the public, restricted, reported-internal and open-weight models, news, other countries, a running comparison with the AI 2027 scenario, what is coming, and small projects you could build. **Cyber risk:** attacks and unexplained outages with what is known about each cause, how attacks are changing, quantum risk, and which encryption is broken, weak or holding, and why.
- **What to do:** a two-key rule for portfolios, with an honest test of what it would have done since 1978, and **trade ideas**: short-term and long-term, each with its evidence on the site, a plan (where to add, trim, take profit and get out, tracked against daily closes), several ways to put it on with the most each can lose, and a small calculator for size, pair ratios and futures contracts. Pairs set a strengthening sector against a weakening one; the currency idea can be switched between currencies. The ideas are Claude’s, not financial advice, and closed ones stay listed with how they turned out.
- **Seven areas:** 43 indicators with charts and a note on what each means for the economy and for markets.

It rebuilds itself on weekdays at about 4:50 a.m., 9:50 a.m. and 5:20 p.m. New York time from [FRED](https://fred.stlouisfed.org), [SEC filings](https://www.sec.gov/edgar), the [World Bank](https://data.worldbank.org) and the [Philadelphia Fed](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters). No API keys, packages or servers are needed.

There are two kinds of content. The numbers, signals, cycle stages and rule-based commentary come from the data at each rebuild. The written reads, company notes, news-based flags and confirmed dates live in `data/notes/`; Claude researches and updates them each weekday morning and evening by following [UPDATE.md](UPDATE.md). The build warns when they are more than a week old.

## Run it

- **As a website:** go to **Settings → Pages**, set **Source** to **GitHub Actions**, then run the workflow once. "Deploy from a branch" shows this README instead of the dashboard.
- **On your computer:** run `python build.py` (Python 3.12 or later), then open `site/index.html`. Add `--offline` to reuse the last download.
- **Download a build:** open a run under **Actions → Update dashboard** and take `economic-indicators` from the bottom of its Summary page.

## How the risk score works

1. Each indicator's reading becomes a chance of recession within six months, using a logistic curve fitted to history.
2. The score is the weighted average of those chances. Weights are in proportion to skill: how often a reading from before a recession looked worse than one from a calm time. Related indicators share a group weight, so many similar series can't outvote the rest.
3. Every past score uses only data that had been published by then and a model refitted each January on outcomes already known. `tests/test_risk.py` proves it by deleting later data and checking that nothing changes.

**Limits:** the data is today's revised version, there have only been eight recessions since 1967, and the indicators and cut-offs were chosen knowing when those were. The score gave no warning in 2020 and a long false alarm in 2022 and 2023.

The methods are standard and public: logistic models of the yield curve (Estrella and Mishkin; Estrella and Trubin), forecast averaging, the Sahm rule, the Chicago Fed's own marker for its activity index, Hamilton's oil price shocks, and the monthly series the NBER lists for dating recessions.

## How the company section works

- **Share price stage:** each industry's index against its ten-month average, the direction of that average, and how far it is above its three-year average.
- **Business stage:** where the leading companies' combined margin sits in its own ten-year range, and whether sales growth is speeding up or slowing.
- **What the stages are worth:** the Cycles page shows what followed each one. Price stages have been close to a coin toss. Peak profits is the one that has held up: those industries went on to lag the market more often than not.
- **Dates:** "expected" means estimated from last year's date or from guidance. A date is shown as fixed only when a source gives it.
- **Not included:** single-stock prices, valuations and option prices, because the free sources don't allow automated use. See [ROADMAP.md](ROADMAP.md).

## How the trend section works

- **Company filings:** annual, quarterly and current reports that use a theme's phrase, counted by month with the SEC's full-text search. Businesses writing about something is slower than chatter, and harder to fake.
- **Public attention:** Wikipedia page views and news coverage, scored from 0 to 100 against the theme's own past three years. Posts on X are added when a key is set (below).
- **Heat:** fund registrations and IPO documents that use the phrase. Products get launched when buyers are keen, which tends to be late.
- **Stage:** Early means filings are up at least 25% on a year ago while attention is under 60 and hasn't been above 70 in two years. Crowded means attention is 85 or more. Fading means attention has dropped 30 points from a peak of 80 or more. `src/trends.py` has the exact rules, and `tests/test_trends.py` checks that no reading uses later data.
- **Limits:** a phrase is a rough net, a theme nobody ends up caring about looks "early" too, and the past-theme test is a handful of famous cases. Claude's view of each theme is a separate judgment and is labeled as such.
- **The list changes:** Claude adds and retires themes in `data/notes/themes.json`, following [UPDATE.md](UPDATE.md).

**Posts on X (optional).** Create a developer account at console.x.com, buy credits, and add the bearer token as a repository secret named `X_BEARER_TOKEN` under **Settings → Secrets and variables → Actions**. The build then counts posts for each theme every other day, about $0.005 a request, and stops for the month at $25, or at the amount in a repository variable named `X_MONTHLY_CAP_USD`. Only counts are stored, never posts.

## Files

| File | Does |
|---|---|
| `src/fetch.py` | Downloads every series into `raw/`. Stops with an error if one fails, so a broken build never replaces a good one. |
| `src/series.py` | Shared tools for reading and reshaping the downloads. |
| `src/risk.py` | The risk score, the 12 models, the cycle comparison and the portfolio test. |
| `src/company.py` | Turns SEC filings into quarterly sales, profit and inventories. |
| `src/corp.py` | Sectors, industries, cycle stages, options and forecasts, and the rules that raise flags. |
| `data/companies.csv` | The companies followed. Add a row with a ticker, SEC number, sector and industry to follow another. |
| `src/trends.py`, `src/trends.js` | Fetches and reads the trend measures; draws the trend pages. |
| `data/notes/themes.json` | The themes followed, with the search words for each. |
| `data/trends/series.json` | The measures by month, saved by the build so each run only fetches what is new. |
| `src/stress.py`, `src/stress.js`, `data/treasury/auctions.csv` | The financial stress checks, the score-history chart, and saved Treasury auction results. |
| `src/curve.js` | The yield curve over time, drawn from the `yc_` series in the chart history. |
| `src/methods.py` | Inflation under earlier methods: the estimate and the official alternatives. |
| `src/realestate.py`, `src/realestate.js`, `data/realestate/`, `vendor/us-albers.json` | The real estate section: downloads, the map’s data files (written to `out/re/` and copied to `site/re/`), the map and its detail. |
| `src/spx.py`, `src/spx.js`, `src/vol.py`, `src/vol.js`, `data/options/putcall.csv`, `data/sections.json` | The optional S&P 500 options section: its code, its saved put/call history, and its on/off switch. |
| `data/notes/` | Written reads, notes, events and flags, each with its sources. `ideas.json` holds the trade ideas (`src/ideas.py` tracks their levels and works out pair ratios, `src/ideas.js` draws the cards); `ai.json` and `cyber.json` hold the AI and cyber briefings (`src/watch.js`). |
| `src/build_data.py` | The 43 indicators and their Calm, Watch and Stress cut-offs. Writes the two data files. |
| `src/narrative.py` | The rules that choose the headlines and commentary. |
| `src/build_page.py` | Explanations and page layout. Writes `site/index.html`. |
| `src/page.js`, `src/corp.js`, `src/page.css` | Charts, controls and styles. |
| `src/standalone.js`, `src/site.css` | What the page needs to run outside Claude. |
| `src/track.js`, `data/site.json` | Visit counting on the website: what is counted, and the switch for it. |
| `src/claude_docs.py` | Prepares the copy of the dashboard on Claude. |
| `tests/` | Commentary checked over thousands of combinations of readings; the risk score and cycle stages checked for look-ahead; the written notes checked for form and sources. |

**To add an indicator card:** add an `add(...)` line and a `RULE` in `build_data.py`, then its text in `C` and its id in `G` in `build_page.py`. **To add one to the risk score:** add an entry to `C` in `risk.py`; its weight is worked out for you.

## What needs a person

- **`data/calendar.csv`** lists upcoming releases by hand. Fed meetings are in for 2027, but jobs and CPI dates only for January. Past dates drop off, and the build warns when few are left.
- **Late series:** the build warns, and the card says so, when a series has had no new data for unusually long.
- **`data/fallback/`** holds saved copies of the two inputs that aren't on FRED or the World Bank. They are used, with a warning, if the live ones can't be reached. Refresh them once a year or so.

## Visit counting

The website counts visits through [Umami](https://umami.is), so you can see which pages and cards get read. It sets no cookies and collects no names, and Umami doesn't keep IP addresses. The copy on Claude is never counted.

- **On and off:** the website id in `data/site.json` is public by design; empty it to turn counting off. `domains` limits counting to the live site, so a copy opened from your computer isn't counted.
- **What is counted** (by `src/track.js`): each page of the dashboard as a page view; one `reading` event for every 15 seconds a page is open and in use, with the heading and card on screen; `link` for links to other sites; `open` for things expanded; `button` for filters and chart periods.
- **To leave out your own visits:** open the site once with `?count=off` at the end of the address. `?count=on` undoes it.

## Secrets

The project needs none. The one optional key is `X_BEARER_TOKEN`, described above. If you add a data source that needs a key, read it from an environment variable: keep it in `.env` on your computer (ignored by git) and under **Settings → Secrets and variables → Actions** on GitHub. Never put it in the code or in anything written to `out/` or `site/`, since the page is published.

## Data terms

The options section uses index histories and daily market statistics that Cboe publishes for download; they remain Cboe's and are subject to its website terms. Some FRED series belong to other companies, including the S&P 500, Nasdaq's industry indexes, VIX and Cboe's other volatility indexes, ICE BofA high-yield spread, Moody's bond yields, Case-Shiller home prices and University of Michigan sentiment. Check their terms on FRED before reusing the data. Long-run S&P 500 prices and dividends come from Robert Shiller's data, through the [datasets project](https://github.com/datasets/s-and-p-500). D3 is included under its ISC license (`vendor/d3-LICENSE`).
