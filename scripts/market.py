"""The Trading pages: every item on the currency exchange, priced hour by hour. Needs: pip install duckdb pandas numpy numba

For each item, league and mode:
  price     the middle of the day's hourly prices. An hour's price is what was paid in that hour divided by the units traded, all in one currency
  flip      a rule tested on every hour: order at the low price of the past 24 hours (a quarter of its hours were cheaper), and once the market has been there, offer at the
            high price (a quarter of its hours were dearer). If the market does not get there within 24 hours, sell at the going price.
            A league's figure is the average of its flips without the best and the worst tenth
  hold      buy in one period, sell in a later one. Periods with fewer than ten units traded on the middle day don't count
  sell      each period's price against the item's average price over days 1 to 84
The days around known patches and exploits are left out (event day and the two after), and every pick is tested on a league that had no part in choosing it.
Names: repoe-fork.github.io (base_items). Gold fees: data/market/gold-*.json, from PoEDB and PoE2DB.
Older Path of Exile 1 leagues come from poe.ninja's files. --listings reads those again and keeps what is needed in data/poe1/listings.json.gz.
Run after build_db.py. Writes data/market/<game>/index.json and data/market/<game>/NNN.json.
Usage:  python market.py [--game poe2] [--db C:/Dev/poe2-data/poe2.duckdb] [--names base_items.min.json]
"""
import csv, gzip, json, re, shutil, sys, urllib.request, zipfile
from datetime import date, datetime
from pathlib import Path
import duckdb, numpy as np, pandas as pd
from numba import njit
from games import parse, feed_leagues, DATA, ROOT
from market_stats import PER, SLOT, levels, hold_pick, sell_pick, sig, thin, tested

a = parse(__doc__, db=True); G = a.g; g = G["key"]; arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
OUT = ROOT / "data" / "market" / g; LISTINGS = ROOT / "data" / "poe1" / "listings.json.gz"; NINJA = Path(arg("--ninja", str(DATA / "poe1" / "raw_ninja"))); BLOCK = 10
nf = arg("--names", ""); KEEP = ROOT / "data" / "market" / f"names-{g}.json"
try: NAMES = json.loads(Path(nf).read_text(encoding="utf-8") if nf else urllib.request.urlopen("https://repoe-fork.github.io/" + ("poe2/" if g == "poe2" else "") + "base_items.min.json", timeout=60).read())
except OSError as e: print("Item names from the saved copy:", e); NAMES = {}
SAVED = json.loads(KEEP.read_text(encoding="utf-8")) if KEEP.exists() else {}
def called(p):          # an item that is too new for the list gets a name from its file name
    if p in NAMES: return NAMES[p]["name"]
    return SAVED.get(p) or re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", re.sub(r"^DivinationCard", "", p.split("/")[-1]))
FEE = json.loads((ROOT / f"data/market/gold-{g}.json").read_text(encoding="utf-8"))
c = duckdb.connect(a.db, read_only=True); c.execute("set TimeZone='UTC'"); M = "Metadata/Items/"
path = dict(c.execute("select id,path from items").fetchall()); ident = {p: i for i, p in path.items()}
Q = {"div": ident[M + "Currency/CurrencyModValues"], "chaos": ident[G["items"]["chaos"]]} | ({"ex": ident[G["items"]["exalted"]]} if g == "poe2" else {}); BASE = "ex" if g == "poe2" else "chaos"; QN = {i: k for k, i in Q.items()}
LG = feed_leagues(G); EV = {q[0] for q in G.get("events", [])}; MAIN = [v for v, *_ in LG if v not in EV]; START = {v: date.fromisoformat(s) for v, _, s, _ in LG}

# ---- days that known events disturbed, by league
days = {}
def hit(when, title):
    d0 = date.fromisoformat(when[:10])
    for n, (v, _, s, e) in enumerate(LG):
        d = (d0 - START[v]).days; end = e or (min((x[2] for x in LG if x[2] > s and x[0] not in EV), default="9999") if v not in EV else next(q[4] for q in G["events"] if q[0] == v))
        if d >= 1 and when[:10] < end: days.setdefault(v, {}).setdefault(d, title)
