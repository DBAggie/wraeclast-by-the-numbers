/* A tiny page engine. Each page has one <template id="page"> with {{ name }} slots and a Component
   class whose renderVals() returns the values. No libraries, no build step, no tracking. */
const read = (scope, path) => path.split('.').reduce((o, k) => (o == null ? undefined : o[k]), scope);
const SLOT = /\{\{\s*([\w.]+)\s*\}\}/g;
const fill = (text, scope) => text.replace(SLOT, (_, p) => { const v = read(scope, p); return v == null ? '' : v; });

/* Turns a copy of some markup into a list of functions that keep it up to date. */
function bind(root) {
  const updates = [];
  (function walk(node) {
    if (node.nodeType === 3) {
      const text = node.data; let last;
      if (text.includes('{{')) updates.push((s) => { const v = fill(text, s); if (v !== last) node.data = last = v; });
      return;
    }
    if (node.nodeType === 1) {
      if (node.localName === 'template') { updates.push(node.dataset.for ? loop(node) : when(node)); return; }
      for (const a of [...node.attributes]) {
        if (a.name.startsWith('data-on-')) {
          const path = a.value.replace(/[{}\s]/g, ''); let fn;
          node.addEventListener(a.name.slice(8), (e) => fn && fn(e)); updates.push((s) => { fn = read(s, path); }); node.removeAttribute(a.name);
        } else if (a.name.startsWith('data-set-')) {
          const name = a.name.slice(9), text = a.value; let last;
          updates.push((s) => { const v = fill(text, s); if (v !== last) node.setAttribute(name, last = v); }); node.removeAttribute(a.name);
        } else if (a.name.startsWith('data-prop-')) {
          const name = a.name.slice(10), path = a.value.replace(/[{}\s]/g, '');
          updates.push((s) => { const v = read(s, path); if (v) node[name] = v; }); node.removeAttribute(a.name);
        }
      }
    }
    [...node.childNodes].forEach(walk);
  })(root);
  return (scope) => updates.forEach((u) => u(scope));
}
function piece(template) { const f = document.importNode(template.content, true), update = bind(f); return { f, nodes: [...f.childNodes], update }; }
function anchor(template) { const mark = document.createComment(''); template.replaceWith(mark); return mark; }
function loop(template) {
  const mark = anchor(template), { for: list, as } = template.dataset, items = [];
  return (scope) => {
    const values = read(scope, list) || [];
    while (items.length > values.length) items.pop().nodes.forEach((n) => n.remove());
    values.forEach((v, i) => {
      const fresh = !items[i]; if (fresh) items.push(piece(template));
      items[i].update({ ...scope, [as]: v }); if (fresh) mark.before(items[i].f);
    });
  };
}
function when(template) {
  const mark = anchor(template); let shown = null;
  return (scope) => {
    if (!read(scope, template.dataset.if)) { if (shown) shown.nodes.forEach((n) => n.remove()); shown = null; return; }
    const fresh = !shown; if (fresh) shown = piece(template);
    shown.update(scope); if (fresh) mark.before(shown.f);
  };
}

class Page {
  constructor() { this.state = {}; }
  setState(change) { Object.assign(this.state, change); this.draw(); }
  draw() { if (this.update) this.update(this.renderVals()); if (this.touched) this.address(); }
  /* What a reader chose goes into the address behind a ?, so a view can be shared. The part behind the # always names a place on the page. */
  address() {
    const q = new URLSearchParams(location.search), own = this.constructor.keep || {};
    for (const [key, k] of Object.entries(own)) { const v = this.state[k]; if (v == null || String(v) === String(this.first[k])) q.delete(key); else q.set(key, v); }
    const s = q.toString(); history.replaceState(history.state, '', location.pathname + (s ? '?' + s : '') + location.hash);
  }
}
/* The ?v= on this script's own address. Data is loaded with the same one, so a page never mixes new code with old data. scripts/build.py writes it. */
const VERSION = new URL(document.currentScript.src).search;
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/* Pages come with a saved copy of their first view (scripts/build.py), which stays up until the data is here. The live page then takes its place:
   panels that were open stay open, the focus stays where it was, and so does the reader. */
