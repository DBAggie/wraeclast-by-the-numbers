"""Retention measured two ways, from data/players_daily.csv. Standard library only.

  launch : week 1 = days 1-7   (first seven full UTC days after a Friday launch: Saturday to Friday)
  settled: week 1 = days 4-10  (starts the Tuesday after launch, once any free weekend has ended)
Both cover one of each weekday, so later weeks compare like with like. Launch day itself is left out:
servers open late in the UTC day, so most of that day is downtime.
Writes data/retention.csv and data/launch_weekend.csv.
"""
import csv
from datetime import date, datetime, timedelta
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data"
L = [("0.1", "2024-12-06", 0), ("0.2", "2025-04-04", 0), ("0.3", "2025-08-29", 1), ("0.4", "2025-12-12", 1),
     ("0.5", "2026-05-29", 1), ("0.5.5", "2026-09-04", 0), ("1.0", "2026-12-11", 0)]
END = {"0.1": "2025-04-04", "0.2": "2025-08-29", "0.3": "2025-12-12", "0.4": "2026-05-29", "0.5": "2026-09-04", "0.5.5": "2026-12-08"}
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


def mean(s, lo, hi, last=None):
    d = [s + timedelta(i) for i in range(lo, hi + 1)]
    return sum(avg[x] for x in d) / len(d) if all(x in avg and (last is None or x < last) for x in d) else None


def half_life(s, start, last, n):
    """Days from the middle of week 1 until a 7-day average first falls to half of week 1."""
    base = mean(s, start, start + 6)
    for i in range(start, n):
        m = mean(s, i, i + 6, last)
        if m is not None and m <= base / 2:
            return i - start
    return None


rows, wk = [], []
for v, s, free in L:
    s = date.fromisoformat(s); last = date.fromisoformat(END[v]) if v in END else None
    for name, st in (("launch", 1), ("settled", 4)):
        base = mean(s, st, st + 6)
        r = {"league": v, "basis": name, "free_weekend": free, "week1_average": round(base)}
        for k in (1, 2, 3, 4, 6, 8):
            m = mean(s, st + 7 * k, st + 6 + 7 * k, last); r[f"after_{k}w"] = "" if m is None else round(100 * m / base, 1)
        hl = half_life(s, st, last, 110); r["days_to_half"] = "" if hl is None else hl
        rows.append(r)
    sat1, sat2 = mean(s, 1, 2), mean(s, 8, 9)
    mid1, mid2 = mean(s, 4, 6), mean(s, 11, 13)
    wk.append({"league": v, "free_weekend": free, "launch_weekend": round(sat1), "midweek_after": round(mid1), "second_weekend": round(sat2) if sat2 else "",
               "midweek_vs_launch_weekend": round(100 * mid1 / sat1, 1), "second_weekend_vs_launch": round(100 * sat2 / sat1, 1) if sat2 else "",
               "normal_midweek_dip_week2": round(100 * mid2 / sat2, 1) if mid2 and sat2 else "", "estimated_day": int(s + timedelta(1) in est), "_dip2": mid2 / sat2 if mid2 and sat2 else None, "_w": sat1, "_m": mid1})
# How big a drop to expect after a launch weekend: each league's own week-2 dip from weekend to midweek,
# times the average of (launch dip / week-2 dip) over the leagues that had no free weekend and are not 1.0.
paid = [r["_m"] / r["_w"] / r["_dip2"] for r in wk if r["_dip2"] and not r["free_weekend"] and r["league"] != "1.0"]
factor = sum(paid) / len(paid)
for r in wk:
    dip2, w, m = r.pop("_dip2"), r.pop("_w"), r.pop("_m")
    exp = dip2 * factor if dip2 else None
    r["expected_midweek_pct"] = round(100 * exp, 1) if exp else ""
    r["shortfall_players"] = round(w * exp - m) if exp else ""
    r["shortfall_pct"] = round(100 * (1 - m / (w * exp)), 1) if exp else ""
for f, x in (("retention.csv", rows), ("launch_weekend.csv", wk)):
    with open(D / f, "w", newline="") as o:
        w = csv.DictWriter(o, x[0].keys()); w.writeheader(); w.writerows(x)
if __name__ == "__main__":
    for r in rows + wk: print(*r.values(), sep="\t")
    print("paid-league factors:", [round(x, 3) for x in paid], "mean", round(factor, 3))
    print("estimated days:", {str(d): round(avg[d]) for d in est})
