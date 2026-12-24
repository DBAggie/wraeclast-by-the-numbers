"""Economy statistics from the trade database. Needs: pip install duckdb numpy

Writes to data/: economy_daily.csv, market_daily.csv, economy_summary.csv, players_vs_economy.csv, leagues.csv
Usage:  python analyze_economy.py [--db C:/Dev/poe2-data/poe2.duckdb]
"""
import argparse, csv, math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
import duckdb, numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("--db", default="C:/Dev/poe2-data/poe2.duckdb"); a = ap.parse_args()
OUT = Path(__file__).resolve().parent.parent / "data"
c = duckdb.connect(a.db, read_only=True)
CUR = "Metadata/Items/Currency/"
ITEMS = {"exalted": "CurrencyAddModToRare", "chaos": "CurrencyRerollRare", "annulment": "CurrencyRemoveMod",
         "whittling": "OmenOnChaosLowestLevelMod", "fracturing": "CurrencyFractureRare", "perfect_exalted": "CurrencyAddModToRare3",
         "perfect_chaos": "CurrencyRerollRare3", "light": "OmenOnAnnulRemoveAbyssMod", "hinekora": "CurrencyHinekorasLock", "mirror": "CurrencyDuplicate"}
ident = lambda s: c.execute("select id from items where path = ?", [CUR + s]).fetchone()[0]
D = ident("CurrencyModValues"); ID = {k: ident(v) for k, v in ITEMS.items()}; NAME = {v: k for k, v in ID.items()}
E, H = ID["exalted"], ID["chaos"]
# version, league in the feed, launch day, launch of the next one (0.1 carries on forever as the permanent league, so it is cut there)
LEAGUES = [("0.1", "Early Access", "2024-12-06", "2025-04-04"), ("0.2", "Dawn of the Hunt", "2025-04-04", ""), ("0.3", "Rise of the Abyssal", "2025-08-29", ""),
           ("0.4", "Fate of the Vaal", "2025-12-12", ""), ("0.5", "Runes of Aldur", "2026-05-29", ""), ("0.5.5", "Forbidden Rites", "2026-09-04", ""),
           ("1.0", "Conquerors of Wraeclast", "2026-12-11", "")]
START = {v: date.fromisoformat(s) for v, _, s, _ in LEAGUES}
last_full = c.execute("select max(hour)::date - 1 from trades").fetchone()[0]          # today is never complete
c.execute("create temp table lg(v varchar, league varchar, s date, e date)")
c.executemany("insert into lg values (?,?,?::date,nullif(?, '')::date)", LEAGUES)
c.execute(f"""create temp table t as select v, hardcore hc, hour::date d, a, b, sum(vol_a) va, sum(vol_b) vb
  from trades join lg using(league) where hour::date >= s and (e is null or hour::date < e) and hour::date <= date '{last_full}'
  and hour::date < (select max(hour)::date from trades x where x.league = trades.league and not x.hardcore)   -- a closing day is never complete
  group by all""")
# 1. Exalted and Chaos per Divine, from their direct market with the Divine Orb
c.execute(f"""create temp table rate as select v, hc, d, sum(case when i={E} then u end)/sum(case when i={E} then w end) ex, sum(case when i={H} then u end)/sum(case when i={H} then w end) ch
  from (select v,hc,d,a i,va u,vb w from t where b={D} union all select v,hc,d,b,vb,va from t where a={D}) where i in ({E},{H}) group by all""")
# 2. Every item priced from its trades against Divine, Exalted and Chaos, converted to Divines at that day's rates
c.execute(f"""create temp table leg as select v,hc,d,i,u, case q when {D} then w when {E} then w/ex else w/ch end dv from
  (select v,hc,d,a i,b q,va u,vb w from t where b in ({D},{E},{H}) union all select v,hc,d,b,a,vb,va from t where a in ({D},{E},{H})) join rate using(v,hc,d)""")