own = {"launch", "league_end"}
for r in csv.DictReader(open(ROOT / "data" / G["dir"] / "events.csv", encoding="utf-8")):
    if (r["major"] == "1" or r["type"] == "exploit_fix") and r["type"] not in own and r["type"] not in ("event", "announcement", "free_weekend", "server"): hit(r["time_utc"], r["title"])
OFF = {v: sorted({x for d in e for x in (d, d + 1, d + 2)}) for v, e in days.items()}

# ---- hourly prices
c.execute("create temp table lg(v varchar, league varchar, s date, e date)"); c.executemany("insert into lg values (?,?,?::date,nullif(?, '')::date)", LG)
qs = ",".join(map(str, QN))
c.execute(f"""create temp table h as with t as (select v,hardcore hc,hour,s,a,b,vol_a,vol_b from trades join lg using(league) where hour::date>=s and (e is null or hour::date<e) and hour::date<(select max(hour)::date from trades))
  select v,hc,hour::date-s d,date_diff('hour',s::timestamp,hour) t,i,q,sum(u) u,sum(w) w from (select v,hc,hour,s,a i,b q,vol_a u,vol_b w from t where b in ({qs}) union all select v,hc,hour,s,b,a,vol_b,vol_a from t where a in ({qs})) group by all""")
rate = c.execute(f"select v,hc,d,t,i q,sum(w)/sum(u) r from h where q={Q['div']} and i in ({qs}) group by all").df()          # Divines per unit of the other currency
RD = rate.groupby(["v", "hc", "d", "q"]).r.median()
c.register("rd", RD.reset_index()); c.register("rh", rate)
H = c.execute(f"""select h.v,h.hc,h.d,h.t,h.i,h.q,h.u,h.w,h.w/h.u p, case when h.q={Q['div']} then h.w else h.w*coalesce(rh.r,rd.r) end dv
  from h left join rh on (rh.v,rh.hc,rh.t,rh.q)=(h.v,h.hc,h.t,h.q) left join rd on (rd.v,rd.hc,rd.d,rd.q)=(h.v,h.hc,h.d,h.q) order by h.v,h.hc,h.i,h.q,h.t""").df()
print(g, f"{len(H):,} item-hours", flush=True)
# rates per day in the base currency: how many Chaos (or Exalted) one of each is worth
rates = {}
for (v, hc), x in RD.reset_index().groupby(["v", "hc"]):
    y = x.pivot(index="d", columns="q", values="r"); b = 1 / y[Q[BASE]]; n = int(y.index.max()) + 1; o = {"div": b.reindex(range(n))}
    if g == "poe2": o["chaos"] = (y[Q["chaos"]] * b).reindex(range(n))
    rates[v, hc] = o
# daily price in the base currency: the middle of the hourly prices, whatever they were paid in
one = H.dropna(subset=["dv"]).groupby(["v", "hc", "i", "d", "t"], sort=False)[["u", "dv"]].sum().reset_index(); one["p"] = one.dv / one.u
DAY = one.groupby(["v", "hc", "i", "d"], sort=False).agg(p=("p", "median"), n=("p", "size"), u=("u", "sum"), dv=("dv", "sum")).reset_index()
cheap = {ident[p] for k, p in G["items"].items() if k in G["min_units"]}
DAY = DAY[(DAY.n >= 3) & ((DAY.u >= 5) | (DAY.i.isin(cheap) & (DAY.u >= 3)))]
DAY["base"] = DAY.p * [rates[v, hc]["div"].get(d, np.nan) for v, hc, d in zip(DAY.v, DAY.hc, DAY.d)]; DAY = DAY.dropna(subset=["base"]).sort_values("d")

