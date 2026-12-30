"""Builds the website: every page from source/, the files for search engines, and the preview images. Needs: pip install playwright, and Google Chrome or Chromium.

  source/pages/*.html   what is on each page: its sections, and a script that works out the figures from the data
  this file             everything the pages share: head, header, menu, footer, "On this page", one page per league
Each finished page also holds a saved copy of its first view, so its text is there before any script runs.

Usage:  python scripts/build.py [--images] [--only part-of-a-name] [--chrome /path/to/chrome]
--images draws the preview images again (assets/preview/). Afterwards, scripts/check_figures.py shows whether any figure changed.
"""
import argparse, functools, hashlib, html, http.server, json, re, shutil, sys, threading
from datetime import date
from pathlib import Path
R = Path(__file__).resolve().parent.parent; SRC = R / "source/pages"; SITE = "https://wraeclastbythenumbers.com/"; GH = "https://github.com/DBAggie/wraeclast-by-the-numbers"; NAME = "Wraeclast by the numbers"
ap = argparse.ArgumentParser(); ap.add_argument("--images", action="store_true"); ap.add_argument("--only", default=""); ap.add_argument("--chrome", default=shutil.which("google-chrome") or shutil.which("chromium")); ARG = ap.parse_args()

# page: title, description, label above the headline
P = {
    "index.html": ("Path of Exile player counts and economy, league by league", "How many people play Path of Exile 1 and 2, how long they stay, and what their currency is worth: Steam player counts and prices for every league, with every calculation shown.", ""),
    "sections.html": ("Every section of Wraeclast by the numbers", "All sections about Path of Exile 1 and 2 in one list: players, prices, leagues, patches, exploits, forecasts and methods.", ""),
    "1-vs-2.html": ("Path of Exile vs Path of Exile 2: player counts and economy compared", "PoE 1 and PoE 2 side by side: Steam player counts, how many people come back for each league, how long they stay, and whose currency prices are steadier.", ""),
    "help.html": ("Help solve the open questions in Path of Exile's player and price data", "Player jumps, price swings and missing days in PoE 1 and PoE 2 that we can't explain. If you were there, you may know the answer.", ""),
    "poe1/index.html": ("Path of Exile player count history and league statistics since 2013", "Thirteen years of PoE leagues in numbers: Steam player counts, league starts, currency prices, patches and exploits, from Domination to Covens of Umbra.", "Path of Exile 1"),
    "poe1/players.html": ("Path of Exile player count by league, 2013 to now", "How many people played each PoE league on Steam, how fast they left, how many came back for the next one, and why some leagues did better.", "Path of Exile 1 player counts"),
    "poe1/economy.html": ("Path of Exile currency prices by league: Divine, Chaos, Mirror", "PoE currency prices since 2016: what a Divine, Mirror, Hinekora's Lock or Headhunter cost in each league, when prices calm down, and what held its value.", "Path of Exile 1 economy"),
    "poe1/trading.html": ("Path of Exile currency exchange trading: prices, margins and when to sell", "Price history of every item on PoE's currency exchange in each league, what quick flips and longer holds returned, and the best weeks to sell fossils, cards, scarabs and more.", "Path of Exile 1 trading"),
    "poe1/events.html": ("Path of Exile patches and exploits: what they did to players and prices", "What happened to PoE's player count and currency prices around each big patch, bug, exploit and Path of Exile 2 league start, compared with a normal week.", "Path of Exile 1 events"),
    "poe1/outlook.html": ("Path of Exile 3.30 outlook: player count and price forecasts", "Where PoE 3.30 Covens of Umbra could go next, based on earlier leagues, with a public scorecard of how our forecasts turn out.", "Path of Exile 1 forecasts"),
    "poe1/leagues.html": ("Every Path of Exile league: players, prices and events", "All 42 PoE leagues since 2013. Pick one to see its Steam player count, currency prices, patches and what could have shaped it.", ""),
    "poe1/compare.html": ("Compare Path of Exile leagues by player count and prices", "Put any two PoE leagues side by side by days since league start, or see all 42 in one table.", "Path of Exile 1 leagues"),
    "poe1/methods.html": ("How these Path of Exile statistics are calculated", "Every PoE figure on this site in plain words: what it means, why we chose it, its formula, and what it can't tell you.", "Path of Exile 1 methods"),
    "poe2/index.html": ("Path of Exile 2 player count and economy since Early Access", "PoE 2 in numbers: Steam player counts for every league, currency prices, what patches and exploits changed, and what may come next.", "Path of Exile 2"),
    "poe2/players.html": ("Path of Exile 2 player count by league, Early Access to 1.0", "How many people played each PoE 2 league on Steam, how long they stayed, what free weekends did, and how 1.0 compares.", "Path of Exile 2 player counts"),
    "poe2/economy.html": ("Path of Exile 2 currency prices: Divine, Exalted, Chaos, Mirror", "Which PoE 2 currency held its value in each league, how far prices swing, and when the market calms down.", "Path of Exile 2 economy"),
    "poe2/trading.html": ("Path of Exile 2 currency exchange trading: prices, margins and when to sell", "Price history of every item on the PoE 2 currency exchange in each league, what quick flips and longer holds returned, and the best weeks to sell omens, runes, gems and more.", "Path of Exile 2 trading"),
    "poe2/events.html": ("Path of Exile 2 patches and exploits: effect on players and prices", "What the temple exploit, nerfs, content patches and other events did to PoE 2's player count and currency prices.", "Path of Exile 2 events"),
    "poe2/outlook.html": ("Path of Exile 2 1.0 outlook: player count and price forecasts", "How many people may play PoE 2 1.0 in the coming weeks, based on earlier leagues, with a public scorecard of how our forecasts turn out.", "Path of Exile 2 forecasts"),
    "poe2/leagues.html": ("Every Path of Exile 2 league: players, prices and events", "All PoE 2 leagues since Early Access. Pick one to see its Steam player count, currency prices and what happened when.", ""),
    "poe2/compare.html": ("Compare Path of Exile 2 leagues by player count and prices", "Put any two PoE 2 leagues side by side by days since league start, on players and currency prices.", "Path of Exile 2 leagues"),
    "poe2/methods.html": ("How these Path of Exile 2 statistics are calculated", "Every PoE 2 figure on this site in plain words: what it means, why we chose it, its formula, and what it can't tell you.", "Path of Exile 2 methods"),
}

