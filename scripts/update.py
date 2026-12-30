"""Everything that has to happen to bring the site's data up to date, in the right order. Stops at the first step that fails.

Trade history and other big files live in the data folder: POE_DATA, or C:/Dev/poe2-data. The trade files are deleted once they are in the database.
Usage:  python scripts/update.py                everything: download, work out, export
        python scripts/update.py --no-download  only work everything out again from what is already here
"""
import os, subprocess, sys, time
from pathlib import Path
from games import DATA, ROOT
S = ROOT / "scripts"; ONE = ["--game", "poe1"]
GET = [["fetch_exchange", "--db", "--workers", "4", "--delay", "0.2"], ["fetch_exchange", *ONE, "--db", "--workers", "4", "--delay", "0.2"], ["build_db"], ["build_db", *ONE],
       ["fetch_players", "--add"], ["fetch_players", *ONE, "--add"], ["fetch_steam_extra"], ["fetch_consoles"]]
WORK = [[n, *g] for g in ([], ONE) for n in ("retention", "analyze_economy", "analyze_story")] + [
    ["holidays"], ["analyze_long"], ["compare_games"], ["weekday"], ["sensitivity"], ["trading"], ["categories"], ["categories", *ONE], ["supply_per_player"], ["patch_changes"], ["reviews"],
    ["market"], ["market", *ONE], ["market_other"], ["export_site"], ["export_poe1"]]
NINJA = {"market_other"}          # needs poe.ninja's files. Without them, what is in data/ stays

def run(step):
    name, *rest = step; t = time.time()
    if name in NINJA and not (DATA / "poe1" / "raw_ninja").exists(): print(f"   -  {name}: poe.ninja files aren't here, kept as it was", flush=True); return
    r = subprocess.run([sys.executable, str(S / f"{name}.py"), *rest], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=os.environ | {"PYTHONIOENCODING": "utf-8"})
    last = (r.stdout.strip().splitlines() or [""])[-1][:160]; print(f"{time.time() - t:4.0f}s {' '.join(step)}: {last}", flush=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-3000:], sep="\n"); sys.exit(f"Stopped: {' '.join(step)} failed.")

if __name__ == "__main__":
    for s in ([] if "--no-download" in sys.argv else GET): run(s)
    if "--no-download" not in sys.argv:
        for f in [*(DATA / "raw_exchange").glob("*"), *(DATA / "poe1" / "raw_exchange").glob("*")]:
            if f.is_file() and os.environ.get("CI"): f.unlink()          # on GitHub: they are in the database now
    for s in WORK: run(s)
    print("Data is up to date.")
