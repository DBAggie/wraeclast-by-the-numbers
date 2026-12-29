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
  draw() { if (this.update) this.update(this.renderVals()); if (this.link && this.state.d) history.replaceState(null, '', '#' + this.state[this.link]); }
}
/* link: the part of the state kept in the address, so a view can be shared (leagues.html#0.4). On a page made for one league, data-at on the
   body names it. Pages come with a saved copy of their first view (scripts/publish.py), which stays up until the data is here. */
/* The ?v= on this script's own address. Data is loaded with the same one, so a page never mixes new code with old data. Raise it whenever either changes. */
const VERSION = new URL(document.currentScript.src).search;
function start(Component, link, allowed) {
  const page = new Component(), want = decodeURIComponent(location.hash.slice(1)), { f, update } = piece(document.getElementById('page'));
  const app = document.getElementById('app'), at = document.body.dataset.at, asked = link && allowed.includes(want), saved = app.childElementCount && !asked;
  if (link && at) page.state[link] = at; if (asked) page.state[link] = want;
  page.update = update; page.draw(); if (!saved) app.replaceChildren(f);
  if (link) {
    const pick = page.setState.bind(page);
    page.setState = (change) => {
      const own = at && link in change && document.querySelector('a[data-v="' + change[link] + '"]'); if (own) { location.href = own.href; return; }
      if (link in change) page.link = link; pick(change);
      const story = document.querySelector('#app article');           // on phones the details sit below the list of events
      if (link === 'e' && 'e' in change && story && matchMedia('(max-width: 720px)').matches) story.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    };
    addEventListener('hashchange', () => { const v = decodeURIComponent(location.hash.slice(1)); if (allowed.includes(v) && v !== page.state[link]) pick({ [link]: v }); });
  }
  fetch((document.body.dataset.src || 'data/site_data.json') + VERSION).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => { if (saved) app.replaceChildren(f); page.setState({ d }); const to = want && !asked && document.getElementById(want); if (to) to.scrollIntoView(); })
    .catch(() => { const p = document.createElement('p'); p.className = 'load-error'; p.setAttribute('role', 'alert'); p.textContent = saved ? "The live charts couldn't load, so this is a saved copy of the page. Refresh to try again." : "The charts couldn't load. Refresh the page to try again."; app.prepend(p); });
}

/* What a launch or patch did to the player count, shown in one of three ways. Each entry is { t, s, c, q }: title, subtitle, color
   and [change %, usual %, lowest and highest % in other leagues, players before, players after]. */
