"""Lists every word a submitted character may contain, so nothing else can get in: base types, unique items, gems, modifier wording and so on.
The lists come from Path of Building Community's data (MIT license, game data (c) Grinding Gear Games). Standard library only.

Run it when a new league adds items or modifiers:
    git clone --depth 1 https://github.com/PathOfBuildingCommunity/PathOfBuilding.git
    git clone --depth 1 https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2.git
    python scripts/character_terms.py --poe1 PathOfBuilding --poe2 PathOfBuilding-PoE2
Writes terms-poe1.json, terms-poe2.json and leagues.json in data/characters/.
"""
import argparse, json, re
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--poe1", required=True); ap.add_argument("--poe2", required=True); A = ap.parse_args()
OUT = Path(__file__).resolve().parent.parent / "data" / "characters"; OUT.mkdir(parents=True, exist_ok=True)
STR = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S)
unesc = lambda s: re.sub(r"\\(.)", lambda m: "\n" if m[1] in "n\n" else m[1], s, flags=re.S)
# A modifier with its numbers taken out: "+(8-12) to Strength" and "+9 to Strength" are both "# to Strength". character.js does the same.
def shape(line):
    line = re.sub(r"\{[^{}]*\}", "", line); line = re.sub(r"[+-]?\(-?[\d.]+-+[\d.]+\)", "#", line)
    return re.sub(r"\s+", " ", re.sub(r"[+-]?(?:\d[\d,]*(?:\.\d+)?|#)", "#", line)).strip()
def read(p): return p.read_text(encoding="utf-8", errors="replace")

