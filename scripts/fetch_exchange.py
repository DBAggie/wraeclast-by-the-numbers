"""Download GGG's hourly currency exchange history for Path of Exile 1 or 2. Standard library only.

One compressed file per hour, saved exactly as GGG returns it. Safe to stop (Ctrl+C) and re-run:
hours already on disk are skipped, so a later run only fetches what is new.

Usage:  python fetch_exchange.py [--game poe2] [--workers 1] [--out C:/Dev/poe2-data] [--delay 0.5] [--limit N] [--contact "optional"]
"""
import argparse, gzip, json, os, shutil, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from games import DATA

FEED = "https://web.poecdn.com/api/currency-exchange/"
GAMES = {"poe2": (FEED + "poe2/", 1733515200, ""),        # first hour in the feed: 2024-12-06 20:00 UTC
         "poe1": (FEED, 1722024000, "poe1")}              # first hour in the feed: 2024-07-26 20:00 UTC, the 3.25 launch

ap = argparse.ArgumentParser()
ap.add_argument("--game", choices=GAMES, default="poe2")
ap.add_argument("--workers", type=int, default=1, help="downloads at the same time, at most 4")
ap.add_argument("--out", default=str(DATA), help="keep this outside OneDrive")
ap.add_argument("--delay", type=float, default=0.5, help="seconds between requests")
ap.add_argument("--limit", type=int, default=0, help="stop after N downloads (for testing)")
ap.add_argument("--db", action="store_true", help="also skip hours that are in the database already, so their files can be deleted")
ap.add_argument("--contact", default="")
args = ap.parse_args()
URL, FIRST, SUB = GAMES[args.game]
UA = "poe2-stat-project/0.1" + (f" (contact: {args.contact})" if args.contact else "")
OUT = Path(args.out) / SUB / "raw_exchange"


def path_for(t):
    d = datetime.fromtimestamp(t, timezone.utc)
    return OUT / f"{d:%Y-%m}" / f"{d:%Y%m%d_%H}.json.gz"


class Failed(Exception):
    pass


def fetch(t):
    """Return (bytes, parsed). (None, None) means GGG has no data for this hour."""
    tries = waited = 0
    while True:
        try:
            req = urllib.request.Request(URL + str(t), headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            if b[:2] == b"\x1f\x8b":
                b = gzip.decompress(b)
            return b, json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, None
            if e.code == 429:                   # rate limited: wait it out, for up to 3 hours in total
                ra = e.headers.get("Retry-After") or ""
                wait = max(int(ra) if ra.isdigit() else 0, 60)
                waited += wait
                if waited > 3 * 3600:
                    raise Failed(f"still rate limited after {waited / 3600:.0f} hours")
                print(f"  rate limited, waiting {wait} s", flush=True)
                time.sleep(wait)
                continue
            why = f"HTTP {e.code}"
        except (urllib.error.URLError, OSError, ValueError) as e:
            why = type(e).__name__
        tries += 1
        if tries >= 5:
            raise Failed(why)
        time.sleep(5 * 2 ** tries)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(OUT).free / 1e9
    print(f"Saving to {OUT} ({free:.0f} GB free)")
    if free < 3:
        sys.exit("Less than 3 GB free here. Pick another drive with --out.")
    now = int(time.time()) // 3600 * 3600
    have = set()
    if args.db and (DATA / f"{args.game}.duckdb").exists():
        import duckdb
        have = {r[0] for r in duckdb.connect(str(DATA / f"{args.game}.duckdb"), read_only=True).execute("select name from files").fetchall()}
    todo = [t for t in range(FIRST, now, 3600) if path_for(t).name not in have and not path_for(t).exists()]
    print(f"{len(todo):,} hours to download, roughly {len(todo) * (args.delay + 0.5) / 3600:.1f} hours")
    n = size = bad = skipped = 0
    t0 = time.time()
    if args.limit:
        todo = todo[:args.limit]

    def job(t):
        try:
            return fetch(t)
        except Failed as e:
            return e
        finally:
            time.sleep(args.delay)

    def results():                              # hands back hours in order, a few hundred at a time
        with ThreadPoolExecutor(max(1, min(4, args.workers))) as pool:
            for i in range(0, len(todo), 200):
                yield from zip(todo[i:i + 200], pool.map(job, todo[i:i + 200]))

    for t, got in results():
        try:
            if isinstance(got, Failed):
                raise got
            b, j = got
            bad = 0
        except Failed as e:                     # leave it out; the next run tries it again
            bad += 1
            skipped += 1
            print(f"  skipped {datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d %H:00} ({e})", flush=True)
            if bad >= 5:
                sys.exit("Five hours in a row failed. Check the connection, then re-run to continue.")
            continue
        if j is None or j["next_change_id"] <= t:
            if t >= now - 6 * 3600:
                print("Reached the end of the published history.")
                break
            with open(OUT / "hours_without_data.txt", "a") as g:      # a hole in the middle: note it, move on
                g.write(f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d %H:00}\n")
            continue
        f = path_for(t)
        f.parent.mkdir(exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(b))
        os.replace(tmp, f)                      # a stopped run never leaves half a file
        n += 1
        size += f.stat().st_size
        if n % 100 == 0:
            left = (len(todo) - n) * (time.time() - t0) / n / 3600
            print(f"{n:,}/{len(todo):,}  up to {datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d %H:00}  "
                  f"{size / 1e6:.0f} MB  about {left:.1f} h left", flush=True)
        if args.limit and n >= args.limit:
            break
    print(f"Downloaded {n:,} files, {size / 1e6:.1f} MB this run.")
    if skipped:
        print(f"{skipped} hours were skipped. Re-run to fetch them.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Re-run to continue.")
