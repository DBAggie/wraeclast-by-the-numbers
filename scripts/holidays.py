"""What Christmas and New Year did to players and prices in the three leagues that were young at the time (0.1, 0.4, 1.0).
Reads the CSVs in data/, writes data/holidays.csv and data/holidays.json. Run after analyze_story.py and before export_site.py. Needs numpy only."""
import csv, json
from datetime import date, datetime, timedelta
from pathlib import Path
import numpy as np

D = Path(__file__).resolve().parent.parent / "data"; read = lambda n: list(csv.DictReader(open(D / n, encoding="utf-8"))); T = timedelta
S = {"0.1": date(2024, 12, 6), "0.2": date(2025, 4, 4), "0.3": date(2025, 8, 29), "0.4": date(2025, 12, 12), "0.5": date(2026, 5, 29), "0.5.5": date(2026, 9, 4), "1.0": date(2026, 12, 11)}
END = {"0.1": date(2025, 4, 4), "0.2": date(2025, 8, 29), "0.3": date(2025, 12, 8), "0.4": date(2026, 5, 26), "0.5": date(2026, 9, 4), "0.5.5": date(2026, 12, 8)}
EVE = {"0.1": date(2024, 12, 24), "0.4": date(2025, 12, 24), "1.0": date(2026, 12, 24)}; PLAIN = [v for v in S if v not in EVE]
pct = lambda r: round(100 * (float(r) - 1), 1)

# 1. Players. Readings below half of both neighbours are Steam or game outages, so they are left out here. Days without hourly readings use the published average.
R = [(datetime.fromisoformat(r["utc_time"]), int(r["players"])) for r in read("players_hourly.csv")]
H = {}; dropped = []
for i in range(1, len(R)):
    t, p = R[i]
    if i + 1 < len(R) and p < 0.5 * min(R[i - 1][1], R[i + 1][1]): dropped.append(t); continue
    H.setdefault(t.date(), {})[t.hour] = p
A = {date.fromisoformat(r["date_utc"]): float(r["average"]) for r in read("players_daily.csv") if r["average"]}
for t in dropped:
    if len(H.get(t.date(), {})) >= 20: A[t.date()] = float(np.mean(list(H[t.date()].values())))
last = max(A); rows, out = [], {}
mean = lambda d0, n=3: float(np.mean([A[d0 + T(i)] for i in range(n)]))
evening = lambda d: float(np.mean([H[d][h] for h in range(16, 22) if h in H[d]]))          # 16:00 to 21:59 UTC, the busiest hours on Steam
def week(v, k):                                                                             # three days from league day k against the same weekdays a week before
    try: return pct(mean(S[v] + T(k)) / mean(S[v] + T(k - 7)))
    except KeyError: return None
def step(v, k):                                                                             # one day against the day before
    a, b = S[v] + T(k), S[v] + T(k - 1); return pct(A[a] / A[b]) if a in A and b in A and a <= last else None
def add(v, what, value, k, f):
    ref = [x for u in PLAIN if (x := f(u, k)) is not None] if f else []
    rows.append([v, what, value, round(float(np.median(ref)), 1) if ref else "", min(ref, default=""), max(ref, default="")]); return [value, *rows[-1][3:]]
for v, e in EVE.items():
    k = (e - S[v]).days; o = out[v] = dict(eve=str(e))
    hours = lambda d: [round(H[d][h]) if h in H.get(d, {}) else None for h in range(24)]
    o["hours"] = [hours(e - T(7)), hours(e)]
    o["evening"] = add(v, "Christmas Eve evening, 16 to 22 UTC, against the same weekday a week before", pct(evening(e) / evening(e - T(7))), k, None)[0]
    o["before"] = add(v, "December 21 to 23 against a week before", week(v, k - 3), k - 3, week)
    o["xmas"] = add(v, "December 24 to 26 against a week before", week(v, k), k, week)
    if e + T(8) <= last:
        o["nye"] = add(v, "December 31 against December 30", step(v, k + 7), k + 7, step)
        o["ny"] = add(v, "January 1 against December 31", step(v, k + 8), k + 8, step)

# 2. Prices and trade value, softcore: December 24 to 26 against 20 to 22, ranked like the events in analyze_story.py.
Q, W = {}, {}
for r in read("economy_daily.csv"):
    if r["mode"] == "softcore" and r["enough_trades"] == "1" and S[r["league"]] + T(int(r["day"])) < END.get(r["league"], date.max): Q.setdefault(r["currency"], {}).setdefault(r["league"], {})[int(r["day"])] = np.log(float(r["price_in_divines"]))
for r in read("market_daily.csv"):
    if r["mode"] == "softcore": W.setdefault(r["league"], {})[int(r["day"])] = np.log(float(r["total_value_in_divines"]))
def jump(s, d):
    x, y = [s[i] for i in range(d - 3, d) if i in s], [s[i] for i in range(d + 1, d + 4) if i in s]
    return float(np.mean(y) - np.mean(x)) if len(x) >= 2 and len(y) >= 2 else None
def rank(series, v, d):
    z = jump(series[v], d) if v in series else None
    ref = [q for u in series for i in range(max(7, d - 10), d + 11) if not (u == v and abs(i - d) <= 5) and (q := jump(series[u], i)) is not None]
    if z is None or len(ref) < 30: return None
    md = float(np.median(ref)); return [pct(np.exp(z)), pct(np.exp(md)), round(100 * float(np.mean(np.abs(np.array(ref) - md) < abs(z - md))))]
for v, e in EVE.items():
    d = (e - S[v]).days - 1; out[v]["prices"] = {}
    for name, series in [*Q.items(), ("total trade value", W)]:
        if (q := rank(series, v, d)): out[v]["prices"][name] = q; rows.append([v, f"{name}: December 24 to 26 against 20 to 22 (bigger than {q[2]}% of similar periods)", q[0], q[1], "", ""])
with open(D / "holidays.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["league", "measure", "change_pct", "usual_change_pct", "lowest_in_leagues_without_a_holiday", "highest_in_leagues_without_a_holiday"]); w.writerows(rows)
(D / "holidays.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
for r in rows: print(*r, sep=" | ")