function takeOver(app, live) {
  const spots = 'a[href], button, summary, input, select, [tabindex="0"]', open = [...app.querySelectorAll('details')].map((e) => e.open), at = [...app.querySelectorAll(spots)].indexOf(document.activeElement), y = scrollY, moved = app.dataset.moved;
  app.replaceChildren(live); app.classList.add('live');
  app.querySelectorAll('details').forEach((e, i) => { if (open[i] !== undefined) e.open = open[i]; });
  if (at > -1) { const e = app.querySelectorAll(spots)[at]; if (e) e.focus({ preventScroll: true }); }
  if (!location.hash || moved) scrollTo({ top: y, behavior: 'instant' });
}
/* Opens a page at the section its address names, and again once the lettering has loaded, because that changes the height of everything above. */
function arrive() {
  const id = decodeURIComponent(location.hash.slice(1)), go = () => { const e = id && document.getElementById(id); if (e && !left) e.scrollIntoView({ behavior: 'instant' }); }; let left = false;
  const leave = () => { left = true; const app = document.getElementById('app'); if (app) app.dataset.moved = 1; }; if (!id || document.documentElement.dataset.back) return;
  for (const e of ['wheel', 'touchmove', 'keydown', 'pointerdown']) addEventListener(e, leave, { once: true, passive: true });
  go(); if (document.fonts) document.fonts.ready.then(() => { go(); requestAnimationFrame(go); }); addEventListener('load', go, { once: true }); setTimeout(go, 600);
}
const nav = performance.getEntriesByType && performance.getEntriesByType('navigation')[0]; if (nav && nav.type === 'back_forward') document.documentElement.dataset.back = 1;          // the browser restores the place itself

/* old: names a part of the state that used to stand behind the #, so old links keep working (leagues.html#0.4) */
function start(Component, old, allowed) {
  const page = new Component(), { f, update } = piece(document.getElementById('page')), app = document.getElementById('app'), q = new URLSearchParams(location.search), want = decodeURIComponent(location.hash.slice(1)), at = document.body.dataset.at; let asked = false;
  page.first = { ...page.state }; if (old && at) page.state[old] = page.first[old] = at;
  for (const [key, k] of Object.entries(Component.keep || {})) if (q.has(key)) { const v = q.get(key); if (/^[\w. -]{1,24}$/.test(v)) { page.state[k] = typeof page.first[k] === 'number' ? +v : v; asked = true; } }
  if (old && allowed.includes(want)) { page.state[old] = want; asked = true; }
  page.update = update; try { page.draw(); } catch (e) { page.state = { ...page.first }; page.draw(); }
  const saved = app.childElementCount; const set = page.setState.bind(page); page.setState = (c) => { page.touched = true; set(c); };
  arrive();
  fetch(document.body.dataset.src + VERSION).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => {
    try { set({ d }); } catch (e) { if (!asked) throw e; page.state = { ...page.first }; set({ d }); }          // an address with a choice that doesn't exist shows the normal view
    takeOver(app, f); page.draw(); arrive();
  }).catch((e) => { console.error(e); const p = document.createElement('p'); p.className = 'load-error'; p.setAttribute('role', 'alert'); p.textContent = saved ? "The live charts couldn't load, so this is a saved copy of the page. Refresh to try again." : "The charts couldn't load. Refresh the page to try again."; app.prepend(p); });
}

/* What a launch or patch did to the player count, shown in one of three ways. Each entry is { t, s, c, q }: title, subtitle, color
   and [change %, usual %, lowest and highest % in other leagues, players before, players after]. */
