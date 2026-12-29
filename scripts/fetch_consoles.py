"""PlayStation and Xbox trades of Path of Exile 1, next to PC. GGG's feed has a separate file per platform. We read every fourth hour of days 1 to 35 of each league.

Writes data/poe1/consoles.csv: Divine Orbs traded and the number of markets, by platform, for the same hours.
Usage:  python fetch_consoles.py [--db C:/Dev/poe2-data/poe1/poe1.duckdb]      needs: pip install duckdb. Leagues already in the file are kept once their 35 days are over.
"""
import csv, json, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import duckdb
from games import GAMES, feed_leagues
db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else "C:/Dev/poe2-data/poe1/poe1.duckdb"
F = Path(__file__).resolve().parent.parent / "data" / "poe1" / "consoles.csv"; HEAD = ["league", "day", "hour_utc", "platform", "divines_traded", "markets"]
DV = "Metadata/Items/Currency/CurrencyModValues"; now = datetime.now(timezone.utc)
old = list(csv.DictReader(open(F, encoding="utf-8"))) if F.exists() else []; done = {r["league"] for r in old if int(r["day"]) == 35}
def one(j):
    v, lg, day, t, p = j
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://web.poecdn.com/api/currency-exchange/{p}/{int(t.timestamp())}", headers={"User-Agent": "wraeclast-by-the-numbers"}), timeout=60) as r: m = [x for x in json.load(r)["markets"] if x["league"] == lg]
            time.sleep(.1); return [v, day, f"{t:%Y-%m-%d %H:00}", p, sum(x["volume_traded"].get(DV, 0) for x in m), len(m)]
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(60 if e.code == 429 else 5)
        except OSError: time.sleep(5)
    raise SystemExit("The feed does not answer. Run again later.")
LG = [q for q in feed_leagues(GAMES["poe1"]) if q[0].startswith("3.") and q[0] not in done]
jobs = [(v, lg, d, t, p) for v, lg, s, _ in LG for d in range(1, 36) for h in range(0, 24, 4) for t in [datetime.fromisoformat(s).replace(tzinfo=timezone.utc) + timedelta(days=d, hours=h)] if t < now - timedelta(hours=3) for p in ("xbox", "sony")]
with ThreadPoolExecutor(3) as ex: new = [r for r in ex.map(one, jobs) if r]
c = duckdb.connect(db, read_only=True); did = c.execute("select id from items where path=?", [DV]).fetchone()[0]; seen = sorted({(r[0], r[1], r[2]) for r in new}); name = {v: lg for v, lg, _, _ in LG}; pc = []
for v, lg in name.items():
    q = {f"{h:%Y-%m-%d %H:00}": (x, n) for h, x, n in c.execute(f"select hour, sum(case when a={did} then vol_a when b={did} then vol_b else 0 end), count(*) from trades where league=? and not hardcore group by 1", [lg]).fetchall()}
    pc += [[v, d, h, "pc", int(q[h][0]), q[h][1]] for w, d, h in seen if w == v and h in q]
rows = [[r[k] for k in HEAD] for r in old if r["league"] in done] + sorted(new + pc, key=lambda r: ([q[0] for q in LG].index(r[0]), r[1], r[2], r[3]))
with open(F, "w", newline="", encoding="utf-8") as f: w = csv.writer(f, lineterminator="\n"); w.writerow(HEAD); w.writerows(rows)
print(len(jobs), "asked,", len(rows), "rows")
