"""How Path of Exile 1 and 2 compare. Needs: pip install numpy
Reads both games' CSVs and story.json, so run it after the other analysis scripts for both games.
Writes data/compare.json for the landing page, data/returns.json for the two sites and, for reviewers, compare_launches.csv, compare_overlap.csv and compare_economy.csv in data/.
"""
import csv, json, subprocess, sys
from datetime import date, timedelta as T
import numpy as np
from games import GAMES, ROOT

D = ROOT / "data"; read = lambda p: list(csv.DictReader(open(D / p, encoding="utf-8")))
if len(sys.argv) > 1 and sys.argv[1] == "--averages":            # helper: retention.py fills in Path of Exile 1's estimated days, one game per process
    from retention import avg
    print(json.dumps({str(k): v for k, v in avg.items()})); sys.exit()
def averages(game):
    r = subprocess.run([sys.executable, __file__, "--averages", "--game", game], capture_output=True, text=True, check=True).stdout
    return {date.fromisoformat(k): v for k, v in json.loads(r.strip().splitlines()[-1]).items()}
A = {g: averages(g) for g in GAMES}; ST = {g: json.load(open(D / GAMES[g]["dir"] / "story.json", encoding="utf-8")) for g in GAMES}
START = {g: {v: date.fromisoformat(s) for v, _, _, s, _, _ in GAMES[g]["leagues"]} for g in GAMES}
END = {g: {v: date.fromisoformat(e) for v, _, _, _, e, _ in GAMES[g]["leagues"] if e} for g in GAMES}
NAME = {g: {v: n for v, n, *_ in GAMES[g]["leagues"]} for g in GAMES}
mean = lambda g, d0, n=7: float(np.mean(x)) if len(x := [A[g][d0 + T(i)] for i in range(n) if d0 + T(i) in A[g]]) == n else None
pct = lambda r: round(100 * (r - 1), 1); med = lambda x: float(np.median(x)); out = {}

# 1. Size: monthly averages since 2013, and every day since July 2024
mon = {g: {} for g in GAMES}
for r in read("poe1/players_monthly.csv"): mon["poe1"][r["month"]] = round(float(r["average"]))
for d, v in A["poe2"].items(): mon["poe2"].setdefault(f"{d:%Y-%m}", []).append(v)
mon["poe2"] = {m: round(float(np.mean(v))) for m, v in mon["poe2"].items() if len(v) >= 20}
part = {}                                                               # SteamCharts lists a month once it is over, so the current one comes from the daily averages
for d, v in A["poe1"].items(): part.setdefault(f"{d:%Y-%m}", []).append(v)
if len(part[max(part)]) >= 20: mon["poe1"].setdefault(max(part), round(float(np.mean(part[max(part)]))))
months = sorted(set(mon["poe1"]) | set(mon["poe2"])); out["months"] = dict(m=months, **{g: [mon[g].get(m) for m in months] for g in GAMES})
d0 = date(2024, 7, 26); last = min(max(A[g]) for g in GAMES); n = (last - d0).days + 1
out["days"] = dict(start=str(d0), last=str(last), **{g: [round(A[g][d]) if (d := d0 + T(i)) in A[g] else None for i in range(n)] for g in GAMES})
both = [(A["poe1"][d], A["poe2"][d]) for i in range(n) if (d := d0 + T(i)) in A["poe1"] and d in A["poe2"] and d > date(2024, 12, 6)]
out["ahead"] = dict(days=len(both), poe2=sum(b > a for a, b in both), last7={g: round(mean(g, last - T(6))) for g in GAMES})

# 2. Launches and staying power
out["launches"], out["keep"] = [], {}
for g in GAMES:
    for v, p in ST[g]["players"].items():
        now = v == GAMES[g]["now"] and p["half_open"] is None
        out["launches"].append(dict(g=g, v=v, name=NAME[g][v], start=str(START[g][v]), open=p["open"], week=p["week"], half=p["half_open"], weeks=[round(100 * q / p["weeks"][0], 1) if q else None for q in p["weeks"][:13]], going=now))
