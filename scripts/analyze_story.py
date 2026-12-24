"""The questions the site answers, turned into numbers. Needs: pip install duckdb numpy pandas

Run after build_db.py, retention.py and analyze_economy.py. Writes data/story.json and, for reviewers,
opening_weekend.csv, event_impact.csv, volatility_by_phase.csv, timing.csv, outliers.csv and projections.csv in data/.
Usage:  python analyze_story.py [--db C:/Dev/poe2-data/poe2.duckdb]
"""
import argparse, json
from datetime import date, datetime, timedelta
from pathlib import Path
import duckdb, numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--db", default="C:/Dev/poe2-data/poe2.duckdb"); a = ap.parse_args()
ROOT = Path(__file__).resolve().parent.parent; D = ROOT / "data"
# version, launch day, last full day of player counts that belong to it (0.5 stops where Forbidden Rites starts)
L = [("0.1", "2024-12-06", 118), ("0.2", "2025-04-04", 144), ("0.3", "2025-08-29", 100), ("0.4", "2025-12-12", 163),
     ("0.5", "2026-05-29", 97), ("0.5.5", "2026-09-04", 93), ("1.0", "2026-12-11", 999)]
S = {v: date.fromisoformat(s) for v, s, _ in L}; V = list(S); OLD = V[:-1]
pct = lambda x: round(100 * (float(np.exp(x)) - 1), 1)
out = {}

# ---------- players ----------
from retention import avg                                   # daily averages, with Dec 7, 2024 estimated
last = max(avg)
A = {v: np.array([avg.get(S[v] + timedelta(i), np.nan) for i in range(min(n, (last - S[v]).days) + 1)]) for v, _, n in L}
def full(x): return float(np.mean(x)) if len(x) and np.isfinite(x).all() else None
def week(v, i): return full(A[v][i:i + 7]) if i + 7 <= len(A[v]) else None      # seven days starting on day i
def below(v, base):                                         # day in the middle of the first 7-day average at or below base
    for i in range(1, len(A[v]) - 6):
        w = week(v, i)
        if w and w <= base: return i + 3
P = {}
for v in V:
    x = A[v]; op, w1, st = full(x[1:4]), week(v, 1), week(v, 4)
    P[v] = dict(days=[None if np.isnan(q) else round(q) for q in x[:4]], open=round(op), week=round(w1), settled=round(st),
                sun_mon=round(100 * (x[3] / x[2] - 1)), half_open=below(v, op / 2), half_week=below(v, w1 / 2), half_settled=below(v, st / 2), quarter=below(v, op / 4),
                weeks=[round(q) if (q := week(v, 1 + 7 * k)) else None for k in range(16)],
                hours68=round(np.nansum(x[1:69]) * 24 / 1e6 * 68 / np.isfinite(x[1:69]).sum(), 1) if len(x) > 68 else None)
out["players"] = P
d0 = date(2024, 12, 7)
out["daily"] = dict(start=str(d0), avg=[round(avg[d]) if (d := d0 + timedelta(i)) in avg else None for i in range((last - d0).days + 1)])
pd.DataFrame([dict(league=v, friday_partial=p["days"][0], saturday=p["days"][1], sunday=p["days"][2], monday=p["days"][3], opening_weekend=p["open"], first_full_week=p["week"],
              first_week_from_tuesday=p["settled"], day_below_half_of_weekend=p["half_open"], day_below_half_of_week=p["half_week"], day_below_half_from_tuesday=p["half_settled"], player_hours_68_days_millions=p["hours68"]) for v, p in P.items()]).to_csv(D / "opening_weekend.csv", index=False)

# ---------- hourly prices ----------
CUR = "Metadata/Items/Currency/"
IT = {"ex": "CurrencyAddModToRare", "ch": "CurrencyRerollRare", "ann": "CurrencyRemoveMod", "whi": "OmenOnChaosLowestLevelMod", "fra": "CurrencyFractureRare",
      "pex": "CurrencyAddModToRare3", "pch": "CurrencyRerollRare3", "lig": "OmenOnAnnulRemoveAbyssMod", "hin": "CurrencyHinekorasLock", "mir": "CurrencyDuplicate"}
