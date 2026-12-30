"""Turn the CSVs in data/ into the one file the website reads: data/site_data.json. Standard library only.
Run after fetch_players.py, retention.py, analyze_economy.py, analyze_story.py, holidays.py and compare_games.py."""
import csv, json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; D = ROOT / "data"
read = lambda n: list(csv.DictReader(open(D / n, encoding="utf-8")))
# version, name, launch, player days shown (0.5 stops where Forbidden Rites starts), last 7 full days before the previous league closed
L = [("0.1", "Early Access launch", "2024-12-06", 119, None), ("0.2", "Dawn of the Hunt", "2025-04-04", 145, "2025-03-28"),
     ("0.3", "Rise of the Abyssal", "2025-08-29", 102, "2025-08-19"), ("0.4", "Fate of the Vaal", "2025-12-12", 165, "2025-12-01"),
     ("0.5", "Runes of Aldur", "2026-05-29", 98, "2026-05-18"), ("0.5.5", "Forbidden Rites", "2026-09-04", 95, "2026-08-28"),
     ("1.0", "Conquerors of Wraeclast", "2026-12-11", 999, "2026-11-30")]
SHORT = [("Free weekend to", "Free weekend"), ("Temporalis dup", "Temporalis duplication exploit fixed"), ("Freedom of Faith", "Ritual tablet exploit fixed, bans announced"),
         ("Temple rooms made", "Temple rooms made more rewarding"), ("Many more rare", "Many more rare monsters in endgame temples"), ("Low-level crystal", "Low-level crystal farming blocked"),
         ("Holten beacon", "Holten beacon trick switched off; temple drops raised"), ("Diminishing", "Diminishing returns on stacked temple rooms"), ("Larger stable", "Temples made easier to grow"),
         ("Medallion limit", "Temple medallion limit undone"), ("Ritual reroll", "Ritual reroll discount capped at 90%"), ("Hinekora's Lock crafting", "Hinekora's Lock crafting outcome disabled"),
         ("Hinekora's Lock bug", "Hinekora's Lock bug fixed"), ("Juatalotli", "Juatalotli's Medallion made rarer"), ("Trial of Chaos", "Trial of Chaos carry bug fixed"),
         ("Atlas features", "Atlas reveal bug fixed at launch"), ("Login queues", "Login queues at launch"), ("Enemy army", "Army power and Citadel boss loopholes fixed")]
from retention import avg, est                                          # daily averages, with days that only have a peak estimated
last = max(avg); ret = defaultdict(dict); num = lambda s: float(s) if s else None
for r in read("retention.csv"):
    ret[r["league"]][r["basis"]] = dict(w1=int(r["week1_average"]), r=[num(r[f"after_{k}w"]) for k in (1, 2, 4, 6, 8)], half=int(r["days_to_half"]) if r["days_to_half"] else None)
events = read("events.csv"); leagues = []
for v, name, s, n, prev in L:
    s0 = date.fromisoformat(s); n = min(n, (last - s0).days + 1); t0 = datetime(s0.year, s0.month, s0.day); ev = []
    for r in events:
        d = (datetime.fromisoformat(r["time_utc"]) - t0).total_seconds() / 86400
        if r["type"] in ("launch", "league_end") or not 0 <= d <= max(n, 13) or not (r["major"] == "1" or r["type"] == "exploit_fix"): continue
        t = next((b for a, b in SHORT if r["title"].startswith(a)), r["title"].replace("Path of Exile 1: ", "Path of Exile 1 launches "))
        ev.append([round(d, 1), r["time_utc"][:10], r["type"], t, r["source"]])
    p = None
    if prev: q = [avg[date.fromisoformat(prev) + timedelta(i)] for i in range(7)]; p = round(sum(q) / 7)
    leagues.append(dict(v=v, name=name, start=s, days=n, avg=[round(avg[s0 + timedelta(i)]) if s0 + timedelta(i) in avg else None for i in range(n)], est=[i for i in range(n) if s0 + timedelta(i) in est], ret=ret[v], prev=p, prev_est=sum(date.fromisoformat(prev) + timedelta(i) in est for i in range(7)) if prev else 0, guess=sum(s0 + timedelta(i) in est for i in range(1, n)), ev=ev))
