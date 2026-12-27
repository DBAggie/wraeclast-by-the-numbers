# Wraeclast by the numbers

Two years of Path of Exile 2 player counts and currency prices, from Early Access to 1.0: how each league did, what patches
and exploits changed, and what may come next.

**Website:** https://dbaggie.github.io/wraeclast-by-the-numbers/

The site is plain HTML, CSS and JavaScript with no libraries, tracking or server. Pages are the `.html` files in this folder,
`assets/app.js` draws them, and every chart reads `data/site_data.json`.

Found a mistake, or know what caused one of the unexplained moves? Please open an issue.

To look at the site on your own computer, run `python -m http.server` in this folder and open http://localhost:8000.

## Run it

One-time setup: `pip install duckdb numpy pandas`. Then, from this folder, in this order:

    python scripts/fetch_exchange.py      # new trade hours to C:\Dev\poe2-data
    python scripts/fetch_players.py       # Steam player counts
    python scripts/build_db.py            # adds new hours to C:\Dev\poe2-data\poe2.duckdb
    python scripts/retention.py           # player retention
    python scripts/analyze_economy.py     # prices, trade value, volatility, correlations
    python scripts/analyze_story.py       # launches, event impact, volatility by phase, timing, outliers, projections
    python scripts/holidays.py            # Christmas and New Year
    python scripts/export_site.py         # data/site_data.json, the one file the website reads

If `python` is not recognized, use `py`. Every step can be re-run safely; the first three only fetch or load what is new.
Trade history is about 1.3 GB, so it is not in this repository. `fetch_exchange.py` downloads it from GGG's public feed, which takes many hours.

Re-running updates every chart. Headlines and sentences in the `.html` files are written by hand, so check them against the new numbers.

## Economy files in data/

| File | Contents |
|---|---|
| economy_daily.csv | Daily price of ten currencies, by league and mode. `enough_trades` = 0 marks days too thin to use |
| market_daily.csv | Total trade value per day in Divines, and the share involving each currency |
| economy_summary.csv | Prices on days 7, 14, 32 and 60, volatility, average share |
| players_vs_economy.csv | Correlation of daily changes, with 95% ranges |
| leagues.csv | First and last trade in each league |

## Story files in data/ (made by analyze_story.py)

| File | Contents |
|---|---|
| opening_weekend.csv | Friday to Monday averages, first full week, day the weekly average fell below half, hours played in 68 days |
| volatility_by_phase.csv | Typical swing within a day on days 1, 2 and 3, days 4 to 7, week 2 and later |
| timing.csv | Growth of each currency against the Divine, by when it was bought |
| event_impact.csv | Price and player changes around each event, next to what is usual at that league age |
| outliers.csv | Days and three-day price moves that fit the pattern least |
| projections.csv | Estimates for 1.0, with the size of the miss when tested on past leagues |
| holidays.csv | Players and prices around Christmas and New Year in 0.1, 0.4 and 1.0 (made by holidays.py) |

Each formula and the reason for it is on the site's Methods page.

## data/players_daily.csv (UTC days)

| Column | Meaning |
|---|---|
| peak | Highest hourly player count that day |
| average | Average players that day. **Main measure**: it covers the first month of every league |
| *_source | steamcharts_hourly, steamcharts_daily, or steamcharts_player_hours (player-hours / 24) |
| hourly_samples | Hourly readings available that day |
| census_peak_check_only | The Game Census (CC BY 4.0). Runs low, do not use to fill gaps |

## data/retention.csv and data/launch_weekend.csv

Made by `python scripts/retention.py`. Retention is measured two ways: `launch` counts from the first full day (Saturday UTC;
servers open at 19:00-20:00 UTC on Friday), and `settled` starts the Tuesday after, once any free weekend is over.
`launch_weekend.csv` compares the drop after launch weekend with the drop to expect from an ordinary week.
Dec 7, 2024 is estimated from 12 hourly readings.

## data/events.csv (UTC times)

Launches, free weekends, exploits and fixes, reward changes, patches, and Path of Exile 1 launches, each with a source link.
`major` = 1 marks the ones to label on charts. `source_type` is GGG (official) or press.
Events show timing only. They do not prove that something caused a price or player change.

## Known limits

- Steam only. No console, Epic or standalone client players.
- Concurrent players, not unique players. Steam does not split softcore and hardcore.
- 0.3, 0.4 and 0.5 launched with free weekends (Friday to Monday).
- 0.5.5 Forbidden Rites ran alongside 0.5 Runes of Aldur; Steam shows both together.

## Sources

SteamCharts (live and via the Wayback Machine), GGG currency exchange API, The Game Census.
This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

Fonts: Marcellus and Instrument Sans, SIL Open Font License 1.1 (licenses in `assets/`).
