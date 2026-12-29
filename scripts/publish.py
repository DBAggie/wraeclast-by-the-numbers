"""Last step before uploading: makes the pages easy to find and quick to open. Needs: pip install playwright, and Google Chrome or Chromium.

  1. titles, descriptions, canonical links and structured data for search engines
  2. one page per league, made from leagues.html (poe1/league/, poe2/league/)
  3. a saved copy of each page's first view inside the page, so its text is there before any script runs
  4. sitemap.xml
Run it after changing a page or the data. Use --clear first to take the saved copies out, which makes the pages easier to edit.
Usage:  python scripts/publish.py [--clear] [--chrome /path/to/chrome]
"""
import argparse, functools, html, http.server, json, re, shutil, threading
from pathlib import Path
R = Path(__file__).resolve().parent.parent; SITE = "https://wraeclastbythenumbers.com/"; GH = "https://github.com/DBAggie/wraeclast-by-the-numbers"; NAME = "Wraeclast by the numbers"
ap = argparse.ArgumentParser(); ap.add_argument("--clear", action="store_true"); ap.add_argument("--chrome", default=shutil.which("google-chrome") or shutil.which("chromium")); ARG = ap.parse_args()

# page: title, description, label above the headline
P = {
    "index.html": ("Path of Exile vs Path of Exile 2: player counts and economy compared", "PoE 1 and PoE 2 side by side: Steam player counts, how many people come back for each league, how long they stay, and whose currency prices are steadier.", ""),
    "help.html": ("Help solve the open questions in Path of Exile's player and price data", "Player jumps, price swings and missing days in PoE 1 and PoE 2 that we can't explain. If you were there, you may know the answer.", ""),
    "poe1/index.html": ("Path of Exile player count history and league statistics since 2013", "Thirteen years of PoE leagues in numbers: Steam player counts, league starts, currency prices, patches and exploits, from Domination to Covens of Umbra.", "Path of Exile 1"),
    "poe1/players.html": ("Path of Exile player count by league, 2013 to now", "How many people played each PoE league on Steam, how fast they left, how many came back for the next one, and why some leagues did better.", "Path of Exile 1 player counts"),
    "poe1/economy.html": ("Path of Exile currency prices by league: Divine, Chaos, Mirror", "PoE currency prices since 2016: what a Divine, Mirror, Hinekora's Lock or Headhunter cost in each league, when prices calm down, and what held its value.", "Path of Exile 1 economy"),
    "poe1/events.html": ("Path of Exile patches and exploits: what they did to players and prices", "What happened to PoE's player count and currency prices around each big patch, bug, exploit and Path of Exile 2 league start, compared with a normal week.", "Path of Exile 1 events"),
    "poe1/outlook.html": ("Path of Exile 3.30 outlook: player count and price forecasts", "Where PoE 3.30 Covens of Umbra could go next, based on earlier leagues, with a public scorecard of how our forecasts turn out.", "Path of Exile 1 forecasts"),
    "poe1/leagues.html": ("Every Path of Exile league: players, prices and events", "All 42 PoE leagues since 2013. Pick one to see its Steam player count, currency prices, patches and what could have shaped it.", ""),
    "poe1/compare.html": ("Compare Path of Exile leagues by player count and prices", "Put any two PoE leagues side by side by days since league start, or see all 42 in one table.", "Path of Exile 1 leagues"),
    "poe1/methods.html": ("How these Path of Exile statistics are calculated", "Every PoE figure on this site in plain words: what it means, why we chose it, its formula, and what it can't tell you.", "Path of Exile 1 methods"),
    "poe2/index.html": ("Path of Exile 2 player count and economy since Early Access", "PoE 2 in numbers: Steam player counts for every league, currency prices, what patches and exploits changed, and what may come next.", "Path of Exile 2"),
    "poe2/players.html": ("Path of Exile 2 player count by league, Early Access to 1.0", "How many people played each PoE 2 league on Steam, how long they stayed, what free weekends did, and how 1.0 compares.", "Path of Exile 2 player counts"),
    "poe2/economy.html": ("Path of Exile 2 currency prices: Divine, Exalted, Chaos, Mirror", "Which PoE 2 currency held its value in each league, how far prices swing, and when the market calms down.", "Path of Exile 2 economy"),
    "poe2/events.html": ("Path of Exile 2 patches and exploits: effect on players and prices", "What the temple exploit, nerfs, content patches and other events did to PoE 2's player count and currency prices.", "Path of Exile 2 events"),
    "poe2/outlook.html": ("Path of Exile 2 1.0 outlook: player count and price forecasts", "How many people may play PoE 2 1.0 in the coming weeks, based on earlier leagues, with a public scorecard of how our forecasts turn out.", "Path of Exile 2 forecasts"),
    "poe2/leagues.html": ("Every Path of Exile 2 league: players, prices and events", "All PoE 2 leagues since Early Access. Pick one to see its Steam player count, currency prices and what happened when.", ""),
    "poe2/compare.html": ("Compare Path of Exile 2 leagues by player count and prices", "Put any two PoE 2 leagues side by side by days since league start, on players and currency prices.", "Path of Exile 2 leagues"),
    "poe2/methods.html": ("How these Path of Exile 2 statistics are calculated", "Every PoE 2 figure on this site in plain words: what it means, why we chose it, its formula, and what it can't tell you.", "Path of Exile 2 methods"),
}
OPEN = bool(json.loads((R / "data/characters/api.json").read_text())["url"])          # is the server for characters running? Until then its page stays out of the menu and out of search
if OPEN: P["characters.html"] = ("Add your Path of Exile character to a free, anonymous build database", "Share a level 90 or higher PoE 1 or PoE 2 character from Path of Building. Names and accounts are taken out in your browser. Anyone can download the data.", "")
PART = {"players": "Players", "economy": "Economy", "events": "Events", "outlook": "Outlook", "leagues": "Leagues", "compare": "Compare", "methods": "Methods"}
COUNT = """<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{"token": "cc82583eda534d6f8d2262a5e9ecb604"}'></script>\n"""          # visits to the site, without cookies
esc = lambda s: html.escape(s, quote=True)
rd = lambda p: (R / p).read_text(encoding="utf-8")
def wr(p, t): (R / p).parent.mkdir(parents=True, exist_ok=True); (R / p).write_text(t, encoding="utf-8", newline="\n")
url = lambda p: SITE + re.sub(r"index\.html$", "", p)
def swap(t, a, b, new):          # replace what stands between a and b, both kept
    i = t.index(a) + len(a); return t[:i] + new + t[t.index(b, i):]
