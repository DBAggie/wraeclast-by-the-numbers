# The pictures that Reddit, Discord and search engines show for a link: one per page and one per league, in the look of the page tops. Run by scripts/build.py --images.
import subprocess
card = b.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1); (R / "assets/preview").mkdir(exist_ok=True); card.goto(BASE + "404.html")          # fonts load only from the site's own address
CSS = rd("assets/style.css").replace("url(", f"url({BASE}assets/")
def shot(name, kick, head, pic, small=""):
    size = 74 if len(head) < 44 else 62 if len(head) < 72 else 52
    card.set_content(f"""<!doctype html><style>{CSS}
body{{background:var(--oxblood);width:1200px;height:630px;overflow:hidden;position:relative}}.sky{{position:absolute!important;inset:0!important;height:auto!important}}.sky .ln{{stroke-width:3.5}}.sky .tag,.sky .pt{{display:none}}
.c{{position:absolute;z-index:2;left:56px;top:44px;right:56px;text-align:left}}.br{{display:flex;align-items:center;gap:14px;font:400 32px/1 Marcellus,serif}}.br svg{{width:38px;height:38px}}.k{{margin-top:38px;font-size:27px;font-weight:600;color:var(--on-ox-2)}}
h1{{font-size:{size}px;line-height:1.08;max-width:1040px;margin-top:10px;text-wrap:balance}}.s{{font-size:26px;color:var(--on-ox-2);margin-top:16px;max-width:900px}}</style>
{pic}<div class="c"><div class="br">{MARK}Wraeclast by the numbers</div><div class="k">{kick}</div><h1>{head}</h1><div class="s">{small}</div></div>""", wait_until="load"); card.evaluate("document.fonts.ready"); card.wait_for_timeout(120)
    f = R / f"assets/preview/{name}.png"; card.screenshot(path=str(f))
    if shutil.which("pngquant"): subprocess.run(["pngquant", "--force", "--skip-if-larger", "--ext", ".png", "64", str(f)])
    else:
        from PIL import Image; Image.open(f).convert("RGB").quantize(64, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(f, optimize=True)
M = CM["months"]; both = lambda h: sky([("poe1", M["poe1"]), ("poe2", M["poe2"])], [], "", h); mine = lambda g, h: sky([(g, [v for v in M[g] if v])], [], "", h)
for p in P:
    if p == "sections.html": continue
    g, part, up = places(p); t = fill(p, source(p)[0]); h = re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)[1]); shot((g + "-" if g else "") + part, f"{FULL[g]}: {PART[part]}" if g else {"index": "Every league of Path of Exile 1 and 2", "1-vs-2": "Path of Exile 1 vs 2"}.get(part, "Path of Exile 1 and 2"), h, mine(g, 3.2) if g else both(1.9))
for g in LEAGUES:
    P0 = D[g]["story"]["players"]
    for v, name, p, l in LEAGUES[g]:
        a = l["avg"][:60]; q = []; last = next((x for x in a if x), None)
        for x in a: last = x if x else last; q.append(last)          # a gap is bridged here: this is a picture, not a chart
        o = P0.get(v, {}).get("open"); shot(f"{g}-{Path(p).stem}", f"{FULL[g]}, {MON[int(l['start'][5:7]) - 1]} {l['start'][:4]}", esc(name_of(v, name)), sky([(g, q)], [], "", 2.6) if last else "", f"{n0(o)} average players on the opening weekend on Steam" if o else "Player counts and prices, as far as records survive")
card.set_viewport_size({"width": 180, "height": 180}); card.set_content(f'<style>body{{margin:0;background:#5c1518;color:#efe9e1;display:grid;place-items:center;height:180px}}svg{{width:128px}}</style>{MARK}'); card.screenshot(path=str(R / "assets/touch-icon.png")); card.close(); print(len(list((R / "assets/preview").glob("*.png"))), "preview images,", sum(f.stat().st_size for f in (R / "assets/preview").glob("*.png")) // 1024, "KB")