OPEN = bool(json.loads((R / "data/characters/api.json").read_text())["url"])          # is the server for characters running?
if OPEN: P["characters.html"] = ("Add your Path of Exile character to a free, anonymous build database", "Share a level 90 or higher PoE 1 or PoE 2 character from Path of Building. Names and accounts are taken out in your browser. Anyone can download the data.", "")
NAV = [("index", "Overview"), ("players", "Players"), ("economy", "Economy"), ("trading", "Trading"), ("leagues", "Leagues"), ("events", "Patches &amp; exploits"), ("outlook", "Forecast"), ("methods", "Methods")]
PART = {k: html.unescape(n) for k, n in NAV} | {"compare": "Compare two leagues"}
COUNT = """<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{"token": "cc82583eda534d6f8d2262a5e9ecb604"}'></script>\n"""          # visits to the site, without cookies
esc = lambda s: html.escape(s, quote=True)
rd = lambda p: (R / p).read_text(encoding="utf-8")
def wr(p, t): (R / p).parent.mkdir(parents=True, exist_ok=True); (R / p).write_text(t, encoding="utf-8", newline="\n")
url = lambda p: SITE + re.sub(r"index\.html$", "", p)
D = {"poe1": json.loads(rd("data/poe1/site_data.json")), "poe2": json.loads(rd("data/site_data.json"))}; LAST = max(d["players_to"] for d in D.values())
MON = "January February March April May June July August September October November December".split()
day = lambda s: f"{MON[int(s[5:7]) - 1]} {int(s[8:])}, {s[:4]}"
sys.path.insert(0, str(R / "source")); from facts import facts, put; FACTS = facts(R)          # the sentences that change with the data
FULL = {"poe1": "Path of Exile 1", "poe2": "Path of Exile 2"}
slug = lambda v, n: re.sub(r"[^a-z0-9.]+", "-", f"{v} {n}".lower().replace("'", "")).strip("-")
name_of = lambda v, n: f"{v} {n}" if v[0].isdigit() else n
LEAGUES = {g: [(l["v"], l["name"], f"{g}/league/{slug(l['v'] if l['v'][0].isdigit() else '', l['name'])}.html", l) for l in list(reversed(D[g]["leagues"])) + list(reversed(D[g].get("side", [])))] for g in D}          # newest first, then the short events
V = hashlib.sha1(b"".join((R / f).read_bytes() for f in ["assets/app.js", "assets/chart.js", "assets/site.js", "assets/style.css", "assets/poe1.js", "assets/poe2.js", "assets/trading.js", "data/market/poe1/index.json", "data/market/poe2/index.json", "assets/character.js", "assets/characters-page.js", "data/site_data.json", "data/poe1/site_data.json", "data/compare.json"])).hexdigest()[:8]          # new whenever code or data change, so nobody gets half of an update

