"""The public scorecard: every forecast on the Outlook pages, saved before its dates begin, then marked once they have passed. Standard library only.

data/forecasts.json is the record. Rules, set on December 28, 2026, before any result was known:
- A set of forecasts is saved when the site's data is updated, at most once every 14 days for a league. Saved numbers are never changed or removed.
- Only forecasts whose dates haven't begun are saved, so no part of the answer is known.
- A forecast is marked once all of its days are in the data. Players: the average of the seven days, with at least four of them known.
  Prices: the geometric mean of the five days around the date, with at least three known. A result is written once and then kept.
- Miss = exp|ln(guess / result)| - 1, the same as in the tests on past leagues. "Closer" means closer than assuming nothing changes.
- A forecast is only canceled if its league ends first, because then there is nothing to measure. Events, patches and rival launches are no excuse.
The export scripts call update(). Run this file on its own to list what is still waiting:  python forecasts.py
"""
import json
from datetime import date, timedelta
from math import exp, log
from games import GAMES, ROOT

F = ROOT / "data" / "forecasts.json"; T = timedelta; day = date.fromisoformat
def load(): return json.load(open(F, encoding="utf-8")) if F.exists() else {"sets": []}
def make(game, d, today):
    """A new set from the projections in d, the site's data."""
    g = GAMES[game]; p = d["story"]["proj"]; v = g["now"]; start = day(next(l["start"] for l in d["leagues"] if l["v"] == v)); known = day(d["players_to"]); out = []
    def add(what, a, b, q, same):
        if start + T(a) > known: out.append({"what": what, "from": str(start + T(a)), "to": str(start + T(b)), "guess": q["mid"], "low": min(q["lo"], q["hi"]), "high": max(q["lo"], q["hi"]), "same": same, "leagues": q["n"], "result": None})
    for k, q in p["players"].items(): w = int(k); add("players", 1 + 7 * (w - 1), 7 * w, q, p["recent"])
    for k in g["outlook"]:
        for t, q in p[k].items():
            if isinstance(q, dict): add(k, int(t) - 2, int(t) + 2, q, p[k]["now"])
    return {"game": game, "league": v, "saved": str(today), "data_to": str(known), "forecasts": sorted(out, key=lambda q: (q["what"] != "players", q["from"]))}
def actual(d, v, q):
    l = next(l for l in d["leagues"] if l["v"] == v); a, b = ((day(q[k]) - day(l["start"])).days for k in ("from", "to"))
    if q["what"] == "players": x = [y for y in l["avg"][a:b + 1] if y]; return sum(x) / len(x) if len(x) >= 4 else None
    x = [y for y in d["eco"][v]["s"].get(q["what"], [])[a:b + 1] if y]; return exp(sum(map(log, x)) / len(x)) if len(x) >= 3 else None
def update(game, d, today=None, rec=None, save=True):
    """Mark what can be marked, save a new set if one is due, and return this game's sets."""
    today = today or date.today(); rec = rec if rec is not None else load(); g = GAMES[game]; known = day(d["players_to"]); ends = {q[0]: q[4] for q in g["leagues"]}
    mine = [s for s in rec["sets"] if s["game"] == game]
    for s in mine:
        for q in s["forecasts"]:
            if q["result"]: continue
            if ends.get(s["league"]) and day(ends[s["league"]]) <= day(q["to"]): q["result"] = {"canceled": True, "marked": str(today)}; continue
            if day(q["to"]) > known or (x := actual(d, s["league"], q)) is None: continue
            miss = lambda y: round(100 * (exp(abs(log(y / x))) - 1), 1); m, n = miss(q["guess"]), miss(q["same"])
            q["result"] = {"value": round(x, 1) if x < 1000 else round(x), "miss": m, "same_miss": n, "in_range": q["low"] <= x <= q["high"], "closer": m < n, "marked": str(today)}
    if not mine or mine[-1]["league"] != g["now"] or (known - day(mine[-1]["data_to"])).days >= 14:
        s = make(game, d, today)
        if s["forecasts"]: rec["sets"].append(s); mine.append(s)
    if save: F.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return mine
if __name__ == "__main__":
    for s in load()["sets"]:
        print(s["game"], s["league"], "saved", s["saved"])
        for q in s["forecasts"]: print("  ", q["what"], q["from"], "to", q["to"], "guess", q["guess"], "->", q["result"] or "waiting")
