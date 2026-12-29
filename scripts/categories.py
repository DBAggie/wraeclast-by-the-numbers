"""What else players trade: the whole currency exchange by kind of item, days 0 to 35 of each league. Needs: pip install duckdb

Every market is valued once, in Divines, the way analyze_economy.py does it, and counted for the item that was bought or sold with Divine, Exalted or Chaos Orbs.
If neither side is one of those three, each side gets half. Trades among the three themselves are "Divine, Exalted and Chaos".
Writes categories.csv and top_items.csv to data/ or data/poe1/.
Usage:  python categories.py [--game poe2] [--db C:/Dev/poe2-data/poe2.duckdb]
"""
import csv, re
from collections import defaultdict
import duckdb
from games import parse, feed_leagues
a = parse(__doc__, db=True); G, OUT = a.g, a.out; c = duckdb.connect(a.db, read_only=True); LAST = 35
M = "Metadata/Items/"; one = lambda s: c.execute("select id from items where path=?", [s]).fetchone()[0]
D, E, H = one(M + "Currency/CurrencyModValues"), one(G["items"]["exalted"]), one(G["items"]["chaos"]); LOCK = one(G["items"]["hinekora"])
KINDS = [("cards", r"DivinationCards/"), ("scarabs", r"(Scarabs|Threads)/"), ("maps", r"(MapFragments|Pinnacle|Expedition|Ultimatum|Heist)/|Currency/(ScoutingReports|Expedition)/|Currency/CurrencyMap"),
         ("gems", r"Gems?/"), ("runes", r"SoulCores/|Currency/KalguuranRune"), ("omens", r"Currency/(AncestralOmen|Omen)"), ("mirror", r"Currency/CurrencyDuplicate"),
         ("crafting", r"Delve/|Currency/(Currency(Lesser|Greater|Perfect|Corrupted)?Essence|CurrencyConquerorsBloodboundEssence|CurrencyDelve|CurrencyJewel|Mushrune|HarvestSeed|AncestralTattoo|Runegraft|DistilledEmotion|EndgameDistilled|CurrencyVerisium|CurrencyAffliction)")]
P = {i: p.replace(M, "") for i, p in c.execute("select id,path from items").fetchall()}
def kind(i):
    if i in (D, E, H): return "base"
    if i == LOCK: return "mirror"
    return next((k for k, r in KINDS if re.match(r, P[i])), "other")
c.execute("create temp table kd(i int, k varchar)"); c.executemany("insert into kd values (?,?)", [(i, kind(i)) for i in P])
c.execute("create temp table lg(v varchar, league varchar, s date, e date)"); LG = feed_leagues(G); c.executemany("insert into lg values (?,?,?::date,nullif(?, '')::date)", LG)
c.execute(f"""create temp table t as select v, hardcore hc, hour::date d, a, b, sum(vol_a) va, sum(vol_b) vb from trades join lg using(league)
  where hour::date >= s and (e is null or hour::date < e) and hour::date <= s + {LAST} group by all""")
c.execute(f"""create temp table rate as select v,hc,d,sum(case when i={E} then u end)/sum(case when i={E} then w end) ex, sum(case when i={H} then u end)/sum(case when i={H} then w end) ch
  from (select v,hc,d,a i,va u,vb w from t where b={D} union all select v,hc,d,b,vb,va from t where a={D}) where i in ({E},{H}) group by all""")
c.execute(f"""create temp table price as select v,hc,d,i,sum(dv)/sum(u) p from (select v,hc,d,i,u, case q when {D} then w when {E} then w/ex else w/ch end dv from
  (select v,hc,d,a i,b q,va u,vb w from t where b in ({D},{E},{H}) union all select v,hc,d,b,a,vb,va from t where a in ({D},{E},{H})) join rate using(v,hc,d)) where dv is not null group by all""")
c.execute(f"""create temp table val as select t.v,t.hc,a,b, case when a={D} then va when b={D} then vb when a={E} then va/ex when b={E} then vb/ex
  when a={H} then va/ch when b={H} then vb/ch else coalesce(va*x.p, vb*y.p) end dv
  from t join rate using(v,hc,d) left join price x on (x.v,x.hc,x.d,x.i)=(t.v,t.hc,t.d,t.a) left join price y on (y.v,y.hc,y.d,y.i)=(t.v,t.hc,t.d,t.b)""")
B = f"({D},{E},{H})"
c.execute(f"""create temp table item as select v,hc,i,sum(dv) dv from (
  select v,hc,a i,dv from val where a not in {B} and b in {B} union all select v,hc,b,dv from val where b not in {B} and a in {B}
  union all select v,hc,a,dv/2 from val where a not in {B} and b not in {B} union all select v,hc,b,dv/2 from val where a not in {B} and b not in {B}
  union all select v,hc,{D},dv from val where a in {B} and b in {B}) where dv is not null group by all""")
nm = lambda i: re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", re.sub(r"^DivinationCard", "", P[i].split("/")[-1]))
rows, top = [], []
order = {l[0]: n for n, l in enumerate(LG)}
S = defaultdict(float); I = defaultdict(list)
for v, hc, i, x in c.execute("select v,hc,i,dv from item").fetchall(): S[v, hc, kind(i)] += x; I[v, hc].append((x, i))
for (v, hc), L in sorted(I.items(), key=lambda q: (order[q[0][0]], q[0][1])):
    m = "hardcore" if hc else "softcore"; tot = sum(x for x, _ in L)
    for k in ["base", "mirror", *[k for k, _ in KINDS if k != "mirror"], "other"]:
        if S[v, hc, k]: rows.append([v, m, k, f"{S[v, hc, k]:.0f}", f"{100 * S[v, hc, k] / tot:.2f}"])
    for n, (x, i) in enumerate(sorted((q for q in L if q[1] != D), reverse=True)[:15], 1): top.append([v, m, n, nm(i), kind(i), f"{x:.0f}", f"{100 * x / tot:.2f}", P[i]])
def save(f, h, r):
    with open(OUT / f, "w", newline="", encoding="utf-8") as o: w = csv.writer(o, lineterminator="\n"); w.writerow(h); w.writerows(r)
save("categories.csv", ["league", "mode", "kind", "value_in_divines", "share"], rows); save("top_items.csv", ["league", "mode", "rank", "item", "kind", "value_in_divines", "share", "game_path"], top)
print(len(rows), len(top), "rows")
