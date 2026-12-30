"""Did Harvest crafting change prices? Compares the leagues around it, 3.9 to 3.15, with poe.ninja's daily listings. Needs: pip install pandas numpy

Harvest let players choose which modifiers to add or remove. It was in the game in 3.11 and 3.13, out in 3.12, and cut down in 3.14.
So something it replaced should be cheap in 3.11 and 3.13 and dearer in the leagues between and around them. Rare gear is not in any public price file.
Prices are in Exalted Orbs, days 22 to 42 of each league. Writes data/poe1/harvest.json.
Usage:  python scripts/harvest.py [--ninja C:/Dev/poe2-data/poe1/raw_ninja]
"""
import argparse, json, zipfile
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd
from games import DATA
ap = argparse.ArgumentParser(); ap.add_argument("--ninja", default=str(DATA / "poe1" / "raw_ninja")); A = ap.parse_args()
OUT = Path(__file__).resolve().parent.parent / "data" / "poe1" / "harvest.json"; FIRST, LAST = 22, 42
LEAGUES = [("3.9", "Metamorph", "2019-12-13"), ("3.10", "Delirium", "2020-03-13"), ("3.11", "Harvest", "2020-06-19"), ("3.12", "Heist", "2020-09-18"), ("3.13", "Ritual", "2021-01-15"), ("3.14", "Ultimatum", "2021-04-16"), ("3.15", "Expedition", "2021-07-23")]
V = [v for v, *_ in LEAGUES]; ON = ["3.11", "3.13"]
CONQ = [f"{x}'s Exalted Orb" for x in ("Crusader", "Hunter", "Redeemer", "Warlord")]
def frame(z, name, s):
    x = pd.read_csv(z.open(name), sep=";", low_memory=False, dtype={"Links": str, "Variant": str, "BaseType": str}); x["day"] = (pd.to_datetime(x["Date"]) - pd.Timestamp(s)).dt.days + 1; return x[x.day.between(FIRST, LAST)]
res = {}
for mode, pre in (("softcore", ""), ("hardcore", "Hardcore ")):
    cur, items = {}, []
    for v, n, s in LEAGUES:
        z = zipfile.ZipFile(Path(A.ninja) / f"{n}.zip"); c = frame(z, f"{pre}{n}.currency.csv", s); c = c[c.Pay == "Chaos Orb"].pivot_table(index="day", columns="Get", values="Value"); ex = c["Exalted Orb"]; r = {}
        q = [float((c[g] / ex).median()) for g in CONQ if g in c]; r["conqueror"] = float(np.exp(np.mean(np.log(q)))); r["each"] = [round(x, 2) for x in q]
        for k, g in (("annulment", "Orb of Annulment"), ("divine", "Divine Orb"), ("mirror", "Mirror of Kalandra")): r[k] = float((c[g] / ex).median()) if g in c else None
        r["exalted_in_chaos"] = float(ex.median()); cur[v] = r
        i = frame(z, f"{pre}{n}.items.csv", s); i = i[i.Type.isin(["Fossil", "Essence", "Beast", "UniqueArmour", "UniqueWeapon", "UniqueAccessory", "UniqueJewel", "UniqueFlask"])].copy(); i["ex"] = i.Value / i.day.map(ex)
        i["key"] = i[["Type", "Name", "BaseType", "Variant", "Links"]].fillna("").agg("|".join, axis=1); g = i.groupby("key").agg(chaos=("Value", "median"), ex=("ex", "median"), n=("Value", "size")); g = g[g.n >= 7]; g["v"] = v; items.append(g.reset_index())
    t = pd.concat(items); P, C = (t.pivot_table(index="key", columns="v", values=k).reindex(columns=V) for k in ("ex", "chaos")); kind = P.index.str.split("|").str[0]; groups = {}
    for k, m, floor in (("fossils", kind == "Fossil", 1.5), ("essences", kind == "Essence", 2), ("beasts", kind == "Beast", 3), ("uniques", kind.str.startswith("Unique"), 50)):          # the same items in every league, and only those worth something
        p = np.log(P[m & P.notna().all(axis=1) & (C.median(axis=1) >= floor)]); e = np.exp(p.sub(p.median(axis=1), axis=0).median()); groups[k] = dict(items=len(p), rel={v: round(float(e[v]), 2) for v in V})
    res[mode] = dict(currency=cur, groups=groups)
    rank = lambda f: sorted(V, key=f); print("\n" + mode)
    for k in ("conqueror", "annulment", "divine", "mirror", "exalted_in_chaos"): print(f"{k:18}", {v: round(cur[v][k], 3) for v in V}, "| cheapest two:", rank(lambda v: cur[v][k])[:2])
    for k, g in groups.items(): print(f"{k:12} ({g['items']})", g["rel"], "| cheapest two:", rank(lambda v: g["rel"][v])[:2])
    for i, g in enumerate(CONQ): print(" ", g, {v: cur[v]["each"][i] for v in V}, rank(lambda v: cur[v]["each"][i])[:2])
OUT.write_text(json.dumps(dict(leagues=V, on=ON, days=[FIRST, LAST], **res), separators=(",", ":")), encoding="utf-8")
