"""What came with each league, checked by the same rules for every league, and whether it goes with a smaller opening or a shorter stay.
Used by compare_games.py. The rules, sources and hand-collected entries are in data/causes.json."""
import json
from datetime import date
from pathlib import Path
import numpy as np

C = json.loads((Path(__file__).resolve().parent.parent / "data" / "causes.json").read_text(encoding="utf-8"))
med = lambda x: float(np.median(x))

def luck(a, b):          # how often a random split gives medians at least this far apart
    if min(len(a), len(b)) < 5: return None
    d, z, n, rng = abs(med(a) - med(b)), np.array(a + b, float), len(a), np.random.default_rng(1)
    return round(float(np.mean([abs(np.median(q[:n]) - np.median(q[n:])) >= d - 1e-9 for q in (rng.permutation(z) for _ in range(10000))])), 3)

def add_causes(back, starts):
    for g, other in (("poe1", "poe2"), ("poe2", "poe1")):
        R = [r for r in back[g]["rows"] if not r["side"]]; op = [r["open"] for r in R]; K = C[g]
        for i, r in enumerate(R):
            s = date.fromisoformat(r["start"]); near = [op[j] for j in range(max(0, i - 4), min(len(R), i + 5)) if j != i]; r["open_usual"] = round(med(near)); r["open_vs"] = round(100 * r["open"] / med(near))
            v = [100 * r[k] / r[k + "_usual"] for k in ("w5", "half") if r.get(k) and r.get(k + "_usual")]; r["stay_vs"] = round(sum(v) / len(v)) if v else None
            r["kind"] = None if not v else "weak" if max(v) < 90 else "strong" if min(v) > 110 else "usual"
            r["size"] = "small" if r["open_vs"] <= 85 else "big" if r["open_vs"] >= 120 else "usual"
        for i, r in enumerate(R):
            s = date.fromisoformat(r["start"]); T, v, p = [], r["v"], R[i - 1] if i and r["ratio"] else None
            add = lambda k, w, t, u="": T.append(dict(k=k, w=w, t=t, u=u))      # k: cause, w: o = could change the opening, s = how long people stay
            r["before_kind"] = p["kind"] if p else None
            if p and p["kind"] in ("weak", "strong"): add("before_" + p["kind"], "o", f"Came after a {p['kind']} league, {p['v']}")
            for n, d, u in C["releases"]:
                x = (date.fromisoformat(d) - s).days
                if -28 <= x <= 2: add("rival", "o", f"{n} came out " + (f"{-x} day{'s' if x < -1 else ''} before" if x < 0 else "the same day" if x == 0 else f"{x} day{'s' if x > 1 else ''} after"), u)
                elif 3 <= x <= 35: add("rival_during", "s", f"{n} came out on day {x}", u)
            for t, d, u in C["reveals"] if g == "poe1" else []:
                x = (s - date.fromisoformat(d)).days
                if -2 <= x <= 28: add("reveal", "o", f"{t}, {x} days before", u)
            for o, d in starts[other].items():
                x = (d - s).days
                if -28 <= x <= 2: add("poe", "o", f"Path of Exile {other[-1]} {o} launched {-x} days before")
                elif 3 <= x <= 35: add("poe_during", "s", f"Path of Exile {other[-1]} {o} launched on day {x}")
            if s.month == 12: add("december", "s", "Started in December")
            if r["weeks"] and r["weeks"] > 17: add("wait", "o", f"{round(r['weeks'])} weeks after the last league start")
            if v in K["expansion"]: add("expansion", "o", "Came with the expansion " + K["expansion"][v])
            for k in ("objected", "tech", "exploit", "crafting", "other"):
                if v in K[k]: add(k, "os", *K[k][v])
            r["tags"] = T
        if g == "poe2": continue
        has = lambda r, k: any(t["k"] == k for t in r["tags"]); tests = {}
        def test(name, k, f, fields, ok=lambda r: True):
            A, B = [r for r in R if ok(r) and f(r)], [r for r in R if ok(r) and not f(r)]; q = dict(n=len(A), rest=len(B), leagues=[r["v"] for r in A])
            for x in fields: a, b = [r[x] for r in A if r.get(x)], [r[x] for r in B if r.get(x)]; q[x] = [round(med(a)), round(med(b)), luck(a, b)] if a and b else None
            for x, y in (("kind", "weak"), ("kind", "strong"), ("size", "small"), ("size", "big")): q[y] = [sum(r[x] == y for r in A), sum(r[x] == y for r in B)]
            tests[name] = q
        OPEN, STAY, prev = ("open_vs", "ratio"), ("w5_vs", "half_vs"), lambda r: r["before_kind"] is not None
        test("before_weak", 0, lambda r: r["before_kind"] == "weak", OPEN + STAY, prev); test("before_strong", 0, lambda r: r["before_kind"] == "strong", OPEN + STAY, prev)
        for k in ("rival", "reveal", "rival_during", "december", "wait", "expansion", "objected", "tech", "exploit", "crafting"): test(k, k, lambda r, k=k: has(r, k), OPEN + STAY, (lambda r: r["weeks"] is not None) if k == "wait" else (lambda r: True))
        test("crafting_not_december", 0, lambda r: has(r, "crafting"), STAY, lambda r: not has(r, "december"))
        test("objected_not_december", 0, lambda r: has(r, "objected"), STAY, lambda r: not has(r, "december"))
        tests["both"] = [dict(weak=a, rival=b, n=len(z), open_vs=round(med([r["open_vs"] for r in z])), leagues=[r["v"] for r in z]) for a in (0, 1) for b in (0, 1) if (z := [r for r in R if prev(r) and (r["before_kind"] == "weak") == a and has(r, "rival") == b])]
        back[g]["causes"] = tests
