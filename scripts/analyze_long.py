"""Ten years of Path of Exile 1 prices in Chaos Orbs, 2.4 (2016) to today. Needs: pip install numpy pandas

Leagues before 3.25 use poe.ninja's daily prices from public listings (CC BY-SA 3.0, https://poe.ninja/poe1/data).
From 3.25 on they come from GGG's trade feed, through data/poe1/economy_daily.csv. Chaos is the unit because the main currency for
big purchases changed: Exalted Orbs until 3.18, Divine Orbs since 3.19. Listings carry no volume, so older leagues have no trade value.
Run after fetch_ninja.py and analyze_economy.py --game poe1. Writes data/poe1/long_prices.csv, long_events.csv and long.json.
Usage:  python analyze_long.py [--data C:/Dev/poe2-data]
"""
import argparse, json, zipfile
from datetime import date, timedelta
from pathlib import Path
import numpy as np, pandas as pd
from games import DATA, POE1, ROOT

ap = argparse.ArgumentParser(); ap.add_argument("--data", default=str(DATA)); a, _ = ap.parse_known_args()
D = ROOT / "data" / "poe1"; RAW = Path(a.data) / "poe1" / "raw_ninja"
NAMES = {"Divine Orb": "div", "Exalted Orb": "ex", "Orb of Annulment": "ann", "Fracturing Orb": "fra", "Valdo's Puzzle Box": "val", "Mirror Shard": "msh", "The Apothecary": "apo", "Hinekora's Lock": "hin",
         "House of Mirrors": "hou", "Mirror of Kalandra": "mir", "Headhunter": "hh"}
L = POE1["leagues"]; first = [v for v, *_ in L].index("3.25"); rows = []
for v, name, _, s, e, _ in L[[v for v, *_ in L].index("2.4"):]:
    z = zipfile.ZipFile(RAW / f"{name}.zip") if (RAW / f"{name}.zip").exists() else None
    if z is None: continue
    old = [q[0] for q in L].index(v) < first
    for m, pre in (("softcore", ""), ("hardcore", "Hardcore ")):
        f = {k: next((n for n in z.namelist() if n.split("/")[-1] == f"{pre}{name}.{k}.csv"), None) for k in ("currency", "items")}
        x = pd.DataFrame()
        if f["currency"]:
            q = pd.read_csv(z.open(f["currency"]), sep=";"); q = q[(q.Pay == "Chaos Orb") & q.Get.isin(NAMES)]; x = q[["Date", "Get", "Value", "Confidence"]].rename(columns={"Get": "Name"})
        if f["items"]:
            q = pd.read_csv(z.open(f["items"]), sep=";", usecols=["Date", "Type", "Name", "Links", "Value", "Confidence"], low_memory=False)
            q = q[q.Name.isin(NAMES) & ~q.Name.isin(x.Name.unique() if len(x) else []) & q.Type.astype(str).str.contains("Card|Accessor|Currency", regex=True)]; x = pd.concat([x, q[["Date", "Name", "Value", "Confidence"]]])
        x = x[x.Confidence.isin(["High", "Medium"])].copy(); x["Value"] = pd.to_numeric(x.Value, errors="coerce"); x["Date"] = pd.to_datetime(x.Date, format="%Y-%m-%d", errors="coerce"); x = x.dropna(subset=["Date", "Value"])
        if not old: x = x[x.Name == "Headhunter"]                                       # everything else has real trades from here on
        for (dt, n), p in x[x.Value > 0].groupby(["Date", "Name"]).Value.median().items():
            d = (dt.date() - date.fromisoformat(s)).days
            if d >= 0 and (not e or dt.date() < date.fromisoformat(e)): rows.append([v, m, dt.date(), d, NAMES[n], p, "poe.ninja"])
for v, _, name, s, e, _ in POE1["events"]:                                              # short events: only Headhunter, since GGG's feed has their currency. They stay out of the ten-year figures
    if not (RAW / f"{name}.zip").exists(): continue
    z = zipfile.ZipFile(RAW / f"{name}.zip")
    for m, pre in (("softcore", ""), ("hardcore", "Hardcore ")):
        q = pd.read_csv(z.open(f"{pre}{name}.items.csv"), sep=";", usecols=["Date", "Name", "Value", "Confidence"], low_memory=False)
        for dt, p in q[(q.Name == "Headhunter") & q.Confidence.isin(["High", "Medium"])].groupby("Date").Value.median().items():
            d = (date.fromisoformat(dt) - date.fromisoformat(s)).days
            if d >= 0 and dt <= e: rows.append([v, m, date.fromisoformat(dt), d, "hh", p, "poe.ninja"])
got = {(q[0], q[1], q[4]) for q in rows}; past = pd.read_csv(D / "long_prices.csv", dtype={"league": str}) if (D / "long_prices.csv").exists() else None
if past is not None:                                                                    # leagues whose files aren't here: their prices as worked out before
    rows += [[r.league, r.mode, r.date_utc, r.day, r.item, r.chaos, r.source] for r in past[past.source == "poe.ninja"].itertuples() if (r.league, r.mode, r.item) not in got]