def group(key, sel):
    x = [q for q in out["launches"] if sel(q)]
    curve = [round(med(z), 1) if len(z := [q["weeks"][k] for q in x if q["weeks"][k] is not None]) >= max(2, len(x) // 2) else None for k in range(9)]
    out["keep"][key] = dict(n=len(x), leagues=[q["v"] for q in x], half=med([q["half"] for q in x if q["half"]]), curve=curve, open=round(med([q["open"] for q in x])))
major = lambda v: tuple(int(i) for i in v.split("."))
group("poe2", lambda q: q["g"] == "poe2"); group("poe1_now", lambda q: q["g"] == "poe1" and major(q["v"]) >= (3, 25)); group("poe1_before", lambda q: q["g"] == "poe1" and (3, 0) <= major(q["v"]) < (3, 25)); group("poe1_early", lambda q: q["g"] == "poe1" and major(q["v"]) < (3, 0))

# Coming back: every launch next to the one before it, how full a league was at its end, and the weeks between launches
SIDE = {"poe2": {"0.5.5"}, "poe1": set()}; out["back"] = {}            # Forbidden Rites ran beside another league, so it isn't one of the regular launches
def rank(x): s = sorted(x); return [s.index(q) + (s.count(q) - 1) / 2 for q in x]
def link(pairs):
    a, b = np.array(rank([p[0] for p in pairs])), np.array(rank([p[1] for p in pairs])); r = np.corrcoef(a, b)[0, 1]; rng = np.random.default_rng(1)
    return dict(r=round(float(r), 2), n=len(pairs), p=round(float(np.mean([abs(np.corrcoef(a, rng.permutation(b))[0, 1]) >= abs(r) - 1e-9 for _ in range(10000)])), 2))
for g in GAMES:
    P, vs, rows = ST[g]["players"], [v for v in START[g] if v not in SIDE[g]], []
    for i, v in enumerate(START[g]):
        if v not in P: continue
        k = vs.index(v) if v in vs else None; u = vs[k - 1] if k else None; s, e = START[g][v], END[g].get(v)
        e = e or min([x for x in START[g].values() if x > s], default=None); end = mean(g, e - T(8)) if e and v != "0.5" else None     # 0.5 overlapped Forbidden Rites
        rows.append(dict(v=v, name=NAME[g][v], start=str(s), open=P[v]["open"], week=P[v]["week"], weeks=round((s - START[g][u]).days / 7, 1) if u else None, before=u, ratio=round(100 * P[v]["open"] / P[u]["open"]) if u in P else None,
                         half=P[v]["half_open"], days=(e - s).days if e else None, end=round(100 * end / P[v]["week"], 1) if end else None, end_n=round(end) if end else None, side=v in SIDE[g]))
    R = {q["v"]: q for q in rows}; x = [q for q in rows if q["ratio"]]
    out["back"][g] = dict(rows=rows, n=len(x), same=sum(q["ratio"] >= 90 for q in x), more=sum(q["ratio"] > 100 for q in x), link=link([(R[q["before"]]["half"], q["ratio"]) for q in x if R[q["before"]]["half"]]))
# How long players stayed, next to the leagues around it, and what the next launch did. "Usual" is the median of up to four regular leagues before and four after
def usual_for(x, i, before=4, after=4):
    q = [x[j] for j in range(max(0, i - before), min(len(x), i + after + 1)) if j != i and x[j] is not None]
    return float(np.median(q)) if len(q) >= 3 else None
def gap(a, b):          # difference between the two medians, against 10,000 random splits
    d, z, n, rng = abs(np.median(a) - np.median(b)), np.array(a + b, float), len(a), np.random.default_rng(1)
    return round(float(np.mean([abs(np.median(q[:n]) - np.median(q[n:])) >= d - 1e-9 for q in (rng.permutation(z) for _ in range(10000))])), 3)
def follow(nx, X, U):   # leagues below and above usual: what the next launch drew, and how long people stayed in it
    o = {}; side = {"below": [], "above": []}
    for i in range(len(X) - 1):
        if X[i] is None or U[i] is None or nx[i] is None: continue      # nx is empty where the next league has no launch figures
        side["below" if X[i] < U[i] else "above"].append((nx[i], 100 * X[i + 1] / U[i + 1] if X[i + 1] is not None and U[i + 1] else None))
    for k, z in side.items(): s = [b for _, b in z if b is not None]; o[k] = dict(n=len(z), next=round(med([a for a, _ in z])), grew=sum(a > 100 for a, _ in z), stay=round(med(s)), stay_n=len(s))
    B, A = side["below"], side["above"]; o["p_next"] = gap([a for a, _ in B], [a for a, _ in A]); o["p_stay"] = gap([b for _, b in B if b is not None], [b for _, b in A if b is not None])
    return o
for g in GAMES:
    reg = [q for q in out["back"][g]["rows"] if not q["side"]]; nx = [100 * b["open"] / a["open"] if b["ratio"] else None for a, b in zip(reg, reg[1:])] + [None]; res = {}
    for q in reg: w = ST[g]["players"][q["v"]]["weeks"]; q["w5"] = round(100 * w[4] / w[0], 1) if w[0] and w[4] else None
    for k in ("half", "w5"):
        X = [q[k] for q in reg]; U = [usual_for(X, i) for i in range(len(X))]
        for q, x, u in zip(reg, X, U): q[k + "_usual"] = round(u, 1) if u else None; q[k + "_vs"] = round(100 * x / u) if x is not None and u else None
        if g == "poe1": res[k] = follow(nx, X, U); res[k]["earlier"] = follow(nx, X, [usual_for(X, i, 5, 0) for i in range(len(X))]); res[k]["link"] = link([(q[k + "_vs"], z) for q, z in zip(reg, nx) if q[k + "_vs"] and z])
    for q, u in zip(reg, reg[1:]): q["next"] = u["v"] if u["ratio"] else None; q["next_ratio"] = u["ratio"]
    out["back"][g]["after"] = res
D26 = date(2025, 6, 1); cal = sorted((s, v, g) for g in GAMES for v, s in START[g].items() if s >= D26)
out["calendar"] = [dict(g=g, v=v, name=NAME[g][v], start=str(s), weeks=round((s - cal[i - 1][0]).days / 7, 1) if i else None) for i, (s, v, g) in enumerate(cal)]
from causes import add_causes; add_causes(out["back"], START)          # what came with each league: scripts/causes.py
(D / "returns.json").write_text(json.dumps(out["back"], separators=(",", ":")), encoding="utf-8")

# 3. Do they take players from each other? Seven days after the other game's launch against seven days before, next to the same age in the game's other leagues
def change(g, d): a, b = mean(g, d - T(7)), mean(g, d + T(1)); return b / a if a and b else None
def usual(g, v, k):
    x = []
    for u, s in START[g].items():
        if u == v or (g == "poe1" and major(u) < (3, 0)): continue
        for j in range(k - 3, k + 4):
            d = s + T(j); e = END[g].get(u, date.max)
            if j >= 8 and d + T(7) < e and not any(abs((d - o).days) <= 8 for h in GAMES if h != g for o in START[h].values()) and (r := change(g, d)): x.append(r)
    return x
out["overlap"] = []
for g, h in (("poe1", "poe2"), ("poe2", "poe1")):
    for w, d in START[h].items():
        v = max((u for u, s in START[g].items() if s < d), key=lambda u: START[g][u], default=None)
        if v is None or d < date(2024, 12, 1): continue
        k = (d - START[g][v]).days; r = change(g, d); ref = usual(g, v, k); b, c = mean(g, d - T(7)), mean(g, d + T(1)); gone = END[g].get(v) and d + T(7) >= END[g][v]
        out["overlap"].append(dict(hit=g, league=v, by=h, launch=w, name=NAME[h][w], date=str(d), day=k, change=pct(r) if r else None, usual=pct(med(ref)) if len(ref) >= 5 else None, lo=pct(min(ref)) if len(ref) >= 5 else None, hi=pct(max(ref)) if len(ref) >= 5 else None,
            before=round(b) if b else None, after=round(c) if c else None, gained=round(mean(h, d + T(1)) - (mean(h, d - T(7)) or 0)) if mean(h, d + T(1)) else None, ending=bool(gone)))

# 4. Economy, softcore: the same measures for the currencies both games share, plus market health
C = {g: GAMES[g]["code"] for g in GAMES}; same = [c for c in C["poe1"].values() if c in C["poe2"].values()]; PH = ["Day 1", "Day 2", "Day 3", "Days 4 to 7", "Week 2", "Later"]
EV = {v for v, *_ in GAMES["poe1"]["events"]}; fin = {g: [v for v in ST[g]["health"]["s"] if v not in EV and v != GAMES[g]["now"]] for g in GAMES}; allv = {g: [v for v in ST[g]["health"]["s"] if v not in EV] for g in GAMES}
out["swing"] = {c: {g: [round(med(z), 1) if len(z := [r[i] for v, r in ST[g]["swing"]["s"][c].items() if v in allv[g] and r[i] is not None]) >= 3 else None for i in range(6)] for g in GAMES} for c in same}
out["health"] = {g: {k: round(med([ST[g]["health"]["s"][v][k] for v in fin[g]]), 1) for k in ("tradable", "swing", "gap", "markets")} for g in GAMES}
out["healthh"] = {g: {k: round(med([ST[g]["health"]["h"][v][k] for v in fin[g]]), 1) for k in ("tradable", "swing", "gap", "markets")} for g in GAMES}
out["hold"] = {c: {g: ST[g]["timing"]["s"][c][1] for g in GAMES} for c in same}                        # bought on days 4 to 7, worth by days 46 to 60, in Divines
vol = {}
for g in GAMES:
    for r in read(f"{GAMES[g]['dir']}/economy_summary.csv" if GAMES[g]["dir"] else "economy_summary.csv"):
        if r["mode"] == "softcore" and r["volatility_pct_days7_60"] and r["league"] in fin[g]: vol.setdefault(C[g][r["currency"]], {}).setdefault(g, []).append(float(r["volatility_pct_days7_60"]))
out["daily"] = {c: {g: [round(med(vol[c][g]), 1), len(vol[c][g])] for g in GAMES if g in vol.get(c, {})} for c in same}
def save(n, head, rows):
    with open(D / n, "w", newline="", encoding="utf-8") as f: w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows)
save("compare_launches.csv", ["game", "league", "name", "launch", "opening_weekend_average", "first_week_average", "days_to_half_of_weekend"] + [f"week{k + 1}_pct" for k in range(13)], [[q["g"], q["v"], q["name"], q["start"], q["open"], q["week"], q["half"] or ""] + [x if x is not None else "" for x in q["weeks"]] + [""] * (13 - len(q["weeks"])) for q in out["launches"]])
S2 = ST["poe2"]["events"]   # keep the same figures as the Path of Exile 2 pages
for q in out["overlap"]:
    e = S2.get("poe" + q["launch"].replace(".", "")) if q["hit"] == "poe2" else None
    if e and e["players"]: q["change"], q["usual"], q["lo"], q["hi"] = e["players"]
(D / "compare.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
save("compare_overlap.csv", list(out["overlap"][0]), [["" if x is None else x for x in q.values()] for q in out["overlap"]])
save("compare_economy.csv", ["currency", "measure", "poe1", "poe2"], [[c, f"daily swing, {PH[i]}, pct", *("" if out["swing"][c][g][i] is None else out["swing"][c][g][i] for g in GAMES)] for c in same for i in range(6)] + [[c, "spread of daily changes, days 7 to 60, pct", *(out["daily"][c].get(g, ["", 0])[0] for g in GAMES)] for c in same] + [["all", k, *(out["health"][g][k] for g in GAMES)] for k in ("tradable", "swing", "gap", "markets")])
if __name__ == "__main__":
    print(out["ahead"]); print(json.dumps(out["keep"]))
    for q in out["overlap"]: print(*q.values(), sep=" | ")
    for k in ("swing", "health", "healthh", "hold", "daily"): print(k, json.dumps(out[k]))