LONG = {"exalted": "ex", "chaos": "ch", "annulment": "ann", "whittling": "whi", "fracturing": "fra", "perfect_exalted": "pex", "perfect_chaos": "pch", "light": "lig", "hinekora": "hin", "mirror": "mir"}
FEED = {"0.1": "Early Access", "0.2": "Dawn of the Hunt", "0.3": "Rise of the Abyssal", "0.4": "Fate of the Vaal", "0.5": "Runes of Aldur", "0.5.5": "Forbidden Rites", "1.0": "Conquerors of Wraeclast"}
c = duckdb.connect(a.db, read_only=True)
idn = lambda s: c.execute("select id from items where path = ?", [CUR + s]).fetchone()[0]
DV = idn("CurrencyModValues"); ID = {k: idn(q) for k, q in IT.items()}; E, H = ID["ex"], ID["ch"]; IDS = ",".join(map(str, ID.values()))
c.execute("create temp table lg(v varchar, league varchar, s timestamp, e timestamp)")
c.executemany("insert into lg values (?,?,?::timestamp,?::timestamp)", [(v, FEED[v], str(S[v]), "2025-04-04" if v == "0.1" else "2100-01-01") for v in V])
c.execute("create temp table t as select v, hardcore hc, hour h, datediff('day', s, hour) d, a, b, vol_a va, vol_b vb from trades join lg using(league) where hour >= s and hour < e")
c.execute(f"""create temp table r0 as select v,hc,h,d, sum(case when i={E} then u end)/sum(case when i={E} then w end) ex, sum(case when i={H} then u end)/sum(case when i={H} then w end) ch
  from (select v,hc,h,d,a i,va u,vb w from t where b={DV} union all select v,hc,h,d,b,vb,va from t where a={DV}) where i in ({E},{H}) group by all""")
c.execute("create temp table r as select v,hc,h, last_value(ex ignore nulls) over w ex, last_value(ch ignore nulls) over w ch from r0 window w as (partition by v,hc order by h)")
hp = c.execute(f"""with leg as (select v,hc,h,d,i,u, case q when {DV} then w when {E} then w/ex else w/ch end dv from
    (select v,hc,h,d,a i,b q,va u,vb w from t where b in ({DV},{E},{H}) and a in ({IDS}) union all select v,hc,h,d,b,a,vb,va from t where a in ({DV},{E},{H}) and b in ({IDS})) join r using(v,hc,h)
    where i not in ({E},{H}) or q = {DV})
  select v,hc,h,d,i, sum(dv)/sum(u) p, sum(dv) dv from leg where dv > 0 group by all having sum(dv) >= 1""").df()
gap = c.execute(f"""select r0.v, r0.hc, r0.d, abs(x.cpe * r0.ex / r0.ch - 1) * 100 gap from r0 join
  (select v,hc,h, sum(case when a={H} then va else vb end)/sum(case when a={H} then vb else va end) cpe from t where (a={H} and b={E}) or (a={E} and b={H}) group by all) x using(v,hc,h) where r0.ex > 0 and r0.ch > 0""").df()
pairs = c.execute("select v,hc,d,count(distinct (a,b)) n from t group by all").df()
eco = pd.read_csv(D / "economy_daily.csv", dtype={"league": str}); eco = eco[eco.enough_trades == 1]; eco["c"] = eco.currency.map(LONG); eco["m"] = eco["mode"].str[0]
mk = pd.read_csv(D / "market_daily.csv", dtype={"league": str}); mk["m"] = mk["mode"].str[0]
end = eco.groupby("league").day.max().to_dict()
hp["c"] = hp.i.map({q: k for k, q in ID.items()}); hp["m"] = np.where(hp.hc, "h", "s"); hp = hp[(hp.d >= 1) & (hp.d <= hp.v.map(end))]
gap["m"] = np.where(gap.hc, "h", "s"); pairs["m"] = np.where(pairs.hc, "h", "s")

