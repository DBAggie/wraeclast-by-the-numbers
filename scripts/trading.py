"""Did easier trading change anything we can measure? Compares every league with public trade data. Needs: pip install duckdb pandas numpy

Trading changed twice: the currency exchange (Path of Exile 1: 3.25; Path of Exile 2: from the start) and selling items while offline (3.27 and 0.3).
Items sold between players are not in any public feed, so this looks for effects on what we do have. Writes data/trading.json.
Usage:  python scripts/trading.py [--db1 C:/Dev/poe2-data/poe1.duckdb] [--db2 C:/Dev/poe2-data/poe2.duckdb]
"""
import argparse, csv, json
from datetime import date, timedelta
from pathlib import Path
import duckdb, numpy as np, pandas as pd
from games import GAMES, feed_leagues
ap = argparse.ArgumentParser(); ap.add_argument("--db1", default="C:/Dev/poe2-data/poe1.duckdb"); ap.add_argument("--db2", default="C:/Dev/poe2-data/poe2.duckdb"); A = ap.parse_args()
D = Path(__file__).resolve().parent.parent / "data"; FIRST, LAST = 8, 28          # days of a league that are compared, launch day is day 1
week5 = {(r["game"], r["league"]): float(r["week5_pct"]) for r in csv.DictReader(open(D / "compare_launches.csv", encoding="utf-8")) if r["week5_pct"]}
OFFLINE = {"poe1": "2025-10-31", "poe2": "2025-08-29"}; out = {}
for game, db in (("poe1", A.db1), ("poe2", A.db2)):
    G = GAMES[game]; F = D / G["dir"]; c = duckdb.connect(db, read_only=True); chaos = c.execute("select id from items where path = ?", [G["items"]["chaos"]]).fetchone()[0]
    avg = pd.read_csv(F / "players_daily.csv").set_index("date_utc")["average"]; hh = {}
    h = pd.read_csv(F / "players_hourly.csv"); h = h.set_index(pd.to_datetime(h.utc_time)).players.resample("1h").mean()
    if game == "poe1":
        x = pd.read_csv(F / "long_prices.csv", dtype={"league": str}); x = x[x["mode"] == "softcore"]; p = x.pivot_table(index=["league", "day"], columns="item", values="chaos"); p = np.log(p["hh"] / p["div"]).dropna()
        for v, s in p.groupby(level=0):
            s = s.droplevel(0); s = s[(s.index >= FIRST) & (s.index <= 56)].sort_index(); m = s.diff()[s.index.to_series().diff() == 1].dropna()
            if len(m) >= 30: hh[v] = round(100 * (np.exp((m - m.median()).abs().median()) - 1), 1)
    rows = []
    for v, feed, start, end in feed_leagues(G):
        if not v[0].isdigit(): continue                                        # events are short and run beside a league
        s0 = date.fromisoformat(start); a, b = s0 + timedelta(FIRST - 1), s0 + timedelta(LAST - 1); day = lambda d: str(d)
        q = c.execute("""with t as (select hour::date d, a i, vol_a v from trades where league = ? and not hardcore and hour::date between ? and ? union all select hour::date, b, vol_b from trades where league = ? and not hardcore and hour::date between ? and ?)
          select d, count(distinct i), sum(v) filter (i = ?) from t group by 1 order by 1""", [feed, a, b, feed, a, b, chaos]).fetchall()
        goods = c.execute("select count(distinct i) from (select a i from trades where league = ? and not hardcore and hour::date between ? and ? union all select b from trades where league = ? and not hardcore and hour::date between ? and ?)", [feed, a, b, feed, a, b]).fetchone()[0]
        per = [u / avg[str(d)] for d, _, u in q if str(d) in avg.index and avg[str(d)] > 0]
        g = h[(h.index >= pd.Timestamp(a)) & (h.index < pd.Timestamp(b) + pd.Timedelta(days=1))].dropna(); g = g.groupby(g.index.date).agg(["count", "min", "max"]); g = g[g["count"] >= 22]
        rows.append(dict(v=v, start=start, offline=start >= OFFLINE[game], days=len(q), goods=goods, chaos_per_player=round(float(np.median(per))) if per else None, quiet=round(100 * float((g["min"] / g["max"]).median())) if len(g) >= 7 else None, quiet_days=len(g), week5=week5.get((game, v)), headhunter=hh.get(v)))
    out[game] = rows; print(pd.DataFrame(rows).to_string())
(D / "trading.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
