"""Downloads every submitted character from the server and writes the public files. GitHub runs it once a day (.github/workflows/characters.yml).
Standard library only. Usage:  python scripts/fetch_characters.py OUTPUT_FOLDER [--api http://127.0.0.1:8787]
"""
import argparse, csv, gzip, io, json, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path
R = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--api", default=json.loads((R / "data/characters/api.json").read_text())["url"]); A = ap.parse_args()
if not A.api: raise SystemExit("The server isn't set up yet: data/characters/api.json has no address.")
OUT = Path(A.out); OUT.mkdir(parents=True, exist_ok=True)

def get(path):
    for n in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(A.api.rstrip("/") + path, headers={"user-agent": "wraeclast-by-the-numbers daily download"}), timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503): raise
        except OSError: pass
        time.sleep(20 * (n + 1))
    raise SystemExit("The server did not answer. The files of the day before stay as they are.")

rows, after = [], ""
while True:
    p = get(f"/v1/characters?limit=40&after={after}"); rows += p["characters"]; after = p["next"]
    if not after: break
    time.sleep(1.1)          # stays under 60 requests a minute
assert len({r["id"] for r in rows}) == len(rows)

STATS = ["Life", "EnergyShield", "Mana", "Armour", "Evasion", "TotalEHP", "FireResist", "ColdResist", "LightningResist", "ChaosResist", "TotalDPS", "CombinedDPS", "FullDPS", "EffectiveMovementSpeedMod"]
YES = lambda x: 1 if x else 0; LIST = lambda x: "[" + " | ".join(x) + "]" if x else ""          # the bracket keeps Excel from reading "+10 to Strength" as a formula
def table(head, body):
    f = io.StringIO(newline=""); w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(body); return f.getvalue().encode()
def pack(name, data): (OUT / name).write_bytes(gzip.compress(data, 9, mtime=0))
(OUT / "characters.csv").write_bytes(table(["id", "week", "game", "league", "hardcore", "ssf", "ruthless", "platform", "level", "class", "ascendancy", "second_ascendancy", "main_skill", "keystones", "uniques", "items", "items_from_game", "lines_removed"] + STATS,
    ([r["id"], r["week"], r["game"], r["league"], YES(r.get("hardcore")), YES(r.get("ssf")), YES(r.get("ruthless")), r.get("platform", ""), r["level"], r["class"], r.get("ascendancy", ""), r.get("second_ascendancy", ""), r.get("main_skill", ""), LIST(r.get("keystones")), LIST([i["name"] for i in r["items"] if i.get("name")]), len(r["items"]), r["items_from_game"], r["lines_removed"]] + [r.get("stats", {}).get(s, "") for s in STATS] for r in rows)))
COLS = ["slot", "rarity", "name", "base", "item_level", "quality", "sockets", "armour", "evasion", "energy_shield", "ward"]
pack("items.csv.gz", table(["character", "game"] + COLS + ["influences", "flags", "runes", "from_game", "implicit", "other_mods"],
    ([r["id"], r["game"]] + [i.get(c, "") for c in COLS] + [LIST(i.get("influences")), LIST(i.get("flags")), LIST(i.get("runes")), YES(i.get("imported")), LIST([m["text"] for m in i.get("mods", []) if "implicit" in m.get("kind", [])]), LIST([m["text"] for m in i.get("mods", []) if "implicit" not in m.get("kind", [])])] for r in rows for i in r["items"])))
pack("characters.jsonl.gz", "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows).encode())
(OUT / "README.md").write_text(f"""# Submitted characters

{len(rows):,} characters, level 90 or above, made {datetime.now(timezone.utc):%Y-%m-%d}. License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit "Wraeclast by the numbers".

- `characters.csv`: one row per character
- `items.csv.gz`: one row per item
- `characters.jsonl.gz`: the full records, one JSON object per line. Fields are explained in [api/README.md](https://github.com/DBAggie/wraeclast-by-the-numbers/blob/main/api/README.md)

Players chose to take part, so this is not a fair sample of everyone who plays. Characters can't be verified; `items_from_game` says how many items came straight from the game.
Players can delete their character. This branch is replaced every day and keeps no history, so please use the newest files. Please don't try to find out who a character belongs to.

[Add your own character](https://dbaggie.github.io/wraeclast-by-the-numbers/characters.html). This isn't affiliated with or endorsed by Grinding Gear Games in any way.
""", encoding="utf-8", newline="\n")
print(len(rows), "characters")
