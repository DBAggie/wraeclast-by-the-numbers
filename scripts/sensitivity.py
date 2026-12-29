"""Do the findings about weak and strong leagues depend on where we drew the lines? Standard library plus numpy.

Repeats the checks in causes.py with other rules: which leagues serve as the yardstick, how many of them, and where "weak" and "small" begin.
Reads data/returns.json. Run after compare_games.py and before export_poe1.py. Writes data/poe1/sensitivity.json.
"""
import json
from math import comb
from pathlib import Path
import numpy as np
D = Path(__file__).resolve().parent.parent / "data"; B = json.load(open(D / "returns.json", encoding="utf-8"))["poe1"]; R = [r for r in B["rows"] if not r["side"]]
med = lambda x: float(np.median(x)); dec = [r["start"][5:7] == "12" for r in R]; has = lambda r, k: any(t["k"] == k for t in r["tags"])
def fisher(a, n, b, m):          # chance of a split at least this lopsided if the cause made no difference (Fisher's exact test, two-sided)
    k = a + b; p = lambda x: comb(n, x) * comb(m, k - x) / comb(n + m, k); return sum(p(x) for x in range(max(0, k - m), min(n, k) + 1) if p(x) <= p(a) * (1 + 1e-9))
def run(december=False, side=4, weak=10, small=85):
    out = []
    for i, r in enumerate(R):
        v = []
        for k in ("w5", "half"):
            q = [R[j][k] for s in (range(i - 1, -1, -1), range(i + 1, len(R))) for j in [j for j in s if december or not dec[j]][:side] if R[j][k] is not None]
            if r[k] is not None and len(q) >= 3: v.append(100 * r[k] / med(q))
        near = [R[j]["open"] for j in range(max(0, i - side), min(len(R), i + side + 1)) if j != i]
        out.append(dict(r=r, kind=None if not v else "weak" if max(v) < 100 - weak else "strong" if min(v) > 100 + weak else "usual", small=round(100 * r["open"] / med(near)) <= small))
    def split(f, g): a = [g(q) for q in out if f(q["r"])]; b = [g(q) for q in out if not f(q["r"])]; return [sum(a), len(a), sum(b), len(b), round(fisher(sum(a), len(a), sum(b), len(b)), 3)]
    return dict(weak=[q["r"]["v"] for q in out if q["kind"] == "weak"], december=split(lambda r: has(r, "december"), lambda q: q["kind"] == "strong"), rival=split(lambda r: has(r, "rival"), lambda q: q["small"]), objected=split(lambda r: has(r, "objected"), lambda q: q["kind"] == "weak"))
base = run(); assert base["weak"] == [r["v"] for r in R if r["kind"] == "weak"] and base["rival"][0] == sum(r["size"] == "small" and has(r, "rival") for r in R), "the base case must match causes.py"
rows = [dict(rule="The rules we use", **base)] + [dict(rule=n, **run(**k)) for n, k in (("December leagues count as neighbors", dict(december=True)), ("Three leagues on each side", dict(side=3)), ("Five leagues on each side", dict(side=5)), ("Weak and strong start at 5%", dict(weak=5)), ("Weak and strong start at 15%", dict(weak=15)), ("Small opening is 80% or less", dict(small=80)), ("Small opening is 90% or less", dict(small=90)))]
p = [(v[2], f"{c}, {k}") for c, q in B["causes"].items() if c != "both" for k, v in q.items() if k in ("open_vs", "ratio", "w5_vs", "half_vs") and v and v[2] is not None]; p.sort()
keep = []                          # Holm's correction: the smallest result must beat 0.05 divided by the number of tests, the next by one fewer, and so on
for i, (x, n) in enumerate(p):
    if x > 0.05 / (len(p) - i): break
    keep.append(n)
(D / "poe1" / "sensitivity.json").write_text(json.dumps(dict(rows=rows, tests=len(p), under=sum(x < 0.05 for x, _ in p), keep=keep)), encoding="utf-8")
if __name__ == "__main__":
    for r in rows: print(r["rule"], "| weak", len(r["weak"]), " ".join(r["weak"]), "| december", r["december"], "| rival", r["rival"], "| objected", r["objected"])
    print(len(p), "tests,", sum(x < 0.05 for x, _ in p), "under 0.05, after correction:", keep); print(p[:12])
