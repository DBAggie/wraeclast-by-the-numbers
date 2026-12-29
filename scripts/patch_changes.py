"""What balance changes did to prices, and how the market fills after a launch. Needs: pip install duckdb. Writes data/patch_changes.json (both games).

CHANGES lists each change in GGG's patch notes that should clearly push the price of a traded item one way, whatever the price then did. Left out: changes that pull both ways, items that
were removed or are new, and items used as the yardstick. Price: median of the daily prices on the same days of the league (day 4 to 30, or as far as both leagues have run), softcore.
"times": new price / old price, divided by the same figure for the typical item, so that a change in the value of the Chaos Orb itself drops out. "beats": percent of items that moved less that way.
Usage:  python patch_changes.py [--poe1 C:/Dev/poe2-data/poe1/poe1.duckdb] [--poe2 C:/Dev/poe2-data/poe2.duckdb]
"""
import json, re, statistics as S, sys
from pathlib import Path
import duckdb
from games import GAMES, feed_leagues
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
DB = {"poe1": arg("--poe1", "C:/Dev/poe2-data/poe1/poe1.duckdb"), "poe2": arg("--poe2", "C:/Dev/poe2-data/poe2.duckdb")}; F = "https://www.pathofexile.com/forum/view-thread/"; C = "Currency/Currency"
CHANGES = {"poe1": [   # league, item, pattern of its path, expected direction, kind, what GGG changed, source
  ("3.26", "Orb of Regret", C + "PassiveRefund$", 1, "drop", "Lower drop chance", F + "3787013"),
  ("3.28", "Exalted Orb", C + "AddModToRare$", -1, "drop", "More common", F + "3913392"),
  ("3.28", "Regal Orb", C + "UpgradeMagicToRare$", -1, "drop", "More common", F + "3913392"),
  ("3.28", "Fracturing Orb", C + "FractureRare$", -1, "drop", "Added to the core drop pool", F + "3913392"),
  ("3.28", "Ancient Orb", C + "RerollUnique$", -1, "drop", "Added to the core drop pool", F + "3913392"),
  ("3.28", "Fossils", C + "DelveCrafting", 1, "drop", "Only from Delve, but more common there", F + "3913392"),
  ("3.29", "Chromatic Orb", C + "RerollSocketColours$", 1, "drop", "Rarer, and no longer sold by vendors", F + "3985332"),
  ("3.29", "Catalysts", C + "JewelleryQuality", 1, "drop", "Only from Ultimatum", F + "3985332"),
  ("3.29", "Timeless Splinters", C + r"Legion\w+Shard$", 1, "drop", "Only from Legion and Kingsmarch maps", F + "3985332"),
  ("3.29", "Reflecting Mist", "Currency/ReflectiveMist$", -1, "drop", "Drops much more often, and is weaker", F + "3985332"),
  ("3.30", "Orb of Chance", C + "UpgradeRandomly$", 1, "drop", "Much rarer, and no longer sold by vendors", F + "4013680"),
  ("3.30", "Foulborn Regal, Exalted and Augmentation", C + "Mutated(UpgradeMagicToRare|AddModToRare|AddModToMagic)$", -1, "drop", "Added to the core drop pool on day 6", F + "4017726")],
 "poe2": [
  ("0.4", "Omens of Homogenising Exaltation and Coronation", r"Currency/OmenOn(Exalt|Regal)AddExistingModType$", 1, "drop", "No longer drop", F + "3883495"),
  ("0.5", "Greater and Perfect Chaos, Regal and Exalted Orbs", C + r"(RerollRare|UpgradeMagicToRare|AddModToRare)[23]$", 1, "drop", "Somewhat rarer", F + "3932540"),
  ("0.5", "Greater and Perfect Transmutation and Augmentation", C + r"(UpgradeToMagic|AddModToMagic)[23]$", 1, "drop", "Much rarer", F + "3932540"),
  ("1.0", "Fracturing Orb", C + "FractureRare$", -1, "use", "Needs four affixes that can be fractured. Desecrated ones no longer count", "https://comicbook.com/gaming/news/path-of-exile-2-1-0-patch-notes-officially-revealed-bringing-major-changes-to-the-game/")]}
