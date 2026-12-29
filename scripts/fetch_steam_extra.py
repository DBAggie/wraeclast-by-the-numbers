"""Steam reviews by month and day, and today's achievement shares, for both games. Standard library only. Re-run any time: days already saved are kept.

Writes data/reviews_monthly.csv, reviews_daily.csv (Steam only gives the last 30 days, so it grows with every run) and achievements.csv (one snapshot per day).
Usage:  python fetch_steam_extra.py
"""
import csv, json, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "data"; APPS = {"poe1": 238960, "poe2": 2694490}; now = datetime.now(timezone.utc)
def get(u):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "wraeclast-by-the-numbers"}), timeout=60) as r: return json.load(r)
        except Exception:
            if k == 3: raise
            time.sleep(5 * (k + 1))
def merge(name, head, new, keys):
    p = D / name; old = {tuple(r[k] for k in keys): r for r in csv.DictReader(open(p, encoding="utf-8"))} if p.exists() else {}
    old.update({tuple(str(r[k]) for k in keys): r for r in new})
    with open(p, "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, head, lineterminator="\n"); w.writeheader(); w.writerows(old[k] for k in sorted(old))
    print(name, len(new), "read,", len(old), "kept")
day = lambda t, f: datetime.fromtimestamp(t, timezone.utc).strftime(f); mo, da, ac = [], [], []
for g, app in APPS.items():
    r = get(f"https://store.steampowered.com/appreviewhistogram/{app}?l=english")["results"]; assert r["rollup_type"] == "month"
    row = lambda x, f, k: {"game": g, k: day(x["date"], f), "up": x["recommendations_up"], "down": x["recommendations_down"]}
    mo += [row(x, "%Y-%m", "month") for x in r["rollups"]]; da += [row(x, "%Y-%m-%d", "date_utc") for x in r["recent"] if day(x["date"], "%Y-%m-%d") < now.strftime("%Y-%m-%d")]
    ac += [{"date_utc": now.strftime("%Y-%m-%d"), "game": g, "name": x["name"], "percent": x["percent"]} for x in get(f"https://api.steampowered.com/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/?gameid={app}")["achievementpercentages"]["achievements"]]
merge("reviews_monthly.csv", ["game", "month", "up", "down"], mo, ["game", "month"]); merge("reviews_daily.csv", ["game", "date_utc", "up", "down"], da, ["game", "date_utc"])
merge("achievements.csv", ["date_utc", "game", "name", "percent"], ac, ["date_utc", "game", "name"])