const IMPACT = {
  a: ['Players', 'Bar length is average players on Steam over seven days, starting at zero. Each box has its own scale, so compare bars inside a box and read the numbers across boxes.'],
  b: ['Out of 10', 'Each figure stands for a tenth of the players from the week before. Colored figures were still playing a week later, and grey ones weren\u2019t. It counts how many were playing, not which people.'],
  c: ['Size of drop', 'Bar length is the share of players lost in a week, from 0% to 100%. A full bar would mean everyone left.'],
};
function impact(page, entries, view) {
  const n0 = (x) => Math.round(x).toLocaleString('en-US'), to100 = (x) => Math.round(x / 100) * 100, GREY = 'var(--other)';
  const times = (r) => r < 0.28 ? 'About a fifth of' : r < 0.42 ? 'About a third of' : r < 0.6 ? 'About half' : r < 0.7 ? 'About two-thirds of' : r < 0.77 ? 'About three-quarters of' : r < 0.87 ? 'About four-fifths of' : r < 1.15 ? 'About the same as' : r < 1.3 ? 'A little more than' : r < 1.7 ? 'About one and a half times' : r < 1.95 ? 'Almost twice' : r < 2.5 ? 'About twice' : 'About ' + (['', '', '', 'three', 'four', 'five'][Math.round(r)] || Math.round(r)) + ' times';
  return { views: Object.keys(IMPACT).map((k) => ({ name: IMPACT[k][0], on: k === view ? 'true' : 'false', pick: () => page.setState({ iv: k }) })), cap: IMPACT[view][1], list: entries.map((e) => {
    const [ch, us, lo, hi, was, now, est] = e.q, known = us != null, o = { t: e.t, s: e.s, a: null, b: null };
    if (view === 'b') {
      const ten = (x) => Math.max(0, Math.min(10, Math.round(10 + x / 10))), men = (n, c) => Array.from({ length: 10 }, (_, i) => ({ st: 'color:' + (i < n ? c : 'var(--line)') })), k = ten(ch), u = known ? ten(us) : null;
      o.b = [{ n: 'What happened', p: men(k, e.c), t: k + ' in 10' }].concat(known ? [{ n: 'A normal week', p: men(u, 'var(--ink-2)'), t: u + ' in 10' }] : []);
      o.p = !known ? '' : k === u ? 'The same as in a normal week.' : Math.abs(u - k) + (k < u ? ' fewer' : ' more') + ' in every 10 than in a normal week.';
    } else if (view === 'c') {
      const bar = (x, c) => 'width:' + Math.max(0, -x) + '%;background:' + c, say = (x) => x > 0 ? 'Gained ' + Math.round(x) + '%' : 'Lost ' + Math.round(-x) + '%';
      o.a = [{ n: 'What happened', st: bar(ch, e.c), t: say(ch) }].concat(known ? [{ n: 'A normal week', st: bar(us, 'var(--ink-2)'), t: say(us) }] : []); o.track = 'track';
      o.p = !known ? '' : ch > 0 ? 'The count rose, when it normally falls.' : times(ch / us) + ' the normal drop.';
    } else {
      const ex = known ? to100(was * (1 + us / 100)) : null, mx = Math.max(was, now, ex || 0), bar = (x, c) => 'width:' + 100 * x / mx + '%;background:' + c, gap = known ? now - ex : 0;
      o.a = [{ n: 'The week before', st: bar(was, GREY), t: n0(was) }].concat(known ? [{ n: 'Expected a week later', st: bar(ex, 'var(--ink-2)'), t: n0(ex) }] : [], [{ n: 'What happened', st: bar(now, e.c), t: n0(now) }]);
      o.p = !known ? '' : 'About ' + n0(Math.max(100, to100(Math.abs(gap)))) + (gap < 0 ? ' fewer' : ' more') + ' players than expected.';
    }
    o.r = !known ? 'No other league ran this long, so we can\u2019t say what was normal.' : ch < lo ? 'No other league fell this much at the same age.' : ch > hi ? (ch > 0 ? 'Every other league lost players at the same age.' : 'Every other league fell more at the same age.') : 'Other leagues have moved by as much at the same age.';
    if (est) o.r += ' ' + (est === 14 ? 'All 14 days are' : est + ' of the 14 days ' + (est === 1 ? 'is' : 'are')) + ' estimated from daily peaks.';
    return o;
  }) };
}

