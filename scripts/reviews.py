"""Steam reviews next to each league. Standard library only. Needs data/reviews_monthly.csv (fetch_steam_extra.py) and data/compare.json. Writes data/reviews.json.

Steam only gives old reviews by month. A league gets the month it launched in. If it launched after the 10th, the next month counts too, and after the 20th only the next month.
Leagues with fewer than 100 reviews are left out. The link with how long players stayed is a rank correlation, tested by shuffling the leagues 10,000 times.
"""
import csv, json, random, statistics as S
from datetime import date, timedelta
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "data"; R = {}
for r in csv.DictReader(open(D / "reviews_monthly.csv", encoding="utf-8")): R[r["game"], r["month"]] = (int(r["up"]), int(r["down"]))
B = json.load(open(D / "compare.json", encoding="utf-8"))["back"]; out = {}
def rank(v): o = sorted(v); return [o.index(x) + (o.count(x) - 1) / 2 for x in v]
def cor(a, b): ma, mb = S.mean(a), S.mean(b); return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** .5
for g in ("poe1", "poe2"):
    rows = []
    for q in B[g]["rows"]:
        s = date.fromisoformat(q["start"]); m0, m1 = f"{s:%Y-%m}", f"{s.replace(day=1) + timedelta(days=32):%Y-%m}"; ms = [m1] if s.day > 20 else [m0] + [m1] * (s.day > 10)
        got = [R[g, m] for m in ms if (g, m) in R]; u, d = sum(x[0] for x in got), sum(x[1] for x in got)
        if u + d >= 100: rows.append({"v": q["v"], "name": q["name"], "months": [m for m in ms if (g, m) in R], "up": u, "down": d, "pos": round(100 * u / (u + d)), "stay_vs": q.get("stay_vs"), "w5": q.get("w5")})
    T = [(x["pos"], x["stay_vs"]) for x in rows if x["stay_vs"]]; o = {"rows": rows, "all": round(100 * sum(u for (k, _), (u, d) in R.items() if k == g) / sum(u + d for (k, _), (u, d) in R.items() if k == g)), "total": sum(u + d for (k, _), (u, d) in R.items() if k == g), "median": round(S.median(x["pos"] for x in rows))}
    if len(T) >= 10:
        a, b = rank([x for x, _ in T]), rank([y for _, y in T]); r = cor(a, b); rng = random.Random(1); n = 0
        for _ in range(10000): rng.shuffle(b); n += abs(cor(a, b)) >= abs(r)
        o |= {"r": round(r, 2), "luck": n / 10000, "n": len(T)}
    out[g] = o
json.dump(out, open(D / "reviews.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
for g, o in out.items(): print(g, {k: v for k, v in o.items() if k != "rows"}); print([(x["v"], x["pos"], x["up"] + x["down"], x["stay_vs"], x["w5"], x["months"]) for x in o["rows"]])
