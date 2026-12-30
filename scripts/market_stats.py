"""The sums behind the Trading pages, shared by market.py and market_other.py. assets/trading.js repeats levels, hold and sell in the browser, for any currency."""
from math import floor, log10
from statistics import median
import numpy as np

# periods for margins: name, first day, last day. Day 0 is the day the league starts, so day 1 is the first full day
PER = [("Day 1", 1, 1), ("Day 2", 2, 2), ("Day 3", 3, 3), ("Days 4 to 7", 4, 7), ("Week 2", 8, 14), ("Week 3", 15, 21), ("Week 4", 22, 28), ("Weeks 5 and 6", 29, 42), ("Weeks 7 and 8", 43, 56), ("Weeks 9 to 12", 57, 84)]
SLOT = PER[:4] + [(f"Week {w}", 7 * w - 6, 7 * w) for w in range(2, 13)]
def sig(x, n=4): return None if x is None or not np.isfinite(x) else 0 if x == 0 else (lambda y: int(y) if y == int(y) and abs(y) >= 1 else y)(round(float(x), n - 1 - floor(log10(abs(x)))))
def level(s, lo, hi, off):          # middle price of a period, without event days. Needs a price on half of its remaining days
    ok = [d for d in range(lo, hi + 1) if d not in off]; x = [s[d] for d in ok if d in s and s[d] == s[d]]
    return median(x) if ok and len(x) >= max(1, len(ok) / 2) else None
def levels(s, off, slots=PER): s = dict(s.items()); off = set(off); return [level(s, lo, hi, off) for _, lo, hi in slots]
TRADED = 10          # units on the middle day of a period, or nobody could have relied on buying or selling then
def merge(u): return u[:7] + [None if u[k] is None or u[k + 1] is None else (u[k] + u[k + 1]) / 2 for k in (7, 9)] + [None if None in u[11:15] else sum(u[11:15]) / 4]          # units by slot -> by period
def thin(L, u): u = merge(u) if len(L) == len(PER) else u; return [x if q is not None and q >= TRADED else None for x, q in zip(L, u)]
def best_sale(L, a, use, need):          # bought in period a: the later period with the best middle return, if at least three in four leagues made a profit
    top = None
    for b in range(a + 1, len(PER)):
        x = [L[v][b] / L[v][a] - 1 for v in use if L[v][a] and L[v][b]]
        if len(x) >= need and sum(q > 0 for q in x) >= .75 * len(x) and (top is None or median(x) > top[1]): top = (b, median(x), sum(q > 0 for q in x), len(x))
    return top
ALL = {}          # every test of every item, also of items without a pick: the honest success rate of the method
def hold_pick(L):          # for each buying period: [selling period, middle %, leagues in profit, leagues, tested on the league left out: middle %, in profit, tests], or 0
    out = []
    for a in range(len(PER) - 1):
        V = [v for v in L if L[v][a]]; top = best_sale(L, a, V, 3); t = []
        for v in V:
            b = best_sale(L, a, [u for u in V if u != v], 2)
            if b and L[v][b[0]]: t.append(L[v][b[0]] / L[v][a] - 1)
        ALL.setdefault(a, []).extend(t)
        out.append(0 if not top else [top[0], round(100 * top[1]), top[2], top[3]] + ([round(100 * median(t)), sum(q > 0 for q in t), len(t)] if len(t) >= 3 else [None, 0, len(t)]))
    return out if any(out) else None
def index(s, off):          # each slot's price against the average of days 1 to 84
    d = dict(s.items()); x = [d[k] for k in range(1, 85) if k in d and d[k] == d[k]]
    if len(x) < 50: return None
    m = sum(x) / len(x); L = levels(s, off, SLOT); return [None if q is None else q / m for q in L]
def best_slot(I, use):
    top = None
    for k in range(len(SLOT)):
        x = [I[v][k] for v in use if I[v][k]]
        if len(x) >= max(2, len(use) / 2) and (top is None or median(x) > top[1]): top = (k, median(x))
    return top
def sell_pick(S, OFF, U=None):          # [best slot, middle % above the average price, leagues above, leagues, worst slot, middle %, tested: middle %, above, tests]
    I = {v: x if U is None else thin(x, U[v]) for v, s in S.items() if (x := index(s, OFF.get(v, []))) is not None}
    if len(I) < 3: return None
    top = best_slot(I, list(I)); x = [I[v][top[0]] for v in I if I[v][top[0]]]
    low = min(((k, median(y)) for k in range(len(SLOT)) if len(y := [I[v][k] for v in I if I[v][k]]) >= max(2, len(I) / 2)), key=lambda q: q[1]); t = []
    for v in I:
        b = best_slot(I, [u for u in I if u != v])
        if b and I[v][b[0]]: t.append(I[v][b[0]])
    ALL.setdefault("sell", []).extend(q - 1 for q in t)
    return [top[0], round(100 * (top[1] - 1)), sum(q > 1 for q in x), len(x), low[0], round(100 * (low[1] - 1))] + ([round(100 * (median(t) - 1)), sum(q > 1 for q in t), len(t)] if t else [None, 0, 0])
def tested(): return {str(k): [len(x), round(100 * sum(q > 0 for q in x) / len(x)), round(100 * median(x))] for k, x in ALL.items() if x}