c.execute("create temp table price as select v,hc,d,i,sum(u) units,sum(dv) dv,sum(dv)/sum(u) p from leg where dv is not null group by all")
c.execute(f"""create or replace temp table price2 as select p.v,p.hc,p.d,p.i,units,dv, case when i={E} then 1/ex when i={H} then 1/ch else p end p from price p join rate using(v,hc,d)""")
# 3. Value of each market once: its Divine side if it has one, else Exalted, else Chaos, else the priced item
c.execute(f"""create temp table val as select t.v,t.hc,t.d,a,b, case when a={D} then va when b={D} then vb when a={E} then va/ex when b={E} then vb/ex
  when a={H} then va/ch when b={H} then vb/ch else coalesce(va*x.p, vb*y.p) end dv
  from t join rate using(v,hc,d) left join price2 x on (x.v,x.hc,x.d,x.i)=(t.v,t.hc,t.d,t.a) left join price2 y on (y.v,y.hc,y.d,y.i)=(t.v,t.hc,t.d,t.b)""")
tot = {(v, hc, d): (x, n) for v, hc, d, x, n in c.execute("select v,hc,d,sum(dv),count(*) from val group by all").fetchall() if x}
inv = {(v, hc, d, i): x for v, hc, d, i, x in c.execute(f"select v,hc,d,i,sum(dv) from (select v,hc,d,a i,dv from val union all select v,hc,d,b,dv from val) where i in ({','.join(map(str, [D, *ID.values()]))}) group by all").fetchall() if x}

MIN_DIV, MIN_UNITS = 20, {"mirror": 3, "hinekora": 3}
rows, series = [], defaultdict(dict)
for v, hc, d, i, units, dv, p in c.execute(f"select v,hc,d,i,units,dv,p from price2 where i in ({','.join(map(str, ID.values()))}) order by v,hc,i,d").fetchall():
    k = NAME[i]; ok = dv is not None and p is not None and dv >= MIN_DIV and units >= MIN_UNITS.get(k, 0); day = (d - START[v]).days
    if ok: series[v, hc, k][day] = p
    rows.append([v, "hardcore" if hc else "softcore", d, day, k, f"{p:.6g}" if p else "", f"{1/p:.6g}" if p else "", f"{units:.0f}", f"{dv:.1f}" if dv is not None else "", int(ok)])
def save(name, head, x):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(x)
save("economy_daily.csv", ["league", "mode", "date_utc", "day", "currency", "price_in_divines", "per_divine", "units_traded", "value_in_divines", "enough_trades"], rows)
save("market_daily.csv", ["league", "mode", "date_utc", "day", "total_value_in_divines", "markets_traded", "share_divine"] + [f"share_{k}" for k in ID],
     [[v, "hardcore" if hc else "softcore", d, (d - START[v]).days, f"{x:.0f}", n] + [f"{100*inv.get((v,hc,d,i),0)/x:.2f}" for i in [D, *ID.values()]] for (v, hc, d), (x, n) in sorted(tot.items())])
save("leagues.csv", ["league", "name", "mode", "first_trade_hour_utc", "last_trade_hour_utc"],
     [[v, n, "hardcore" if hc else "softcore", *c.execute("select min(hour), max(hour) from trades where league=? and hardcore=? and (?='' or hour < try_cast(nullif(?,'') as timestamp))", [n, hc, e, e]).fetchone()] for v, n, s, e in LEAGUES for hc in (False, True)])

# 4. Volatility: standard deviation of daily log changes, days 7 to 60, needs at least 40 changes
def vol(s, lo=7, hi=60, need=40):
    ch = [math.log(s[i] / s[i - 1]) for i in range(lo + 1, hi + 1) if i in s and i - 1 in s]
    return (100 * float(np.std(ch, ddof=1)) if len(ch) >= need else None)