K = {"exalted": "ex", "chaos": "ch", "annulment": "ann", "whittling": "whi", "fracturing": "fra", "perfect_exalted": "pex", "perfect_chaos": "pch", "light": "lig", "hinekora": "hin", "mirror": "mir"}
def fill(d):
    return [d.get(i) for i in range(max(d) + 1)] if d else []
g4 = lambda x: float(f"{x:.4g}")
S = defaultdict(dict); V = defaultdict(dict); SH = defaultdict(lambda: defaultdict(list))
for r in read("economy_daily.csv"):
    if r["enough_trades"] == "1": S[r["league"], r["mode"][0], K[r["currency"]]][int(r["day"])] = g4(float(r["per_divine" if r["currency"] in ("exalted", "chaos") else "price_in_divines"]))
for r in read("market_daily.csv"):
    d = int(r["day"]); V[r["league"], r["mode"][0]][d] = round(float(r["total_value_in_divines"]))
    if 4 <= d <= 12:                                       # days every league has, 1.0 included
        for a, b in [("divine", "div"), *K.items()]: SH[r["league"], r["mode"][0]][b].append(float(r[f"share_{a}"]))
eco = {v: {m: {k: fill(S[v, m, k]) for k in K.values() if S.get((v, m, k))} for m in "sh"} for v, *_ in L}
vol = {v: {m: fill(V[v, m]) for m in "sh"} for v, *_ in L}
share = {v: {m: {k: round(sum(x) / len(x), 1) for k, x in SH[v, m].items()} for m in "sh"} for v, *_ in L}
volat = defaultdict(lambda: defaultdict(dict))
for r in read("economy_summary.csv"):
    if r["volatility_pct_days7_60"]: volat[r["league"]][r["mode"][0]][K[r["currency"]]] = round(float(r["volatility_pct_days7_60"]), 1)
corr = [[r["league"], r["measure"], int(r["lag_days"]), float(r["correlation"]), float(r["low95"]), float(r["high95"]), int(r["days_used"])] for r in read("players_vs_economy.csv")]
story = json.load(open(D / "story.json", encoding="utf-8"))
from games import add_stay; add_stay(story["proj"])
def around(day):                                           # average players in the 7 days before and the 7 days after an event
    m = lambda s: [avg.get(date.fromisoformat(day) + timedelta(s * i)) for i in range(1, 8)]
    b, c = m(-1), m(1); n = sum(date.fromisoformat(day) + timedelta(s * i) in est for s in (-1, 1) for i in range(1, 8)); return [round(sum(b) / 7), round(sum(c) / 7), n] if all(b) and all(c) else [None, None, 0]
for q in json.load(open(D / "compare.json", encoding="utf-8"))["overlap"]:                 # Path of Exile 1 launches: the same figures as the comparison page
    for e in story["events"].values():
        if q["hit"] == "poe2" and q["date"] == e["date"]: e["players"] = [q["change"], q["usual"], q["lo"], q["hi"]] if q["change"] is not None else None
for e in story["events"].values():
    if e["players"]: e["players"] = e["players"][:4] + around(e["date"])
out = D / "site_data.json"
full = dict(players_to=str(last), leagues=leagues, eco=eco, vol=vol, share=share, volat=volat, corr=corr, story=story, hol=json.load(open(D / "holidays.json", encoding="utf-8")), back=json.load(open(D / "returns.json", encoding="utf-8"))["poe2"], weekday=json.load(open(D / "weekday.json", encoding="utf-8"))["poe2"])
from forecasts import update; full["scorecard"] = update("poe2", full)
out.write_text(json.dumps(full, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
print(f"{out} written, {out.stat().st_size / 1000:.0f} KB")
if __name__ == "__main__":
    for l in leagues: print(l["v"], l["days"], "prev", l["prev"], "gain", round(l["ret"]["settled"]["w1"] / l["prev"], 1) if l["prev"] else None)
