# Wraeclast by the numbers

Player counts and currency prices of Path of Exile 1 (since 2013) and Path of Exile 2 (since Early Access): how each league did,
what patches and exploits changed, what may come next, and how the two games compare.

**Website:** https://wraeclastbythenumbers.com/

The site is plain HTML, CSS and JavaScript with no libraries, tracking or server. `assets/app.js` draws the pages.

| Pages | Data they read |
|---|---|
| `index.html`, the comparison of both games | `data/compare.json` |
| `poe1/` | `data/poe1/site_data.json` |
| `poe2/` | `data/site_data.json` |
| `help.html`, open questions for the community | none |
| `characters.html`, where players add a character | `data/characters/`, and the server in [`api/`](api/README.md) |

`poe1/league/` and `poe2/league/` hold one page per league. They are made from each `leagues.html`, so edit that one and never the copies.

The other `.html` files in this folder only forward old links to `poe2/`.

The open questions are on [the Help page](https://wraeclastbythenumbers.com/help.html). If you know an answer or found a mistake, please open an issue.

To look at the site on your own computer, run `python -m http.server` in this folder and open http://localhost:8000.

## It updates itself

Every day `.github/workflows/update.yml` runs on GitHub. It asks for three times, because GitHub starts such runs hours late and sometimes skips one. The first one that works does the update. It downloads new trades and player counts, works everything out again (`scripts/update.py`), checks the
result (`scripts/check_update.py`), builds the pages and publishes them. Nothing is published if a step fails or a number looks wrong: the site stays as it was, and the issue
"The daily update needs a look" says why. The same issue lists sentences that no longer fit the data. A change to `source/` or `assets/` is built and published right after the push.

- The trade history (about 800 MB) and the results of the last update are kept in GitHub's cache. If they are ever lost, the next run downloads everything from GGG's feed again, which takes a few hours.
- Player counts, reviews, achievements, console trades and the forecast record can't all be downloaded again, so each update saves them in `data/` here. Other files in `data/` are a snapshot from the day they were last committed. The site always has the current ones.
- Sentences about the running leagues are in `source/facts.py`. A page uses them as `{=name=}`. The date in `source/checked.txt` is when a person last read all text against the data.
- `python scripts/update.py --no-download` works everything out again on your own computer.

**When a new league starts**, the update holds until the league is known. Add its name and first day in `scripts/games.py`, give the league before it an end date, set `now`, and write its texts.
When poe.ninja publishes a finished Path of Exile 1 league, run `fetch_ninja.py` (add the league's name there first), then `market.py --game poe1 --listings`, `market_other.py`, `analyze_long.py` and `harvest.py`, and commit `data/`.

## Run it

One-time setup: `pip install -r scripts/requirements.txt`. The steps below are what `scripts/update.py` runs. By hand, from this folder, in this order. Path of Exile 2:

    python scripts/fetch_exchange.py      # new trade hours to C:\Dev\poe2-data
    python scripts/fetch_players.py       # Steam player counts
    python scripts/build_db.py            # adds new hours to C:\Dev\poe2-data\poe2.duckdb
    python scripts/retention.py           # player retention
    python scripts/analyze_economy.py     # prices, trade value, volatility, correlations
    python scripts/analyze_story.py       # launches, event impact, volatility by phase, timing, outliers, projections
    python scripts/holidays.py            # Christmas and New Year
    python scripts/compare_games.py       # data/compare.json and data/returns.json, needs both games analyzed
    python scripts/weekday.py             # Mirror prices by weekday, needs analyze_long.py from the Path of Exile 1 steps
    python scripts/export_site.py         # data/site_data.json
    python scripts/fetch_steam_extra.py   # Steam reviews and achievements of both games
    python scripts/reviews.py             # data/reviews.json, reviews next to each league, after compare_games.py
    python scripts/supply_per_player.py   # data/poe1/supply_per_player.json, amounts traded per player, for Keepers and Mirage
    python scripts/patch_changes.py       # data/patch_changes.json, prices before and after balance changes, needs both games
    python scripts/categories.py          # everything players trade, by kind. Same with --game poe1
    python scripts/market.py              # data/market/poe2/, every item's prices, quick flips, holds and best times to sell. Same with --game poe1

Path of Exile 1 uses the same scripts with `--game poe1`, plus three of its own:

    python scripts/fetch_exchange.py --game poe1 --workers 4 --delay 0.2
    python scripts/fetch_ninja.py         # poe.ninja price dumps, for leagues before 3.25
    python scripts/fetch_players.py --game poe1
    python scripts/build_db.py --game poe1
    python scripts/retention.py --game poe1
    python scripts/analyze_economy.py --game poe1
    python scripts/analyze_story.py --game poe1
    python scripts/fetch_consoles.py      # data/poe1/consoles.csv, PlayStation and Xbox trades
    python scripts/analyze_long.py        # ten years of prices in Chaos Orbs
    python scripts/compare_games.py       # data/compare.json, needs both games
    python scripts/weekday.py             # data/weekday.json, Mirror prices by weekday in both games
    python scripts/sensitivity.py         # data/poe1/sensitivity.json, the weak-league results under other rules
    python scripts/harvest.py             # data/poe1/harvest.json, prices around Harvest crafting, only when the poe.ninja files change
    python scripts/trading.py             # data/trading.json, trading before and after offline selling, needs both games
    python scripts/market_other.py        # data/market/poe1/other/, uniques, gems and more from poe.ninja, after market.py --game poe1
    python scripts/export_poe1.py         # data/poe1/site_data.json

Leagues, dates and currencies of both games are in `scripts/games.py`.

If `python` is not recognized, use `py`. Every step can be re-run safely; the first three only fetch or load what is new.
Trade history is about 1.3 GB per game, so it is not in this repository. `fetch_exchange.py` downloads it from GGG's public feed, which takes many hours.

## Publish it

    pip install playwright
    python scripts/character_terms.py --poe1 PathOfBuilding --poe2 PathOfBuilding-PoE2     # word lists for submitted characters, after a new league
    python scripts/build.py --images      # after editing or updating data, as the last step. Leave out --images to skip the preview pictures

Edit pages in `source/pages/`, never the `.html` files outside `source/`: the build writes those. The league page of both games is `source/parts/league.html`.

The build adds the header, menu, footer, "On this page" lists, titles and descriptions for search engines, the page of each league, the list of all sections,
the 404 page, the preview pictures, `sitemap.xml`, and a saved copy of every page's first view, so its text is there before any script runs.
It also gives the code and data a new version tag, so browsers don't keep old files. It needs Google Chrome or Chromium.

To see which figures a change moved, press every button on every page before and after it and compare the two files:

    python scripts/check_figures.py snapshot . before.json

The text file with a long code as its name proves to search engines that we own the site (IndexNow), and `googledd7c34ff2d60bea6.html` does the same for
Google Search Console. Keep both. `CNAME` holds the site's address for GitHub Pages, so don't delete it.

Re-running the scripts above updates every chart. Most headlines and sentences in `source/pages/` are written by hand, so check them against the new numbers.

The files below exist for both games: Path of Exile 2 in `data/`, Path of Exile 1 in `data/poe1/`.

## Economy files

| File | Contents |
|---|---|
| economy_daily.csv | Daily price of ten currencies, by league and mode. `enough_trades` = 0 marks days too thin to use |
| market_daily.csv | Total trade value per day in Divines, and the share involving each currency |
| economy_summary.csv | Prices on days 7, 14, 32 and 60, volatility, average share |
| players_vs_economy.csv | Correlation of daily changes, with 95% ranges |
| leagues.csv | First and last trade in each league |
| categories.csv, top_items.csv | Everything traded on the exchange in days 0 to 35 of each league, by kind of item, and the 15 most traded goods |

## Beyond player counts and prices

| File in data/ | Contents |
|---|---|
| reviews_monthly.csv, reviews_daily.csv | Positive and negative Steam reviews. Steam only shows the last 30 days by day, so the daily file grows with each run |
| reviews.json | Share of positive reviews around each launch |
| achievements.csv | Percent of Steam players with each achievement, one snapshot per day |
| all_platforms.csv | Player totals for all platforms that GGG has announced, next to Steam |
| patch_changes.json | What balance changes did to prices, and how many different items were traded on the first days of each league |
| poe1/listings.json.gz | Daily poe.ninja prices of leagues before 3.25, for the Trading page. Made by `market.py --game poe1 --listings` |
| poe1/consoles.csv | Divine Orbs traded on PC, PlayStation and Xbox in the same hours, every fourth hour |

## Trading files (made by market.py and market_other.py)

| File in data/market/ | Contents |
|---|---|
| poe1/index.json, poe2/index.json | Leagues, periods, daily rates, days left out, and one row per item with its results |
| poe1/NNN.json, poe2/NNN.json | Ten items each: daily prices per league in Chaos Orbs (Path of Exile 1) or Exalted Orbs (Path of Exile 2), units traded and quick flips |
| poe1/other.json, poe1/other/NNN.json | The same for items that don't trade on the exchange: asking prices from poe.ninja, CC BY-SA 3.0 |
| gold-poe1.json, gold-poe2.json | Gold per unit asked for, from PoEDB and PoE2DB, read on December 29, 2026 |

The sums are in `scripts/market_stats.py`, and `assets/trading.js` repeats them in the browser. Item names come from [repoe-fork](https://repoe-fork.github.io/).

## Story files (made by analyze_story.py)

| File | Contents |
|---|---|
| opening_weekend.csv | Friday to Monday averages, first full week, day the weekly average fell below half, hours played in 68 days |
| volatility_by_phase.csv | Typical swing within a day on days 1, 2 and 3, days 4 to 7, week 2 and later |
| timing.csv | Growth of each currency against the Divine, by when it was bought |
| event_impact.csv | Price and player changes around each event, next to what is usual at that league age |
| outliers.csv | Days and three-day price moves that fit the pattern least |
| projections.csv | Estimates for 1.0, with the size of the miss when tested on past leagues |
| forecasts.json | The public scorecard: every forecast, saved before its dates begin, and what happened. Rules are in scripts/forecasts.py, which the export scripts run |
| weekday.csv, weekday.json | Average daily change of the Mirror price by weekday, for both games |
| holidays.csv | Players and prices around Christmas and New Year in 0.1, 0.4 and 1.0 (made by holidays.py) |

Each formula and the reason for it is on the site's Methods pages.

## Only for Path of Exile 1

| File in data/poe1/ | Contents |
|---|---|
| long_prices.csv | Daily price in Chaos Orbs, 2.4 to today, plus Headhunter in three short events. `source` is poe.ninja (listings) or GGG (trades) |
| long_events.csv, long.json | Prices at the same league age, growth and event effects in Chaos Orbs |
| players_hourly_2017_2020.csv | Readings from the open dataset by Wannigamage and others |
| players_monthly.csv | SteamCharts monthly averages since October 2013 |
| sensitivity.json | How the weak-league results change under other rules, and how many tests we ran |

`data/compare_launches.csv`, `compare_overlap.csv` and `compare_economy.csv` hold the comparison of the two games.
`data/returns.json` holds each launch next to the one before it, how full each league was at its end, and the weeks between launches.
`data/causes.json` holds the possible causes we check for every league (rival releases, showings of Path of Exile 2, unpopular changes, launch trouble, exploits, expansions), with the
rules and sources. `scripts/causes.py` tests them and is run by `compare_games.py`.

Every league of both games empties after its launch. GGG has said it plans for that. The site looks at how many return, and at how
long they stayed next to the leagues around it. Staying power is read as a sign of satisfaction and never as proof of it. Sources: Chris Wilson's GDC 2019 talk (https://youtu.be/pM_5S55jUzk) and
Jonathan Rogers in PC Gamer (March 2025).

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

On some days only the daily peak survives (313 for Path of Exile 1, 110 for Path of Exile 2). Their average is estimated as the peak times the
usual average-to-peak ratio, apart for weekdays and weekends, and gaps of up to three days are bridged. Both games follow the same rule.
The site says where a figure rests on estimated days.

## data/events.csv (UTC times)

Launches, free weekends, exploits and fixes, reward changes, patches, and Path of Exile 1 launches, each with a source link.
`major` = 1 marks the ones to label on charts. `source_type` is GGG (official) or press.
Events show timing only. They do not prove that something caused a price or player change.

## Known limits

- Steam only. No console, Epic or standalone client players.
- Path of Exile 1: no complete first week of player counts for 1.0, 1.1 and 2.0, and no prices for 1.0 to 2.3.
- Concurrent players, not unique players. Steam does not split softcore and hardcore.
- 0.3, 0.4 and 0.5 launched with free weekends (Friday to Monday).
- 0.5.5 Forbidden Rites ran alongside 0.5 Runes of Aldur; Steam shows both together.

## Sources

- SteamCharts, live and via the Wayback Machine, and The Game Census (CC BY 4.0) as a check.
- Grinding Gear Games' currency exchange API.
- Path of Exile 1 player counts, December 2017 to August 2020: Wannigamage and others, https://doi.org/10.17632/ycy3sy3vj2.1, CC BY 4.0.
- Path of Exile 1 prices before 3.25, and Headhunter in every league and event: poe.ninja, https://poe.ninja/poe1/data, CC BY-SA 3.0. The files made from them (`long_prices.csv`, `long_events.csv`, `long.json`
  and the matching parts of `site_data.json` in `data/poe1/`) are shared under the same licence, https://creativecommons.org/licenses/by-sa/3.0/. They were filtered, matched to league days and rounded.
- Claims about Path of Exile 1 leagues that the site compares with the data: Snap, "The Kalandrification of PoE", https://youtu.be/PqJoIAWYqak.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

## License

The code and the text of this site are open source under the [MIT license](LICENSE). Some files keep the license of their source:

- Files made from poe.ninja's data, listed above: CC BY-SA 3.0.
- Files made from the Wannigamage dataset or The Game Census: CC BY 4.0, with credit to them.
- Path of Exile names and game data belong to Grinding Gear Games. The MIT license doesn't cover them.
- Fonts: Marcellus and Instrument Sans, SIL Open Font License 1.1 (licenses in `assets/`).