/* The same changes on one scale, from -75% to +25%: what happened, what is usual at that age, and the range in other leagues */
function rivalRows(page, entries) {
  const n0 = (x) => Math.round(x).toLocaleString('en-US'), X = (v) => Math.max(0, Math.min(100, v + 75)), pc = (v) => (v < 0 ? '\u2212' : '+') + Math.round(Math.abs(v)) + '%';
  return { list: entries.map((e) => {
    const [ch, us, lo, hi, was, now, est] = e.q, known = us != null;
    return { t: e.t, s: e.s, ch: pc(ch), dot: 'left:' + X(ch) + '%;background:' + e.c, tick: known ? 'left:' + X(us) + '%' : null, band: known && lo != null ? 'left:' + X(lo) + '%;width:' + Math.max(0.6, X(hi) - X(lo)) + '%' : null,
      v: !known ? 'No other league ran this long' : ch < lo ? 'A bigger drop than in any other league' : ch > hi ? (ch > 0 ? 'Up, when every other league fell' : 'A smaller drop than in any other league') : Math.abs(ch - us) < 1 ? 'As usual' : ch < us ? 'More than usual, inside the range' : 'Less than usual, inside the range', p: (est ? '\u2248 ' : '') + n0(was) + ' \u2192 ' + n0(now) + ' players' };
  }) };
}

/* What a purchase became in every league, as dots. rows: [name, { x: middle league, each: { league: multiple } }] */
function valueDots(rows, color, name) {
  const say = (x) => x >= 1 ? 'even the worst rose: \u00d7' + x : 'worst: lost ' + Math.round(100 * (1 - x)) + '% in ';
  return { kind: 'dots', rows: rows.filter((r) => r[1] && r[1].each).map(([n, q]) => { const pts = Object.entries(q.each).map(([v, x]) => ({ n: name(v), v: x, k: v })).sort((a, b) => a.v - b.v), w = pts[0]; return { n, mid: q.x, c: color, pts, t: say(w.v) + (w.v >= 1 ? ' in ' : '') + (/^\d/.test(w.k) ? w.k : w.n) }; }) };
}

/* For phones, where a table with twelve columns doesn't fit: one measure at a time, as a ranked list. all: [{ v, n, x: { measure: number } }] */
const RANK = { open: ['Opening weekend', (x) => Math.round(x).toLocaleString('en-US')], week: ['First full week', (x) => Math.round(x).toLocaleString('en-US')], half: ['Days until half had moved on', (x) => x + ' days'], w5: ['Still playing in week 5', (x) => Math.round(x) + '%'], ratio: ['Against the league before', (x) => x + '%'], prev: ['Against the week before', (x) => '\u00d7' + Math.round(x)] };
function ranking(page, all, marked) {
  const k = page.state.rk in RANK ? page.state.rk : 'open', q = all.filter((l) => l.x[k] != null).sort((a, b) => b.x[k] - a.x[k]), top = q.length ? q[0].x[k] : 1;
  return { v: k, pick: (e) => page.setState({ rk: e.target.value }), opts: Object.keys(RANK).map((x) => ({ v: x, n: RANK[x][0] })), list: q.map((l, i) => ({ r: i + 1, n: l.n, on: marked.includes(l.v) ? 'on' : '', st: 'width:' + 100 * l.x[k] / top + '%;background:' + (marked.includes(l.v) ? 'var(--here)' : 'var(--other)'), t: RANK[k][1](l.x[k]) })), left: all.length - q.length ? (all.length - q.length === 1 ? '1 league has' : all.length - q.length + ' leagues have') + ' no figure for this.' : '' };
}

