"""Everything that differs between the two games: leagues, dates, currencies and file locations. Used by the other scripts."""
import argparse, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("POE_DATA", "C:/Dev/poe2-data"))          # trade history and other big files, outside the repository
CUR, CARD = "Metadata/Items/Currency/", "Metadata/Items/DivinationCards/DivinationCard"

# version, site name, name in the trade feed, launch day, first day no longer counted (the next league or the league's end), paid league with a free weekend
POE2 = dict(key="poe2", dir="", db="poe2.duckdb",
    leagues=[("0.1", "Early Access launch", "Early Access", "2024-12-06", "2025-04-04", 0), ("0.2", "Dawn of the Hunt", "Dawn of the Hunt", "2025-04-04", "2025-08-29", 0),
             ("0.3", "Rise of the Abyssal", "Rise of the Abyssal", "2025-08-29", "2025-12-12", 1), ("0.4", "Fate of the Vaal", "Fate of the Vaal", "2025-12-12", "2026-05-29", 1),
             ("0.5", "Runes of Aldur", "Runes of Aldur", "2026-05-29", "2026-09-04", 1), ("0.5.5", "Forbidden Rites", "Forbidden Rites", "2026-09-04", "2026-12-08", 0),
             ("1.0", "Conquerors of Wraeclast", "Conquerors of Wraeclast", "2026-12-11", "", 0)],
    last_day={"0.1": 118, "0.2": 144, "0.3": 100, "0.4": 163, "0.5": 97, "0.5.5": 93},        # last full day of player counts used in the story analysis
    feed_end={"0.1": "2025-04-04"},                                                           # 0.1 carries on as the permanent league, so its trades are cut here
    items={"exalted": CUR + "CurrencyAddModToRare", "chaos": CUR + "CurrencyRerollRare", "annulment": CUR + "CurrencyRemoveMod", "whittling": CUR + "OmenOnChaosLowestLevelMod",
           "fracturing": CUR + "CurrencyFractureRare", "perfect_exalted": CUR + "CurrencyAddModToRare3", "perfect_chaos": CUR + "CurrencyRerollRare3",
           "light": CUR + "OmenOnAnnulRemoveAbyssMod", "hinekora": CUR + "CurrencyHinekorasLock", "mirror": CUR + "CurrencyDuplicate"},
    code={"exalted": "ex", "chaos": "ch", "annulment": "ann", "whittling": "whi", "fracturing": "fra", "perfect_exalted": "pex", "perfect_chaos": "pch", "light": "lig", "hinekora": "hin", "mirror": "mir"},
    key_events=[("temporalis", "2025-01-02 22:26"), ("p011", "2025-01-16 20:00"), ("ritual02", "2025-04-08 04:04"), ("p020g", "2025-05-01 03:28"), ("p021", "2025-06-05 23:32"), ("poe326", "2025-06-13 20:00"),
       ("poe327", "2025-10-31 19:00"), ("temple_up", "2025-12-22 05:17"), ("holten", "2025-12-30 08:05"), ("temple_nerf", "2026-01-03 01:11"), ("poe328", "2026-03-06 19:00"), ("ritual05", "2026-06-02 07:52"), ("lock", "2026-06-06 00:39"),
       ("p052", "2026-06-11 22:28"), ("poe329", "2026-07-24 20:00"), ("trial", "2026-09-07 00:45"), ("reveal", "2026-11-06 20:30"), ("poe330", "2026-11-13 20:00")],
    min_units={"mirror": 3, "hinekora": 3}, now="1.0", basic=["ex", "ch", "ann", "mir"], outlook=["ex", "ch", "mir"], cut={"0.5": 97}, together={"0.5.5": "0.5"})

