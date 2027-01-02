"""Sentences about the leagues that are still running. They change with the data, so the build writes them. In a page, {=name=} is replaced by the text of that name.
A push that only changes source/ or assets/ goes live in about two minutes, with the data of the last update.

facts(root) gives all of them. checks(root) compares sentences that people wrote with today's data, and lists those that need another look.
"""
import csv, json, re, sys
from datetime import date, timedelta
from pathlib import Path
MON = "January February March April May June July August September October November December".split(); T = timedelta
ORD = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split()
NUM = "no one two three four five six seven eight nine ten".split()
nth = lambda k: ORD[k - 1] if k <= 20 else f"{k}{'th' if k % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}"; num = lambda k: NUM[k] if k <= 10 else str(k)
few = lambda k: "none" if k == 0 else num(k); n0 = lambda x: f"{round(x):,}"; day = date.fromisoformat; md = lambda d: f"{MON[d.month - 1]} {d.day}"; mdy = lambda d: f"{md(d)}, {d.year}"
def r2(x, k=2): e = len(str(int(x))) - k; return n0(round(x, -e) if e > 0 else x)          # 262,271 -> 260,000
def also(L): return L[0] if len(L) == 1 else ", ".join(L[:-1]) + " and " + L[-1]

def load(root):
    J = lambda p: json.loads((root / "data" / p).read_text(encoding="utf-8")); sys.path.insert(0, str(root / "scripts")); from games import GAMES, calm_days
    X = dict(poe1=J("poe1/site_data.json"), poe2=J("site_data.json"), cmp=J("compare.json"), rev=J("reviews.json"), t1=J("market/poe1/index.json"), t2=J("market/poe2/index.json"), names=J("market/names-poe2.json"))
    X["csv"] = lambda p: list(csv.DictReader(open(root / "data" / p, encoding="utf-8"))); G = {}
    for g in ("poe1", "poe2"):
        d = X[g]; v = GAMES[g]["now"]; l = next(q for q in d["leagues"] if q["v"] == v); s, z = day(l["start"]), day(d["players_to"]); p = d["story"]["proj"]
        G[g] = dict(d=d, v=v, l=l, start=s, last=z, age=(z - s).days, p=p, W=[int(k) for k in p["players"]], P=d["story"]["players"][v], calm=calm_days(p["eday"]), eday=p["eday"], w=lambda k, s=s: s + T(7 * k - 6), at=lambda k, s=s: s + T(k), T=[int(k) for k in p["ex"] if k != "now"])
    return X, G

