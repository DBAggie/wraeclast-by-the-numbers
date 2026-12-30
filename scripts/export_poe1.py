"""Turn data/poe1/ into the one file the Path of Exile 1 pages read: data/poe1/site_data.json. Standard library plus games.py and retention.py.
Run last: after retention.py, analyze_economy.py and analyze_story.py (all with --game poe1), analyze_long.py and compare_games.py."""
import csv, json, sys
from collections import defaultdict
from datetime import date, datetime, timedelta as T
from games import POE1, ROOT, add_stay, feed_leagues
from forecasts import update
if "--game" not in sys.argv: sys.argv += ["--game", "poe1"]
from retention import avg, est                                          # daily averages with the estimated days filled in

D = ROOT / "data" / "poe1"; read = lambda n: list(csv.DictReader(open(D / n, encoding="utf-8")))
story, long = (json.load(open(D / n, encoding="utf-8")) for n in ("story.json", "long.json")); last = max(avg); K = POE1["code"]; num = lambda s: float(s) if s else None
def clean(x):                                                           # no NaN: browsers can't read it
    return {k: clean(v) for k, v in x.items()} if isinstance(x, dict) else [clean(v) for v in x] if isinstance(x, list) else None if isinstance(x, float) and x != x else x
story, long = clean(story), clean(long); add_stay(story["proj"])
for q in json.load(open(ROOT / "data" / "compare.json", encoding="utf-8"))["overlap"]:   # Path of Exile 2 launches: the same figures as the comparison page
    for e in story["events"].values():
        if q["hit"] == "poe1" and q["date"] == e["date"]: e["players"] = [q["change"], q["usual"], q["lo"], q["hi"]] if q["change"] is not None else None
def around(day):                                                          # average players in the 7 days before and the 7 days after an event
    m = lambda s: [avg.get(date.fromisoformat(day) + T(s * i)) for i in range(1, 8)]
    b, c = m(-1), m(1); n = sum(date.fromisoformat(day) + T(s * i) in est for s in (-1, 1) for i in range(1, 8)); return [round(sum(b) / 7), round(sum(c) / 7), n] if all(b) and all(c) else [None, None, 0]
for e in story["events"].values():
    if e["players"]: e["players"] = e["players"][:4] + around(e["date"])
FULL = {"3.25": "Settlers of Kalguur", "3.26": "Mercenaries of Trarthus", "3.27": "Keepers of the Flame", "3.29": "Curse of the Allflame", "3.30": "Covens of Umbra"}
feed = {v for v, *_ in feed_leagues(POE1)}; events = read("events.csv"); leagues = []; g4 = lambda x: float(f"{x:.4g}")
ret = defaultdict(dict)
for r in read("retention.csv"): ret[r["league"]][r["basis"]] = dict(w1=num(r["week1_average"]), r=[num(r[f"after_{k}w"]) for k in (1, 2, 4, 6, 8)], half=num(r["days_to_half"]))
def evs(v, s0, n):
    out = []
    for r in events:
        t = datetime.fromisoformat(r["time_utc"]); d = (t - datetime(s0.year, s0.month, s0.day)).total_seconds() / 86400
        if r["type"] in ("launch", "league_end") or r["league"] != v or not 0 <= d <= max(n, 13): continue
        out.append([round(d, 1), r["time_utc"][:10], r["type"], r["title"].replace("Path of Exile 2: ", "Path of Exile 2 launches "), r["source"]])
    return out
prev = None
for v, name, _, s, e, _ in POE1["leagues"]:
    s0 = date.fromisoformat(s); stop = date.fromisoformat(e) if e else last + T(1); n = min((stop - s0).days, (last - s0).days + 1)
    a = [round(avg[d]) if (d := s0 + T(i)) in avg else None for i in range(n)]; miss = sum(x is None for x in a[1:64]); m = min(63, n - 1)
    guess = sum(s0 + T(i) in est for i in range(1, m + 1)); full = v in story["players"]; q = []
    if not full: q.append("No complete first week of player counts has survived for this league, so it has no league start or retention figures.")
    elif miss: q.append(f"{miss} of its first {m} days have no player count.")
    if guess: q.append(f"{guess} of its first {m} days are estimated from that day's peak or from the days beside it.")
    q.append(("Prices come from GGG's own record of every trade" + ("." if v == POE1["now"] else ", except Headhunter's, which are listing prices from poe.ninja.")) if v in feed else "Prices come from poe.ninja: one listed price per day, in Chaos Orbs. Trade value and swings within a day can't be measured." if v in long["leagues"] else "No price data exists for a league this old.")
    back = [avg.get(s0 - T(i)) for i in range(5, 12)]                   # the last week before the old league closed, a few days before launch
    if full: story["players"][v]["weeks_est"] = [sum(s0 + T(1 + 7 * k + i) in est for i in range(7)) for k in range(16)]
    leagues.append(dict(prev_est=sum(s0 - T(i) in est for i in range(5, 12)), v=v, name=FULL.get(v, name), start=s, end=e or None, days=n, avg=a, est=[i for i in range(n) if s0 + T(i) in est], ret=ret.get(v, {}), prev=round(sum(back) / 7) if all(back) else None, ev=evs(v, s0, n), note=q, src="GGG" if v in feed else "ninja" if v in long["leagues"] else None))
