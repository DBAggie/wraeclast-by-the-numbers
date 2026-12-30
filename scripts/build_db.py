"""Load GGG's hourly trade files into a DuckDB database. Needs: pip install duckdb

Only files not loaded before are read, so re-run it after fetch_exchange.py to add new hours.
Kept: every market with at least one trade, in public leagues. The raw files stay untouched, so
anything left out here (private leagues, markets without trades) can still be recovered.

Usage:  python build_db.py [--game poe2] [--data C:/Dev/poe2-data] [--db PATH] [--max-seconds N]
"""
import argparse, time
from pathlib import Path
import duckdb
from games import DATA

ap = argparse.ArgumentParser()
ap.add_argument("--game", choices=["poe1", "poe2"], default="poe2")
ap.add_argument("--data", default=str(DATA))
ap.add_argument("--db", default="", help="default: poe1.duckdb or poe2.duckdb inside --data")
ap.add_argument("--max-seconds", type=int, default=0)
a = ap.parse_args()
raw = Path(a.data) / ("poe1" if a.game == "poe1" else "") / "raw_exchange"
db = Path(a.db) if a.db else Path(a.data) / f"{a.game}.duckdb"
t0 = time.time()
con = duckdb.connect(str(db))
con.execute("set TimeZone = 'UTC'")      # without this, hours follow the computer's own time zone
con.execute("""
create table if not exists files(name varchar primary key);
create table if not exists items(id integer, path varchar);
create table if not exists trades(
  hour timestamp,           -- UTC, start of the hour
  league varchar, hardcore boolean,
  a integer, b integer,     -- item ids of the two sides
  vol_a double, vol_b double,
  low_a double, low_b double, high_a double, high_b double);
""")
done = {r[0] for r in con.execute("select name from files").fetchall()}
todo = [f for f in sorted(raw.glob("*/*.json.gz")) if f.name not in done]
print(f"{len(done):,} files already loaded, {len(todo):,} to load")
M = "MAP(VARCHAR, DOUBLE)"
SPEC = ("{next_change_id: 'BIGINT', markets: 'STRUCT(league VARCHAR, market_pair VARCHAR[], volume_traded %s, "
        "lowest_ratio %s, highest_ratio %s)[]'}" % (M, M, M))
for i in range(0, len(todo), 250):
    if a.max_seconds and time.time() - t0 > a.max_seconds:
        print("Time limit reached. Run again to continue."); break
    part = [str(f) for f in todo[i:i + 250]]
    con.execute("begin")
    con.execute(f"""create or replace temp table t as
      with j as (select to_timestamp(next_change_id - 3600)::timestamp h, unnest(markets) m
                 from read_json(?, columns={SPEC}, format='auto', maximum_object_size=67108864)),
      k as (select h, m.league league, m.market_pair[1] a, m.market_pair[2] b, m.volume_traded v, m.lowest_ratio lo, m.highest_ratio hi from j)
      select h, league, a, b, v[a] va, v[b] vb, lo[a] la, lo[b] lb, hi[a] ha, hi[b] hb from k
      where v[a] > 0 and v[b] > 0 and not regexp_matches(league, '\\(PL\\d+\\)')""", [part])
    con.execute("""insert into items select (select coalesce(max(id), 0) from items) + row_number() over (order by path), path
      from (select distinct unnest([a, b]) path from t) where path not in (select path from items)""")
    con.execute("""insert into trades select h, regexp_replace(league, '^(HC|Hardcore) (.+)$', '\\2'), league like 'HC %' or league like 'Hardcore%',
      x.id, y.id, va, vb, la, lb, ha, hb from t join items x on x.path = t.a join items y on y.path = t.b order by h, league""")
    con.executemany("insert into files values (?)", [(Path(f).name,) for f in part])
    con.execute("commit")
    print(f"  {min(i + 250, len(todo)):,}/{len(todo):,}  {time.time() - t0:.0f} s", flush=True)
if a.game == "poe2":          # Early Access later became Standard, and GGG's feed sometimes answers with that name for its old hours. Nothing else traded then
    con.execute("update trades set league = 'Early Access' where hour < '2025-04-04' and league in ('Standard', 'Hardcore')")
n, h0, h1 = con.execute("select count(*), min(hour), max(hour) from trades").fetchone()
print(f"{n:,} market-hours with trades, {h0} to {h1}")
con.close()