def ld(p, title, desc, crumbs):
    out = [{"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc, "url": url(p), "dateModified": LAST, "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": NAME, "url": SITE}}]
    if crumbs: out.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": url(u)} for i, (n, u) in enumerate(crumbs)]})
    if p == "1-vs-2.html":
        who = {"@type": "Person", "name": "DBAggie", "url": "https://github.com/DBAggie"}; csv = lambda f, n: {"@type": "DataDownload", "encodingFormat": "text/csv", "name": n, "contentUrl": SITE + "data/" + f}
        out += [{"@context": "https://schema.org", "@type": "Dataset", "name": n, "description": x, "url": SITE, "creator": who, "isAccessibleForFree": True, "dateModified": LAST, "temporalCoverage": f"{a}/{LAST}", "keywords": k, "distribution": f} for n, x, a, k, f in (
            ("Path of Exile 1 and 2 daily Steam player counts", "Daily average and peak Steam player counts of Path of Exile (since October 2013) and Path of Exile 2 (since December 2024), collected from live and archived SteamCharts pages. Each row names its source, and missing days are left empty.", "2013-10-23", ["Path of Exile", "Path of Exile 2", "Steam player count", "leagues"], [csv("poe1/players_daily.csv", "Path of Exile 1, by day"), csv("players_daily.csv", "Path of Exile 2, by day")]),
            ("Path of Exile 1 and 2 daily currency prices by league", "Daily prices of ten currencies in each league and mode, worked out from every trade in Grinding Gear Games' public Currency Exchange feed, for Path of Exile since 3.25 and Path of Exile 2 since Early Access.", "2024-07-26", ["Path of Exile", "Path of Exile 2", "currency prices", "Divine Orb", "game economy"], [csv("poe1/economy_daily.csv", "Path of Exile 1, by day"), csv("economy_daily.csv", "Path of Exile 2, by day")]))]
    return "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False).replace("</", "<\\/")}</script>\n' for x in out)


# ---- the parts every page shares
I = {"back": "M15 6l-6 6 6 6", "down": "M6 9l6 6 6-6", "go": "M9 6l6 6-6 6", "find": "M20 20l-4.2-4.2M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0", "close": "M6 6l12 12M18 6L6 18", "up": "M6 15l6-6 6 6", "link": "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"}
icon = lambda k: f'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="{I[k]}"/></svg>'
MARK = '<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M10 50L17 14Q23 42 34 46L39 24Q44 45 54 48" fill="none" stroke="currentColor" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'

def places(p):          # where am I: game, part, and the way up to the top folder
    b = p.split("/"); g = b[0] if len(b) > 1 else None; return g, ("leagues" if "league" in b else Path(p).stem), "../" * (len(b) - 1)

def switch(p, cls=""):
    g, part, up = places(p); o = lambda k: f"{up}{k}/" + ("" if not g or part == "index" else "leagues.html" if "/league/" in p else part + ".html"); cur = lambda x: ' aria-current="true"' if x else ""
    return f'<div class="sw{cls}" role="group" aria-label="Choose a game, or both compared"><a href="{o("poe1")}"{cur(g == "poe1")}><i class="d1"></i>PoE 1</a><a href="{o("poe2")}"{cur(g == "poe2")}><i class="d2"></i>PoE 2</a><a href="{up}1-vs-2.html"{cur(p == "1-vs-2.html")}><i class="d1"></i><i class="d2 lap"></i>1 vs 2</a></div>'

def header(p):
    g, part, up = places(p); at = lambda f: ' aria-current="page"' if p == f else ""; one = "leagues" if part == "compare" else part
    t = f'<a class="skip" href="#main">Skip to the page</a>\n<header class="mast {g or "both"}"><div class="w r1"><a class="brand" href="{up or "./"}" aria-label="{NAME}, home">{MARK}<span class="nm"><span>Wraeclast</span> <span class="b2">by the numbers</span></span></a>{switch(p)}'
    t += f'<nav class="site" aria-label="Site"><a href="{up}help.html"{at("help.html")}>Unsolved questions</a>' + (f'<a href="{up}characters.html"{at("characters.html")}>Add your character</a>' if OPEN else "") + '</nav><a class="menu" href="#all-pages" data-open="menu" aria-haspopup="dialog">Menu</a></div>'
    if g:
        base = "../" if "/league/" in p else ""
        t += f'<div class="w r2"><nav class="pages" aria-label="{FULL[g]}">' + "".join(f'<a href="{base}{"./" if k == "index" else k + ".html"}"' + (' aria-current="page"' if k == one else "") + f'>{n}</a>' for k, n in NAV) + f'</nav><span class="fresh">Data to {day(D[g]["players_to"])}</span></div>'
    return t + "</header>\n"

def footer(p):
    up = places(p)[2]; col = lambda h, L: f"<div><h2>{h}</h2><ul>" + "".join(f'<li><a href="{up}{u}">{n}</a></li>' for u, n in L) + "</ul></div>"
    game = lambda g: [(f"{g}/" if k == "index" else f"{g}/{k}.html", n) for k, n in NAV] + [(f"{g}/compare.html", "Compare two leagues")]
    a = col("The site", [("", "Home"), ("1-vs-2.html", "The two games compared"), ("help.html", "Unsolved questions")] + ([("characters.html", "Add your character")] if OPEN else [])).replace("</ul>", f'<li><a href="{GH}">Data and code on GitHub</a></li></ul>').replace(f'href="{up}"', f'href="{up or "./"}"', 1)
    return f"""<footer class="ft" id="all-pages" tabindex="-1"><div class="w"><div class="ftg">{a}{col(FULL["poe1"], game("poe1"))}{col(FULL["poe2"], game("poe2"))}</div>
<div class="small"><p>Path of Exile 1 data to {day(D["poe1"]["players_to"])}, Path of Exile 2 to {day(D["poe2"]["players_to"])}. Player counts are Steam only, from SteamCharts, live and archived, and an <a href="https://doi.org/10.17632/ycy3sy3vj2.1">open dataset</a> by Wannigamage and others (CC BY 4.0). Prices come from Grinding Gear Games' public Currency Exchange feed, and before 3.25 from <a href="https://poe.ninja/">poe.ninja</a> (CC BY-SA 3.0).</p>
<p>The numbers and charts are updated every morning. The text around them was last checked on {FACTS["checked"]}, so a figure in a sentence can be a little behind its chart.</p>
<p>Anyone can check or repeat the work. The code is open source under the <a href="{GH}/blob/main/LICENSE">MIT license</a>, and the data keeps the licenses of its sources. This site isn't affiliated with or endorsed by Grinding Gear Games in any way.</p>
<p>We count visits with <a href="https://developers.cloudflare.com/web-analytics/about/">Cloudflare Web Analytics</a>, which uses no cookies.</p></div></div></footer>
"""

def menu(p):          # the same pages as the footer, in a panel. Without script, Menu leads to the footer
    g, part, up = places(p); one = "leagues" if part == "compare" else part; cur = lambda x: ' aria-current="page"' if x else ""; about = {"index": "The story so far", "players": "League starts, and how long people stay", "economy": "Prices, trade and when to buy", "trading": "Every item's price, margins and best time to sell", "leagues": "Every league, and any two side by side", "events": "What they did to players and prices", "outlook": "Where this league could go, and our record", "methods": "How every number is worked out"}
    G = g or "poe1"; pages = "".join(f'<a href="{up}{G}/{"" if k == "index" else k + ".html"}"{cur(g and k == one)}><b>{n}</b><span>{about[k]}</span></a>' for k, n in NAV)
    return f'<dialog class="sheet" id="menu" aria-label="Menu"><div class="shh"><span class="serif">Menu</span><button type="button" class="xb" data-close>{icon("close")}Close</button></div><div class="shb">{switch(p, " wide-sw")}<h2>{FULL[G]}{'' if g else '. Path of Exile 2 has the same pages'}</h2><nav class="big-links" aria-label="Pages">{pages}</nav><h2>The site</h2><nav class="big-links" aria-label="Site pages"><a href="{up or "./"}"{cur(p == "index.html")}><b>Home</b><span>Short answers, and a way in</span></a><a href="{up}1-vs-2.html"{cur(p == "1-vs-2.html")}><b>The two games compared</b><span>Size, coming back, visits, prices</span></a><a href="{up}help.html"{cur(p == "help.html")}><b>Unsolved questions</b><span>What we can\'t explain. Were you there?</span></a>' + (f'<a href="{up}characters.html"{cur(p == "characters.html")}><b>Add your character</b><span>Anonymous, level 90 and up</span></a>' if OPEN else "") + "</nav></div></dialog>\n"

def contents(body):          # "On this page", from the sections' own headings. data-part starts a group
    out, last = [], None
    for m in re.finditer(r'<section([^>]*) id="([^"]+)"([^>]*)>(.*?)</section>', body, re.S):
        at = m[1] + m[3]; h = re.search(r"<h2[^>]*>(.*?)</h2>", m[4], re.S); n = re.search(r'data-short="([^"]*)"', at) or h
        if not n or "{{" in n[1]: continue
        q = re.search(r'data-part="([^"]*)"', at)
        if q and q[1] != last: out.append(("part", q[1], "")); last = q[1]
        out.append(("to", re.sub(r"<[^>]+>", "", n[1]).strip(), m[2]))
    return out

def parts(body):          # names each part at its first section
    seen = []
    def f(m):
        if m[2] in seen: return m[0]
        seen.append(m[2]); return m[1] + f'<p class="part">{m[2]}</p>'
    return re.sub(r'(<section[^>]* data-part="([^"]*)"[^>]*><div class="w">\s*)', f, body)
def toc(p, L):
    g, part, up = places(p); N = sum(1 for x in L if x[0] == "to"); where = f"{FULL[g]} · {PART[part]}" if g else {"1-vs-2": "The two games compared", "help": "Unsolved questions"}.get(part, "This page"); short = f'{"PoE " + g[-1]} · {PART[part]}' if g else where
    t, on = "", False
    for k, n, i in L:
        if k == "part": t += ("</ul>" if on else "") + f'<h3>{n}</h3><ul>'; on = True
        else: t += ("" if on else "<ul>") + f'<li><a href="#{i}">{n}</a></li>'; on = True
    return (f'<nav class="toc" id="toc" aria-label="On this page"><p class="loc">{where}</p><h2>On this page</h2>{t}</ul><a class="totop" href="#main">{icon("up")}Back to top</a></nav>',
            f'<div class="w otpw"><a class="btn" href="#toc" data-open="otp" aria-haspopup="dialog">On this page: {N} sections {icon("down")}</a></div><div class="lbar"><a class="lb-home" href="{up or "./"}" aria-label="{NAME}, home">{MARK}</a><a class="lb-otp" href="#toc" data-open="otp" aria-haspopup="dialog"><span class="l"><span class="l1">{short}</span><span class="l2" data-rest="On this page: {N} sections">On this page: {N} sections</span></span>{icon("down")}</a><a class="lb-menu" href="#all-pages" data-open="menu" aria-haspopup="dialog">Menu</a></div>')

ERAS = {"poe1": [("3.25 to 3.30, 2024 to now", lambda v: v[0] == "3" and int(v.split(".")[1]) >= 25), ("3.13 to 3.24, 2021 to 2024", lambda v: v[0] == "3" and 13 <= int(v.split(".")[1]) < 25), ("3.0 to 3.12, 2017 to 2020", lambda v: v[0] == "3" and int(v.split(".")[1]) < 13), ("Before 3.0, 2013 to 2017", lambda v: v[0] in "12"), ("Short events with a fresh start", lambda v: not v[0].isdigit())], "poe2": [("Early Access to now", lambda v: True)]}
def league_list(g, here=""):          # every league, by period, with its opening weekend
    out = ""; P = D[g]["story"]["players"]; deep = "" if here else "league/"
    for head, fits in ERAS[g]:
        out += f"<h3 class=\"mt2\">{head}</h3><ul class=\"ll\">" + "".join(f'<li><a href="{deep}{u.split("/")[-1]}"' + (' aria-current="page"' if v == here else "") + f'><b>{esc(name_of(v, n))}</b><span>{MON[int(l["start"][5:7]) - 1]} {l["start"][:4]}' + (f', opened with {P[v]["open"]:,}' if v in P else "") + "</span></a></li>" for v, n, u, l in LEAGUES[g] if fits(v)) + "</ul>"
    return f'<section class="sec alt" aria-label="Every league" id="all"><div class="w"><h2>{"Every league of " + FULL[g]}</h2><p class="note">With the month it started and the average number of players on Steam over its opening weekend, where the counts survive.</p>{out}</div></section>\n'
def around(g, v):          # the league before and the one after
    L = [x for x in LEAGUES[g] if x[0][0].isdigit()]; k = next((i for i, x in enumerate(L) if x[0] == v), None); f = lambda i: L[i][2].split("/")[-1]; b = ""
    if k is not None:
        if k + 1 < len(L): b += f'<a class="btn" href="{f(k + 1)}">{icon("back")}<span><small>Before</small>{esc(L[k + 1][0] + " " + L[k + 1][1])}</span></a>'
        if k: b += f'<a class="btn" href="{f(k - 1)}"><span><small>After</small>{esc(L[k - 1][0] + " " + L[k - 1][1])}</span>{icon("go")}</a>'
        b += f'<a class="btn" href="../compare.html?a={v}&amp;b={L[k + 1][0] if k + 1 < len(L) else L[k - 1][0]}">Compare it</a>'
    return f'<div class="pn">{b}<a class="btn" href="#all">All leagues</a></div>'

def finder(up):          # find a league by its name or number. Without script the list below it does the same
    opts = "".join(f'<option value="{esc(name_of(v, n))}" data-u="{up}{u}">{FULL[g]}, {l["start"][:4]}</option>' for g in ("poe2", "poe1") for v, n, u, l in LEAGUES[g])
    return f'<form class="fi" data-finder><label for="find">Find a league</label><div class="frow"><span class="inp">{icon("find")}<input id="find" list="leagues" placeholder="Ritual or 3.13" autocomplete="off" spellcheck="false"></span><button type="submit">Open</button></div><output aria-live="polite"></output><datalist id="leagues">{opts}</datalist></form>'

def page(p, title, desc, crumbs, content, scripts, body_at="", rail=True):
    g, part, up = places(p); src = {"poe1": "data/poe1/site_data.json", "poe2": "data/site_data.json"}.get(g, "data/compare.json"); src = f"data/market/{g}/index.json" if part == "trading" else src; live = "{{" in content
    content = content.replace("<!--finder-->", finder(up)).replace("<!--data-day-->", day(LAST)); hero = ""
    m = re.match(r'\s*<section class="hero[^"]*".*?</section>\n?', content, re.S)
    if m and "{{" not in m[0]: hero = m[0]; content = content[m.end():]
    L = contents(content) if rail else []; content = parts(content); nav, bar = toc(p, L) if sum(1 for x in L if x[0] == "to") > 4 else ("", "")
    img = f"assets/preview/{(g + '-' if g else '') + (Path(p).stem if '/league/' in p else part)}.png"; img = img if (R / img).exists() or ARG.images else "assets/preview/index.png"
    head = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="theme-color" content="#5c1518">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url(p)}">
<meta property="og:image" content="{SITE}{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}assets/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}assets/touch-icon.png">
<link rel="preload" href="{up}assets/marcellus.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{up}assets/instrument-sans.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/style.css?v={V}">
<script>document.documentElement.classList.add('js')</script>
<link rel="canonical" href="{url(p)}">
{ld(p, title, desc, crumbs)}</head>
<body{" class=" + chr(34) + "home-page" + chr(34) if p == "index.html" else ""}{body_at}{f' data-src="{up}{src}"' if live else ""}>
"""
    noscript = f'<noscript><p class="load-error">The buttons on this page need JavaScript. Without it you see a saved copy. The data is <a href="{GH}">on GitHub</a>.</p></noscript>\n' if live else ""
    main = f'{hero}{bar}<div class="{"cols" if nav else "plain"}">{nav}<div id="app">' + ("" if live else content) + "</div></div>"
    js = f'<script src="{up}assets/site.js?v={V}" defer></script>\n' + (f'<script src="{up}assets/chart.js?v={V}"></script>\n<script src="{up}assets/app.js?v={V}"></script>\n' + (f'<script src="{up}assets/{"trading" if part == "trading" else g}.js?v={V}"></script>\n' if g else "") if live else "")
    if g and hero: hero = re.sub(r'(<p class="kick">[^<]*)', lambda q: q[1] + f'<span class="kd">, data to {day(D[g]["players_to"])}</span>', hero, count=1)
    k = [x for x, _ in NAV]; o = {"poe1": "poe2", "poe2": "poe1"}.get(g); nx = k[(k.index(part) + 1) % len(k)] if g and part in k else "leagues" if g else None
    card = lambda u, a, c: f'<a class="go" href="{u}"><b>{a}</b><small>{c}</small></a>'; file = lambda a, x: f"{up}{a}/" + ("" if x == "index" else x + ".html")
    if g and "/league/" not in p: main += f'<nav class="nextp" aria-label="Next"><div class="w"><h2>Where to next</h2><div class="next">{card(file(g, nx), PART[nx], "The next page about " + FULL[g])}{card(file(o, part), FULL[o] + ": " + PART[part], "The same page for the other game")}{card(up + "1-vs-2.html", "The two games compared", "On the same measures")}</div></div></nav>'
    return head + header(p) + noscript + f'<main id="main" tabindex="-1" class="{g or "both"}">\n{main}\n</main>\n' + footer(p) + menu(p) + (f'<template id="page">\n{content}</template>\n' if live else "") + js + re.sub(r"\?v=\w+", f"?v={V}", scripts) + COUNT + "</body>\n</html>\n"

n0 = lambda x: f"{round(x):,}"
def league_words(g, v, l):
    name = l["name"]
    q = D[g]["story"]["players"].get(v) or {}; f = {"poe1": "Path of Exile", "poe2": "Path of Exile 2"}[g]; bits = []
    if q.get("open"): bits.append(f"{n0(q['open'])} average players on the opening weekend")
    if q.get("half_open"): bits.append(f"half had moved on by day {q['half_open']}")
    desc = f"{f} {name_of(v, name)}, started {l['start']}: " + ("; ".join(bits) + ". Steam player count, currency prices and events by day." if bits else "Steam player count, prices and events, as far as records survive.")
    title = f"{f} {name_of(v, l['name'])}: player count and economy"; return title, desc

# ---- pictures and figures made from the data
CM = json.loads(rd("data/compare.json")); n0 = lambda x: f"{round(x):,}"
def years(m0, n):          # the scale of years under a skyline. m0: first month as year * 12 + month
    X = lambda y: 100 * (y * 12 - m0) / (n - 1); return '<div class="years" aria-hidden="true">' + "".join(f'<span style="left:{X(y):.2f}%"' + (' class="opt"' if (y - 2014) % 4 else ' class="y0"' if y == 2014 else "") + f">{y}</span>" for y in range(2014, 2027, 2)) + "</div>"
def sky(series, tags, label, head=1.42):          # the oxblood field ends in the data. series: [(game, values)], tags: [(game, index, big, long, short, side)]
    n = len(series[0][1]); top = max(v for _, s in series for v in s if v) * head; X = lambda i: 1000 * i / (n - 1); Y = lambda v: 1000 * (1 - v / top)
    hi = [max([s[i] or 0 for _, s in series]) for i in range(n)]; svg = f'<path class="ground" d="M0 1000' + "".join(f"L{X(i):.1f} {Y(v):.1f}" for i, v in enumerate(hi)) + 'L1000 1000Z"/>'
    for g, s in series: svg += f'<path class="ln" stroke="var(--{g})" d="' + "".join(("M" if i == 0 or s[i - 1] is None else "L") + f"{X(i):.1f} {Y(v):.1f}" for i, v in enumerate(s) if v is not None) + '"/>'
    t = ""
    for g, i, big, long, short, side in tags:
        v = next(s for k, s in series if k == g)[i]; x, y = X(i) / 10, Y(v) / 10; t += f'<i class="pt{" end" if side == "end" else ""}" style="left:{x:.2f}%;top:{y:.2f}%;background:var(--{g})"></i>'
        pos = f"right:14px;bottom:{100 - y + 3:.2f}%" if side == "end" else f"right:{100 - x + 1:.2f}%;" + (f"top:{y:.2f}%" if side == "" else f"bottom:{100 - y + 2:.2f}%"); pos = f"left:{x + 1.5:.2f}%;top:{y:.2f}%" if side == "rt" else pos
        t += f'<span class="tag {side}" style="{pos}"><b>{big}</b><span><i class="dot" style="background:var(--{g})"></i><span class="lg">{long}</span><span class="sm">{short}</span></span></span>'
    return f'<div class="sky" role="img" aria-label="{esc(label)}"><svg viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true">{svg}</svg><div aria-hidden="true">{t}</div></div>'
def mth(m): return MON[int(m[5:]) - 1] + " " + m[:4]
def home_hero():
    M = CM["months"]; a, b = M["poe1"], M["poe2"]; i1 = max(range(len(a)), key=lambda i: a[i] or 0); i2 = next(i for i, v in enumerate(b) if v); e = len(b) - 1; full = LAST[:7] > M["m"][e] or LAST[8:] in ("30", "31")
    pic = sky([("poe1", a), ("poe2", b)], [("poe2", i2, n0(b[i2]), f"Path of Exile 2, {mth(M['m'][i2])},<br>its first month in Early Access", f"PoE 2, {mth(M['m'][i2])}", ""), ("poe1", i1, n0(a[i1]), f"Path of Exile 1, {mth(M['m'][i1])},<br>its highest month", f"PoE 1, {mth(M['m'][i1])}", "low"), ("poe2", e, n0(b[e]), mth(M["m"][e]) + ("" if full else " so far"), mth(M["m"][e]), "end")],
              f"Average players on Steam by month, {mth(M['m'][0])} to {mth(M['m'][e])}. Path of Exile 1 peaks at {n0(a[i1])} in {mth(M['m'][i1])}. Path of Exile 2 starts at {n0(b[i2])} in {mth(M['m'][i2])} and stands at {n0(b[e])} in {mth(M['m'][e])}.")
    return f'<section class="hero home"><div class="w copy"><h1>Path of Exile 1 and 2 by the numbers: players and prices, league by league</h1><p>In both games, people arrive for a league start, play for a few weeks, leave and come back for the next one. Every calculation is shown. Player counts are Steam only.</p>{finder("")}<p class="hint">Every league of both games has a page of its own. <a href="poe1/leagues.html">Path of Exile 1 leagues</a>, <a href="poe2/leagues.html">Path of Exile 2 leagues</a></p></div>{pic}</section>\n{years(2013 * 12 + 9, len(a))}<div class="w"><p class="cap"><b>Average players on Steam, by month.</b> {mth(M["m"][0])} to {mth(M["m"][e])}{"" if full else ", and " + mth(M["m"][e]) + " covers the days so far"}. Every spike is a league start. Both games can also be played through their own launcher and on consoles, so the real totals are higher.</p></div>\n'
def over(g):          # the top of a game's overview: its own months
    M = CM["months"]; m0 = next(i for i, v in enumerate(M[g]) if v); s = M[g][m0:]; m = M["m"][m0:]; e = len(s) - 1; full = LAST[:7] > m[e] or LAST[8:] in ("30", "31"); hi = max(range(len(s)), key=lambda i: s[i] or 0)
    if g == "poe1" and not full: s, m, e = s[:-1], m[:-1], e - 1          # a month that isn't over would end the line too low
    tags = [(g, hi, n0(s[hi]), f"{mth(m[hi])},<br>" + {"poe1": "its highest month", "poe2": "its first month in Early Access"}[g], mth(m[hi]), "low" if hi > e / 3 else "rt")] + ([(g, e, n0(s[e]), mth(m[e]) + ("" if full else " so far"), mth(m[e]), "end")] if g == "poe2" else [])
    y, q = map(int, m[0].split("-")); return sky([(g, s)], tags, f"Average players on Steam each month, {mth(m[0])} to {mth(m[e])}. The highest is {mth(m[hi])} with {n0(s[hi])}.", 1.75 if g == "poe1" else 2.7)
def tape():          # the two games on the same measures
    K, L7 = CM["keep"], CM["ahead"]["last7"]; wk = {g: (lambda l: f"week {(date.fromisoformat(CM['days']['last']) - date.fromisoformat(l['start'])).days // 7 + 1} of {l['v']}")([l for l in CM["launches"] if l["g"] == g][-1]) for g in ("poe1", "poe2")}
    top = max(L7["poe2"], K["poe2"]["open"], L7["poe1"], K["poe1_now"]["open"]) * 1.05; who = lambda g: f'<span class="who"><i class="dot" style="background:var(--{g})"></i>PoE {g[-1]}</span>'
    bar = lambda g, v, ctx: f'<div class="pair">{who(g)}<span class="track"><i style="width:{100 * v / top:.2f}%;background:var(--{g})"></i></span><b>{n0(v)}</b><span class="ctx">{ctx}</span></div>'
    late = lambda g, v: g == "poe2" or (v[0] == "3" and int(v.split(".")[1]) >= 25); x = {g: [round(D[g]["story"]["players"][l["v"]]["week"] / l["prev"]) for l in D[g]["leagues"] if l["prev"] and l["v"] in D[g]["story"]["players"] and late(g, l["v"]) and l["v"] != "0.5.5"]          # 0.5.5 ran beside another league
         for g in D}
    rng = lambda g: f'<div class="pair">{who(g)}<span class="track"><i class="rng" style="left:{2.5 * min(x[g])}%;width:{2.5 * (max(x[g]) - min(x[g]))}%;background:var(--{g})"></i></span><b>{min(x[g])} to {max(x[g])}×</b><span class="ctx">{"since 3.25" if g == "poe1" else "0.2 to 1.0"}</span></div>'
    return f'<div class="tape"><h2>The two games on the same measures</h2><div class="metric"><h3>Opening weekend <small>average players, the middle league start</small></h3>{bar("poe2", K["poe2"]["open"], "0.1 to " + K["poe2"]["leagues"][-1])}{bar("poe1", K["poe1_now"]["open"], K["poe1_now"]["leagues"][0] + " to " + K["poe1_now"]["leagues"][-1])}</div><div class="metric"><h3>Steam players now <small>average of the last week</small></h3>{bar("poe2", L7["poe2"], wk["poe2"])}{bar("poe1", L7["poe1"], wk["poe1"])}</div><div class="metric"><h3>First week against the week before <small>how many times bigger</small></h3>{rng("poe2")}{rng("poe1")}</div></div>'
def sections():          # every section of the site in one list
    out = ""
    for p, (title, _, _) in P.items():
        g, part, up = places(p)
        if p in ("index.html", "sections.html", "characters.html") or part in ("leagues", "compare"): continue
        L = [(m[2], h) for m in re.finditer(r'<section([^>]*) id="([^"]+)"([^>]*)>(.*?)</section>', source(p)[0], re.S) if (h := re.search(r"<h2[^>]*>(.*?)</h2>(.*)", m[4], re.S))]; name = f"{FULL[g]}: {PART[part]}" if g else {"1-vs-2": "The two games compared", "help": "Unsolved questions"}[part]
        li = ""
        for i, h in L:
            s = re.search(r'<p class="lead">(.*?)</p>', h[2], re.S); s = re.sub(r"<[^>]+>", "", s[1]) if s and "{{" not in s[1] else ""; s = re.split(r"(?<=[.?!]) (?=[A-Z])", s)[0]; li += f'<li><a href="{p}#{i}"><b>{re.sub("<[^>]+>", "", h[1])}</b>' + (f"<span>{s}</span>" if s else "") + "</a></li>"
        out += f'<section class="sec" aria-label="{esc(name)}" id="{(g + "-" if g else "") + part}"><div class="w"><h2>{name}</h2><ul class="paths idx">{li}</ul></div></section>\n'; N[0] += len(L)
    return out
N = [0]

# ---- the pages
pages = []
def source(p):
    t = (SRC / p).read_text(encoding="utf-8"); t = put(re.sub(r"<!--include:(\w+)-->", lambda m: rd(f"source/parts/{m[1]}.html"), t), FACTS); i = t.find("<script"); return (t, "") if i < 0 else (t[:i], t[i:])
TRADE = {"poe1": {"old": " Leagues before 3.25 use poe.ninja's listing prices. Before 3.19 there is no price in Divines, because the Divine wasn't the main currency then.", "melt": "Early in a league the Chaos Orb loses value against the Divine, week after week. Measured in Chaos, almost everything looks like a good investment. Divines are what players save in, so a gain in Divines is a real one. You can switch to Chaos to see the difference.",
             "listlead": "After the second week, quick flips on the 25 most-traded items returned next to nothing in our test. Items outside the top 300 returned a quarter or more, but fewer than 35 Divines' worth of each changes hands in a day.", "odds": FACTS["odds1"] + " Buying in weeks 7 and 8 lost more often than it won. " + FACTS["odds1b"], "db": "https://poedb.tw/us/Currency_Exchange", "dbn": "PoEDB", "feed": "Prices come from the PC exchange. Consoles have markets of their own."},
    "poe2": {"old": "", "melt": "The Exalted Orb loses value against the Divine in every league. Measured in Exalted, almost everything looks like a good investment. Divines are what players save in, so a gain in Divines is a real one. You can switch to Exalted or Chaos to see the difference.",
             "listlead": "From the third week on, quick flips on the 25 most-traded items lost money in our test, up to 4% a flip. Items outside the top 300 returned about a third or more, but far less of each changes hands in a day.", "odds": FACTS["odds2"], "db": "https://poe2db.tw/us/Currency_Exchange", "dbn": "PoE2DB", "feed": "Prices come from GGG's public exchange feed."}}
def fill(p, t):          # the parts of a page that come from the data
    g, part, up = places(p); link = lambda a, v: up + next(u for x, _, u, _ in LEAGUES[a] if x == v)
    t = re.sub(r"<!--league:(?:(poe\d):)?([\w. ]+)-->", lambda m: link(m[1] or g, m[2]), t); t = re.sub(r'href="((?:\.\./)?(?:poe\d/)?)leagues\.html#([\d.]+)"', lambda m: f'href="{link((re.search("poe.", m[1]) or [g])[0], m[2])}"', t)
    if part == "trading":
        for k, x in TRADE[g].items(): t = t.replace(f"<!--{k}-->", x)
    for k, f in {"home-hero": home_hero, "tape-inner": tape, "sky": lambda: over(g), "tape": lambda: f'<div class="w first">{tape()}<div class="routes"><a class="go" href="poe1/"><b><i class="dot" style="background:var(--poe1)"></i>Path of Exile 1</b><small>42 leagues since 2013, plus three events</small></a><a class="go" href="poe2/"><b><i class="dot" style="background:var(--poe2)"></i>Path of Exile 2</b><small>7 leagues since December 2024</small></a></div></div>', "stamp": lambda: f'Path of Exile 1 data to {day(D["poe1"]["players_to"])}, Path of Exile 2 to {day(D["poe2"]["players_to"])}.', "list": lambda: league_list(g), "sections": sections}.items():
        if f"<!--{k}-->" in t: t = t.replace(f"<!--{k}-->", f())
    return t
for p, (title, desc) in ((p, x[:2]) for p, x in P.items()):
    g, part, up = places(p); content, js = source(p); crumbs = [(NAME, "index.html")] + ([(FULL[g], f"{g}/index.html")] if g else []) + ([(PART.get(part, title), p)] if part != "index" else []) if p != "index.html" else []
    wr(p, page(p, title, desc, crumbs, fill(p, content), js, rail=part not in ("leagues", "compare", "characters", "sections") and p != "index.html")); pages.append(p)
for g in LEAGUES:
    shutil.rmtree(R / g / "league", ignore_errors=True); content, js = source(f"{g}/league.html")
    for v, name, p, l in LEAGUES[g]:
        title, desc = league_words(g, v, l); here = re.sub(r'(href=")(?!https?:|#|\{|mailto:)', r"\1../", content).replace("<!--around-->", around(g, v)) + league_list(g, v)
        wr(p, page(p, title, desc, [(NAME, "index.html"), (FULL[g], f"{g}/index.html"), ("Leagues", f"{g}/leagues.html"), (name_of(v, name), p)], here, js, f' data-at="{v}"', rail=False)); pages.append(p)
wr("404.html", re.sub(r'(href|src)="(?!https?:|#|/)([^"]*)"', r'\1="/\2"', page("404.html", "Page not found", "This page doesn't exist.", [], source("404.html")[0], "", rail=False)).replace('<link rel="canonical" href="' + SITE + '404.html">\n', '<meta name="robots" content="noindex">\n'))

# ---- the saved copy of each page's first view
from playwright.sync_api import sync_playwright
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(R.parent))); threading.Thread(target=srv.serve_forever, daemon=True).start(); BASE = f"http://127.0.0.1:{srv.server_port}/{R.name}/"; SLOT = '<div id="app"></div>'
with sync_playwright() as w:
    b = w.chromium.launch(executable_path=ARG.chrome, args=["--no-sandbox", "--no-proxy-server"]); tab = b.new_page(viewport={"width": 1280, "height": 900}, reduced_motion="reduce"); bad = []; tab.route("**://static.cloudflareinsights.com/**", lambda r: r.abort()); tab.route("**://challenges.cloudflare.com/**", lambda r: r.abort()); tab.on("pageerror", lambda e: bad.append(str(e))); tab.on("console", lambda m: bad.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text else None)
    for p in pages:
        t = rd(p)
        if SLOT not in t or ARG.only not in p: continue
        tab.goto(BASE + p, wait_until="networkidle"); tab.wait_for_selector("#app.live", state="attached", timeout=8000); got = tab.evaluate("() => { document.querySelectorAll('#app select').forEach((s) => [...s.options].forEach((o) => o.toggleAttribute('selected', o.value === s.value))); return document.getElementById('app').innerHTML; }")
        got = re.sub(r"<!--.*?-->", "", got, flags=re.S); word = re.search(r".{60}(?:undefined|NaN|\{\{).{40}", got, re.S); assert not bad and not word and len(got) > 2500, (p, bad[:3], word and word[0], len(got))
        wr(p, t.replace(SLOT, SLOT[:-6] + got + "</div>", 1))
    if ARG.images: exec((R / "source/preview.py").read_text(encoding="utf-8"))
    b.close()

prio = lambda p: "1.0" if p == "index.html" else "0.8" if p.count("/") < 2 else "0.6"
wr("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{url(p)}</loc><lastmod>{LAST}</lastmod><priority>{prio(p)}</priority></url>\n" for p in pages) + "</urlset>\n")
print(len(pages), "pages,", sum((R / p).stat().st_size for p in pages) // 1024, "KB, data to", LAST, "version", V)