# 1. Swing: how far apart a day's high and low hours are (90th vs 10th percentile). Needs 12 priced hours.
g = hp.groupby(["v", "m", "c", "d"]).p
sw = pd.DataFrame(dict(n=g.size(), lo=g.quantile(.1), hi=g.quantile(.9))).reset_index(); sw = sw[sw.n >= 12]; sw["sw"] = 100 * (sw.hi / sw.lo - 1)
PH = [("Day 1", 1, 1), ("Day 2", 2, 2), ("Day 3", 3, 3), ("Days 4 to 7", 4, 7), ("Week 2", 8, 14), ("Later", 15, 999)]
swing, rows = {}, []
for (v, m, k), q in sw.groupby(["v", "m", "c"]):
    r = [round(float(z.median()), 1) if len(z := q[(q.d >= lo) & (q.d <= hi)].sw) >= (hi - lo + 1 if hi < 99 else 7) * .5 else None for _, lo, hi in PH]
    swing.setdefault(m, {}).setdefault(k, {})[v] = r; rows.append([v, m, k, *r])
out["swing"] = swing; pd.DataFrame(rows, columns=["league", "mode", "currency"] + [p[0] for p in PH]).to_csv(D / "volatility_by_phase.csv", index=False)

# 2. Timing: how a price in Divines changed from one part of a league to a later part, in finished leagues
Q = {(v, m, k): np.log(x.set_index("day").price_in_divines) for (v, m, k), x in eco.groupby(["league", "m", "c"])}
T = {(v, m): np.log(x.set_index("day").total_value_in_divines) for (v, m), x in mk.groupby(["league", "m"])}
def mid(s, lo, hi):
    x = s[(s.index >= lo) & (s.index <= hi)]; return float(x.mean()) if len(x) >= (hi - lo + 1) / 2 else np.nan
WIN = [("Days 1 to 3", 1, 3), ("Days 4 to 7", 4, 7), ("Week 2", 8, 14), ("Days 15 to 30", 15, 30), ("Days 46 to 60", 46, 60)]
timing, rows = {}, []
for m in "sh":
    for k in IT:
        for n, lo, hi in WIN[:-1]:
            ch = {v: mid(Q[v, m, k], *WIN[-1][1:]) - mid(Q[v, m, k], lo, hi) for v in OLD if (v, m, k) in Q}; ch = {v: q for v, q in ch.items() if not np.isnan(q)}
            r = dict(x=round(float(np.exp(np.median(list(ch.values())))), 2), lo=round(float(np.exp(min(ch.values()))), 2), hi=round(float(np.exp(max(ch.values()))), 2), up=sum(q > 0 for q in ch.values()), n=len(ch)) if len(ch) >= 3 else None
            timing.setdefault(m, {}).setdefault(k, []).append(r)
            if r: rows.append([m, k, n, *r.values(), json.dumps({v: round(float(np.exp(q)), 2) for v, q in ch.items()})])
out["timing"] = timing; pd.DataFrame(rows, columns=["mode", "currency", "bought", "median_multiple_by_days_46_60", "lowest", "highest", "leagues_up", "leagues", "each_league"]).to_csv(D / "timing.csv", index=False)

# 3. Health checks, days 15 to 60 (1.0 has not got there yet)
health = {}
for v in V:
    for m in "sh":
        lo, hi = (15, 60) if v != "1.0" else (4, 12); f = lambda x: x[(x.v == v) & (x.m == m) & (x.d >= lo) & (x.d <= hi)]
        n = hi - lo + 1; q = f(hp); s1 = f(sw)
        health.setdefault(m, {})[v] = dict(tradable=round(100 * len(q[q.c.isin(["ex", "ch", "ann", "mir"])]) / (4 * 24 * n)), swing=round(float(s1[s1.c.isin(["ex", "ch", "ann"])].sw.median()), 1) if len(s1) else None,
            gap=round(float(f(gap).gap.median()), 1), markets=round(float(f(pairs).n.median())))
out["health"] = health

# 4. Events. Prices: average of 3 days after against 3 days before, ranked against the same measure at a similar age in every league.
ev = pd.read_csv(D / "events.csv", dtype={"league": str})
def jump(s, d, k=3):
    x, y = s.reindex(range(d - k, d)).dropna(), s.reindex(range(d + 1, d + k + 1)).dropna()
    return float(y.mean() - x.mean()) if len(x) >= 2 and len(y) >= 2 else np.nan