out = {}
for g, db in DB.items():
    G = GAMES[g]; c = duckdb.connect(db, read_only=True); M = "Metadata/Items/"; one = lambda s: c.execute("select id from items where path=?", [s]).fetchone()[0]
    D, E, H = one(M + "Currency/CurrencyModValues"), one(G["items"]["exalted"]), one(G["items"]["chaos"]); LG = [q for q in feed_leagues(G) if re.match(r"\d", q[0])]; V = [q[0] for q in LG]
    c.execute("create temp table lg(v varchar, league varchar, s date, e date)"); c.executemany("insert into lg values (?,?,?::date,nullif(?, '')::date)", LG)
    c.execute("create temp table t as select v,hour::date-s n,a,b,sum(vol_a) va,sum(vol_b) vb from trades join lg using(league) where not hardcore and hour::date-s between 0 and 30 and (e is null or hour::date<e) and hour::date < (select max(hour)::date from trades) group by all")
    c.execute(f"create temp table rate as select v,n,sum(case when i={E} then u end)/sum(case when i={E} then w end) ex,sum(case when i={H} then u end)/sum(case when i={H} then w end) ch from (select v,n,a i,va u,vb w from t where b={D} union all select v,n,b,vb,va from t where a={D}) where i in ({E},{H}) group by all")
    c.execute(f"create temp table pr as select v,n,path,sum(dv)/sum(u)*any_value(ch) p,sum(u) u,sum(dv) dv from (select v,n,i,u,ch,case q when {D} then w when {E} then w/ex else w/ch end dv from (select v,n,a i,b q,va u,vb w from t where b in ({D},{E},{H}) union all select v,n,b,a,vb,va from t where a in ({D},{E},{H})) join rate using(v,n)) join items on items.id=i where dv is not null group by all")
    last = dict(c.execute("select v,max(n) from t group by 1").fetchall()); rows, typ = [], {}
    def moves(a, b):
        hi = min(30, last[a], last[b]); q = {}
        for v, path, p, u, dv, k in c.execute("select v,path,median(p),median(u),median(dv),count(*) from pr where v in (?,?) and n between 4 and ? group by 1,2", [a, b, hi]).fetchall():
            if k >= 5 and dv >= 5: q.setdefault(path.replace(M, ""), {})[v] = (p, u)
        r = {k: (x[b][0] / x[a][0], x[b][1] / x[a][1], x[a][0], x[b][0]) for k, x in q.items() if a in x and b in x}; m = S.median(z[0] for z in r.values()); return {k: (z[0] / m, *z[1:]) for k, z in r.items()}, hi, m
    for v, item, pat, way, kind, what, src in CHANGES[g]:
        a = V[V.index(v) - 1]; r, hi, m = moves(a, v); hit = [k for k in r if re.match(pat, k)]
        if not hit: print("no price:", g, v, item); continue
        x = S.median(r[k][0] for k in hit); rest = [z[0] for k, z in r.items() if k not in hit]
        rows.append({"v": v, "before": a, "item": item, "n": len(hit), "way": way, "kind": kind, "what": what, "src": src, "old": S.median(r[k][2] for k in hit), "new": S.median(r[k][3] for k in hit), "raw": S.median(r[k][3] / r[k][2] for k in hit),
                     "times": x, "units": S.median(r[k][1] for k in hit), "beats": round(100 * sum((z < x) if way > 0 else (z > x) for z in rest) / len(rest)), "of": len(rest), "days": hi}); typ[f"{a}>{v}"] = m
    fill = {v: {n: k for n, k in c.execute("select n,count(distinct path) from pr where v=? and n in (0,1,2,3,7,14,30) group by 1", [v]).fetchall()} for v in V}
    first = {v: c.execute("select date_diff('hour', (select min(hour) from trades where league=?), min(hour)) from trades where league=? and not hardcore and (a=? or b=?)", [lg, lg, one(G["items"]["mirror"]), one(G["items"]["mirror"])]).fetchone()[0] for v, lg, _, _ in LG}
    out[g] = {"rows": rows, "typical": typ, "goods": fill, "first_mirror_hours": first}
    for q in rows: print(g, q["v"], q["item"][:44].ljust(44), "n", q["n"], f"{q['old']:.3g} > {q['new']:.3g} c", "times %.2f" % q["times"], "units x%.2f" % q["units"], "beats", q["beats"], "of", q["of"], "expected", "up" if q["way"] > 0 else "down", "OK" if (q["times"] > 1) == (q["way"] > 0) else "MISS")
    print(fill, first)
json.dump(out, open(Path(__file__).resolve().parent.parent / "data" / "patch_changes.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), default=float)