def facts(root):
    X, G = load(Path(root)); a, b = G["poe1"], G["poe2"]; f = {}; week = lambda g: g["age"] // 7 + 1; L7 = X["cmp"]["ahead"]["last7"]; k = L7["poe2"] / L7["poe1"]
    # which game is bigger
    f["bigger"] = "Path of Exile 2, and right now it isn't close." if k >= 3 else "Path of Exile 2, right now." if k >= 1.1 else "Right now they are about the same size." if k > .9 else "Path of Exile 1, right now."
    f["bigger_how"] = f"In the last week it averaged {n0(L7['poe2'])} players on Steam, against {n0(L7['poe1'])} for Path of Exile 1." if k >= 1.1 else f"In the last week Path of Exile 2 averaged {n0(L7['poe2'])} players on Steam, and Path of Exile 1 {n0(L7['poe1'])}."
    f["bigger_how"] += f" Part of that is timing: {b['v']} is in its {nth(week(b))} week, and {a['v']} is in its {nth(week(a))}."
    # half of the opening weekend
    P = b["P"]; share = L7["poe2"] / P["open"]
    f["half2"] = f"{b['v']} is still {'well ' if share > .65 else ''}above half." if P["half_open"] is None else f"{b['v']} got there after {P['half_open']} days."
    f["half_both"] = f"{b['v']} is still above half, and 3.27 has missing days, so neither is shown." if P["half_open"] is None else "3.27 has missing days, so it isn't shown."
    # months that aren't over
    z = max(a["last"], b["last"]); over = (z + T(1)).day == 1; mth = f"{MON[z.month - 1]} {z.year}"; have = a["d"]["months"][-1][0]
    f["month_open"] = "" if have >= f"{z:%Y-%m}" else f" {mth} isn't {'in SteamCharts yet' if over else 'over'}, so it isn't shown."; f["month_part"] = "" if over else f" {mth} covers the days so far."
    y, m = int(have[:4]), int(have[5:7]); f["year_part"] = "" if m == 12 else f" {y} covers {'January' if m == 1 else 'January to ' + MON[m - 1]}."
    f["axis_end"] = str(z + T(35)); f["years_axis"] = json.dumps(list(range(2014, z.year + 1, 2)))
    # prices in days 15 to 60, for the running league
    lo, hi = a["calm"]; sw = round(a["d"]["story"]["health"]["s"][a["v"]]["swing"]); f["calm1"] = "" if hi >= 60 else f" {a['v']} covers days {lo} to {hi}."; f["swing1"] = f"It {'is' if hi < 60 else 'was'} {sw}% {'so far ' if hi < 60 else ''}in {a['v']}."
    lo, hi = b["calm"]; f["calm2"] = f" {b['v']} uses days {lo} to {hi}, the unsettled part, so its swing isn't comparable yet." if lo < 15 else "" if hi >= 60 else f" {b['v']} covers days {lo} to {hi} so far."
    f["fewer2"] = "" if b["eday"] >= 30 else f" For {b['v']} we have fewer days, so both leagues stop there."
    f["pending2"] = f"Dates show when {b['v']} will have enough data. " if b["eday"] < 32 else ""
    # what players trade: the running league's row and its top items
    C = {r["kind"]: float(r["share"]) for r in X["csv"]("categories.csv") if r["league"] == b["v"] and r["mode"] == "softcore"}; star = "*" if b["eday"] < 35 else ""
    KN = [("base", "Divine, Exalted and Chaos"), ("omens", "Omens"), ("gems", "Gems"), ("mirror", "Mirrors and Hinekora's Locks"), ("maps", "Fragments and keys"), ("runes", "Runes and soul cores"), ("crafting", "Essences, Fossils and other crafting items"), ("other", "Other currency")]
    pc = lambda x: f"{x:.0f}%" if x >= .5 or x == 0 else "under 1%"
    f["kinds2"] = f'<tr><th scope="row"><span>{b["v"]}{star}</span></th>' + "".join(f'<td data-l="{n}"><span>{pc(C.get(k, 0))}</span></td>' for k, n in KN) + "</tr>"; f["star2"] = f'<p class="note">* Only the first {b["eday"]} days of {b["v"]} so far.</p>' if star else ""
    base = {"CurrencyModValues", "CurrencyAddModToRare", "CurrencyRerollRare"}; I = [r for r in X["csv"]("top_items.csv") if r["league"] == b["v"] and r["mode"] == "softcore" and r["game_path"].split("/")[-1] not in base][:8]; top = max(float(r["share"]) for r in I) / .92
    name = lambda r: X["names"].get("Metadata/Items/" + r["game_path"], r["item"]) + (" (gem)" if r["kind"] == "gems" else "")
    f["top2"] = "".join(f'<div class="row" role="listitem"><span>{name(r)}</span><span class="bv"><i style="width:{100 * float(r["share"]) / top:.1f}%;background:var(--poe2)"></i><strong>{float(r["share"]):.1f}%</strong></span></div>' for r in I)
    # Steam reviews
    for g, i in (("poe1", "1"), ("poe2", "2")): r = X["rev"][g]; f["reviews" + i] = f"{r['total']:,} people have reviewed this game there, and {r['all']}% recommend it."
    r = X["rev"]["poe2"]; q = r["rows"][-1]; gap = q["pos"] - r["median"]; f["pos2"] = f'<span class="bv"><i style="width:{q["pos"]:.1f}%;background:var(--poe2)"></i><strong>{q["pos"]}%</strong></span>'
    f["pos2_title"] = f"{q['v']} is " + ("close to the middle" if abs(gap) <= 7 else "above the middle" if gap > 0 else "below the middle"); f["pos2_text"] = f"{q['pos']}% of its first {r2(q['up'] + q['down'], 3)} reviews are positive. The middle league has {r['median']}%." + (" This figure can still change." if b["age"] < 60 else "")
    # New Year
    h = json.loads((Path(root) / "data" / "holidays.json").read_text(encoding="utf-8"))["1.0"]; f["ny_title"] = "New Year is the next one to watch"; f["ny"] = "1.0 may well do the same."
    if "ny" in h:
        (x, ux), (y, uy) = h["nye"][:2], h["ny"][:2]; says = lambda q: f"{'lost' if q < 0 else 'gained'} {abs(q):.0f}%"; was = lambda q: f"a {'loss' if q < 0 else 'gain'} of {abs(q):.0f}%"
        f["ny_title"] = "Three New Years, one pattern" if x < ux and y > uy else "New Year moved the count"; f["ny"] = f"1.0 {says(x)} on December 31, when {was(ux)} is usual at that age, and {says(y)} on January 1, when {was(uy)} is usual."
    # how many stayed, in the latest full week
    K = b["d"]["story"]["players"]; k = max(i for i, w in enumerate(P["weeks"]) if w); part = lambda p: round(100 * p["weeks"][k] / p["weeks"][0]); me = part(P); rest = {v: part(p) for v, p in K.items() if v != b["v"] and p["weeks"][0] and p["weeks"][k]}
    top = max(rest, key=rest.get); who = "the original launch" if top == "0.1" else top; f["stay2"] = f"In week {k + 1} it averaged {me}% of its first week's players." + (f" The most any earlier league had at that point was {rest[top]}%, in {who}." if me > rest[top] else f" {who[0].upper() + who[1:]} had {rest[top]}% at that point, the most of any league.") if k else ""
    # forecasts of players
    for g, i in ((a, "1"), (b, "2")):
        Q = g["p"]["players"]; W = g["W"]; near, far = W[0], W[min(3, len(W) - 1)]; q, r = Q[str(near)], Q[str(far)]; ages = [Q[str(k)] for k in W]; ns = sorted({x["n"] for x in ages}); good = sum(x["miss"] + 5 < x["stay"] for x in ages); g["near"], g["far"] = near, far
        f["say" + i] = f"it will average about {r2(q['mid'])} players in the week of {md(g['w'](near))}" + (f" and {r2(r['mid'])} in the week of {md(g['w'](far))}" if far != near else "")
        f["near" + i] = md(g["w"](near)); f["near_mid" + i] = r2(q["mid"]); f["near_range" + i] = f"{r2(min(q['lo'], q['hi']), 3)} to {r2(max(q['lo'], q['hi']), 3)}"; f["to" + i] = md(g["last"])
        w = max(ages, key=lambda x: x["worst"]); f["miss" + i] = f"In tests, the guess for the first week was typically {q['miss']}% off, and {q['worst']}% at worst." + (f" Further ahead it has been up to {w['worst']}% off." if w["worst"] > q["worst"] + 10 else "")
        f["typical" + i] = f"The typical error was {min(x['miss'] for x in ages)}% to {max(x['miss'] for x in ages)}%."; f["leagues" + i] = num(ns[0]) if len(ns) == 1 else f"{num(ns[0])} or {num(ns[1])}" if ns[1] == ns[0] + 1 and len(ns) == 2 else f"{num(ns[0])} to {num(ns[-1])}"
        f["help" + i] = f"Assuming the count stays as it is would have missed by {min(x['stay'] for x in ages)}% or more in every one of those weeks, so here the method does help." if good == len(ages) else f"Compared with assuming that the count stays as it is, the method came clearly closer in {few(good)} of the {num(len(ages))} weeks."
        f["span" + i] = num(W[-1] - g["age"] // 7 - 1) if W[-1] - g["age"] // 7 - 1 > 1 else "coming"; f["age" + i] = str(g["age"]); f["now" + i] = g["v"]
    q = b["p"]["players"]; near, far = str(b["near"]), str(b["far"]); f["like_first"] = f" If it lasts like the original launch, those would be about {r2(q[near]['each']['0.1'], 3)} and {r2(q[far]['each']['0.1'], 3)}." if "0.1" in q[near]["each"] and "0.1" in q[far]["each"] else ""
    seven = {b["last"] - T(k) for k in range(7)}; f["holiday2"] = ' Christmas falls in those days, but it <a href="players.html#christmas">barely changed the pace</a>.' if date(2026, 12, 25) in seven else " New Year falls in those days, and in earlier leagues it moved the count for a day or two." if date(2027, 1, 1) in seven or date(2026, 12, 31) in seven else ""
    f["free_for"] = f"It has been free for only {b['age']} days." if b["age"] < 60 else f"It has been free for only {b['age'] // 7} weeks."
    # forecasts of prices
    CN = dict(ex="Exalted Orbs", ch="Chaos Orbs", mir="Mirrors")
    for g, i in ((a, "1"), (b, "2")):
        A, B = g["T"][:2]; e = g["eday"]; R = [(k, t, g["p"][k][str(t)]) for k in ("ex", "ch", "mir") for t in (A, B)]; ours = [(k, t) for k, t, q in R if q["miss"] + 5 < q["stay"]]; same = [(k, t) for k, t, q in R if abs(q["miss"] - q["stay"]) <= 5]; none = 6 - len(ours) - len(same)
        f["pd" + i] = f"day {e}"; f["pa" + i], f["pb" + i] = md(g["at"](A)), md(g["at"](B)); f["ka" + i], f["kb" + i] = str(A), str(B); f["pnote" + i] = f"Now is the average of days {e - 2} to {e}. {f['pa' + i]} is day {A} and {f['pb' + i]} is day {B}."
        f["score" + i] = f"We tested it on earlier leagues, with three currencies at two dates. Of those six tests, our guess came clearly closer in {few(len(ours))}, assuming that a price stays where it is came closer in {few(none)}, and {few(len(same))} {'was' if len(same) == 1 else 'were'} about the same."
        both = [CN[k] for k in ("mir", "ch", "ex") if (k, A) in ours and (k, B) in ours]; f["better" + i] = f"Still, for {also(both)}, past leagues have been a better guide than assuming today's price holds." if both else "In tests on past leagues, it did no better than assuming today's price holds."
        g["win"] = len(ours) > 3 and none == 0; f["ptitle" + i] = "Prices: our guess is no better than today's price" if len(ours) <= none + 1 else "Prices: our guess is a little better than today's price"
        f["advice" + i] = "So take the table as a record of what past leagues did, not as a prediction. It isn't advice either." if len(ours) <= none + 1 else "The ranges are still wide, so take the table as a record of what past leagues did. It isn't advice."
        def used(t): E = {v for k in ("ex", "ch", "mir") for v in g["p"][k][str(t)]["each"]}; m = [v for v in E if v[0].isdigit()]; x = [{"Phrecia": "Legacy of Phrecia", "Phrecia 2": "Legacy of Phrecia 2.0", "Ancestors": "the Ancestors event"}.get(v, v) for v in sorted(E) if not v[0].isdigit()]; return f"up to {num(len(m))} leagues" + (f" and {also(x)}" if x else "")
        f["used" + i] = f"{f['pa' + i]} uses {used(A)}, and {f['pb' + i]} uses {used(B)}."
    f["early2"] = f"{b['v']} is still in its first weeks, when prices move a lot and past leagues give a direction. That is why our method can help here. Later in a league it may not: for Path of Exile 1, now at day {a['eday']}, <a href=\"../poe1/outlook.html#prices\">see how it compares with today's price</a>." if b["eday"] < 30 else "Past leagues give a direction mostly in the first weeks, when prices move a lot. After that there is less left to predict."
    # trading tests
    t1, t2 = X["t1"]["test"], X["t2"]["test"]; f["odds1"] = f"Buying in week 2 and holding made a profit in {t1['4'][1]}% of tests."; f["odds1b"] = f"Selling farmed items in the best week beat the average in {t1['sell'][1]}%."
    f["odds2"] = f"Buying in week 2 and holding made a profit in {t2['4'][1]}% of tests, and buying in week 3 in {t2['5'][1]}%. Selling what you farm in the best week beat the average in {t2['sell'][1]}%."
    f["checked"] = mdy(day((Path(root) / "source" / "checked.txt").read_text().strip()))
    return f

def put(t, f):
    def one(m):
        assert m[1] in f, f"No text called {m[1]} in source/facts.py"; return f[m[1]]
    return re.sub(r"\{=(\w+)=\}", one, t)

def checks(root):          # (page, words on it, still true?)
    X, G = load(Path(root)); a, b = G["poe1"], G["poe2"]; t1, t2 = X["t1"], X["t2"]; C = {(r["league"], r["kind"]): float(r["share"]) for r in X["csv"]("categories.csv") if r["mode"] == "softcore"}; P = b["P"]; w = lambda k: (P["weeks"][k - 1] or 0) / P["weeks"][0]
    L = [("poe1/trading.html", "Buying in weeks 7 and 8 lost more often than it won", t1["test"]["8"][1] < 50),
         ("poe2/economy.html", "Omens stay near a fifth of trade in every league", 14 <= C["1.0", "omens"] <= 26), ("poe2/economy.html", "Fragments: since 0.3 it has been 1% to 6%", .5 <= C["1.0", "maps"] < 6.5), ("poe2/economy.html", "0.4: Mirrors and Locks more than twice as much as in any other league", 2 * C["1.0", "mirror"] < C["0.4", "mirror"]),
         ("poe2/outlook.html", "No league since the original launch has had more than 41% left in week 5", P["weeks"][4] is None or w(5) <= .415), ("poe2/outlook.html", "Visits last a few weeks: half has moved on within 22 days in five leagues, and 43 in the other", P["half_open"] is None),
         ("poe2/players.html and others", "sentences about how long people stay leave 1.0 out, because it was still above half", P["half_open"] is None), ("poe1/players.html", "Steam reviews: 83% of the reviews around 3.30 are positive", X["rev"]["poe1"]["rows"][-1]["pos"] == 83), ("poe1/players.html", "Steam reviews: the middle league has 87%, link 0.32", X["rev"]["poe1"]["median"] == 87 and abs(X["rev"]["poe1"]["r"] - .32) < .03),
         ("poe1/outlook.html", "Those still playing 3.30: no new league since", a["v"] == "3.30"), ("poe2/outlook.html", "1.0 will wind down: still the running league, and still above its first quarter", b["v"] == "1.0" and P["quarter"] is None)]
    return [f"{p}: {t}" for p, t, ok in L if not ok]

if __name__ == "__main__":
    R = Path(__file__).resolve().parent.parent
    for k, v in facts(R).items(): print(f"{k}: {v[:400]}")
    print("\nTo look at:", *checks(R) or ["nothing"], sep="\n  ")