eco = pd.read_csv(D / "economy_daily.csv", dtype={"league": str}); eco = eco[(eco.enough_trades == 1) & eco.league.isin([q[0] for q in L])]
ch = eco[eco.currency == "chaos"].set_index(["league", "mode", "day"]).per_divine
for r in eco.itertuples():
    c = ch.get((r.league, r.mode, r.day))
    if c is not None: rows.append([r.league, r.mode, r.date_utc, r.day, "div" if r.currency == "chaos" else POE1["code"][r.currency], c if r.currency == "chaos" else r.price_in_divines * c, "GGG"])
T = pd.DataFrame(rows, columns=["league", "mode", "date_utc", "day", "item", "chaos", "source"]).sort_values(["mode", "item", "date_utc"])
T["chaos"] = T.chaos.map(lambda x: float(f"{x:.5g}")); T.to_csv(D / "long_prices.csv", index=False)
Q = {k: np.log(x.set_index("day").chaos) for k, x in T.groupby(["league", "mode", "item"])}
V = [v for v, *_ in L if any(k[0] == v for k in Q)]; ITEMS = list(dict.fromkeys(NAMES.values()))
def mid(s, lo, hi):
    x = s[(s.index >= lo) & (s.index <= hi)]; return float(x.mean()) if len(x) >= (hi - lo + 1) / 2 else None
g = lambda x: None if x is None else float(f"{np.exp(x):.4g}")
out = dict(leagues=V, at={}, vol={}, timing={}, events={})
for m in ("softcore", "hardcore"):
    for i in ITEMS:
        S = {v: Q[v, m, i] for v in V if (v, m, i) in Q}
        out["at"].setdefault(m[0], {})[i] = {v: [g(mid(s, lo, hi)) for lo, hi in ((1, 3), (5, 9), (28, 32), (56, 60))] for v, s in S.items()}      # days 2, 7, 30 and 58
        vol = {}
        for v, s in S.items():                                                         # standard deviation of daily changes, days 7 to 60. The other pages use the median distance, but old listing prices often stand still for days
            c = [s[d] - s[d - 1] for d in range(8, 61) if d in s.index and d - 1 in s.index]
            if len(c) >= 40: vol[v] = round(100 * float(np.std(c, ddof=1)), 1)
        out["vol"].setdefault(m[0], {})[i] = vol; t = []
        for lo, hi in ((1, 3), (4, 7), (8, 14), (15, 30)):
            c = {v: q - p for v, s in S.items() if (p := mid(s, lo, hi)) is not None and (q := mid(s, 46, 60)) is not None}
            t.append(dict(x=round(float(np.exp(np.median(list(c.values())))), 2), lo=round(float(np.exp(min(c.values()))), 2), hi=round(float(np.exp(max(c.values()))), 2), up=sum(q > 0 for q in c.values()), n=len(c)) if len(c) >= 5 else None)
        out["timing"].setdefault(m[0], {})[i] = t
# The events before 3.25, measured like the others: three days after against three days before, ranked against the same age in every league
def jump(s, d):
    x, y = s.reindex(range(d - 3, d)).dropna(), s.reindex(range(d + 1, d + 4)).dropna(); return float(y.mean() - x.mean()) if len(x) >= 2 and len(y) >= 2 else None
ev = pd.read_csv(D / "events.csv", dtype={"league": str}); rows = []
START = {v: date.fromisoformat(s) for v, _, _, s, _, _ in L}
for r in ev[(ev.major == 1) | (ev.type == "exploit_fix")].itertuples():
    v = r.league
    if v not in V or [q[0] for q in L].index(v) >= first or r.type == "launch": continue
    d = (date.fromisoformat(r.time_utc[:10]) - START[v]).days; e = out["events"][r.time_utc] = dict(v=v, d=d, title=r.title, src=r.source, s={})
    for i in ITEMS[:-1]:
        S = {u: Q[u, "softcore", i] for u in V if (u, "softcore", i) in Q}; z = jump(S[v], d) if v in S else None
        ref = [q for u in S for k in range(max(3, d - 1), d + 2) if u != v and (q := jump(S[u], k)) is not None]
        if z is None or len(ref) < 15: continue
        md = float(np.median(ref)); e["s"][i] = [round(100 * (np.exp(z) - 1), 1), round(100 * (np.exp(md) - 1), 1), round(100 * float(np.mean(np.abs(np.array(ref) - md) < abs(z - md))))]
        rows.append([r.time_utc, v, d, r.title, i, *e["s"][i]])
pd.DataFrame(rows, columns=["time_utc", "league", "day", "title", "item", "change_pct", "usual_change_pct", "bigger_than_pct_of_similar_periods"]).to_csv(D / "long_events.csv", index=False)
(D / "long.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8"); print(f"{len(T):,} prices, {len(V)} leagues")