# ---- quick flips, in each currency an item trades in
@njit
def flips(t, p, look=24, wait=24, need=6):
    n = len(t); lo = np.full(n, np.nan); ret = np.full(n, np.nan); done = np.zeros(n)
    for k in range(n):
        j = k
        while j > 0 and t[j - 1] >= t[k] - look: j -= 1
        if k - j < need: continue
        w = np.sort(p[j:k]); a, b = np.quantile(w, .25), np.quantile(w, .75)
        if p[k] > a or b <= a: continue                 # the order at the low price would not have been reached
        out = np.nan; ok = 0
        for m in range(k + 1, n):
            if t[m] > t[k] + wait: break
            out = p[m]
            if p[m] >= b: out = b; ok = 1; break
        if not np.isnan(out): ret[k] = out / a - 1; done[k] = ok
    return ret, done
H["ret"] = np.nan; H["done"] = 0.0
P, T, R_, D_ = H.p.to_numpy(), H.t.to_numpy().astype(np.int64), np.full(len(H), np.nan), np.zeros(len(H))
key = H.groupby(["v", "hc", "i", "q"], sort=False).indices
for ix in key.values():
    if len(ix) >= 24: r, dn = flips(T[ix], P[ix]); R_[ix] = r; D_[ix] = dn
H["ret"], H["done"] = R_, D_; print("flips done", flush=True)
per = np.full(200, -1);
for n, (_, lo, hi) in enumerate(PER): per[lo:hi + 1] = n
H["per"] = np.where(H.d < 200, per[np.clip(H.d, 0, 199)], -1); H = H[H.per >= 0]
off = {(v, d) for v, L in OFF.items() for d in L}; H["ev"] = [x in off for x in zip(H.v, H.d)]
c.register("hx", H); B = c.execute("select v,hc,i,q,per,d,ev,count(*) n,quantile_cont(p,.25) lo,quantile_cont(p,.75) hi from hx group by all").df()
B = B[B.n >= 12]; B["gap"] = 100 * (B.hi / B.lo - 1)
F = c.execute("select v,hc,i,q,per,ev,ret,done from hx where ret is not null").df()
def table(b, f):
    k = ["v", "hc", "i", "q", "per"]; c.register("b_", b); c.register("f_", f)
    return c.execute("""select * from (select v,hc,i,q,per,median(lo) lo,median(hi) hi,median(gap) gap from b_ group by all)
      left join (select v,hc,i,q,per,100*avg(ret) filter (r>floor(n/10) and r<=n-floor(n/10)) ret,100*avg(done) done from
        (select *,row_number() over (partition by v,hc,i,q,per order by ret) r,count(*) over (partition by v,hc,i,q,per) n from f_) group by all having count(*)>=5) using(v,hc,i,q,per)""").df()
FL = {0: table(B[~B.ev], F[~F.ev]), 1: table(B, F)}

