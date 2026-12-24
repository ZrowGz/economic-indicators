# Ideas for later

## Next big one: outside the US

A copy of the economy and company sections for the rest of the world, as its own tab next to Overview, Economy, Companies and What to do.

- **Economies:** euro area, UK, Japan, China, India, Canada, Mexico, Brazil, South Korea, Taiwan. Growth, prices, jobs, central bank rate, 10-year yield and currency for each.
- **Early signals of world trade:** South Korea's 20-day exports, Taiwan's export orders, China's credit growth, German factory orders, copper, freight rates.
- **Companies:** ASML, TSMC, Samsung, SK Hynix, Novo Nordisk, Roche, Toyota, BYD, LVMH, Nestlé, Shell, BHP, HSBC and the leaders beside them.
- **Things that connect it to the US:** where US companies earn their sales, tariffs by country, the dollar, and money moving between US and foreign shares.
- **Known gap:** foreign companies don't file quarterly figures with the SEC in the same form, so results need another source.

## Needs a market data provider

- Price, P/E and distance from high for each company, not only its industry.
- The move options imply for each earnings date, compared with how far the shares moved on past ones.
- Unusual changes in option prices, and which companies' options look cheap or expensive against their own history.
- What a rising or falling P/E has meant for each industry, tested the same way as the cycle stages.

## Needs a contact address on file with the SEC

- Insider sales and purchases, separating plans set up in advance (10b5-1) from decisions made at the time.
- A daily scan of company announcements for FDA dates, buyouts, guidance changes and executive departures.
- What large funds bought and sold each quarter.

## Trends, next steps

- **Read trusted accounts on X:** pull the day's original posts from a short list of specialists (about $0.005 a post) so Claude reads what they are discussing, not just how many posts a theme gets. Post text can't be stored in a public repository.
- **Who is posting:** for a theme that is heating up, sample its posts and measure the share from small accounts. A flood of new small accounts is a late sign.
- **Score the calls:** the build saves each theme's stage as it changes (`log` in `data/trends/series.json`). Show what happened to price 3, 6 and 12 months after each "early" and "crowded" reading, and after each of the reader's own hunches.
- **More attention measures:** Google Trends (its API is by application), Reddit, YouTube, podcast and newsletter mentions, app-store ranks.
- **More hard evidence:** job postings, patent filings, clinical trial starts, capital spending by theme, shipping and customs data.
- **New fund names:** fund filings name the trust, not the new fund, so new themed ETFs are counted by phrase only. Reading the filings themselves needs a contact address on file with the SEC.
- **A price for every theme:** most themes have no clean price here. A market data provider would allow a basket per theme.

## Can be built with what is here

- **Alerts:** a message when a flag appears, a stage changes or the risk level moves.
- **Track record for flags:** store each flag with its date and show what happened 1, 3 and 6 months later.
- **What changed since last time:** a short list at the top of the overview.
- **Drug trial table:** every late-stage trial due to finish in the next year, from ClinicalTrials.gov.
- **Earnings season scoreboard:** who grew faster or slower than the quarter before, by sector, as filings arrive.
- **AI spending tracker:** capital spending against cash from operations for the largest builders, by quarter.
- **Your holdings:** pick the sectors you own and see only their flags and dates.
- **Commodity page:** oil, gas, gold, copper, farm goods, with stocks on hand and what each drives.
