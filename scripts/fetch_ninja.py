"""Download poe.ninja's price history for past Path of Exile 1 leagues. Standard library only.

GGG's own trade feed starts with 3.25, so older leagues use these files: one price per item per day, from public listings.
They hold no trade volume. Source: https://poe.ninja/poe1/data, licensed CC BY-SA 3.0.
Safe to re-run: leagues already on disk are skipped.

Usage:  python fetch_ninja.py [--out C:/Dev/poe2-data] [--delay 3]
"""
import argparse, time, urllib.parse, urllib.request
from pathlib import Path
from games import DATA

LEAGUES = ("Essence Breach Legacy Harbinger Abyss Bestiary Incursion Delve Betrayal Synthesis Legion Blight Metamorph Delirium Harvest Heist "
           "Ritual Ultimatum Expedition Scourge Archnemesis Sentinel Kalandra Sanctum Crucible Ancestor Affliction Necropolis "
           "Settlers Mercenaries Keepers Mirage Allflame").split()            # the last five overlap GGG's feed and show how well the two agree
LEAGUES += ["Phrecia", "Phrecia 2.0", "Ancestors"]                       # short events; GGG's feed has their currency, these files add items
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(DATA), help="keep this outside OneDrive")
ap.add_argument("--delay", type=float, default=3)
a = ap.parse_args()
out = Path(a.out) / "poe1" / "raw_ninja"; out.mkdir(parents=True, exist_ok=True)
for n in LEAGUES:
    f = out / f"{n}.zip"
    if f.exists(): continue
    req = urllib.request.Request("https://poe.ninja/poe1/api/data/dumps/dump?name=" + urllib.parse.quote(n), headers={"User-Agent": "poe2-stat-project/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: b = r.read()
        if b[:2] != b"PK": raise ValueError("not a zip file")
        f.write_bytes(b); print(f"{n}: {len(b) / 1e6:.1f} MB", flush=True)
    except Exception as e: print(f"{n}: failed ({e}). Run again later.", flush=True)
    time.sleep(a.delay)