def rank(series, v, d, own=5):
    z = jump(series[v], d); ref = np.array([q for u in series for i in range(max(7, d - 10), d + 11) if not (u == v and abs(i - d) <= own) and not np.isnan(q := jump(series[u], i))])
    if np.isnan(z) or len(ref) < 30: return None
    md = float(np.median(ref)); return [pct(z), pct(md), round(100 * float(np.mean(np.abs(ref - md) < abs(z - md))))]
# Players: 7 days after against 7 days before, next to the other leagues at the same age (within 3 days)
def pjump(v, d):
    x, y = A[v][max(0, d - 7):d], A[v][d + 1:d + 8]
    return float(np.log(np.mean(y) / np.mean(x))) if d - 7 >= 1 and len(y) == 7 and np.isfinite(np.r_[x, y]).all() else np.nan
def prank(v, d):
    z = pjump(v, d); ref = np.array([q for u in OLD if u != v for i in range(max(8, d - 3), d + 4) if not np.isnan(q := pjump(u, i))])
    if np.isnan(z) or len(ref) < 5: return None
    return [pct(z), pct(np.median(ref)), pct(ref.min()), pct(ref.max())]
KEY = [("temporalis", "2025-01-02 22:26"), ("p011", "2025-01-16 20:00"), ("ritual02", "2025-04-08 04:04"), ("p020g", "2025-05-01 03:28"), ("p021", "2025-06-05 23:32"), ("poe326", "2025-06-13 20:00"),
       ("poe327", "2025-10-31 19:00"), ("temple_up", "2025-12-22 05:17"), ("holten", "2025-12-30 08:05"), ("temple_nerf", "2026-01-03 01:11"), ("poe328", "2026-03-06 19:00"), ("ritual05", "2026-06-02 07:52"), ("lock", "2026-06-06 00:39"),
       ("p052", "2026-06-11 22:28"), ("poe329", "2026-07-24 20:00"), ("trial", "2026-09-07 00:45"), ("reveal", "2026-11-06 20:30"), ("poe330", "2026-11-13 20:00")]
events, rows = {}, []
for key, when in KEY:
    r = ev[ev.time_utc == when].iloc[0]; v = r.league; d = (datetime.fromisoformat(when).date() - S[v]).days
    e = dict(v=v, d=d, date=when[:10], title=r.title, src=r.source, players=prank(v, d), s={}, h={})
    for m in "sh":
        for k in IT:
            ser = {u: Q[u, m, k] for u in V if (u, m, k) in Q}
            if v in ser and (q := rank(ser, v, d)): e[m][k] = q
        if (q := rank({u: T[u, m] for u in V if (u, m) in T}, v, d)): e[m]["vol"] = q
        for k, q in e[m].items(): rows.append([key, v, d, when, r.title, m, k, *q])
    e["n"] = {m: [sum(q[2] >= 95 for k, q in e[m].items() if k != "vol"), sum(k != "vol" for k in e[m])] for m in "sh"}
    if e["players"]: rows.append([key, v, d, when, r.title, "all", "players", e["players"][0], e["players"][1], ""])
    events[key] = e
out["events"] = events; pd.DataFrame(rows, columns=["event", "league", "day", "time_utc", "title", "mode", "measure", "change_pct", "usual_change_pct", "bigger_than_pct_of_similar_periods"]).to_csv(D / "event_impact.csv", index=False)

# 5. Outliers. Players: a day's change next to the other leagues' change on the same league day (same weekday). Prices: 3-day change against that currency's usual 3-day change.
op, rows = [], []
for v in V:
    for i in range(5, len(A[v])):
        o = [q for u in V if u != v and i < len(A[u]) and np.isfinite(q := np.log(A[u][i] / A[u][i - 1]))]; q = np.log(A[v][i] / A[v][i - 1])
        if len(o) >= 2 and np.isfinite(q): op.append([float(q - np.median(o)), v, i, float(q)])
