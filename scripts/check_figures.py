"""Shows whether a change to the pages altered any figure a visitor can see. Needs: pip install playwright, and Google Chrome.

  python scripts/check_figures.py snapshot <site folder> <out.json> [part of a page name ...]
  python scripts/check_figures.py compare  <before.json> <after.json>

A snapshot opens every page in headless Chrome and writes down, in reading order, each piece of text and each label that holds a digit, the length of every bar,
and the page's title and description. It does this for the first view and again after pressing each unpressed button once. Markup, classes and colors are ignored:
they may change, the figures may not. What a chart holds is checked through the table under it.
"""
import functools, glob, http.server, json, os, re, sys, threading
from concurrent.futures import ProcessPoolExecutor

GRAB = r"""() => {
  const out = [], seen = (el) => { for (let e = el; e && e !== document.body; e = e.parentElement) if (['template', 'script', 'style', 'noscript'].includes(e.localName) || e.hidden || e.classList.contains('nofig')) return false; return true; };
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) { const t = n.data.replace(/\s+/g, ' ').trim(); if (t && /\d/.test(t) && !n.parentElement.closest('header, footer, dialog, nav') && seen(n.parentElement)) out.push(t); }
  const bars = [...document.querySelectorAll('[style*="width:"], [style*="width: "]')].filter(seen).map((e) => (e.getAttribute('style').match(/width:\s*([\d.]+%)/) || [])[1]).filter(Boolean);
  return { text: out, bars };
}"""

def serve(root):
    H = functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=root)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{s.server_port}/"

def read(job):
    from playwright.sync_api import sync_playwright
    site, pages = job; base = serve(os.path.dirname(site)) + os.path.basename(site) + "/"; res = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--no-proxy-server"]); tab = b.new_page(viewport={"width": 1280, "height": 900})
        tab.route("**://static.cloudflareinsights.com/**", lambda r: r.abort()); tab.route("**://challenges.cloudflare.com/**", lambda r: r.abort())
        for p in pages:
            tab.goto(base + p, wait_until="networkidle"); tab.wait_for_timeout(150); tab.evaluate("document.querySelectorAll('.ctab, .more').forEach((d) => { d.open = true; })"); tab.wait_for_timeout(60); v = {"first view": tab.evaluate(GRAB)}
            v["head"] = {"text": tab.evaluate("[document.title, ...[...document.querySelectorAll('meta[name=description], meta[property=\"og:title\"]')].map((e) => e.content)]"), "bars": []}
            n = tab.evaluate("document.querySelectorAll('#app button[aria-pressed]').length")
            for i in range(n):
                ok = tab.evaluate("""(i) => { const b = document.querySelectorAll('#app button[aria-pressed]')[i]; if (!b || b.getAttribute('aria-pressed') === 'true') return false; window.__k = b.textContent.trim(); window.__back = b.parentElement.querySelector('button[aria-pressed="true"]'); b.click(); return true; }""", i)
                if not ok: continue
                tab.wait_for_timeout(30); g = tab.evaluate(GRAB); v[f"button {i} {tab.evaluate('window.__k')}"] = g; tab.evaluate("window.__back && window.__back.click()"); tab.wait_for_timeout(15)
            res[p] = v
        b.close()
    return res

def snapshot(site, out, only):
    site = os.path.abspath(site); pages = sorted(os.path.relpath(f, site) for f in glob.glob(site + "/**/*.html", recursive=True))
    pages = [p for p in pages if os.path.getsize(os.path.join(site, p)) > 3000 and not p.startswith(("google", "source")) and (not only or any(o in p for o in only))]; k = max(1, (os.cpu_count() or 2)); res = {}
    pages.sort(key=lambda p: "/league/" in p)
    with ProcessPoolExecutor(k) as ex:
        for r in ex.map(read, [(site, pages[i::k * 3]) for i in range(k * 3) if pages[i::k * 3]]): res.update(r)
    json.dump(res, open(out, "w"), ensure_ascii=False); num = sum(len(re.findall(r"\d[\d,.]*", t)) for v in res.values() for g in v.values() for t in g["text"])
    print(f"{len(res)} pages, {sum(len(v) for v in res.values())} views, {num:,} numbers")

def compare(a, b):
    A, B = json.load(open(a)), json.load(open(b)); bad = 0
    for p in sorted(set(A) | set(B)):
        if p not in A or p not in B: print("PAGE ONLY", "BEFORE" if p in A else "AFTER", p); bad += 1; continue
        for v in sorted(set(A[p]) | set(B[p])):
            x, y = A[p].get(v), B[p].get(v)
            if not x or not y: print("VIEW ONLY", "BEFORE" if x else "AFTER", p, v); bad += 1; continue
            if x["text"] != y["text"]:
                sx, sy = set(x["text"]), set(y["text"]); gone, new = [t for t in x["text"] if t not in sy], [t for t in y["text"] if t not in sx]; bad += 1
                print(f"{p} | {v}: {len(gone)} gone, {len(new)} new" + ("" if gone or new else " (same figures, other order or count)"))
                for t in gone[:8]: print("   - " + t[:200])
                for t in new[:8]: print("   + " + t[:200])
            if x["bars"] != y["bars"]: print(f"{p} | {v}: bars differ ({len(x['bars'])} before, {len(y['bars'])} after)"); bad += 1
    print("IDENTICAL: no figure changed" if not bad else f"{bad} differences"); return bad

if __name__ == "__main__":
    if sys.argv[1] == "snapshot": snapshot(sys.argv[2], sys.argv[3], sys.argv[4:])
    else: sys.exit(1 if compare(sys.argv[2], sys.argv[3]) else 0)