side = []
for v, name, _, s, e, host in POE1["events"]:
    s0 = date.fromisoformat(s); n = (date.fromisoformat(e) - s0).days + 1
    b, c = [avg.get(s0 - T(i)) for i in range(1, 8)], [avg.get(s0 + T(i)) for i in range(1, 8)]
    side.append(dict(v=v, name=name, start=s, end=e, days=n, host=host, before=round(sum(b) / 7) if all(b) else None, after=round(sum(c) / 7) if all(c) else None, avg=[round(avg[d]) if (d := s0 + T(i)) in avg else None for i in range(n)]))
def fill(d): return [d.get(i) for i in range(max(d) + 1)] if d else []
S, V, SH = defaultdict(dict), defaultdict(dict), defaultdict(lambda: defaultdict(list))
for r in read("economy_daily.csv"):
    if r["enough_trades"] == "1": S[r["league"], r["mode"][0], K[r["currency"]]][int(r["day"])] = g4(float(r["per_divine" if r["currency"] in ("exalted", "chaos") else "price_in_divines"]))
for r in read("market_daily.csv"):
    d = int(r["day"]); V[r["league"], r["mode"][0]][d] = round(float(r["total_value_in_divines"]))
    if 4 <= d <= 12:
        for a, b in [("divine", "div"), *K.items()]: SH[r["league"], r["mode"][0]][b].append(float(r[f"share_{a}"]))
FV = [v for v, *_ in feed_leagues(POE1)]; P = defaultdict(dict)
for r in read("long_prices.csv"): P[r["league"], r["mode"][0], r["item"]][int(r["day"])] = g4(float(r["chaos"]))
chaos = {v: {m: {i: fill(P[v, m, i]) for i in ("div", *K.values(), "hh") if P.get((v, m, i))} for m in "sh"} for v in long["leagues"]}
for v in FV:                                                             # Headhunter isn't on GGG's exchange: poe.ninja's price in Chaos, divided by GGG's Chaos per Divine that day
    for m in "sh":
        x = {d: g4(p / c) for d, p in P.get((v, m, "hh"), {}).items() if (c := S.get((v, m, "ch"), {}).get(d))}
        if x: S[v, m, "hh"] = x
out = dict(players_to=str(last), leagues=leagues, side=side, eco={v: {m: {k: fill(S[v, m, k]) for k in (*K.values(), "hh") if S.get((v, m, k))} for m in "sh"} for v in FV}, vol={v: {m: fill(V[v, m]) for m in "sh"} for v in FV},
           share={v: {m: {k: round(sum(x) / len(x), 1) for k, x in SH[v, m].items()} for m in "sh"} for v in FV}, chaos=chaos, months=[[r["month"], round(float(r["average"])), int(r["peak"])] for r in read("players_monthly.csv")],
           corr=[[r["league"], r["measure"], int(r["lag_days"]), float(r["correlation"]), float(r["low95"]), float(r["high95"]), int(r["days_used"])] for r in read("players_vs_economy.csv") if r["lag_days"] == "0"], story=story, long=long, back=json.load(open(ROOT / "data" / "returns.json", encoding="utf-8"))["poe1"], sens=json.load(open(D / "sensitivity.json", encoding="utf-8")), weekday={k: v for k, v in json.load(open(ROOT / "data" / "weekday.json", encoding="utf-8")).items() if k != "poe2"})
out["scorecard"] = update("poe1", out)
f = D / "site_data.json"; f.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
if __name__ == "__main__":
    print(f"{f} written, {f.stat().st_size / 1000:.0f} KB")
    for l in leagues: print(l["v"], l["days"], l["prev"], len(l["ev"]), " ".join(l["note"]))
    for q in side: print(q["v"], q["before"], q["after"], q["avg"][:10])