L1 = """1.0|Domination and Nemesis|2013-10-23|2014-03-03;1.1|Ambush and Invasion|2014-03-05|2014-08-18;1.2|Rampage and Beyond|2014-08-20|2014-12-10;1.3|Torment and Bloodlines|2014-12-12|2015-03-30
2.0|Warbands and Tempest|2015-07-10|2015-09-28;2.1|Talisman|2015-12-11|2016-02-29;2.2|Perandus|2016-03-04|2016-05-30;2.3|Prophecy|2016-06-03|2016-08-29;2.4|Essence|2016-09-02|2016-11-28
2.5|Breach|2016-12-02|2017-02-27;2.6|Legacy|2017-03-03|2017-07-31;3.0|Harbinger|2017-08-04|2017-12-04;3.1|Abyss|2017-12-08|2018-02-26;3.2|Bestiary|2018-03-02|2018-05-28
3.3|Incursion|2018-06-01|2018-08-28;3.4|Delve|2018-08-31|2018-12-03;3.5|Betrayal|2018-12-07|2019-03-05;3.6|Synthesis|2019-03-08|2019-06-03;3.7|Legion|2019-06-07|2019-09-02
3.8|Blight|2019-09-06|2019-12-09;3.9|Metamorph|2019-12-13|2020-03-09;3.10|Delirium|2020-03-13|2020-06-15;3.11|Harvest|2020-06-19|2020-09-14;3.12|Heist|2020-09-18|2021-01-11
3.13|Ritual|2021-01-15|2021-04-12;3.14|Ultimatum|2021-04-16|2021-07-19;3.15|Expedition|2021-07-23|2021-10-18;3.16|Scourge|2021-10-22|2022-02-01;3.17|Archnemesis|2022-02-04|2022-05-10
3.18|Sentinel|2022-05-13|2022-08-16;3.19|Kalandra|2022-08-19|2022-12-06;3.20|Sanctum|2022-12-09|2023-04-04;3.21|Crucible|2023-04-07|2023-08-15;3.22|Ancestor|2023-08-18|2023-12-05
3.23|Affliction|2023-12-08|2024-03-26;3.24|Necropolis|2024-03-29|2024-07-23;3.25|Settlers|2024-07-26|2025-06-09;3.26|Mercenaries|2025-06-13|2025-10-27;3.27|Keepers|2025-10-31|2026-03-02
3.28|Mirage|2026-03-06|2026-07-20;3.29|Allflame|2026-07-24|2026-11-10;3.30|Covens|2026-11-13|"""
POE1 = dict(key="poe1", dir="poe1", db="poe1.duckdb",
    leagues=[(v, n, n, s, e, 0) for v, n, s, e in (x.split("|") for x in L1.replace("\n", ";").split(";"))],
    last_day={}, feed_end={}, feed_from="3.25",                                               # GGG's trade feed starts with 3.25; older prices come from poe.ninja (analyze_long.py)
    # Short events with their own economy, run beside a league. Necro Settlers (November 2024) is left out: most currencies had too few trades on most days.
    events=[("Phrecia", "Legacy of Phrecia", "Phrecia", "2025-02-20", "2025-04-23", "3.25"), ("Phrecia 2", "Legacy of Phrecia 2.0", "Phrecia 2.0", "2026-01-29", "2026-02-19", "3.27"),
            ("Ancestors", "Ancestors event", "Ancestors", "2026-06-25", "2026-07-16", "3.28")],
    items={"exalted": CUR + "CurrencyAddModToRare", "chaos": CUR + "CurrencyRerollRare", "annulment": CUR + "CurrencyRemoveMod", "fracturing": CUR + "CurrencyFractureRare",
           "valdo": CUR + "CurrencyValdoPuzzleBox", "mirror_shard": CUR + "CurrencyDuplicateShard", "apothecary": CARD + "TheApothecary", "hinekora": CUR + "CurrencyHinekorasLock",
           "house": CARD + "HouseOfMirrors", "mirror": CUR + "CurrencyDuplicate"},
    code={"exalted": "ex", "chaos": "ch", "annulment": "ann", "fracturing": "fra", "valdo": "val", "mirror_shard": "msh", "apothecary": "apo", "hinekora": "hin", "house": "hou", "mirror": "mir"},
    key_events=[("scry", "2024-07-29 08:35"), ("p3251", "2024-08-14 21:00"), ("ea", "2024-12-06 19:00"), ("unravel", "2025-06-30 23:00"), ("valdo5", "2025-07-22 23:33"), ("p03", "2025-08-29 20:00"), ("p327c", "2025-11-12 22:30"),
       ("p04", "2025-12-12 19:00"), ("memory", "2026-03-11 04:14"), ("p328c", "2026-03-17 22:32"), ("p05", "2026-05-29 20:00"), ("p3291", "2026-07-30 21:31"), ("infamy", "2026-08-12 21:30"), ("p055", "2026-09-04 20:00"),
       ("loot330", "2026-11-19 20:32"), ("p10", "2026-12-11 19:00")],
    min_units={"mirror": 3, "hinekora": 3, "house": 3, "apothecary": 3, "mirror_shard": 3}, now="3.30", basic=["ex", "ch", "ann", "mir"], outlook=["ex", "ch", "mir"], cut={}, together={})