# ---- older Path of Exile 1 leagues, from poe.ninja: one listing price a day, in Chaos Orbs, no volume
old, oldrate, OLD = {}, {}, []
name = {i: called(p) for i, p in path.items()}; KEEP.write_text(json.dumps({p: name[i] for i, p in sorted(path.items(), key=lambda q: q[1])}, ensure_ascii=False, indent=0), encoding="utf-8")
if g == "poe1" and "--listings" in sys.argv:
    arr3 = lambda s, n: [int(s.index.min()), [None if pd.isna(x) else sig(x, n) for x in s.reindex(range(int(s.index.min()), int(s.index.max()) + 1))]]
    first = [q[0] for q in G["leagues"]].index(G["feed_from"]); want = {n: i for i, n in name.items()}
    for v, nm, _, s, e, _ in G["leagues"][:first]:
        f = NINJA / f"{nm}.zip"
        if not f.exists(): continue
        z = zipfile.ZipFile(f); OLD.append(v)
        for hc, pre in ((False, ""), (True, "Hardcore ")):
            fr = []
            for kind in ("currency", "items"):
                m = next((x for x in z.namelist() if x.split("/")[-1] == f"{pre}{nm}.{kind}.csv"), None)
                if not m: continue
                if kind == "currency": q = pd.read_csv(z.open(m), sep=";"); q = q[q.Pay == "Chaos Orb"].rename(columns={"Get": "Name"})[["Date", "Name", "Value", "Confidence"]]
                else:
                    q = pd.concat(x[x.Name.isin(want) & ~x.Type.astype(str).str.contains("Unique|SkillGem|BaseType|HelmetEnchant|Prophecy|Beast|Map$")][["Date", "Name", "Value", "Confidence"]] for x in pd.read_csv(z.open(m), sep=";", usecols=["Date", "Type", "Name", "Value", "Confidence"], chunksize=500000, low_memory=False))
                fr.append(q)
            if not fr: continue
            q = pd.concat(fr); q = q[q.Confidence.isin(["High", "Medium"]) & q.Name.isin(want)]; q["Value"] = pd.to_numeric(q.Value, errors="coerce"); q = q[q.Value > 0]
            q["d"] = (pd.to_datetime(q.Date, errors="coerce") - pd.Timestamp(s)).dt.days; q = q[(q.d >= 0) & (q.d < ((date.fromisoformat(e) - date.fromisoformat(s)).days if e else 999))]
            for (n, ), x in q.groupby(["Name"]):
                y = x.groupby("d").Value.median()
                if len(y) >= 14: old.setdefault((want[n], hc), {})[v] = y
                if n == "Divine Orb": oldrate[v, hc] = y
        print("poe.ninja", v, flush=True)
    LISTINGS.write_bytes(gzip.compress(json.dumps(dict(leagues=OLD, rate=[[v, hc, arr3(s, 4)] for (v, hc), s in oldrate.items()], items=[[path[i], hc, {v: arr3(s, 3) for v, s in q.items()}] for (i, hc), q in old.items()]), separators=(",", ":")).encode(), 9, mtime=0))
if g == "poe1" and LISTINGS.exists():
    z = json.loads(gzip.decompress(LISTINGS.read_bytes())); ser = lambda a: pd.Series(a[1], index=range(a[0], a[0] + len(a[1])), dtype=float).dropna(); OLD = z["leagues"]
    oldrate = {(v, hc): ser(a) for v, hc, a in z["rate"]}; old = {(ident[p], hc): {v: ser(a) for v, a in q.items()} for p, hc, q in z["items"] if p in ident}

# ---- one record per item
KIND = [("cards", r"DivinationCards/"), ("scarabs", r"(Scarabs)/"), ("fossils", r"Delve/|Currency/CurrencyDelve"), ("essences", r"Currency/(Currency(Lesser|Greater|Perfect|Corrupted)?Essence|CurrencyConquerorsBloodboundEssence|CurrencyEssence)"),
        ("gems", r"Gems?/"), ("runes", r"SoulCores/|Currency/(KalguuranRune|Runegraft|CurrencyVerisium|Mushrune)"), ("omens", r"Currency/(AncestralOmen|Omen)"), ("tattoos", r"Currency/AncestralTattoo"),
        ("delirium", r"Currency/(CurrencyAffliction|DistilledEmotion|EndgameDistilled|Mushrune)"), ("catalysts", r"Currency/CurrencyJewel"), ("maps", r"(MapFragments|Pinnacle|Expedition|Ultimatum|Heist|Threads|AtlasExiles|Deepwater)/|Currency/(ScoutingReports|Expedition)|Currency/CurrencyMap"), ("currency", r"Currency/")]