/* How far off our price forecasts were on past leagues, beside the guess that the price won't change */
function missRows(J, items, when) {
  return !J ? [] : items.flatMap(([k, n]) => when.map(([t, w]) => { const q = J[k][t], g = q.miss - q.stay; return { n, a: w, b: q.miss + '%', c: q.stay + '%', d: Math.abs(g) <= 5 ? 'About the same' : g < 0 ? 'Ours' : 'No change', e: q.closer + ' of ' + q.n }; }));
}
/* The scorecard: saved forecasts and what happened. Uses page.state.fs, the set to show (the newest by default) */
function scorecard(page, d) {
  if (!d) return { sets: [], rows: [], sum: '' };
  const S = d.scorecard, at = page.state.fs == null ? S.length - 1 : page.state.fs, date = (s, k) => page.date(new Date(Date.parse(s) + (k || 0) * 864e5).toISOString().slice(0, 10), { year: undefined }), n0 = (x) => Math.round(x).toLocaleString('en-US');
  const N = { players: 'Average players', ex: 'Exalted per Divine', ch: 'Chaos per Divine', mir: 'Mirror, in Divines' }, all = S.flatMap((s) => s.forecasts), done = all.filter((q) => q.result && q.result.value), m = done.map((q) => q.result.miss).sort((a, b) => a - b), mid = m.length ? (m[m.length - 1 >> 1] + m[m.length >> 1]) / 2 : 0;
  const first = all.filter((q) => !q.result).map((q) => q.to).sort()[0], inR = done.filter((q) => q.result.in_range).length, cl = done.filter((q) => q.result.closer).length;
  return { sets: S.map((s, i) => ({ name: page.date(s.saved), on: i === at ? 'true' : 'false', pick: () => page.setState({ fs: i }) })), set: 'Saved for ' + S[at].league + ', using data up to ' + page.date(S[at].data_to) + '.',
    sum: done.length ? done.length + ' of ' + all.length + ' forecasts have results. ' + inR + ' landed inside the range of past leagues, and ' + cl + ' came closer than assuming nothing changes. The typical miss was ' + Math.round(mid) + '%.' : 'No results yet. The first can be filled in after ' + date(first) + ', the next time we update the data.',
    rows: S[at].forecasts.map((q) => { const r = q.result, over = q.to <= d.players_to; return { n: N[q.what], a: q.what === 'players' ? 'Week of ' + date(q.from) : 'Around ' + date(q.from, 2), b: n0(q.guess), c: n0(q.low) + ' to ' + n0(q.high), d: n0(q.same), e: r && r.value ? n0(r.value) : '\u2013',
      f: !r ? over ? 'Too little data' : 'Waiting' : r.canceled ? 'Canceled, league ended' : (r.in_range ? 'In range, ' : 'Out of range, ') + Math.round(r.miss) + '% off' }; }) };
}
/* Average daily change by weekday, as bars from a zero line. sets: [{ days, c }] */
function weekRows(sets) {
  const all = sets.flatMap((s) => s.days), lo = Math.min(0, ...all), hi = Math.max(0, ...all), z = -100 * lo / (hi - lo), say = (x) => (x < 0 ? '\u2212' : '+') + Math.abs(x).toFixed(1) + '%';
  return ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((n, i) => ({ n, zero: 'left:' + z + '%', b: sets.map((s) => { const w = 100 * Math.abs(s.days[i]) / (hi - lo); return { st: 'margin-left:' + (s.days[i] < 0 ? z - w : z) + '%;width:' + w + '%;background:' + s.c, t: say(s.days[i]) }; }) }));
}

/* Helpers for the comparison and Path of Exile 1 pages. */
class Tools extends Page {
  constructor(state) { super(); this.state = Object.assign({ d: null }, state); }
  btn(on, name, change) { return { name, on: on ? 'true' : 'false', pick: typeof change === 'function' ? change : () => this.setState(change) }; }
  n0(x) { return x == null ? 'No data' : Math.round(x).toLocaleString('en-US'); }
  num(v) { return v == null ? '\u2013' : v === 0 ? '0' : v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 1e4 ? Math.round(v / 1e3) + 'K' : v >= 10 ? Math.round(v).toLocaleString('en-US') : v >= 1 ? v.toFixed(1) : v.toFixed(v < 0.1 ? 3 : 2); }
  sg(x, unit = '%') { const r = Math.round(Math.abs(x)); return (x < 0 && r ? '\u2212' : r ? '+' : '') + r.toLocaleString('en-US') + unit; }
  mult(x) { return '\u00d7' + (x >= 10 ? Math.round(x) : x >= 1 ? x.toFixed(1) : x.toFixed(2)); }
  date(s, o) { return new Date(s + 'T00:00:00Z').toLocaleDateString('en-US', Object.assign({ month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }, o || {})); }
  mix(a, b, t) { const h = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)), x = h(a), y = h(b); return 'rgb(' + x.map((q, i) => Math.round(q + (y[i] - q) * Math.max(0, Math.min(1, t)))).join(', ') + ')'; }
  /* What a price became: five classes that mirror each other. The class names the color, and the dots repeat it without color. */
  heat(x) { return x == null ? 'h' : x >= 2 ? 'h h5' : x >= 1.1 ? 'h h4' : x > 1 / 1.1 ? 'h h3' : x > 0.5 ? 'h h2' : 'h h1'; }
  /* How much something swings: brighter is more */
  swing(x) { return x == null ? 'h' : 'h w' + (x < 10 ? 1 : x < 25 ? 2 : x < 50 ? 3 : x < 100 ? 4 : 5); }
  /* A share of the first week: the game's own color, stronger for more */
  share(x) { return 'background:color-mix(in srgb, var(--here) ' + Math.round(Math.min(100, x) * 0.42) + '%, var(--bg))'; }
  /* Describes a line chart for <wbn-chart>: lines are [{ s: values, c: color, n: name, w: width, ctx: true for one of many others }]. */
  plot(lines, o = {}) { return { f: (v) => this.num(v), ...o, series: lines }; }
  days(n) { const st = n > 100 ? 30 : n > 45 ? 20 : 7, t = []; for (let k = 0; k < n; k += st) t.push([k, k ? 'Day ' + k : 'Start']); return t; }
}