summ = []
for v, *_ in LEAGUES:
    for hc in (False, True):
        T = {(d - START[v]).days: x for (vv, h, d), (x, n) in tot.items() if vv == v and h == hc}
        week = lambda a0: (sum(T[i] for i in range(a0, a0 + 7)) / 7) if all(i in T for i in range(a0, a0 + 7)) else None
        for k in ID:
            s = series.get((v, hc, k), {}); f = lambda q: f"{(1/s[q] if k in ('exalted','chaos') else s[q]):.5g}" if q in s else ""
            vv = vol(s); sh = [100 * inv.get((v, hc, START[v] + timedelta(i), ID[k]), 0) / T[i] for i in range(4, 39) if i in T]
            summ.append([v, "hardcore" if hc else "softcore", k, f(7), f(14), f(32), f(60), f"{vv:.2f}" if vv else "", f"{sum(sh)/len(sh):.2f}" if sh else "", len(s), f"{week(4):.0f}" if week(4) else "", f"{week(32):.0f}" if week(32) else ""])
save("economy_summary.csv", ["league", "mode", "currency", "day7", "day14", "day32", "day60", "volatility_pct_days7_60", "avg_share_pct_days4_38", "days_with_price", "market_value_per_day_days4_10", "market_value_per_day_days32_38"], summ)

# 5. Players and economy: correlation of daily log changes with the weekday pattern removed
pl = {date.fromisoformat(r["date_utc"]): float(r["average"]) for r in csv.DictReader(open(OUT / "players_daily.csv")) if r["average"]}
rng = np.random.default_rng(20261223)
def changes(s, v, lo=4, hi=90):
    x = {i: math.log(s[i] / s[i - 1]) for i in range(lo + 1, hi + 1) if s.get(i) and s.get(i - 1)}
    m = defaultdict(list)
    for i, q in x.items(): m[i % 7].append(q)
    return {i: q - sum(m[i % 7]) / len(m[i % 7]) for i, q in x.items()}
def corr(p, q): return float(np.corrcoef(p, q)[0, 1])
def boot(pairs, n=2000, block=7):               # moving blocks of 7 days inside each league
    blocks = [seg[i:i + block] for seg in pairs for i in range(max(1, len(seg) - block + 1))]; size = sum(map(len, pairs)); out = []
    for _ in range(n):
        z, m = [], 0
        while m < size: b = blocks[rng.integers(len(blocks))]; z.append(b); m += len(b)
        z = np.concatenate(z)[:size]; out.append(corr(z[:, 0], z[:, 1]))
    return np.percentile(out, [2.5, 97.5])
res, pool = [], defaultdict(list)
CUT = {"0.5": 97}                                # after this day Steam counts Forbidden Rites players too
for v, *_ in LEAGUES:
    hi = min(90, CUT.get(v, 999), max((d - START[v]).days for (vv, h, d) in tot if vv == v))
    if hi < 40: continue
    P = {i: pl.get(START[v] + timedelta(i)) for i in range(0, hi + 1)}
    V = defaultdict(float)
    for (vv, h, d), (x, n) in tot.items():
        if vv == v or (v == "0.5.5" and vv == "0.5"): V[(d - START[v]).days] += x     # both leagues, softcore and hardcore, like Steam
    dp = changes(P, v, hi=hi)
    for name, s in (("trade volume", V), ("exalted per divine", {i: 1 / q for i, q in series[v, False, "exalted"].items()}), ("mirror price", series[v, False, "mirror"])):
        dq = changes(s, v, hi=hi)
        for lag in range(-3, 4):                 # lag > 0: the economy moves that many days after players
            z = [(dp[i], dq[i + lag]) for i in sorted(dp) if i + lag in dq]
            if len(z) < 30: continue
            z = np.array(z); pool[name, lag].append((z - z.mean(0)) / z.std(0))
            if lag == 0: lo, up = boot([z]); res.append([v, name, lag, len(z), f"{corr(z[:,0], z[:,1]):.3f}", f"{lo:.3f}", f"{up:.3f}"])
for (name, lag), z in sorted(pool.items()):
    lo, up = boot(z); y = np.concatenate(z); res.append(["all", name, lag, len(y), f"{corr(y[:,0], y[:,1]):.3f}", f"{lo:.3f}", f"{up:.3f}"])
save("players_vs_economy.csv", ["league", "measure", "lag_days", "days_used", "correlation", "low95", "high95"], res)
print(f"Done. Last full day: {last_full}. {len(rows):,} price rows, {len(tot):,} market days.")
