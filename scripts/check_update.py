"""Looks over fresh data before it may go on the site. Anything that looks wrong holds the update, and yesterday's site stays up.

Usage:  python scripts/check_update.py <folder with the data/ of the site as it is now> [--report report.md]
Ends with code 1 if the update has to be held. The report also lists what a person should look at when there is time.
"""
import csv, json, os, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import duckdb
from games import DATA, GAMES, ROOT, feed_leagues
OLD = Path(sys.argv[1]); NEW = ROOT / "data"; hold, look = [], []; today = datetime.now(timezone.utc).date()
rows = lambda p: list(csv.reader(open(p, encoding="utf-8"))) if p.exists() else []; J = lambda p: json.loads(p.read_text(encoding="utf-8")); day = date.fromisoformat
if os.environ.get("TEST_HOLD"): hold.append("This is a test of the alert. Nothing is wrong.")

def same(a, b):          # equal, or one step apart in the last digit shown: that is rounding, not new data
    if len(a) != len(b): return False
    for x, y in zip(a, b):
        if x == y: continue
        try: p, q = float(x), float(y)
        except ValueError: return False
        if abs(p - q) > max(1.01 * 10.0 ** -min(len(s.partition(".")[2]) for s in (x, y)) if "e" not in x + y else 0, 2e-5 * abs(p)): return False
    return True

for g, G in GAMES.items():
    n = "Path of Exile " + g[-1]; o, d = OLD / G["dir"], NEW / G["dir"]; now = G["now"]
    # is it new, and is it whole?
    c = duckdb.connect(str(DATA / G["db"]), read_only=True); last = c.execute("select max(hour) from trades").fetchone()[0]; age = (datetime.now(timezone.utc).replace(tzinfo=None) - last).total_seconds() / 3600
    if age > 72: hold.append(f"{n}: the newest trades are {age / 24:.0f} days old. GGG's feed may be down or changed.")
    elif age > 12: look.append(f"{n}: the newest trades are {age:.0f} hours old.")
    site = J(d / "site_data.json"); late = (today - day(site["players_to"])).days
    if late > 4: hold.append(f"{n}: the newest player counts are from {site['players_to']}. SteamCharts may be down or changed.")
    elif late > 2: look.append(f"{n}: the newest player counts are from {site['players_to']}.")
    # a league we don't know yet would be mixed up with the old one
    known = {f for _, f, *_ in feed_leagues(G)} | {"Standard", "Hardcore", "Ruthless"}
    for l, k, first in c.execute("select league, count(*), min(hour) from trades where hour > ? - interval 3 day group by 1", [last]).fetchall():
        if l not in known and l.replace("Ruthless ", "") not in known and k > 300: hold.append(f"{n}: a new league called \"{l}\" has started trading (since {first:%B %d}). It needs its name and dates in scripts/games.py, and the league before it needs its end date. Until then the site stays as it is.")
    hours = c.execute("select count(distinct hour) from trades where hour >= ?::date - 1 and hour < ?::date", [last, last]).fetchone()[0]
    if hours < 12: hold.append(f"{n}: only {hours} hours of trades for the last full day.")
    c.close()
    # what is over must not change
    for f, key in (("economy_daily.csv", 0), ("market_daily.csv", 0), ("players_daily.csv", None), ("long_prices.csv", 0), ("retention.csv", 0)):
        a, b = rows(o / f), rows(d / f)
        if not a: continue
        if len(b) < len(a): hold.append(f"{n}: {f} lost {len(a) - len(b)} rows.")
        fixed = {tuple(r) for r in a[1:] if (r[key] != now if key is not None else r[0] < str(day(a[-1][0]) - timedelta(35)))}; gone = fixed - {tuple(r) for r in b}
        if gone:
            k = {"economy_daily.csv": 5, "market_daily.csv": 4, "players_daily.csv": 1, "long_prices.csv": 5, "retention.csv": 2}[f]; at = {tuple(r[:k]): r for r in b}; gone = {r for r in gone if not same(r, at.get(r[:k], ()))}
        if gone: (look if os.environ.get("ACCEPT_HISTORY") else hold).append(f"{n}: {len(gone)} rows of finished leagues or older days changed in {f}, for example {', '.join(sorted(gone)[0][:4])}.")
    # do the newest numbers make sense?
    P = [(r["date_utc"], float(r["average"])) for r in csv.DictReader(open(d / "players_daily.csv", encoding="utf-8")) if r["average"]][-9:]
    for (x, p), (y, q) in zip(P, P[1:]):
        if (day(y) - day(x)).days <= 2 and not .4 < q / p < 2.5: hold.append(f"{n}: the average player count went from {p:,.0f} on {x} to {q:,.0f} on {y}.")
    E = {}
    for r in csv.DictReader(open(d / "economy_daily.csv", encoding="utf-8")):
        if r["league"] == now and r["mode"] == "softcore" and r["enough_trades"] == "1" and r["currency"] in ("exalted", "chaos", "mirror"): E.setdefault(r["currency"], []).append((int(r["day"]), float(r["price_in_divines"])))
    if len(E) < 3: hold.append(f"{n}: a main currency has no prices in {now}.")
    for k, x in E.items():
        for (i, p), (j, q) in list(zip(x, x[1:]))[-3:]:
            if i > 7 and not .25 < q / p < 4: hold.append(f"{n}: the {k} price moved {q / p:.1f} times from day {i} to day {j} of {now}.")
            elif i > 7 and not .67 < q / p < 1.5: look.append(f"{n}: the {k} price moved by {100 * (q / p - 1):+.0f}% from day {i} to day {j} of {now}. An event worth adding?")
    a, b = J(OLD / "market" / g / "index.json"), J(NEW / "market" / g / "index.json")
    if len(b["items"]) < .98 * len(a["items"]): hold.append(f"{n}: the Trading page lost items, {len(a['items'])} before and {len(b['items'])} now.")
    if g == "poe1":
        a, b = (J(d / "market" / g / "other.json") if (d / "market" / g / "other.json").exists() else {"items": []} for d in (OLD, NEW))
        if len(b["items"]) < max(1, .98 * len(a["items"])): hold.append(f"{n}: the uniques and gems on the Trading page lost items, {len(a['items'])} before and {len(b['items'])} now.")