kind = lambda i: next((k for k, r in KIND if re.match(r, path[i].replace(M, ""))), "currency")
arr = lambda s, n=4: (lambda lo, hi: [lo, [None if pd.isna(x) else sig(x, n) for x in s.reindex(range(lo, hi + 1))]])(int(s.index.min()), int(s.index.max()))
DV = DAY.groupby(["i", "hc", "v"]); price = {k: x.set_index("d").base for k, x in DV}; value = {k: x.set_index("d").dv for k, x in DV}; units = {k: x.set_index("d").u for k, x in DV}
main = H[H.v.isin(MAIN[-3:])].groupby(["i", "q"]).agg(dv=("dv", "sum"), n=("dv", "size")).reset_index().sort_values("dv").groupby("i").q.last()
now = MAIN[-1]; today = max(int(x.index.max()) for (i, hc, v), x in price.items() if v == now and not hc); at = int(per[today])
FI = {k: {q: x for q, x in y.groupby("i")} for k, y in FL.items()}
def flip_record(i, hc):
    o = {}
    for ev in (0, 1):
        x = FI[ev].get(i)
        if x is None: continue
        x = x[x.hc == hc]
        for (q, v), y in x.groupby(["q", "v"]):
            rows = {int(r.per): [sig(r.lo, 4), sig(r.hi, 4), round(r.gap, 1), None if pd.isna(r.ret) else round(r.ret, 1), None if pd.isna(r.done) else round(r.done)] for r in y.itertuples()}
            o.setdefault(QN[q], {}).setdefault(v, [None, None])[ev] = [rows.get(n) for n in range(len(PER))]
    for q in o:
        for v in o[q]:
            if o[q][v][0] == o[q][v][1]: o[q][v][1] = 0          # events made no difference: the page uses the first
    return o
def mid(i, hc, q, col, ev=0):          # the middle league per period, main leagues only, at least 2 of them
    x = FI[ev].get(i)
    if x is None: return [None] * len(PER)
    x = x[(x.hc == hc) & (x.q == q) & x.v.isin(MAIN)]; out = []
    for n in range(len(PER)):
        y = x[x.per == n][col].dropna(); out.append(round(float(y.median()), 1) if len(y) >= 2 else None)
    return out
perday = {k: x.set_index("d").u for k, x in DV}
def slots(s):          # units traded on the middle day of each slot, days without a trade counted as none
    top = int(s.index.max()); return [None if lo > top else float(np.median([float(s.get(d, 0)) for d in range(lo, min(hi, top) + 1)])) for _, lo, hi in SLOT]