APP, END = '<div id="app">', '</div>\n<template id="page">'
clear = lambda t: swap(t, APP, END, "") if END in t else t
D = {"poe1": json.loads(rd("data/poe1/site_data.json")), "poe2": json.loads(rd("data/site_data.json"))}; LAST = max(d["players_to"] for d in D.values())
FULL = {"poe1": "Path of Exile", "poe2": "Path of Exile 2"}
slug = lambda v, n: re.sub(r"[^a-z0-9.]+", "-", f"{v} {n}".lower().replace("'", "")).strip("-")
LEAGUES = {g: [(l["v"], l["name"], f"{g}/league/{slug(l['v'], l['name'])}.html", l) for l in reversed(D[g]["leagues"])] for g in D}

def ld(p, title, desc, crumbs):
    out = [{"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc, "url": url(p), "dateModified": LAST, "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": NAME, "url": SITE}}]
    if crumbs: out.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": url(u)} for i, (n, u) in enumerate(crumbs)]})
    if p == "index.html":
        who = {"@type": "Person", "name": "DBAggie", "url": "https://github.com/DBAggie"}; csv = lambda f, n: {"@type": "DataDownload", "encodingFormat": "text/csv", "name": n, "contentUrl": SITE + "data/" + f}
        out[0]["@type"] = "WebSite"; out[0].pop("isPartOf"); out[0]["name"] = NAME; out[0]["alternateName"] = ["Path of Exile statistics", "PoE player counts by league"]
        out += [{"@context": "https://schema.org", "@type": "Dataset", "name": n, "description": x, "url": SITE, "creator": who, "isAccessibleForFree": True, "dateModified": LAST, "temporalCoverage": f"{a}/{LAST}", "keywords": k, "distribution": f} for n, x, a, k, f in (
            ("Path of Exile 1 and 2 daily Steam player counts", "Daily average and peak Steam player counts of Path of Exile (since October 2013) and Path of Exile 2 (since December 2024), collected from live and archived SteamCharts pages. Each row names its source, and missing days are left empty.", "2013-10-23", ["Path of Exile", "Path of Exile 2", "Steam player count", "leagues"], [csv("poe1/players_daily.csv", "Path of Exile 1, by day"), csv("players_daily.csv", "Path of Exile 2, by day")]),
            ("Path of Exile 1 and 2 daily currency prices by league", "Daily prices of ten currencies in each league and mode, worked out from every trade in Grinding Gear Games' public Currency Exchange feed, for Path of Exile since 3.25 and Path of Exile 2 since Early Access.", "2024-07-26", ["Path of Exile", "Path of Exile 2", "currency prices", "Divine Orb", "game economy"], [csv("poe1/economy_daily.csv", "Path of Exile 1, by day"), csv("economy_daily.csv", "Path of Exile 2, by day")]))]
    return "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False).replace("</", "<\\/")}</script>\n' for x in out)

def dress(p, t, title, desc, label, crumbs):          # step 1. Safe to run on a page that already has it
    t = re.sub(r"<title>.*?</title>", lambda _: f"<title>{esc(title)}</title>", t, count=1, flags=re.S)
    for a, v in (('name="description"', desc), ('property="og:title"', title), ('property="og:description"', desc), ('property="og:url"', url(p))):
        t, n = re.subn(rf'(<meta {a} content=")[^"]*"', lambda m: m[1] + esc(v) + '"', t, count=1); assert n, (p, a)
    t = re.sub(r'<link rel="canonical"[^>]*>\n|<script type="application/ld\+json">.*?</script>\n', "", t, flags=re.S)
    t = t.replace("</head>", f'<link rel="canonical" href="{url(p)}">\n{ld(p, title, desc, crumbs)}</head>', 1)
    t = re.sub(r"<noscript>.*?</noscript>", f'<noscript><p class="load-error">The buttons on this page need JavaScript. Without it you see a saved copy. The data is <a href="{GH}">on GitHub</a>.</p></noscript>', t, count=1, flags=re.S)
    up = "../" * p.count("/"); i = t.index("<header"); j = t.index("</nav>", i)
    if "help.html" not in t[i:j]: t = t[:j] + f'<a href="{up}help.html">Help</a>' + t[j:]
    t = re.sub(r'<a href="(?:\.\./)*characters\.html"[^>]*>Characters</a>', "", t)
    if OPEN: t = re.sub(r'(<a href="(?:\.\./)*help\.html"[^>]*>Help</a>)</nav>', lambda m: f'<a href="{up}characters.html"{" aria-current=" + chr(34) + "page" + chr(34) if p == "characters.html" else ""}>Characters</a>{m[1]}</nav>', t, count=1); assert "characters.html" in t; t = t.replace('<meta name="robots" content="noindex">\n', "")
    t = re.sub(r'<p[^>]*>We count visits.*?</p>|<script[^>]*cloudflareinsights[^>]*></script>\n', "", t); i = t.rindex("</div></footer>")
    t = t[:i] + '<p style="margin: 10px 0 0; max-width: 84ch">We count visits with <a style="color: #fff" href="https://developers.cloudflare.com/web-analytics/about/">Cloudflare Web Analytics</a>, which uses no cookies.</p>' + t[i:]
    i = t.rindex("</body>"); t = t[:i] + COUNT + t[i:]
    if label and 'class="kick"' not in t: t = t.replace("<h1", f'<p class="kick">{label}</p><h1', 1)
    return t

def league_list(g, up, here=""):
    return f'<section class="sec" aria-label="Every league" id="all"><div class="w"><h2>Every league of {FULL[g]}</h2><p class="note">Each has a page of its own, so you can link to it.</p><ul class="ll">' + "".join(f'<li><a data-v="{v}" href="{up}{u}"' + (' aria-current="page"' if v == here else "") + f'>{v} {esc(n)}</a></li>' for v, n, u, _ in LEAGUES[g]) + "</ul></div></section>\n"

n0 = lambda x: f"{round(x):,}"
def league_page(g, v, name, p, l, base):          # step 2
    q = D[g]["story"]["players"].get(v) or {}; f = FULL[g]; bits = []
    if q.get("open"): bits.append(f"{n0(q['open'])} average players on the opening weekend")
    if q.get("half_open"): bits.append(f"half had moved on by day {q['half_open']}")
    desc = f"{f} {v} {name}, started {l['start']}: " + ("; ".join(bits) + ". Steam player count, currency prices and events by day." if bits else "Steam player count, prices and events, as far as records survive.")
    t = base.replace("<body ", f'<body data-at="{v}" ', 1)
    t = re.sub(r'((?:href|src)=")(?!https?:|#|/|\{|mailto:)(\.\./|\./)?', lambda m: m[1] + ("../../" if m[2] == "../" else "../"), t)
    t = t.replace(league_list(g, "../../"), league_list(g, "../../", v)); assert f'data-v="{v}" href="../../{p}"' in t and f'data-src="../../data/' in t, p
    return dress(p, t, f"{f} {v} {name}: player count and economy", desc, "", [(NAME, "index.html"), (f, f"{g}/index.html"), ("Leagues", f"{g}/leagues.html"), (f"{v} {name}", p)])

pages = [p for p in P if (R / p).exists()]
if ARG.clear:
    for p in pages: wr(p, clear(rd(p)))
    print("cleared", len(pages)); raise SystemExit
for p in pages:
    t = clear(rd(p)); title, desc, label = P[p]; g = p.split("/")[0] if "/" in p else None; part = Path(p).stem
    crumbs = [(NAME, "index.html")] + ([(FULL[g], f"{g}/index.html")] if g else []) + ([(PART[part], p)] if g and part in PART else []) if p != "index.html" else []
    if part == "leagues":
        t = re.sub(r'<section class="sec" aria-label="Every league" id="all">.*?</section>\n', "", t, flags=re.S); i = t.rindex("<footer"); t = t[:i] + league_list(g, "../") + t[i:]
    wr(p, dress(p, t, title, desc, label, crumbs))
for g in LEAGUES:
    shutil.rmtree(R / g / "league", ignore_errors=True); base = rd(f"{g}/leagues.html")
    for v, name, p, l in LEAGUES[g]: wr(p, league_page(g, v, name, p, l, base)); pages.append(p)

# step 3
from playwright.sync_api import sync_playwright
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(R.parent))); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as w:
    b = w.chromium.launch(executable_path=ARG.chrome, args=["--no-sandbox", "--no-proxy-server"]); tab = b.new_page(viewport={"width": 1280, "height": 900}); bad = []; tab.route("**://static.cloudflareinsights.com/**", lambda r: r.abort()); tab.on("pageerror", lambda e: bad.append(str(e)))
    for p in pages:
        t = rd(p)
        if END not in t: continue
        tab.goto(f"http://127.0.0.1:{srv.server_port}/{R.name}/{p}", wait_until="networkidle"); got = tab.evaluate("document.getElementById('app').innerHTML")
        got = re.sub(r"<!--.*?-->", "", got, flags=re.S); assert not bad and "{{" not in got and "undefined" not in got and "NaN" not in got and len(got) > 3000, (p, bad)
        wr(p, t.replace(APP + END, APP + got.replace("\\", "\\") + END, 1))
    b.close()

# step 4
prio = lambda p: "1.0" if p == "index.html" else "0.8" if p.count("/") < 2 else "0.6"
wr("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{url(p)}</loc><lastmod>{LAST}</lastmod><priority>{prio(p)}</priority></url>\n" for p in pages) + "</urlset>\n")
print(len(pages), "pages,", sum((R / p).stat().st_size for p in pages) // 1024, "KB, data to", LAST)