# no file may disappear, except numbered blocks of items when there are fewer items
gone = [str(p.relative_to(OLD)) for p in OLD.rglob("*") if p.is_file() and not p.stem.isdigit() and not (NEW / p.relative_to(OLD)).exists()]
if gone: hold.append(f"{len(gone)} data files disappeared, for example {gone[0]}.")
# the public record of forecasts may only grow
a, b = J(OLD / "forecasts.json")["sets"], J(NEW / "forecasts.json")["sets"]; bare = lambda s: json.dumps([{k: v for k, v in q.items() if k != "result"} for q in s["forecasts"]])
if len(b) < len(a) or any(bare(x) != bare(y) or any(p["result"] and p["result"] != q["result"] for p, q in zip(x["forecasts"], y["forecasts"])) for x, y in zip(a, b)): hold.append("A saved forecast changed. They must never change.")
if not hold:
    sys.path.insert(0, str(ROOT / "source")); from facts import checks; look += ["Text that no longer fits the data. " + x for x in checks(ROOT)]

t = ("**The update was held. The site still shows the data from before.**\n\n" + "\n".join("- " + x for x in hold) + "\n\n" if hold else "") + ("Worth a look when there is time. The site was updated:\n\n" if look and not hold else "Also worth a look:\n\n" if look else "") + "\n".join("- " + x for x in look)
if "--report" in sys.argv: Path(sys.argv[sys.argv.index("--report") + 1]).write_text(t.strip() + "\n" if t.strip() else "", encoding="utf-8")
print(t or "Everything looks right."); sys.exit(1 if hold else 0)
