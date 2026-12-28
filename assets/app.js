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
/* link: the part of the state kept in the address, so a view can be shared (leagues.html#0.4). */
function start(Component, link, allowed) {
  const page = new Component(), want = decodeURIComponent(location.hash.slice(1)), { f, update } = piece(document.getElementById('page'));
  if (link && allowed.includes(want)) page.state[link] = want;
  page.update = update; page.draw(); document.getElementById('app').replaceChildren(f);
  if (link) {
    const pick = page.setState.bind(page);
    page.setState = (change) => {
      if (link in change) page.link = link; pick(change);
      const story = document.querySelector('#app article');           // on phones the details sit below the list of events
      if (link === 'e' && 'e' in change && story && matchMedia('(max-width: 720px)').matches) story.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    };
    addEventListener('hashchange', () => { const v = decodeURIComponent(location.hash.slice(1)); if (allowed.includes(v) && v !== page.state[link]) pick({ [link]: v }); });
  }
  fetch(document.body.dataset.src || 'data/site_data.json').then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => { page.setState({ d }); const at = want && !(link && allowed.includes(want)) && document.getElementById(want); if (at) at.scrollIntoView(); })
    .catch(() => { const p = document.createElement('p'); p.className = 'load-error'; p.setAttribute('role', 'alert'); p.textContent = "The charts couldn't load. Refresh the page to try again."; document.getElementById('app').prepend(p); });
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
  dots(e, lo, hi) { const x = (v) => 100 * (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) + '%'; return e.map((q) => ({ t: q.t, s: q.s, v: this.sg(q.x), u: q.u == null ? 'nothing to compare with' : 'usual ' + this.sg(q.u), r: q.u == null ? 'display:none' : 'left:' + x(q.a) + ';width:calc(' + x(q.b) + ' - ' + x(q.a) + ')', m: q.u == null ? 'display:none' : 'left:' + x(q.u), d: 'left:' + x(q.x) + ';background:' + (q.c || '#338ced') })); }
}
