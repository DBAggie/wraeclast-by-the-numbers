"""Retention measured two ways, from data/players_daily.csv. Standard library only.

  launch : week 1 = days 1-7   (first seven full UTC days after a Friday launch: Saturday to Friday)
  settled: week 1 = days 4-10  (starts the Tuesday after launch, once any free weekend has ended)
Both cover one of each weekday, so later weeks compare like with like. Launch day itself is left out:
servers open late in the UTC day, so most of that day is downtime.
Writes data/retention.csv and, for Path of Exile 2, data/launch_weekend.csv.

Both games, by the same rule: some days have a daily peak but no average. There the average is estimated as the peak times the usual
average-to-peak ratio for that kind of day (weekday or weekend), and gaps of up to three days are bridged between their neighbours.
Usage:  python retention.py [--game poe2]
"""
import csv
from games import parse
from datetime import date, datetime, timedelta
from pathlib import Path

_a = parse(__doc__); G, D = _a.g, _a.out
L = [(v, s, free) for v, _, _, s, _, free in G["leagues"]]
END = {v: e for v, _, _, _, e, _ in G["leagues"] if e}
avg = {date.fromisoformat(r["date_utc"]): float(r["average"]) for r in csv.DictReader(open(D / "players_daily.csv")) if r["average"]}
est = set()

# Dec 7, 2024 has only 12 hourly readings. Scale them by how those same hours compare with the full next day.
h = {}
for r in csv.DictReader(open(D / "players_hourly.csv")):
    t = datetime.fromisoformat(r["utc_time"]); h.setdefault(t.date(), {})[t.hour] = int(r["players"])
a, b = date(2024, 12, 7), date(2024, 12, 8)
if a not in avg and len(h.get(b, {})) >= 23:
    hrs = [x for x in h.get(a, {}) if x in h[b]]
    same = sum(h[b][x] for x in hrs) / len(hrs)
    avg[a] = sum(h[a][x] for x in hrs) / len(hrs) * (sum(h[b].values()) / len(h[b])) / same
    est.add(a)

# Days with a peak but no average, by the same rule for both games
peak = {date.fromisoformat(r["date_utc"]): float(r["peak"]) for r in csv.DictReader(open(D / "players_daily.csv")) if r["peak"] and r["date_utc"] >= G["leagues"][0][3]}
launches = {date.fromisoformat(s) for _, s, _ in L}
ratio = lambda wk: sorted(avg[d] / peak[d] for d in avg if d in peak and d not in launches and (d.weekday() >= 5) == wk)
ratio = {wk: (x := ratio(wk))[len(x) // 2] for wk in (True, False)}
for d in peak:
    if d not in avg and d not in launches: avg[d] = peak[d] * ratio[d.weekday() >= 5]; est.add(d)
for d in sorted(avg):
    n = next((k for k in range(2, 5) if d + timedelta(k) in avg), None)
    if d + timedelta(1) in avg or n is None or any(d + timedelta(k) in launches for k in range(n + 1)): continue
    for k in range(1, n): avg[d + timedelta(k)] = avg[d] * (avg[d + timedelta(n)] / avg[d]) ** (k / n); est.add(d + timedelta(k))


def mean(s, lo, hi, last=None):
    d = [s + timedelta(i) for i in range(lo, hi + 1)]
    return sum(avg[x] for x in d) / len(d) if all(x in avg and (last is None or x < last) for x in d) else None


def half_life(s, start, last, n):
    """Days from the middle of week 1 until a 7-day average first falls to half of week 1."""
    base = mean(s, start, start + 6)
    for i in range(start, n):
        m = mean(s, i, i + 6, last)
        if m is not None and m <= base / 2:
            return i - start if i == start or mean(s, i - 1, i + 5, last) is not None else None      # missing days just before: it could have happened earlier
    return None


rows, wk = [], []
for v, s, free in L:
    s = date.fromisoformat(s); last = date.fromisoformat(END[v]) if v in END else None
    for name, st in (("launch", 1), ("settled", 4)):
        base = mean(s, st, st + 6)
        if base is None:
            rows.append({"league": v, "basis": name, "free_weekend": free, "week1_average": "", **{f"after_{k}w": "" for k in (1, 2, 3, 4, 6, 8)}, "days_to_half": ""}); continue
        r = {"league": v, "basis": name, "free_weekend": free, "week1_average": round(base)}
        for k in (1, 2, 3, 4, 6, 8):
            m = mean(s, st + 7 * k, st + 6 + 7 * k, last); r[f"after_{k}w"] = "" if m is None else round(100 * m / base, 1)
        hl = half_life(s, st, last, 110); r["days_to_half"] = "" if hl is None else hl
        rows.append(r)
    if G["key"] == "poe1": continue                    # always free to play, so there are no free weekends to correct for
    sat1, sat2 = mean(s, 1, 2), mean(s, 8, 9)
    mid1, mid2 = mean(s, 4, 6), mean(s, 11, 13)
    wk.append({"league": v, "free_weekend": free, "launch_weekend": round(sat1), "midweek_after": round(mid1), "second_weekend": round(sat2) if sat2 else "",
               "midweek_vs_launch_weekend": round(100 * mid1 / sat1, 1), "second_weekend_vs_launch": round(100 * sat2 / sat1, 1) if sat2 else "",
               "normal_midweek_dip_week2": round(100 * mid2 / sat2, 1) if mid2 and sat2 else "", "estimated_day": int(s + timedelta(1) in est), "_dip2": mid2 / sat2 if mid2 and sat2 else None, "_w": sat1, "_m": mid1})
# How big a drop to expect after a launch weekend: each league's own week-2 dip from weekend to midweek,
# times the average of (launch dip / week-2 dip) over the leagues that had no free weekend and are not 1.0.
paid = [r["_m"] / r["_w"] / r["_dip2"] for r in wk if r["_dip2"] and not r["free_weekend"] and r["league"] != "1.0"]
factor = sum(paid) / len(paid) if paid else None
for r in wk:
    dip2, w, m = r.pop("_dip2"), r.pop("_w"), r.pop("_m")
    exp = dip2 * factor if dip2 else None
    r["expected_midweek_pct"] = round(100 * exp, 1) if exp else ""
    r["shortfall_players"] = round(w * exp - m) if exp else ""
    r["shortfall_pct"] = round(100 * (1 - m / (w * exp)), 1) if exp else ""
for f, x in (("retention.csv", rows), ("launch_weekend.csv", wk)):
    if not x: continue
    with open(D / f, "w", newline="") as o:
        w = csv.DictWriter(o, x[0].keys()); w.writeheader(); w.writerows(x)
if __name__ == "__main__":
    for r in rows + wk: print(*r.values(), sep="\t")
    if paid: print("paid-league factors:", [round(x, 3) for x in paid], "mean", round(factor, 3))
    print("estimated days:", len(est), {str(d): round(avg[d]) for d in sorted(est)[:5]})