seen = {}; rows, blocks = [], {}
for i in sorted(path, key=lambda i: (kind(i), name[i], path[i])):
    P = {hc: {v: price[i, hc, v] for v, *_ in LG if (i, hc, v) in price and len(price[i, hc, v]) >= 3} for hc in (False, True)}
    if not P[False] and not P[True]: continue
    nm = name[i]; seen[nm] = seen.get(nm, 0) + 1
    if seen[nm] > 1: nm = f"{nm} ({seen[nm]})"
    q = int(main.get(i, Q[BASE])); q = QN[q]; n = len(rows); rec = {"p": {}, "f": {}}
    for hc, m in ((False, "s"), (True, "h")):
        if P[hc]: rec["p"][m] = {v: arr(x) for v, x in P[hc].items()}
        o = old.get((i, hc))
        if o: rec.setdefault("o", {})[m] = {v: arr(x, 3) for v, x in o.items()}
        f = flip_record(i, hc)
        if f: rec["f"][m] = f
        rec.setdefault("n", {})[m] = {v: [None if x is None else sig(x, 3) for x in slots(perday[i, hc, v])] for v in P[hc]}
    S = {v: x for v, x in P[False].items() if v in MAIN}; U = {v: slots(perday[i, False, v]) for v in S}
    if (n1 := FEE.get(name[i])) is not None: rec["g"] = n1
    rd4 = lambda x: x.map(lambda q: sig(q, 4)).astype(float)          # the page works with the rounded figures in the files, so these sums do too
    inn = {v: rd4(x) / rd4(rates[v, False]["div"]).reindex(x.index) for v, x in S.items()}          # in Divines, so that a falling Chaos or Exalted Orb doesn't look like a profit
    L = {v: thin(levels(x, OFF.get(v, [])), U[v]) for v, x in inn.items()}; hp = hold_pick(L) if i != Q["div"] else None
    full = {v: x for v, x in inn.items() if v != now}; sp = sell_pick(full, OFF, U) if i != Q["div"] else None
    cur = S.get(now); val = value.get((i, False, now)); lastv = [float(x.loc[max(1, x.index.max() - 6):].median()) for x in [val] if x is not None and len(x)]
    if not lastv: lv = [value[i, False, v] for v in MAIN if (i, False, v) in value]; lastv = [0.0]
    rows.append([nm, kind(i), q, n1 if (n1 := FEE.get(name[i])) is not None else None, sig(float(cur.iloc[-1]), 4) if cur is not None and cur.index.max() >= today - 3 else None, sig(lastv[0], 3),
                 mid(i, False, Q[q], "gap"), mid(i, False, Q[q], "ret"), mid(i, False, Q[q], "done"), hp, sp])
    blocks.setdefault(n // BLOCK, {})[n] = rec
for f in [OUT / "index.json", *OUT.glob("[0-9]*.json")]: f.unlink(missing_ok=True)          # not other.json and other/: those are from market_other.py
OUT.mkdir(parents=True, exist_ok=True); dump = lambda f, x: (OUT / f).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
for k, x in blocks.items(): dump(f"{k:03d}.json", x)
LN = {q[0]: q[1] for q in G["leagues"]} | {q[0]: q[1] for q in G.get("events", [])}
sd = json.loads((ROOT / "data" / G["dir"] / "site_data.json").read_text(encoding="utf-8")); LN |= {l["v"]: l["name"] for l in sd["leagues"] + sd.get("side", []) if l["v"] in LN}          # the full names the other pages use
FIRST = {"poe1": "Mirror Shard", "poe2": "Hinekora's Lock"}[g]; QUICK = {"poe1": ["Mirror Shard", "The Apothecary", "Mirror of Kalandra", "Hinekora's Lock", "Divine Orb", "Stacked Deck", "Faceted Fossil", "Prime Chaotic Resonator"],
         "poe2": ["Hinekora's Lock", "Mirror of Kalandra", "Omen of Light", "Omen of Whittling", "Divine Orb", "Exalted Orb", "Fracturing Orb", "Perfect Chaos Orb"]}[g]
where = {r[0]: n for n, r in enumerate(rows)}; QUICK = [q for q in QUICK if q in where]; fid = where[FIRST]; UN = {"div": "Divine Orb", "chaos": "Chaos Orb", "ex": "Exalted Orb"}; mins = [0, 10, 100, 1000, 10000, 100000][:5 if g == "poe1" else 6]
dump("index.json", dict(first=dict(id=fid, rec=blocks[fid // BLOCK][fid]), quick=QUICK, fees={k: FEE[UN[k]] for k in Q}, unitNames={k: UN[k] for k in Q}, mins=mins, min=100 if g == "poe1" else 1000, other=int(g == "poe1"), base=BASE, block=BLOCK, to=str(c.execute("select max(hour)::date-1 from trades").fetchone()[0]), periods=[list(x) for x in PER], slots=[list(x) for x in SLOT], main=MAIN, now=now, today=today, at=at, leagues=[[v, LN.get(v, v)] for v in OLD] + [[v, LN[v]] for v, *_ in LG], old=OLD,
    side=sorted(EV), test=tested(), off=OFF, events={v: [[d, t] for d, t in sorted(e.items())] for v, e in days.items()},
    rates={m: {v: {k: arr(x.dropna()) for k, x in rates[v, hc].items()} for v, *_ in LG if (v, hc) in rates} | {v: {"div": arr(oldrate[v, hc])} for v in OLD if (v, hc) in oldrate} for hc, m in ((False, "s"), (True, "h"))}, items=rows))
print(g, len(rows), "items", sum(f.stat().st_size for f in OUT.iterdir()) // 1024, "KB, index", (OUT / "index.json").stat().st_size // 1024, "KB; day", today, "event days", {v: len(x) for v, x in OFF.items()})
