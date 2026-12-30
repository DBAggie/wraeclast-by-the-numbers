"""Collect Steam player counts for Path of Exile 1 (app 238960) or 2 (app 2694490). Standard library only.

Safe to re-run: archived pages are cached in data/raw_players, only new data is fetched.
Sources, in order of preference:
  1. SteamCharts chart-data.json, live            (last ~30 days hourly, ~60 before that daily peaks)
  2. The same file as saved by the Wayback Machine (same shape, older windows)
  3. For Path of Exile 1 only, an open dataset of five-minute readings, December 2017 to August 2020 (Wannigamage and others,
     doi.org/10.17632/ycy3sy3vj2.1, CC BY 4.0), kept here as hourly averages in data/poe1/players_hourly_2017_2020.csv
  4. SteamCharts ranking pages in the Wayback Machine (30 days of daily player-hours; / 24 = daily average)
The Game Census (CC BY 4.0) peaks are kept in their own column as a cross-check only: against SteamCharts
they run low, on some days by half, so they are never used to fill a gap.

Usage:  python fetch_players.py [--game poe2] [--contact "optional name or link"] [--max-seconds N]
"""
import argparse, csv, gzip, io, json, re, sys, time, urllib.error, urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

GAMES = {
    "poe2": (2694490, "", ["2024-12-06", "2025-04-04", "2025-08-29", "2025-12-12", "2026-05-29", "2026-09-04", "2026-12-11"]),
    "poe1": (238960, "poe1", ["2013-10-23", "2014-03-05", "2014-08-20", "2014-12-12", "2015-07-10", "2015-12-11", "2016-03-04", "2016-06-03",
                              "2016-09-02", "2016-12-02", "2017-03-03", "2017-08-04", "2017-12-08", "2018-03-02", "2018-06-01", "2018-08-31",
                              "2018-12-07", "2019-03-08", "2019-06-07", "2019-09-06", "2019-12-13", "2020-03-13", "2020-06-19", "2020-09-18",
                              "2021-01-15", "2021-04-16", "2021-07-23", "2021-10-22", "2022-02-04", "2022-05-13", "2022-08-19", "2022-12-09",
                              "2023-04-07", "2023-08-18", "2023-12-08", "2024-03-29", "2024-07-26", "2025-06-13", "2025-10-31", "2026-03-06",
                              "2026-07-24", "2026-11-13"])}
ROOT = Path(__file__).resolve().parent.parent
CENSUS = "https://raw.githubusercontent.com/aimaniac555/thegamecensus-data/main/data/ccu-daily-top2000.csv"
CDX = "https://web.archive.org/cdx/search/cdx?output=txt&fl=timestamp,original&filter=statuscode:200&url="

ap = argparse.ArgumentParser()
ap.add_argument("--game", choices=GAMES, default="poe2")
ap.add_argument("--contact", default="")
ap.add_argument("--max-seconds", type=int, default=0, help="stop fetching after N seconds, keep what was cached")
ap.add_argument("--offline", action="store_true", help="fetch nothing, rebuild the CSVs from pages already saved")
ap.add_argument("--add", action="store_true", help="only add the newest days from SteamCharts to the files we have, without the archive")
args = ap.parse_args()
APP, SUB, LAUNCHES = GAMES[args.game]
LAUNCHES = [date.fromisoformat(d) for d in LAUNCHES]
START = LAUNCHES[0]                 # days before the first launch listed are not looked for
DATA = ROOT / "data" / SUB
RAW = DATA / "raw_players"
UA = "poe2-stat-project/0.1" + (f" (contact: {args.contact})" if args.contact else "")
T0 = time.time()


class OutOfTime(Exception):
    pass


def get(url, tries=4):
    if args.offline:
        return None
    for i in range(tries):
        if args.max_seconds and time.time() - T0 > args.max_seconds:
            raise OutOfTime
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=45) as r:
                b = r.read()
            time.sleep(1.5)
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(5 * (i + 1))
    print("  gave up on", url[:110])
    return None


def cached(name, url):
    f = RAW / (name + ".gz")
    if f.exists():
        return gzip.decompress(f.read_bytes())
    b = get(url)
    if b is not None:
        f.write_bytes(gzip.compress(b))
    return b


