"""Do prices follow the days of the week? The Mirror of Kalandra's daily change by weekday, for both games. Needs: pip install numpy pandas

A day's change is its average price against the day before, in percent, from day 14 on, once prices have calmed down. Each league counts once.
The most extreme 2% of days at each end are pulled in to the edge of the rest, so one odd day can't set a league's figure. Days are UTC.
Leagues need 30 daily changes. Luck: every league's weekdays are rotated at random 20,000 times, and we count how often any run of four days
in a row stands out as much as the real one. Run after analyze_economy.py (both games) and analyze_long.py. Writes data/weekday.json and data/weekday.csv.
Usage:  python weekday.py
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
from games import POE1
D = Path(__file__).resolve().parent.parent / "data"

def change(x, col):
    """Average daily change in percent for Monday to Sunday, or None if the league is too short."""
    x = x[x.day >= 14].sort_values("day"); r = np.log(x[col].astype(float)).diff()[x.day.diff() == 1]
    if len(r) < 30: return None
    r = r.clip(*r.quantile([.02, .98])); w = pd.to_datetime(x.date_utc).dt.dayofweek
    m = r.groupby(w).mean().reindex(range(7)); return None if m.isna().any() else 100 * m.to_numpy()
def trades(path):
    e = pd.read_csv(path, dtype={"league": str}); e = e[(e["mode"] == "softcore") & (e.enough_trades == 1) & (e.currency == "mirror")]
    return {v: change(x, "price_in_divines") for v, x in e.groupby("league", sort=False)}
def listings():
    order = [q[0] for q in POE1["leagues"]]; t = pd.read_csv(D / "poe1" / "long_prices.csv", dtype={"league": str}); t = t[(t["mode"] == "softcore") & (t.item == "mir") & (t.source == "poe.ninja")]
    return {v: change(t[t.league == v], "chaos") for v in order[:order.index("3.25")] if (t.league == v).any()}
gap = lambda m: m[..., :4].mean(-1) - m[..., 4:].mean(-1)                 # Monday to Thursday against Friday to Sunday
def luck(M, n=20000, rng=np.random.default_rng(1)):
    best = lambda q: max(abs(gap(np.roll(q, -k, axis=-1))) for k in range(7)) if q.ndim == 1 else np.max([abs(gap(np.roll(q, -k, axis=-1))) for k in range(7)], axis=0)
    i = (np.arange(7) + rng.integers(0, 7, (n, len(M), 1))) % 7; z = M[np.arange(len(M))[None, :, None], i].mean(1)
    return float((best(z) >= best(M.mean(0))).mean())
out, rows = {}, []
for k, s in (("poe1", trades(D / "poe1" / "economy_daily.csv")), ("poe1_old", listings()), ("poe2", trades(D / "economy_daily.csv"))):
    s = {v: m for v, m in s.items() if m is not None}; M = np.array(list(s.values())); g = gap(M)
    out[k] = dict(leagues=list(s), n=len(s), more=int((g > 0).sum()), days=[round(float(x), 2) for x in np.median(M, 0)], week=round(float(np.median(M[:, :4].mean(1))), 2), end=round(float(np.median(M[:, 4:].mean(1))), 2), gap=round(float(np.median(g)), 2), luck=luck(M))
    rows += [[k, v, *(round(float(x), 2) for x in m), round(float(q), 2)] for (v, m), q in zip(s.items(), g)]
(D / "weekday.json").write_text(json.dumps(out), encoding="utf-8")
pd.DataFrame(rows, columns=["group", "league", "mon", "tue", "wed", "thu", "fri", "sat", "sun", "mon_thu_minus_fri_sun"]).to_csv(D / "weekday.csv", index=False)
for k, q in out.items(): print(k, q)
