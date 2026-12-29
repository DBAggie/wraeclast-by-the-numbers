"""How much is traded per player online, by kind of item, for the six Path of Exile 1 leagues on the Currency Exchange, and what crafting currency did in Keepers. Needs: pip install duckdb. Writes data/poe1/supply_per_player.json.

For every item: units traded a day / average Steam players that day, days 4 to 27, softcore, the median day. Each item is then compared with its own middle league, and the middle item stands for its kind.
Days without a player count are skipped (3.27 has 15 of 24). Steam is only part of the players, so the figures are good for comparing leagues and nothing else.
Usage:  python supply_per_player.py [--db C:/Dev/poe2-data/poe1/poe1.duckdb]
"""
import csv, json, re, statistics as S, sys
from datetime import date, timedelta
from pathlib import Path
import duckdb
from games import GAMES, feed_leagues
db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else "C:/Dev/poe2-data/poe1/poe1.duckdb"; D = Path(__file__).resolve().parent.parent / "data" / "poe1"
P = {r["date_utc"]: float(r["average"]) for r in csv.DictReader(open(D / "players_daily.csv", encoding="utf-8")) if r["average"]}
LG = [q for q in feed_leagues(GAMES["poe1"]) if re.match(r"\d", q[0])]; V = [q[0] for q in LG]; st = {v: date.fromisoformat(s) for v, _, s, _ in LG}; c = duckdb.connect(db, read_only=True); C = "Currency/Currency"
c.execute("create temp table lg(v varchar, league varchar, s date, e date)"); c.executemany("insert into lg values (?,?,?::date,nullif(?, '')::date)", LG); on = lambda v, n: P.get((st[v] + timedelta(days=n)).isoformat())
U = {}
for v, n, p, u in c.execute("""select v,n,path,sum(u) from (select v,hour::date-s n,a i,vol_a u from trades join lg using(league) where not hardcore union all select v,hour::date-s,b,vol_b from trades join lg using(league) where not hardcore)
  join items on items.id=i where n between 4 and 27 group by all""").fetchall():
    if on(v, n): U.setdefault(p.replace("Metadata/Items/", ""), {}).setdefault(v, []).append(u / on(v, n))
M = {k: {v: S.median(x) for v, x in q.items() if len(x) >= 12} for k, q in U.items()}
KINDS = {"All items": ".", "Essences": C + "Essence", "Delirium Orbs": C + "Affliction", "Oils (Blight)": "Currency/Mushrune", "Timeless and Breach Splinters": C + r"(Legion|Breach)\w+Shard", "Divination cards": "DivinationCards/"}
kinds = {n: {v: round(S.median(M[k][v] / S.median(M[k].values()) for k in I if v in M[k]), 2) for v in V if any(v in M[k] for k in I)} for n, p in KINDS.items() if (I := [k for k in M if re.match(p, k) and len(M[k]) >= 5])}
# crafting currency in 3.27 next to 3.26, against the typical item: from the prices patch_changes.py uses
one = lambda s: c.execute("select id from items where path=?", ["Metadata/Items/" + s]).fetchone()[0]; DV, CH = one(C + "ModValues"), one(C + "RerollRare")
pr = c.execute(f"""with t as (select v,hour::date-s n,a,b,sum(vol_a) va,sum(vol_b) vb from trades join lg using(league) where not hardcore and v in ('3.26','3.27') and hour::date-s between 4 and 30 group by all),
  l as (select v,n,a i,b q,va u,vb w from t where b in ({DV},{CH}) union all select v,n,b,a,vb,va from t where a in ({DV},{CH})), r as (select v,n,sum(w)/sum(u) ch from l where i={DV} and q={CH} group by all),
  d as (select v,n,path,sum(case q when {CH} then w else w*ch end)/sum(u) p,sum(case q when {CH} then w/ch else w end) dv from l join r using(v,n) join items on items.id=i group by all) select v,path,median(p) from d group by all having count(*)>=8 and median(dv)>=5""").fetchall()
q = {}
for v, p, x in pr: q.setdefault(p.replace("Metadata/Items/", ""), {})[v] = x
r = {k: x["3.27"] / x["3.26"] for k, x in q.items() if len(x) == 2}; m = S.median(r.values())
CRAFT = {"Fossils": C + "DelveCrafting", "Catalysts": C + "JewelleryQuality", "Influenced Exalted Orbs": "AtlasExiles/AddMod", "Orbs of Annulment": C + "RemoveMod$", "Fracturing Orbs": C + "FractureRare$", "Essences": C + "Essence", "Lifeforce": "Currency/HarvestSeed", "Eldritch currency": C + "Eldritch", "Veiled Orbs": C + r"\w*Veiled", "Exalted Orbs": C + "AddModToRare$"}
craft = {n: round(S.median(r[k] / m for k in r if re.match(p, k)), 2) for n, p in CRAFT.items() if any(re.match(p, k) for k in r)}
json.dump({"kinds": kinds, "items": len([k for k in M if len(M[k]) >= 5]), "player_days": {v: sum(on(v, n) is not None for n in range(4, 28)) for v in V}, "craft_327": craft}, open(D / "supply_per_player.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
for n, x in kinds.items(): print(n, x)
print(craft)