def cdx(name, query):
    """Archive listing, refreshed when older than a day."""
    f = RAW / (name + ".txt")
    if not args.offline and (not f.exists() or time.time() - f.stat().st_mtime > 86400):
        b = get(CDX + query)
        if b is not None:
            f.write_bytes(b)
    return [l.split() for l in f.read_text().splitlines() if l[:2] == "20"] if f.exists() else []


def utcday(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date()


hourly = {}                 # epoch seconds -> players
peak_daily = {}             # day -> daily peak from SteamCharts
hours_daily = {}            # day -> player-hours from ranking pages


def add_chart(b):
    s = json.loads(b)
    for i, (t, v) in enumerate(s):
        if v is None:
            continue
        gap = (s[i + 1][0] - t if i + 1 < len(s) else t - s[i - 1][0]) / 3.6e6
        if gap < 6:
            hourly[t // 1000] = v
        elif gap < 72:
            peak_daily[utcday(t)] = v


def add_ranking(b):
    """Daily player-hours for the game, or False if it is not on this page."""
    html = b.decode("utf-8", "replace")
    m = re.search(r"spark_%d'\);\s*elem\.datax = (\[.*?\]);\s*elem\.datay = (\[.*?\]);" % APP, html, re.S)
    if not m:
        return False
    x, y = json.loads(m[1]), json.loads(m[2])
    for d, v in list(zip(x, y))[1:-1]:          # first and last day can be partial
        d = date.fromisoformat(d[:10])
        hours_daily[d] = max(v, hours_daily.get(d, 0))
    return True


def monthly(b):                      # monthly averages and peaks since the game appeared on Steam
    rows = re.findall(r'month-cell[^>]*>\s*([A-Z][a-z]+ \d{4})\s*</td>\s*<td[^>]*>([\d.,]+)</td>.*?<td class="right num">([\d,]+)</td>', b.decode("utf-8", "replace"), re.S)
    with open(DATA / "players_monthly.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["month", "average", "peak"])
        for m, a, p in reversed(rows):
            w.writerow([f"{datetime.strptime(m, '%B %Y'):%Y-%m}", a.replace(",", ""), p.replace(",", "")])


def add_newest():
    """Every day: the live chart holds about 30 days of hourly counts. Days that are complete there replace ours. Everything older stays as it is."""
    b = get(f"https://steamcharts.com/app/{APP}/chart-data.json")
    if not b: sys.exit("SteamCharts does not answer.")
    add_chart(b); today = datetime.now(timezone.utc).date(); H = {r["utc_time"]: int(r["players"]) for r in csv.DictReader(open(DATA / "players_hourly.csv"))}; n0 = len(H)
    H.update({f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d %H:%M:%S}": v for t, v in hourly.items()})
    with open(DATA / "players_hourly.csv", "w", newline="") as f: w = csv.writer(f); w.writerow(["utc_time", "players"]); w.writerows([t, H[t]] for t in sorted(H))
    old = list(csv.DictReader(open(DATA / "players_daily.csv"))); D = {r["date_utc"]: r for r in old}; by = defaultdict(list); first = str(utcday(min(hourly) * 1000)) if hourly else "9"
    for t, v in H.items():
        if t[:10] >= first: by[t[:10]].append(v)
    last = date.fromisoformat(max(D))
    for k in range(1, (today - last).days): D[str(last + timedelta(k))] = dict.fromkeys(old[0], "") | {"date_utc": str(last + timedelta(k)), "hourly_samples": 0}
    for d, v in by.items():
        if d in D and d < str(today) and len(v) >= max(20, int(D[d]["hourly_samples"] or 0)):
            D[d].update(peak=max(v), peak_source="steamcharts_hourly", average=round(sum(v) / len(v), 1), average_source="steamcharts_hourly", hourly_samples=len(v))
        elif d in D and d < str(today) and not D[d]["average"]: D[d]["hourly_samples"] = len(v)
    for d, v in peak_daily.items():
        if (r := D.get(str(d))) and not r["peak"]: r.update(peak=v, peak_source="steamcharts_daily")
    with open(DATA / "players_daily.csv", "w", newline="") as f: w = csv.DictWriter(f, list(old[0])); w.writeheader(); w.writerows(D[d] for d in sorted(D))
    b = get(f"https://steamcharts.com/app/{APP}")
    if b and (DATA / "players_monthly.csv").exists(): monthly(b)
    print(f"{len(H) - n0} new hourly counts, days to {max(D)}, no average: {[d for d in sorted(D)[-10:] if not D[d]['average']] or 'none'}")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    census = {}
    done = True
    try:
        b = get(f"https://steamcharts.com/app/{APP}/chart-data.json")
        if b:
            (RAW / f"live_{datetime.now(timezone.utc):%Y%m%d}.json.gz").write_bytes(gzip.compress(b))
        for ts, u in cdx("cdx_chart", f"steamcharts.com/app/{APP}/chart-data.json"):
            cached("chart_" + ts, f"https://web.archive.org/web/{ts}id_/{u}")
        b = get(CENSUS)
        if b:
            rows = [r for r in csv.DictReader(io.StringIO(b.decode())) if r["app_id"] == str(APP)]
            (RAW / "census.json").write_text(json.dumps(rows))
    except OutOfTime:
        done = False
    for f in sorted(RAW.glob("chart_*.gz")) + sorted(RAW.glob("live_*.gz")):
        try:
            add_chart(gzip.decompress(f.read_bytes()))
        except ValueError:
            print("  unreadable:", f.name)
    if (RAW / "census.json").exists():
        census = {date.fromisoformat(r["date"]): int(r["max_players"]) for r in json.loads((RAW / "census.json").read_text())}

    # Ranking pages: for each day still lacking an average, try pages saved 1-29 days later.
    by_day = defaultdict(list)
    for t, v in hourly.items():
        by_day[datetime.fromtimestamp(t, timezone.utc).date()].append(v)
    ds = {}                         # day -> (average, peak, hours) from the open dataset
    if (DATA / "players_hourly_2017_2020.csv").exists():
        q = defaultdict(list)
        for r in csv.DictReader(open(DATA / "players_hourly_2017_2020.csv")):
            q[date.fromisoformat(r["utc_hour"][:10])].append((float(r["average_players"]), int(r["peak_players"])))
        ds = {d: (sum(a for a, _ in v) / len(v), max(p for _, p in v), len(v)) for d, v in q.items() if len(v) >= 20}
    for f in RAW.glob("rank_*.gz"):
        add_ranking(gzip.decompress(f.read_bytes()))
    miss_f = RAW / "rank_without_poe2.txt" if args.game == "poe2" else RAW / "rank_without_poe1.txt"
    miss = set(miss_f.read_text().split()) if miss_f.exists() else set()
    today = datetime.now(timezone.utc).date()
    try:
        pages = cdx("cdx_top", f"steamcharts.com/top&matchType=prefix&from={START:%Y%m%d}") + cdx("cdx_home", f"steamcharts.com/&from={START:%Y%m%d}")
        snaps = []
        for ts, u in pages:
            m = re.search(r"steamcharts\.com(?::80)?/(?:top(?:/p\.(\d+))?)?/?$", u)
            if m:
                kind = int(m[1]) if m[1] else (1 if "/top" in u else 0)     # 0 = home page
                if kind <= 5:
                    snaps.append((datetime.strptime(ts, "%Y%m%d%H%M%S").date(), kind, ts, u))
        print(len(snaps), "archived ranking pages available")
        # Weeks right after a launch first: they matter most, and PoE2 ranks high enough to be listed.
        order = sorted((START + timedelta(i) for i in range((today - START).days)),
                       key=lambda d: (d - max(l for l in LAUNCHES if l <= d)).days)
        tried = 0
        for d in order:
            if d in hours_daily or d in ds or len(by_day[d]) >= 20:
                continue
            if tried and tried % 50 == 0:
                print(f"  {tried} pages fetched, now at days like {d}", flush=True)
            c = [s for s in snaps if d + timedelta(1) <= s[0] <= d + timedelta(29) and s[2] + str(s[1]) not in miss]
            c.sort(key=lambda s: (s[1] == 0, -s[0].toordinal(), s[1]))      # /top pages first, latest first
            for s in c[:5]:
                tried += 1
                key = s[2] + str(s[1])
                b = get(f"https://web.archive.org/web/{s[2]}id_/{s[3]}")
                if b and add_ranking(b):
                    (RAW / f"rank_{key}.html.gz").write_bytes(gzip.compress(b))
                    if d in hours_daily:
                        break
                elif b:
                    miss.add(key)
                    miss_f.write_text("\n".join(sorted(miss)))
    except OutOfTime:
        done = False

    # A ranking page's first and last days are partial and skipped above, but a day beside a gap can still be partly counted.
    known = lambda d: len(by_day.get(d, [])) >= 20 or d in ds or d in hours_daily
    level = lambda d: sum(by_day[d]) / len(by_day[d]) if len(by_day.get(d, [])) >= 20 else ds[d][0] if d in ds else hours_daily[d] / 24
    for d in sorted(hours_daily):
        near = [d + timedelta(k) for k in (-1, 1)]
        if len(by_day.get(d, [])) >= 20 or d in ds or all(map(known, near)) or any(x in LAUNCHES for x in [d, *near]): continue
        if (n := next(filter(known, near), None)) and hours_daily[d] / 24 < 0.85 * level(n) and not hours_daily[d] / 24 >= 0.62 * peak_daily.get(d, 1e9):
            print("  partly counted, left out:", d); del hours_daily[d]

    # SteamCharts sometimes stopped counting for part of a day. The average then falls far below what that day's peak allows, except on launch days, which start late.
    low = lambda d, r: d in hours_daily and d in peak_daily and hours_daily[d] / 24 < r * peak_daily[d]
    for d in sorted(hours_daily):
        if low(d, 0.35) and not any(x in LAUNCHES for x in (d, d + timedelta(1))):
            for x in [d] + [y for y in (d - timedelta(1), d + timedelta(1)) if low(y, 0.6)]: print("  partly counted, left out:", x); hours_daily.pop(x, None)

    out = DATA
    b = get(f"https://steamcharts.com/app/{APP}") if done else None
    if b: monthly(b)
    with open(out / "players_hourly.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["utc_time", "players"])
        for t in sorted(hourly):
            w.writerow([f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d %H:%M:%S}", hourly[t]])
    n_peak = n_avg = 0; no_avg = []; no_peak = []
    days = [START + timedelta(i) for i in range((today - START).days)]
    with open(out / "players_daily.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date_utc", "peak", "peak_source", "average", "average_source", "hourly_samples", "census_peak_check_only"])
        for d in days:
            h = by_day.get(d, [])
            if len(h) >= 20: pk, ps = max(h), "steamcharts_hourly"
            elif d in ds: pk, ps = ds[d][1], "open_dataset"
            elif d in peak_daily: pk, ps = peak_daily[d], "steamcharts_daily"
            else: pk, ps = "", ""
            if len(h) >= 20: av, s = round(sum(h) / len(h), 1), "steamcharts_hourly"
            elif d in ds: av, s = round(ds[d][0], 1), "open_dataset"
            elif d in hours_daily: av, s = round(hours_daily[d] / 24, 1), "steamcharts_player_hours"
            else: av, s = "", ""
            n_peak += pk != ""; n_avg += av != ""
            if av == "": no_avg.append(d)
            if pk == "": no_peak.append(d)
            w.writerow([d, pk, ps, av, s, len(h), census.get(d, "")])

    def spans(x):
        o = []
        for d in x:
            if o and d - o[-1][1] == timedelta(1): o[-1][1] = d
            else: o.append([d, d])
        return ", ".join(f"{a}..{b}" if a != b else str(a) for a, b in o) or "none"
    print(f"{len(days)} days. Daily peak: {n_peak}. Daily average: {n_avg}.")
    print("No average:", spans(no_avg)); print("No peak:", spans(no_peak))
    print("Finished." if done else "Stopped early (time limit). Run again to continue.")


if __name__ == "__main__":
    add_newest() if args.add else main()