const IMPACT = {
  a: ['Players', 'Bar length is average players on Steam over seven days, starting at zero. Each box has its own scale, so compare bars inside a box and read the numbers across boxes.'],
  b: ['Out of 10', 'Each figure stands for a tenth of the players from the week before. Colored figures were still playing a week later, and grey ones weren\u2019t. It counts how many were playing, not which people.'],
  c: ['Size of drop', 'Bar length is the share of players lost in a week, from 0% to 100%. A full bar would mean everyone left.'],
};
function impact(page, entries, view) {
  const n0 = (x) => Math.round(x).toLocaleString('en-US'), to100 = (x) => Math.round(x / 100) * 100, GREY = '#8a868d';
  const times = (r) => r < 0.28 ? 'About a fifth of' : r < 0.42 ? 'About a third of' : r < 0.6 ? 'About half' : r < 0.7 ? 'About two-thirds of' : r < 0.77 ? 'About three-quarters of' : r < 0.87 ? 'About four-fifths of' : r < 1.15 ? 'About the same as' : r < 1.3 ? 'A little more than' : r < 1.7 ? 'About one and a half times' : r < 1.95 ? 'Almost twice' : r < 2.5 ? 'About twice' : 'About ' + (['', '', '', 'three', 'four', 'five'][Math.round(r)] || Math.round(r)) + ' times';
  return { views: Object.keys(IMPACT).map((k) => ({ name: IMPACT[k][0], on: k === view ? 'true' : 'false', pick: () => page.setState({ iv: k }) })), cap: IMPACT[view][1], list: entries.map((e) => {
    const [ch, us, lo, hi, was, now, est] = e.q, known = us != null, o = { t: e.t, s: e.s, a: null, b: null };
    if (view === 'b') {
      const ten = (x) => Math.max(0, Math.min(10, Math.round(10 + x / 10))), men = (n, c) => Array.from({ length: 10 }, (_, i) => ({ st: 'color:' + (i < n ? c : '#454148') })), k = ten(ch), u = known ? ten(us) : null;
      o.b = [{ n: 'What happened', p: men(k, e.c), t: k + ' in 10' }].concat(known ? [{ n: 'A normal week', p: men(u, '#c9c5ca'), t: u + ' in 10' }] : []);
      o.p = !known ? '' : k === u ? 'The same as in a normal week.' : Math.abs(u - k) + (k < u ? ' fewer' : ' more') + ' in every 10 than in a normal week.';
    } else if (view === 'c') {
      const bar = (x, c) => 'width:' + Math.max(0, -x) + '%;background:' + c, say = (x) => x > 0 ? 'Gained ' + Math.round(x) + '%' : 'Lost ' + Math.round(-x) + '%';
      o.a = [{ n: 'What happened', st: bar(ch, e.c), t: say(ch) }].concat(known ? [{ n: 'A normal week', st: bar(us, '#c9c5ca'), t: say(us) }] : []); o.track = 'track';
      o.p = !known ? '' : ch > 0 ? 'The count rose, when it normally falls.' : times(ch / us) + ' the normal drop.';
    } else {
      const ex = known ? to100(was * (1 + us / 100)) : null, mx = Math.max(was, now, ex || 0), bar = (x, c) => 'width:' + 100 * x / mx + '%;background:' + c, gap = known ? now - ex : 0;
      o.a = [{ n: 'The week before', st: bar(was, GREY), t: n0(was) }].concat(known ? [{ n: 'Expected a week later', st: bar(ex, '#c9c5ca'), t: n0(ex) }] : [], [{ n: 'What happened', st: bar(now, e.c), t: n0(now) }]);
      o.p = !known ? '' : 'About ' + n0(Math.max(100, to100(Math.abs(gap)))) + (gap < 0 ? ' fewer' : ' more') + ' players than expected.';
    }
    o.r = !known ? 'No other league ran this long, so we can\u2019t say what was normal.' : ch < lo ? 'No other league fell this much at the same age.' : ch > hi ? (ch > 0 ? 'Every other league lost players at the same age.' : 'Every other league fell more at the same age.') : 'Other leagues have moved by as much at the same age.';
    if (est) o.r += ' ' + (est === 14 ? 'All 14 days are' : est + ' of the 14 days ' + (est === 1 ? 'is' : 'are')) + ' estimated from daily peaks.';
    return o;
  }) };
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
  btn(on, name, change) { return { name, on: on ? 'true' : 'false', pick: () => this.setState(change) }; }
  n0(x) { return x == null ? 'No data' : Math.round(x).toLocaleString('en-US'); }
  num(v) { return v == null ? '\u2013' : v === 0 ? '0' : v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 1e4 ? Math.round(v / 1e3) + 'K' : v >= 10 ? Math.round(v).toLocaleString('en-US') : v >= 1 ? v.toFixed(1) : v.toFixed(v < 0.1 ? 3 : 2); }
  sg(x) { const r = Math.round(Math.abs(x)); return (x < 0 && r ? '\u2212' : r ? '+' : '') + r.toLocaleString('en-US') + '%'; }
  mult(x) { return '\u00d7' + (x >= 10 ? Math.round(x) : x >= 1 ? x.toFixed(1) : x.toFixed(2)); }
  date(s, o) { return new Date(s + 'T00:00:00Z').toLocaleDateString('en-US', Object.assign({ month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }, o || {})); }
  mix(a, b, t) { const h = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)), x = h(a), y = h(b); return 'rgb(' + x.map((q, i) => Math.round(q + (y[i] - q) * Math.max(0, Math.min(1, t)))).join(', ') + ')'; }
  heat(x) { const l = Math.log(x) / Math.log(10); return l >= 0 ? this.mix('#2f2d33', '#235f9f', Math.min(1, l * 1.3 + (x > 1.05 ? 0.12 : 0))) : this.mix('#2f2d33', '#8a2f33', Math.min(1, -l * 1.3 + (x < 0.95 ? 0.12 : 0))); }
  /* A line chart: lines are [{ s: values, c: color, n: name }], drawn on one scale. log needs positive values. */
  plot(lines, o = {}) {
    const n = o.n || Math.max(1, ...lines.map((l) => l.s.length)), q = lines.flatMap((l) => l.s.slice(0, n)).filter((x) => x != null && (!o.log || x > 0)); let lo = 0, hi = 1, g = [0, 1];
    if (q.length && o.log) { const p = (x) => Math.pow(10, Math.floor(Math.log10(x) + 1e-9)), mn = Math.min(...q), mx = Math.max(...q); lo = [5, 2, 1].map((k) => k * p(mn)).find((k) => k <= mn * 1.0001); hi = [1, 2, 5, 10].map((k) => k * p(mx)).find((k) => k >= mx * 0.9999); if (hi <= lo) hi = lo * 10; g = [];
      for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) for (const k of hi / lo < 200 ? [1, 3] : [1]) { const v = Number((k * Math.pow(10, e)).toPrecision(2)); if (v >= lo * 0.999 && v <= hi * 1.001) g.push(v); } }
    else if (q.length) { const m = o.top || Math.max(...q), p = Math.pow(10, Math.floor(Math.log10(m))), st = [0.2, 0.25, 0.5, 1, 2].map((k) => k * p).find((k) => m / k <= 5.01) || p * 2; hi = Math.ceil(m / st - 1e-9) * st; g = []; for (let v = 0; v <= hi + st / 9; v += st) g.push(v); }
    const X = (i) => 1000 * i / Math.max(1, n - 1), Y = (v) => 1000 * (1 - (o.log ? Math.log(v / lo) / Math.log(hi / lo) : v / hi)), f = o.f || ((v) => this.num(v));
    const path = (s) => { let r = '', up = true; s.slice(0, n).forEach((v, i) => { if (v == null || (o.log && !(v > 0))) { up = true; return; } r += (up ? 'M' : 'L') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); if (up && (s[i + 1] == null)) r += 'l0.1 0'; up = false; }); return r; };
    const i = o.at, rows = i == null ? [] : lines.filter((l) => l.n && l.s[i] != null).map((l) => ({ v: f(l.s[i]), n: l.n, st: 'background:' + l.c })), z = [];
    for (const l of lines) { const e = z.find((k) => k.c === l.c && k.w === (l.w || 2.5)); if (e) e.d += path(l.s); else z.push({ c: l.c, w: l.w || 2.5, d: path(l.s) }); }
    return { X, Y, grid: g.map((v) => ({ st: 'top:' + Y(v) / 10 + '%', label: f(v) })), lines: z.map((k) => ({ d: k.d || 'M0 0', c: k.c, w: k.w })), tip: rows.length ? { head: o.head ? o.head(i) : 'Day ' + i, rows, line: 'left:' + X(i) / 10 + '%', st: 'left:' + X(i) / 10 + '%;transform:translateX(' + (i > n / 2 ? 'calc(-100% - 12px)' : '12px') + ')' } : null,
      ticks: (o.ticks || []).map(([k, label]) => ({ label, st: 'left:' + X(k) / 10 + '%;transform:' + (k <= 0 ? 'none' : k >= (n - 1) * 0.97 ? 'translateX(-100%)' : 'translateX(-50%)') })) };
  }
  hover(key, n) { return { move: (e) => { const r = e.currentTarget.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left) / r.width * (n - 1)))); if (i !== this.state[key]) this.setState({ [key]: i }); }, leave: () => this.setState({ [key]: null }) }; }
  days(n) { const st = n > 100 ? 30 : n > 45 ? 20 : 7, t = []; for (let k = 0; k < n; k += st) t.push([k, k ? 'Day ' + k : 'Launch']); return t; }
}