LEAGUES = {}
for game, root in (("poe1", Path(A.poe1)), ("poe2", Path(A.poe2))):
    D = root / "src" / "Data"; mods, uniques, bases, gems, extra = set(), set(), set(), set(), set()
    for f in sorted((D / "Bases").glob("*.lua")): t = read(f); bases |= {unesc(x) for x in re.findall(r'^itemBases\["((?:[^"\\]|\\.)*)"\]' if game == "poe1" else r'^\tname = "((?:[^"\\]|\\.)*)"', t, re.M)}; mods |= {shape(y) for x in re.findall(r'implicit = "((?:[^"\\]|\\.)*)"', t) for y in unesc(x).split("\n")}
    for f in sorted((D / "Uniques").rglob("*.lua")):
        t = read(f)
        for block in re.findall(r"\[\[\s*\n(.*?)\]\]", t, re.S):
            L = [x.strip() for x in block.strip().split("\n")]
            if len(L) > 1: uniques.add(L[0]); mods |= {shape(x) for x in L[2:] if not re.match(r"^(Variant|Source|League|Requires|Implicits|Has Alt|Selected|Version|Upgrade|Limited to|Radius|Sockets|LevelReq|Item Level):?", x)}
        if f.parent.name == "Special": uniques |= {unesc(x) for x in STR.findall(t) if re.fullmatch(r"[A-Z][A-Za-z' ,-]{3,40}", x)}; mods |= {shape(y) for x in STR.findall(t) for y in unesc(x).split("\n")}
    for f in sorted(D.glob("*.lua")):
        if re.match(r"(Mod|Enchantment|Crucible|ClusterJewels|Vestigial|BeastCraft|CharmEmp|Liquid|Verisium|Tattoo|Essence|TradeSiteStats)", f.name):
            t = read(f)
            if f.name == "ModCache.lua": S = [unesc(x) for x in re.findall(r'^c\["((?:[^"\\]|\\.)*)"\]', t, re.M)]
            else: S = [unesc(x) for x in STR.findall(t)]
            mods |= {shape(y) for x in S for y in x.split("\n")}
        if f.name == "Gems.lua": gems |= {unesc(x) for x in re.findall(r'\bname = "((?:[^"\\]|\\.)*)"', read(f))}
        if f.name == "ModRunes.lua": extra |= {unesc(x) for x in re.findall(r'^\t\["((?:[^"\\]|\\.)*)"\]', read(f), re.M)}
        if f.name == "TattooPassives.lua": extra |= {unesc(x) for x in re.findall(r'\["dn"\] = "((?:[^"\\]|\\.)*)"', read(f))}
    mods |= {shape(re.sub(r"\{\d*(:[^{}]*)?\}", "#", y)) for x in re.findall(r'\btext="((?:[^"\\]|\\.)*)"', read(D / "StatDescriptions" / "stat_descriptions.lua")) for y in unesc(x).split("\n")}
    for f in sorted((D / "Skills").glob("*.lua")): gems |= {unesc(x) for x in re.findall(r'^\s*name = "((?:[^"\\]|\\.)*)"', read(f), re.M)}
    tree = sorted((root / "src" / "TreeData").glob("*_*/tree.lua"), key=lambda p: [int(x) for x in re.findall(r"\d+", p.parent.name)])[-1]; t = read(tree)
    if game == "poe1":
        a, b = t.index('["classes"]'), t.index('["constants"]'); L = re.findall(r'^\t{3}(\t{0,2})\["name"\] = "([^"]*)"', t[a:b], re.M); classes, got = {}, []
        for tabs, n in L:
            if tabs: got.append(n)
            else: classes[n], got = got, []
        classes["Ranger"].append("Raider")          # renamed Warden in 3.25
        second = re.findall(r'\["name"\] = "([^"]*)"', t[:a])
        node = {i: (unesc(n), k) for i, body in re.findall(r"^\t\t\[(\d+)\] = \{\n(.*?)^\t\t\}", t, re.M | re.S) if (n := (re.search(r'\["name"\] = "((?:[^"\\]|\\.)*)"', body) or [0, ""])[1]) and (k := "keystone" if '["isKeystone"]' in body else "notable" if '["isNotable"]' in body else "mastery" if '["isMastery"]' in body else "")}
    else:
        c = json.loads(read(tree.with_name("tree.json"))); classes = {x["name"]: [a["name"] for a in (x["ascendancies"].values() if isinstance(x.get("ascendancies"), dict) else x.get("ascendancies") or [])] for x in c["classes"]}; second = []
        node = {str(i): (n["name"], "keystone" if n.get("isKeystone") else "notable") for i, n in c["nodes"].items() if n.get("name") and (n.get("isKeystone") or n.get("isNotable"))}
        bases |= {unesc(x) for x in STR.findall(read(D / "RenamedBases_1_0.lua")) if not x.startswith("Metadata/")}
    spectres = {i: unesc(n) for i, n in re.findall(r'^minions\["([^"]+)"\] = \{\n\s*name = "((?:[^"\\]|\\.)*)"', read(D / "Spectres.lua"), re.M)}
    names = {n for n, _ in node.values()}; mods |= {shape(f"Allocates {n}") for n in names} | {shape(f"1 Added Passive Skill is {n}") for n in names}
    if game == "poe1": mods |= {shape("1 Added Passive Skill is " + unesc(x)) for x in re.findall(r'"([A-Z][A-Za-z\' -]+)"', read(D / "ClusterJewels.lua"))}
    # A few modifiers are one word, such as Historic. Most one-word texts in the files are something else, such as affix names, so these come from the lists of real modifier lines only
    single = {unesc(x) for x in re.findall(r'^c\["([A-Z][a-z]+(?:-[A-Z][a-z]+)?)"\]', read(D / "ModCache.lua"), re.M)} | set(re.findall(r'\btext="([A-Z][a-z]+(?:-[A-Z][a-z]+)?)"', read(D / "StatDescriptions" / "stat_descriptions.lua")))
    M = root / "src" / "Modules"; conf = read(M / "ConfigOptions.lua"); stats = read(M / "BuildDisplayStats.lua")
    settings = set(re.findall(r'var = "(\w+)"', conf)) - {"customMods"}; choices = {x for x in re.findall(r'val\s*=\s*"((?:[^"\\]|\\.)*)"', conf)}
    stat = set(re.findall(r'stat = "([\w:]+)"', stats)); stat |= {a + b for a, b in re.findall(r'stat = "(\w+)", childStat = "(\w+)"', stats)}
    i = stats.find("extraSaveStats = {"); stat |= set(re.findall(r'"([\w:]+)"', stats[i:stats.index("}", i)])) if i > 0 else set()
    ok = lambda s: 1 < len(s) <= 260 and re.search(r"[a-z]", s) and (" " in s or not re.search(r"[a-z\d#][A-Z]|_|#", s)) and not re.search(r"[<>{}\[\]\\|=_^]|https?:|Metadata/|\.dds|\.png", s)
    out = dict(source=f"Path of Building Community, tree {tree.parent.name}", classes=classes, second=second, bases=sorted(bases), uniques=sorted(u for u in uniques if not re.search(r"[a-z][A-Z]|[<>{}\[\]]", u)), gems=sorted(g for g in gems if ok(g)), extra=sorted(x for x in extra if x),
               settings=sorted(settings), choices=sorted(choices), stats=sorted(stat), spectres=dict(sorted(spectres.items())), nodes={i: [n, k[0]] for i, (n, k) in sorted(node.items(), key=lambda x: int(x[0]))}, mods=sorted(m for m in mods if ok(m) and (" " in m or m in single) and not re.search(r"FIX ME|%[sd]|^of (the )?[A-Z]|^[-/(]|^(str|dex|int)_", m)))
    p = OUT / f"terms-{game}.json"; p.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    SITE_DATA = OUT.parent / ("poe1/site_data.json" if game == "poe1" else "site_data.json")
    LEAGUES[game] = [l["name"] for l in reversed(json.loads(read(SITE_DATA))["leagues"])][:8] + ["Standard"]
    print(game, tree.parent.name, {k: len(v) for k, v in out.items() if k != "source"}, p.stat().st_size // 1024, "KB"); print(" ", out["classes"])
(OUT / "leagues.json").write_text(json.dumps(LEAGUES, ensure_ascii=False, indent=1), encoding="utf-8")