GAMES = {"poe1": POE1, "poe2": POE2}


def parse(doc, db=False):
    """Command line shared by the scripts: which game, and where its database is."""
    ap = argparse.ArgumentParser(description=doc.split("\n")[0])
    ap.add_argument("--game", choices=GAMES, default="poe2")
    if db: ap.add_argument("--db", default="", help="default: poe1.duckdb or poe2.duckdb in the data folder")
    a, _ = ap.parse_known_args(); g = GAMES[a.game]
    if db and not a.db: a.db = str(DATA / g["db"])
    a.g = g; a.out = ROOT / "data" / g["dir"]
    return a


def feed_leagues(g):
    """Leagues with trade data: (version, name in the feed, launch, last day to count or '')."""
    x = [q for q in g["leagues"]]
    if g.get("feed_from"): x = x[[q[0] for q in x].index(g["feed_from"]):]
    return [(v, f, s, g["feed_end"].get(v, "")) for v, _, f, s, _, _ in x] + [(v, f, s, "") for v, _, f, s, _, _ in g.get("events", [])]

def weeks_ahead(day):
    """The weeks a forecast covers, from the last full day we have: the next three, and then two more, two weeks apart."""
    w = (day - 1) // 7 + 1; return [w + k for k in (1, 2, 3, 5, 7)]
def days_ahead(day, works):
    """The two league days a price forecast is for: the next two of a fixed list. Late in a league, when too few past leagues lasted that long, days closer by."""
    x = []
    for d in [d for d in (30, 58, 90, 118) if d - 2 > day] + [day + 28, day + 21, day + 14, day + 7]:
        if len(x) < 2 and d not in x and works(d): x.append(d)
    return sorted(x)

def calm_days(last):
    """The days a running league is measured on, once it has enough of them: 15 to 60, like finished leagues. Before that, days 4 to 12."""
    return (15, min(60, last)) if last >= 21 else (4, min(12, last))

def add_stay(proj):
    """Test the laziest forecast, that nothing changes, on the same leagues as ours: its typical miss, and how often ours came closer."""
    from math import exp, log; from statistics import median
    for k, p in proj.items():
        if not isinstance(p, dict): continue
        for q in p.values():
            if not isinstance(q, dict): continue
            r = {v: log(x / (p.get("now") or proj["recent"])) for v, x in q["each"].items()}; miss = lambda x: 100 * (exp(abs(x)) - 1)
            ours = {v: miss(median(y for u, y in r.items() if u != v) - x) for v, x in r.items()}; stay = {v: miss(x) for v, x in r.items()}
            q["stay"] = round(median(stay.values())); q["closer"] = sum(ours[v] < stay[v] for v in r)
    return proj