mad = lambda x: 1.4826 * float(np.median(np.abs(np.array(x) - np.median(x))))
sc = mad([q[0] for q in op]); pk = []
for q in sorted(op, key=lambda q: -abs(q[0])):
    if abs(q[0]) / sc >= 4 and all(not (q[1] == z["v"] and abs(q[2] - z["d"]) <= 3) for z in pk):
        pk.append(dict(v=q[1], d=q[2], date=str(S[q[1]] + timedelta(q[2])), ch=pct(q[3]), usual=pct(q[3] - q[0]), z=round(q[0] / sc, 1)))
out["out_players"] = pk; oc = []
for k in IT:
    w = [(float(s[i] - s[i - 3]), v, i) for v in V if (s := Q.get((v, "s", k))) is not None for i in s.index if i >= 8 and i - 3 in s.index]
    md, sc = float(np.median([q[0] for q in w])), mad([q[0] for q in w]); seen = []
    for q in sorted(w, key=lambda q: -abs(q[0] - md)):
        if all(not (q[1] == z[1] and abs(q[2] - z[2]) <= 6) for z in seen):
            seen.append(q); oc.append(dict(c=k, v=q[1], d=q[2], frm=str(S[q[1]] + timedelta(q[2] - 3)), to=str(S[q[1]] + timedelta(q[2])), ch=pct(q[0]), z=round((q[0] - md) / sc, 1)))
        if len(seen) == 4: break
out["out_prices"] = sorted(oc, key=lambda q: -abs(q["z"]))
pd.concat([pd.DataFrame(pk).assign(kind="players"), pd.DataFrame(oc).assign(kind="price")]).to_csv(D / "outliers.csv", index=False)

# 6. Projections: how past leagues went on from the same age as 1.0 today. Tested by hiding each past league in turn.
n0 = len(A["1.0"]) - 1; proj, rows = {}, []
def outlook(f, base, back):
    R = {v: f(v) for v in OLD}; R = {v: q for v, q in R.items() if q is not None and np.isfinite(q)}
    miss = {v: round(100 * (float(np.exp(abs(np.log(np.median([q for u, q in R.items() if u != v]) / R[v])))) - 1)) for v in R}; x = list(R.values())
    return dict(mid=back(base * np.median(x)), lo=back(base * min(x)), hi=back(base * max(x)), miss=round(float(np.median(list(miss.values())))), worst=max(miss.values()), n=len(x), each={v: back(base * q) for v, q in R.items()})
recent = lambda v: float(np.nanmean(A[v][n0 - 6:n0 + 1])); r0 = lambda x: round(float(x))
proj["players"] = {k: outlook(lambda v: (float(np.nanmean(A[v][1 + 7 * (k - 1):8 + 7 * (k - 1)])) if np.isfinite(A[v][1 + 7 * (k - 1):8 + 7 * (k - 1)]).sum() >= 4 else np.nan) / recent(v), recent("1.0"), r0) for k in (3, 4, 6, 8, 10)}
e1 = end["1.0"]
for k in ("ex", "ch", "mir"):
    now = mid(Q["1.0", "s", k], e1 - 2, e1); bk = (lambda x: round(1 / float(x), 1)) if k in ("ex", "ch") else r0
    proj[k] = {str(t): outlook(lambda v: float(np.exp(mid(Q[v, "s", k], t - 2, t + 2) - mid(Q[v, "s", k], e1 - 2, e1))), float(np.exp(now)), bk) for t in (30, 58)}; proj[k]["now"] = bk(np.exp(now))
proj["asof"] = str(last); proj["day"] = n0; proj["recent"] = r0(recent("1.0")); out["proj"] = proj
pd.DataFrame([[m, t, q["mid"], q["lo"], q["hi"], q["miss"], q["worst"], q["n"]] for m in ("players", "ex", "ch", "mir") for t, q in proj[m].items() if isinstance(q, dict)],
             columns=["measure", "week_or_day", "middle", "lowest", "highest", "typical_miss_pct", "worst_miss_pct", "leagues"]).to_csv(D / "projections.csv", index=False)
f = D / "story.json"; f.write_text(json.dumps(out, separators=(",", ":"), default=lambda x: x.item()), encoding="utf-8")
print(f"{f} written, {f.stat().st_size / 1000:.0f} KB")
