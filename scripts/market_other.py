"""The Trading page's second list: Path of Exile 1 items that don't trade on the currency exchange, such as uniques and gems. Needs: pip install pandas numpy

From poe.ninja's price files (CC BY-SA 3.0, https://poe.ninja/poe1/data): one price per item per day, taken from what sellers ask. No amounts, and no proof of a sale.
Kept: items with a price on at least 30 days of the last finished league and worth at least 5 Chaos Orbs there. Left out: rare and normal base items, cluster jewels and flasks, because the
files don't say which item level a price belongs to, and Valdo's maps, because no two are the same. Leagues since 3.19, when the Divine Orb became the main currency.
Run after fetch_ninja.py and market.py --game poe1. Writes data/market/poe1/other.json and data/market/poe1/other/NNN.json.
Usage:  python market_other.py [--ninja C:/Dev/poe2-data/poe1/raw_ninja]
"""
import json, re, shutil, sys, zipfile
from datetime import date
from pathlib import Path
import pandas as pd
from games import DATA, POE1 as G, ROOT
from market_stats import PER, SLOT, levels, hold_pick, sell_pick, sig, tested
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
NINJA = Path(arg("--ninja", str(DATA / "poe1" / "raw_ninja"))); OUT = ROOT / "data/market/poe1"; X = json.loads((OUT / "index.json").read_text(encoding="utf-8")); BLOCK = 20
on = {re.sub(r" \(2\)$", "", r[0]) for r in X["items"]}; SKIP = ["BaseType", "ClusterJewel", "Flask", "Wombgift", "ValdoMap", "HelmetEnchant", "ImbuedGem", "ShrineBelt"]
KIND = {"SkillGem": "gems", "ForbiddenJewel": "jewels", "UniqueJewel": "jewels", "UniqueArmour": "armour", "UniqueWeapon": "weapons", "UniqueAccessory": "accessories", "UniqueFlask": "flasks"}
L = [(v, n, s, e) for v, n, _, s, e, _ in G["leagues"]]; L = [q for q in L[[q[0] for q in L].index("3.19"):] if (NINJA / f"{q[1]}.zip").exists()]
T = {}
for v, n, s, e in L:
    z = zipfile.ZipFile(NINJA / f"{n}.zip")
    for m, pre in (("s", ""), ("h", "Hardcore ")):
        f = next((x for x in z.namelist() if x.split("/")[-1] == f"{pre}{n}.items.csv"), None)
        if not f: continue
        q = pd.concat(x[~x.Type.isin(SKIP) & x.Confidence.isin(["High", "Medium"]) & ~x.Name.isin(on)] for x in pd.read_csv(z.open(f), sep=";", chunksize=400000, low_memory=False, usecols=["Date", "Id", "Type", "Name", "Variant", "Links", "Value", "Confidence"]))
        q["Value"] = pd.to_numeric(q.Value, errors="coerce"); q = q[q.Value > 0].fillna({"Variant": "", "Links": ""}); q["d"] = (pd.to_datetime(q.Date, errors="coerce") - pd.Timestamp(s)).dt.days
        q = q[(q.d >= 0) & (q.d < (date.fromisoformat(e) - date.fromisoformat(s)).days)]; T[v, m] = q.groupby(["Type", "Name", "Variant", "Links", "d"]).Value.median(); print(v, m, len(T[v, m]), flush=True)
last = L[-1][0]; S = {}
for (v, m), x in T.items():
    for k, y in x.groupby(level=[0, 1, 2, 3]): S.setdefault(k, {}).setdefault(m, {})[v] = y.droplevel([0, 1, 2, 3])
keep = [k for k, x in S.items() if last in x.get("s", {}) and len(x["s"][last]) >= 30 and x["s"][last].median() >= 5]
def label(k):          # 21/20c is a level 21 gem with 20% quality, corrupted
    t, n, v, l = k; bits = []
    if t == "SkillGem" and (g := re.match(r"^(\d+)(?:/(\d+))?(c?)$", v)): bits = [f"level {g[1]}"] + ([f"{g[2]}% quality"] if g[2] else []) + (["corrupted"] if g[3] else [])
    elif t == "ForbiddenJewel": n, bits = f"{v}: {n}", []
    elif t == "Beast": n = n.split("|")[0]
    elif v: bits = [v[0].lower() + v[1:] if v[:2] != v[:2].upper() else v]
    if l and l != "1-4 links": bits.append(l)
    return n + (" (" + ", ".join(bits) + ")" if bits else "")
arr = lambda s: (lambda lo, hi: [lo, [None if pd.isna(x) else sig(x, 3) for x in s.reindex(range(lo, hi + 1))]])(int(s.index.min()), int(s.index.max()))
rate = {(v, m): pd.Series(r["div"][1], index=range(r["div"][0], r["div"][0] + len(r["div"][1])), dtype=float) for m in "sh" for v, r in X["rates"][m].items()}
off = {v: x for v, x in X["off"].items()}; rows, blocks, seen = [], {}, set()
for k in sorted(keep, key=lambda k: (KIND.get(k[0], "other"), label(k))):
    nm = label(k)
    if nm in seen: nm += f" [{k[0]}]"
    seen.add(nm); x = S[k]; inn = {v: y.map(lambda q: sig(q, 3)) / rate[v, "s"].reindex(y.index) for v, y in x["s"].items() if len(y) >= 14 and (v, "s") in rate}; inn = {v: y.dropna() for v, y in inn.items() if y.notna().sum() >= 14}
    lv = {v: levels(y, off.get(v, [])) for v, y in inn.items()}; n = len(rows); recent = x["s"][last].sort_index()
    rows.append([nm, KIND.get(k[0], "other"), sig(float(recent.iloc[-7:].median()), 3), hold_pick(lv) if len(lv) >= 3 else None, sell_pick(inn, off)])
    blocks.setdefault(n // BLOCK, {})[n] = {"p": {m: {v: arr(y.sort_index()) for v, y in x[m].items() if len(y) >= 14} for m in "sh" if m in x}}
D = OUT / "other"; shutil.rmtree(D, ignore_errors=True); D.mkdir(parents=True); dump = lambda f, o: f.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
for b, o in blocks.items(): dump(D / f"{b:03d}.json", o)
fid = next(n for n, r in enumerate(rows) if r[0] == "Headhunter")
dump(OUT / "other.json", dict(first=dict(id=fid, rec=blocks[fid // BLOCK][fid]), block=BLOCK, last=last, leagues=[[v, n] for v, n, *_ in L], test=tested(), items=rows))
print(len(rows), "items", sum(f.stat().st_size for f in D.iterdir()) // 1024, "KB, index", (OUT / "other.json").stat().st_size // 1024, "KB", tested())