/* How well the data supports a claim. The sign beside it is a shape, not a color: full, half, empty or dotted (see .vd in style.css). */
const RATE = { y: 'Supported by our data', p: 'Partly supported', n: 'Not substantiated by our data', o: 'Too few cases to judge' };
const rate = (k, h, p) => ({ h, p, tag: RATE[k], dot: 'vd ' + k });
const tagsOf = (q, w) => { const t = q.tags.filter((x) => !w || x.w.includes(w)).map((x) => ({ t: x.t, u: x.u, x: !x.u })); return t.length ? t : [{ t: 'Nothing on our list, so the reason is unknown', x: true }]; };

/* ---- one league: the same parts for both games */
/* where a figure stands among all leagues: a word for its place, and a mark for each league on a line */
function place(all, mine, word = 'highest') {
  const q = all.filter((x) => x != null && isFinite(x)); if (mine == null || q.length < 3) return null;
  const lo = Math.min(...q), hi = Math.max(...q), at = (x) => 'left:' + (100 * (x - lo) / ((hi - lo) || 1)).toFixed(1) + '%', r = q.filter((x) => x > mine).length + 1, n = q.length, same = q.filter((x) => x === mine).length > 1, low = q.filter((x) => x < mine).length + 1;
  const nth = (k) => k === 1 ? '' : k + (k % 100 > 10 && k % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][k % 10] || 'th') + ' ', back = { highest: 'lowest', longest: 'shortest' }[word], up = r <= low;
  return { all: q.map(at), me: at(mine), t: (same ? 'Tied for ' : '') + ((up ? nth(r) + word : nth(low) + back)).replace(/^./, (c) => same ? c : c.toUpperCase()) + ' of ' + n };
}
const KIND = { exploit_fix: 'Exploit or bug closed', nerf: 'Nerf', content_patch: 'New content', poe2_launch: 'Path of Exile 2', poe1_launch: 'Path of Exile 1', reward_change: 'Rewards changed', free_weekend: 'Free weekend', trade_change: 'Trading', crafting_change: 'Crafting', announcement: 'Announcement', server: 'Servers', event: 'Event' };
/* the list of what happened, and the numbered rings on the chart that go with it */
const timeline = (page, l) => l.ev.map((e, k) => ({ n: k + 1, day: e[0], date: page.date(e[1]), kind: KIND[e[2]] || '', t: e[3], src: e[4], plain: !e[4] }));
const rings = (ev, n) => ev.filter((e) => e.day <= n - 1).map((e) => ({ i: e.day, k: e.n, t: e.n + ': ' + e.t }));
/* the average price and the swing within a day at six points of a league */
function keyPoints(price, swing, f) {
  const gm = (x, y) => { const q = price.slice(x, Math.min(y, price.length - 1) + 1).filter((z) => z); return q.length ? Math.exp(q.reduce((p, z) => p + Math.log(z), 0) / q.length) : null; };
  return [['Day 1', 1, 1], ['Day 2', 2, 2], ['Day 3', 3, 3], ['Days 4 to 7', 4, 7], ['Week 2', 8, 14], ['Later', 15, 999]].map(([n, x, y], q) => { const g = gm(x, y); return { n, p: g == null ? '\u2013' : f(g), s: swing[q] == null ? '\u2013' : Math.round(swing[q]) + '%' }; });
}
