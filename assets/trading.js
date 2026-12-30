/* The Trading pages. The sums repeat scripts/market_stats.py, so that they also work for hardcore, for every currency, and with event days counted. */
const med = (x) => { const q = [...x].sort((a, b) => a - b), n = q.length; return n ? (n % 2 ? q[(n - 1) / 2] : (q[n / 2 - 1] + q[n / 2]) / 2) : null; };
const slugOf = (n) => n.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f']/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60);
const money = (v) => v == null ? '\u2013' : v >= 1e6 ? (v / 1e6).toFixed(v >= 1e7 ? 0 : 1) + 'M' : v >= 100 ? Math.round(v).toLocaleString('en-US') : v >= 10 ? String(+v.toFixed(1)) : v >= 1 ? String(+v.toFixed(2)) : v === 0 ? '0' : String(+v.toPrecision(2));
const pct = (v) => v == null ? '\u2013' : (v > 0 ? '+' : v < 0 ? '\u2212' : '') + (Math.abs(v) >= 10 ? Math.round(Math.abs(v)).toLocaleString('en-US') : +Math.abs(v).toFixed(1)) + '%';
const UNIT = { div: ['Divine', 'Divine Orbs'], chaos: ['Chaos', 'Chaos Orbs'], ex: ['Exalted', 'Exalted Orbs'] }, TRADED = 10;
const KINDS = { currency: 'Currency', cards: 'Divination cards', scarabs: 'Scarabs', fossils: 'Fossils and resonators', essences: 'Essences', catalysts: 'Catalysts', delirium: 'Delirium Orbs and emotions', omens: 'Omens', tattoos: 'Tattoos', maps: 'Fragments, reports and keys', runes: 'Runes and soul cores', gems: 'Gems', jewels: 'Jewels', armour: 'Unique armour', weapons: 'Unique weapons', accessories: 'Unique accessories', flasks: 'Unique flasks', other: 'Other' };

/* ---- the sums */
const at = (a, d) => a && d >= a[0] ? a[1][d - a[0]] : undefined;
function level(price, lo, hi, off) { const x = []; let ok = 0; for (let d = lo; d <= hi; d++) if (!off.has(d)) { ok++; const v = price(d); if (v != null) x.push(v); } return ok && x.length >= Math.max(1, ok / 2) ? med(x) : null; }
const merge = (u) => [...u.slice(0, 7), ...[7, 9].map((k) => u[k] == null || u[k + 1] == null ? null : (u[k] + u[k + 1]) / 2), u.slice(11, 15).some((q) => q == null) ? null : (u[11] + u[12] + u[13] + u[14]) / 4];
function bestSale(L, a, use, need, n) {
  let top = null;
  for (let b = a + 1; b < n; b++) { const x = use.filter((v) => L[v][a] && L[v][b]).map((v) => L[v][b] / L[v][a] - 1); if (x.length >= need && x.filter((q) => q > 0).length >= 0.75 * x.length) { const m = med(x); if (!top || m > top.m) top = { b, m, up: x.filter((q) => q > 0).length, n: x.length }; } }
  return top;
}
function holdPick(L, a, n) {          // the best sale, and what the same choice made in the league that was left out of it
  const V = Object.keys(L).filter((v) => L[v][a]), top = bestSale(L, a, V, 3, n), t = [];
  for (const v of V) { const b = bestSale(L, a, V.filter((u) => u !== v), 2, n); if (b && L[v][b.b]) t.push(L[v][b.b] / L[v][a] - 1); }
  return top && { ...top, t: t.length >= 3 ? { m: med(t), up: t.filter((q) => q > 0).length, n: t.length } : null };
}
function bestSlot(I, use) { let top = null; for (let k = 0; k < 15; k++) { const x = use.map((v) => I[v][k]).filter((q) => q); if (x.length >= Math.max(2, use.length / 2)) { const m = med(x); if (!top || m > top.m) top = { k, m }; } } return top; }

class Trading extends Page {
  static keep = { item: 'it', league: 'v', price: 'u', worth: 'w', mode: 'm', events: 'ev', period: 'a', rank: 'rk', kind: 'kd', traded: 'mn', other: 'ot', okind: 'ok' };
  constructor() { super(); this.state = { d: null, it: '', v: '', u: '', w: 'div', m: 's', ev: 0, a: -1, rk: 'flip', kd: 'all', mn: -1, more: 25, ot: '', ok: 'all', orank: 'price', omore: 25, od: null }; this.files = {}; this.say = ''; this.osay = ''; }
  draw() {
    super.draw(); for (const e of document.querySelectorAll('#app.live select[data-key]')) if (e.value !== e.dataset.v) e.value = e.dataset.v;
    const o = document.querySelector('#app.live #other'); if (o && !this.eye && this.state.d && this.state.d.other) { this.eye = new IntersectionObserver((q) => { if (q.some((z) => z.isIntersecting)) { this.eye.disconnect(); this.near = true; this.draw(); } }, { rootMargin: '1200px' }); this.eye.observe(o); }
  }
  up() { return document.body.dataset.src.replace(/index\.json$/, ''); }
  load(f, then) { if (this.files[f]) return this.files[f] === 1 ? null : this.files[f]; this.files[f] = 1; fetch(this.up() + f + VERSION).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((x) => { this.files[f] = x; then(); }).catch((e) => { console.error(e); delete this.files[f]; this.say = "The prices couldn't load. Try again."; }); return null; }
  row(slug, list) { const m = list.slugs || (list.slugs = new Map(list.map((r, i) => [slugOf(r[0]), i]))); return m.has(slug) ? m.get(slug) : -1; }
  open(slug, go) { this.setState({ it: slug, u: '', v: this.state.v }); if (go) document.getElementById('item').scrollIntoView({ behavior: 'instant' }); }

  /* everything about one item. rec: its prices, x: { base, off, rates, periods, slots, main, now }, unit: what it is measured in */
  study(rec, x, m, unit, ev, use) {
    const n = x.periods.length, L = {}, I = {}, OLD = {}, own = (rec.p[m] || {});
    const price = (arr, v) => { const r = unit === x.base ? null : (x.rates[m][v] || {})[unit]; return unit !== x.base && !r ? null : (d) => { const p = at(arr, d); if (p == null) return null; if (!r) return p; const q = at(r, d); return q == null ? null : p / q; }; };
    const index = (f, off) => { const q = []; for (let d = 1; d <= 84; d++) { const p = f(d); if (p != null) q.push(p); } if (q.length < 50) return null; const a = q.reduce((s, p) => s + p, 0) / q.length; return x.slots.map(([, lo, hi]) => { const l = level(f, lo, hi, off); return l == null ? null : l / a; }); };
    for (const v of use) if (own[v]) {
      const f = price(own[v], v); if (!f) continue; const off = new Set(ev ? [] : x.off[v] || []), u = rec.n && rec.n[m] && rec.n[m][v], thin = (q, w) => w ? q.map((p, i) => w[i] != null && w[i] >= TRADED ? p : null) : q;
      L[v] = thin(x.periods.map(([, lo, hi]) => level(f, lo, hi, off)), u && merge(u)); if (v !== x.now) { const i = index(f, off); if (i) I[v] = thin(i, u); }
    }
    for (const [v, a] of Object.entries((rec.o || {})[m] || {})) { const f = price(a, v), i = f && index(f, new Set()); if (i) OLD[v] = i; }
    return { L, I, OLD, n, price, own };
  }
  chart(rec, x, m, unit, front, name, now) {
    const s = this.study(rec, x, m, unit, 0, []), all = { ...(rec.o || {})[m], ...s.own }, series = []; let n = 2; const key = Object.keys(all).filter((v) => s.price(all[v], v));
    const line = (v) => { const f = s.price(all[v], v), a = all[v], end = Math.min(140, a[0] + a[1].length - 1), q = []; for (let d = 0; d <= end; d++) q.push(f(d) ?? null); n = Math.max(n, end + 1); return q; };
    for (const v of key) if (v !== front && v !== now) series.push({ n: this.ln(v), c: 'var(--other)', w: 1.2, s: line(v), ctx: true });
    if (front !== now && key.includes(front)) series.push({ n: this.ln(front), c: 'var(--here)', w: 2.75, s: line(front), e: front });
    if (now && key.includes(now)) series.push({ n: this.ln(now) + ', now', c: 'var(--ink)', w: 2.75, s: line(now), e: now });
    if (!series.length) return null;
    const ticks = [[0, 'Start']]; for (let d = 30; d < n; d += 30) ticks.push([d, 'Day ' + d]);
    return { series, n, log: true, f: money, ticks, label: 'Price of ' + name + ' by day since league start, in ' + UNIT[unit][1], unit: UNIT[unit][1] + ' for one, on a log scale', xlabel: 'Days since league start', h: 360 };
  }
  ln(v) { const q = this.names[v]; return /^\d/.test(v) ? v + ' ' + q : q; }
  holdView(s, a, x, unit) {
    const V = Object.keys(s.L).filter((v) => s.L[v][a]), rows = [];
    for (let b = a + 1; b < s.n; b++) { const p = V.filter((v) => s.L[v][b]).map((v) => ({ n: this.ln(v), k: v, v: +(s.L[v][b] / s.L[v][a]).toPrecision(3), c: 'var(--here)' })); if (p.length > 1) { const m = med(p.map((q) => q.v)), up = p.filter((q) => q.v > 1).length; rows.push({ n: x.periods[b][0], pts: p, mid: +m.toPrecision(3), t: 'middle ' + pct(100 * (m - 1)) + ', profit in ' + up + ' of ' + p.length }); } }
    const pick = holdPick(s.L, a, s.n), from = this.when(x.periods[a][0]);
    return { spec: rows.length ? { kind: 'dots', rows, first: 'Sold in' } : null, none: rows.length ? null : V.length ? 'Too few leagues have enough data for a later period.' : 'Too few leagues have enough data ' + from + ' to rely on buying then.',
      text: !rows.length ? '' : !pick ? 'No later period made a profit in at least three out of four leagues. Holding this from ' + this.from(x.periods[a][0]) + ' has not been a dependable trade.' : 'Bought ' + from + ', the best time to sell was ' + this.when(x.periods[pick.b][0]) + ': ' + pct(100 * pick.m) + ' in the middle league, and a profit in ' + pick.up + ' of ' + pick.n + '.',
      test: pick && pick.t ? 'Tested on leagues that had no part in the choice, the same method made ' + pct(100 * pick.t.m) + ' in the middle one, and a profit in ' + pick.t.up + ' of ' + pick.t.n + '.' : pick ? 'There are too few leagues to test this choice.' : '' };
  }
  when(p) { return /^Day \d/.test(p) ? 'on ' + p.toLowerCase() : 'in ' + p.toLowerCase(); }
  from(p) { return p.toLowerCase(); }
  sellView(s, x, unit) {
    const V = Object.keys(s.I); if (V.length < 3) return { none: 'Fewer than three finished leagues have enough prices for this.' };
    const mid = x.slots.map((_, k) => { const q = V.map((v) => s.I[v][k]).filter((p) => p); return q.length >= Math.max(2, V.length / 2) ? { m: med(q), up: q.filter((p) => p > 1).length, n: q.length } : null; }), top = bestSlot(s.I, V); if (!top) return { none: 'Too few units traded in most weeks to call one the best.' };
    let low = null; mid.forEach((q, k) => { if (q && (!low || q.m < low.m)) low = { k, m: q.m }; });
    const t = []; for (const v of V) { const b = bestSlot(s.I, V.filter((u) => u !== v)); if (b && s.I[v][b.k]) t.push(s.I[v][b.k]); }
    const up = t.filter((q) => q > 1).length, share = t.length ? up / t.length : 0, bars = [], name = (k) => x.slots[k][0], O = Object.values(s.OLD).map((i) => i[top.k]).filter((q) => q), oup = O.filter((q) => q > 1).length;
    mid.forEach((q, k) => { if (q) bars.push({ x: k / 14, v: 100 * q.m, n: name(k), c: k === top.k ? 'var(--here)' : 'var(--other)', t: 'above average in ' + q.up + ' of ' + q.n + ' leagues' }); });
    return { spec: { kind: 'cols', bars, start: bars.findIndex((b) => b.n === name(top.k)), noun: 'Of its average price', unit: 'Price against the average of days 1 to 84, in ' + UNIT[unit][1] + '. 100% is average', f: (v) => Math.round(v) + '%', first: 'Period', h: 260, ticks: [[0, 'Day 1'], [3 / 14, 'Week 1'], ...[4, 6, 8, 10, 12].map((w) => [(w + 2) / 14, 'Week ' + w])], label: 'Price in each week as a share of the average' },
      vd: 'vd ' + (share >= 0.8 ? 'y' : share >= 0.6 ? 'p' : 'n'), word: share >= 0.8 ? 'Held up well' : share >= 0.6 ? 'Held up more often than not' : 'No dependable pattern',
      text: 'Best: ' + name(top.k).toLowerCase() + ', ' + pct(100 * (top.m - 1)) + ' against its average price, above average in ' + mid[top.k].up + ' of ' + mid[top.k].n + ' leagues. Worst: ' + name(low.k).toLowerCase() + ', ' + pct(100 * (low.m - 1)) + '.',
      test: (t.length ? 'Tested on leagues that had no part in the choice, the best week beat the average in ' + up + ' of ' + t.length + ', by ' + pct(100 * (med(t) - 1)) + ' in the middle one.' : '') + (O.length >= 4 ? ' In ' + O.length + ' older leagues, going by poe.ninja\u2019s listings, the same week beat the average in ' + oup + '.' : '') };
  }

  finder(list, id, set, say) {
    return (e) => {
      e.preventDefault(); const q = e.target.querySelector('input').value.trim().toLowerCase(), plain = (s) => slugOf(s), hit = (f) => list.filter((r) => f(r[0])); if (!q) return;
      let r = hit((n) => plain(n) === plain(q)); if (!r.length) { const first = (n) => plain(n).startsWith(plain(q)); r = hit((n) => plain(q).split('-').every((w) => plain(n).includes(w))).sort((x, y) => first(y[0]) - first(x[0])); }
      if (r.length === 1 || (r.length && plain(r[0][0]) === plain(q))) { this[say] = ''; e.target.querySelector('input').value = ''; set(slugOf(r[0][0])); return; }
      this[say] = r.length ? { t: r.length + ' items match. Pick one:', l: r.slice(0, 12).map((x) => ({ n: x[0], pick: () => { this[say] = ''; e.target.querySelector('input').value = ''; set(slugOf(x[0])); } })) } : { t: 'Nothing by that name here. Check the spelling, or look through the full list below.', l: [] }; this.setState({});
    };
  }

  renderVals() {
    const { d, m, ev } = this.state; if (!d) return {};
    this.names = Object.fromEntries(d.leagues); const S = this.state, items = d.items, first = d.first, opts = (list, cur) => list.map(([v, n]) => ({ v, n, on: v === cur }));
    /* the item: the one asked for if its prices are here, or else the first */
    let id = S.it ? this.row(S.it, items) : first.id, rec = null, wait = ''; if (id < 0) { id = first.id; }
    if (id === first.id) rec = first.rec; else { const f = String(Math.floor(id / d.block)).padStart(3, '0') + '.json', q = this.load(f, () => this.draw()); if (q) rec = q[id]; else { wait = 'Loading ' + items[id][0] + '\u2026'; if (this.last) { id = this.last.id; rec = this.last.rec; } else { id = first.id; rec = first.rec; } } }
    this.last = { id, rec }; const it = items[id], name = it[0], mode = rec.p[m] ? m : 's', units = Object.keys(d.fees).filter((u) => d.unitNames[u] !== name), u = units.includes(S.u) ? S.u : units.includes(it[2]) ? it[2] : units[0], w = units.includes(S.w) ? S.w : u, own = rec.p[mode] || {};
    const leagues = Object.keys({ ...(rec.o || {})[mode], ...own }).sort((a, b) => this.order(b) - this.order(a)), done = d.main.filter((v) => v !== d.now && own[v]), front = leagues.includes(S.v) ? S.v : done[done.length - 1] || leagues[0], a = this.bought(d);
    const s = this.study(rec, d, mode, w, ev, d.main), chart = this.chart(rec, d, mode, u, front, name, d.now), hold = this.holdView(s, a, d, w), sell = this.sellView(s, d, w);
    /* quick flips */
    const F = (rec.f[mode] || {})[u] || {}, get = (v, k) => { const q = F[v]; if (!q) return null; const z = (ev && q[1] !== 0 ? q[1] : q[0]) || []; return z[k] || null; }, main = d.main.filter((v) => F[v]);
    const flips = d.periods.map(([n], k) => {
      const q = main.map((v) => get(v, k)).filter((r) => r), g = q.map((r) => r[2]), r = q.map((z) => z[3]).filter((z) => z != null), h = q.map((z) => z[4]).filter((z) => z != null), f = get(front, k), v = r.length >= 2 ? med(r) : null;
      return { n, on: k === d.at ? 'on' : '', ret: pct(v), bg: v == null ? 'c' : v < -10 ? 'h1' : v < -2 ? 'h2' : v <= 2 ? 'h3' : v <= 10 ? 'h4' : 'h5', span: r.length >= 2 ? pct(Math.min(...r)) + ' to ' + pct(Math.max(...r)) : '', hit: h.length >= 2 ? Math.round(med(h)) + '%' : '\u2013', gap: g.length >= 2 ? pct(med(g)).replace('+', '') : '\u2013', range: f ? money(f[0]) + ' to ' + money(f[1]) : '\u2013' };
    });
    const good = flips.filter((f) => f.ret !== '\u2013'), pos = good.filter((f) => /^\+/.test(f.ret)).length, cur = flips[d.at];
    const now = own[d.now], price = now ? now[1][now[1].length - 1] : null, rd = (k) => k === d.base ? 1 : at(d.rates.s[d.now][k], d.today), inUnit = price == null ? null : price / rd(u), perDiv = price ? rd('div') / price : null, fee = rec.g, nn = rec.n && rec.n[mode] && rec.n[mode][d.now], units7 = nn ? nn.filter((q) => q != null).pop() : null;
    const gold = fee != null && perDiv ? [fee * perDiv, (rd('div') / rd(u)) * d.fees[u]] : null, goldAll = gold && money(gold[0] + gold[1]);
    const facts = [{ t: 'Price now', v: inUnit == null ? 'Not traded' : money(inUnit), s: inUnit == null ? 'in ' + this.ln(d.now) : UNIT[u][1] + ', ' + this.ln(d.now) + ', day ' + d.today }, { t: 'Traded on a typical day lately', v: units7 == null ? '\u2013' : money(units7), s: 'units' + (it[5] && mode === 's' ? ', worth about ' + money(it[5]) + ' Divines' : '') }, { t: 'Gold to ask for one', v: fee == null ? 'Unknown' : fee.toLocaleString('en-US'), s: goldAll ? 'about ' + goldAll + ' to buy a Divine\u2019s worth and sell it again' : 'not in the lists we use' }];
    /* the ranked list */
    const p = a, low = S.mn >= 0 ? S.mn : d.min, all = items.map((r, i) => ({ r, i })).filter(({ r }) => (S.kd === 'all' || r[1] === S.kd) && (low === 0 || (r[5] || 0) >= low)), H = (r) => r[9] && r[9][p] && r[9][p][4] != null ? r[9][p] : null, T = (r) => r[10] && r[10][6] != null ? r[10] : null, G = (r) => { if (r[3] == null || !r[4]) return null; const q = r[2]; return r[3] * rd('div') / r[4] + rd('div') / rd(q) * d.fees[q]; };
    const RK = { flip: ['Quick-flip result', (r) => r[7][p], pct], gap: ['Price gap within a day', (r) => r[6][p], (v) => pct(v).replace('+', '')], hold: ['Buy and hold, tested', (r) => H(r) && H(r)[4], pct], sell: ['Best week to sell, tested', (r) => T(r) && T(r)[6], pct], vol: ['Traded a day, in Divines', (r) => r[5], money], gold: ['Least gold to flip a Divine\u2019s worth', (r) => { const g = G(r); return g == null ? null : -g; }, (v) => money(-v)] }, rk = RK[S.rk] ? S.rk : 'flip';
    const ranked = all.map((q) => ({ ...q, k: RK[rk][1](q.r) })).filter((q) => q.k != null).sort((x, y) => y.k - x.k || x.i - y.i), shown = ranked.slice(0, S.more), SL = (k) => d.slots[k][0], PN = (k) => d.periods[k][0], bar = Math.max(1e-9, ...shown.map((q) => Math.abs(q.k)));
    const list = shown.map(({ r, i, k }, z) => { const h = H(r), t = T(r), v = r[7][p]; return { z: z + 1, n: r[0], pick: () => this.open(slugOf(r[0]), true), main: RK[rk][2](k), st: 'width:' + 100 * Math.abs(k) / bar + '%;background:' + (k < 0 && rk !== 'gold' ? 'var(--line-strong)' : 'var(--here)'), price: r[4] == null ? '\u2013' : money(r[2] === d.base ? r[4] : r[4] / rd(r[2])) + ' ' + UNIT[r[2]][0], vol: money(r[5]), gap: pct(r[6][p]).replace('+', ''), ret: pct(v), hold: h ? pct(h[4]) : '\u2013', holdS: h ? PN(h[0]) + ', profit in ' + h[5] + ' of ' + h[6] : '', sell: !t ? '\u2013' : t[7] / t[8] >= 0.6 ? SL(t[0]) : 'No pattern', sellS: t && t[7] / t[8] >= 0.6 ? pct(t[6]) + ', ' + t[7] + ' of ' + t[8] : '', gold: money(G(r)) }; });
    const kinds = [['all', 'Everything'], ...Object.keys(KINDS).filter((k) => items.some((r) => r[1] === k)).map((k) => [k, KINDS[k]])], mins = d.mins.map((v) => [v, v ? money(v) + ' Divines or more' : 'Any amount']);
    const test = d.periods.slice(0, -1).map(([n], k) => ({ n, q: d.test[k] })).filter((r) => r.q).map((r) => ({ n: r.n, c: r.q[0].toLocaleString('en-US'), up: r.q[1] + '%', m: pct(r.q[2]) })), sq = d.test.sell;
    const evs = d.main.filter((v) => (d.events[v] || []).length).reverse().map((v) => ({ n: this.ln(v), t: d.events[v].map(([k, t]) => 'day ' + k + ': ' + t).join('; ') }));
    const out = { name, wait, facts, chart, noChart: !chart, only: rec.p[m] ? '' : 'This item has too few hardcore trades, so softcore is shown.', say: this.say, find: this.finder(items, 'item', (q) => this.open(q), 'say'), names: this.typed ? items.map((r) => ({ n: r[0] })) : [], type: () => { if (!this.typed) { this.typed = true; this.draw(); } },
      quick: d.quick.map((n) => ({ name: n, on: n === name ? 'true' : 'false', pick: () => this.open(slugOf(n)) })), unitBtns: units.map((k) => ({ name: UNIT[k][0], on: k === u ? 'true' : 'false', pick: () => this.setState({ u: k }) })), worthBtns: units.map((k) => ({ name: UNIT[k][0], on: k === w ? 'true' : 'false', pick: () => this.setState({ w: k }) })),
      modes: [['s', 'Softcore'], ['h', 'Hardcore']].map(([k, n]) => ({ name: n, on: k === mode ? 'true' : 'false', pick: () => this.setState({ m: k }) })), lg: front, leagues: leagues.filter((v) => v !== d.now).map((v) => ({ v, n: this.ln(v) })), setLg: (e) => this.setState({ v: e.target.value }), evBtns: [[0, 'Left out'], [1, 'Counted']].map(([k, n]) => ({ name: n, on: k === (ev ? 1 : 0) ? 'true' : 'false', pick: () => this.setState({ ev: k }) })),
      flips, frontName: this.ln(front), flipUnit: UNIT[u][1], flipNone: good.length ? null : 'Too few trades against ' + UNIT[u][1] + ' to test quick flips. Pick another currency above.', flipText: !good.length ? '' : 'A quick flip of this item made money in the middle league in ' + pos + ' of the ' + good.length + ' periods with enough trades. ' + (cur.ret !== '\u2013' ? 'For where ' + this.ln(d.now) + ' stands now (' + this.from(d.periods[d.at][0]) + '), the typical result was ' + cur.ret + '.' : ''), goldText: gold ? 'Gold comes on top. At today\u2019s price, buying one Divine\u2019s worth takes about ' + money(gold[0]) + ' gold, and asking for ' + UNIT[u][1] + ' when you sell takes ' + money(gold[1]) + '.' : '',
      a: String(a), periods: d.periods.slice(0, -1).map(([n], k) => ({ v: String(k), n: n + (k === d.at ? ' (now)' : '') })), setA: (e) => this.setState({ a: +e.target.value }), hold, worth: UNIT[w][1], sell, evs, evFew: Object.values(d.off).flat().length,
      rk, ranks: Object.keys(RK).map((k) => ({ v: k, n: RK[k][0] })), setRk: (e) => this.setState({ rk: e.target.value, more: 25 }), kd: S.kd, kinds: kinds.map(([v, n]) => ({ v, n })), setKd: (e) => this.setState({ kd: e.target.value, more: 25 }), mn: String(low), mins: mins.map(([v, n]) => ({ v: String(v), n })), setMn: (e) => this.setState({ mn: +e.target.value, more: 25 }), list, count: ranked.length.toLocaleString('en-US'), more: ranked.length > shown.length, moreN: Math.min(25, ranked.length - shown.length), next: () => this.setState({ more: S.more + 25 }), rankName: RK[rk][0], pName: d.periods[p][0].toLowerCase(), test, sellTest: sq ? { c: sq[0].toLocaleString('en-US'), up: sq[1] + '%', m: pct(sq[2]) } : null, total: items.length.toLocaleString('en-US') };
    return { ...out, o: d.other ? this.other(d) : null };
  }
  bought(d) { const a = this.state.a; return a >= 0 && a < d.periods.length - 1 ? a : d.at <= 6 ? d.at : 4; }          // from when: the league's current period, or week 2 once little of the league is left
  order(v) { return this.names._ ? 0 : this.state.d.leagues.findIndex((q) => q[0] === v); }

  /* items that don't trade on the exchange */
  other(d) {
    const S = this.state, X = (this.near || S.ot) && this.load('other.json', () => this.draw()); if (!X) return { ready: false, wait: true }; const items = X.items, main = X.leagues.map((q) => q[0]), x = { ...d, main, now: null };
    let id = S.ot ? this.row(S.ot, items) : X.first.id, rec = null, wait = ''; if (id < 0) id = X.first.id;
    if (id === X.first.id) rec = X.first.rec; else { const q = this.load('other/' + String(Math.floor(id / X.block)).padStart(3, '0') + '.json', () => this.draw()); if (q) rec = q[id]; else { wait = 'Loading ' + items[id][0] + '\u2026'; const l = this.olast || { id: X.first.id, rec: X.first.rec }; id = l.id; rec = l.rec; } }
    this.olast = { id, rec }; const name = items[id][0], m = rec.p[S.m] ? S.m : 's', u = S.w === 'chaos' ? 'chaos' : 'div', has = Object.keys(rec.p[m]).sort((a, b) => this.order(b) - this.order(a)), front = has.includes(S.v) ? S.v : has[0], a = this.bought(d), s = this.study(rec, x, m, u, S.ev, main);
    const set = (q) => this.setState({ ot: q }), kinds = ['all', ...Object.keys(KINDS).filter((k) => items.some((r) => r[1] === k))], T = (r) => r[4] && r[4][6] != null ? r[4] : null, H = (r) => r[3] && r[3][a] && r[3][a][4] != null ? r[3][a] : null, RK = { price: ['Asking price, in Chaos Orbs', (r) => r[2], money], sell: ['Best week to sell, tested', (r) => T(r) && T(r)[6], pct], hold: ['Buy and hold, tested', (r) => H(r) && H(r)[4], pct] }, rk = RK[S.orank] ? S.orank : 'price';
    const ranked = items.map((r) => ({ r, k: RK[rk][1](r) })).filter((q) => q.k != null && (S.ok === 'all' || q.r[1] === S.ok)).sort((p, q) => q.k - p.k), shown = ranked.slice(0, S.omore);
    return { ready: true, name, wait, find: this.finder(items, 'other', set, 'osay'), names: this.otyped ? items.map((r) => ({ n: r[0] })) : [], type: () => { if (!this.otyped) { this.otyped = true; this.draw(); } }, say: this.osay, chart: this.chart(rec, x, m, u, front, name, null), only: rec.p[S.m] ? '' : 'This item has too few hardcore prices, so softcore is shown.', lg: front, leagues: has.map((v) => ({ v, n: this.ln(v) })), hold: this.holdView(s, a, x, u), sell: this.sellView(s, x, u), units: [['div', 'Divine'], ['chaos', 'Chaos']].map(([k, n]) => ({ name: n, on: k === u ? 'true' : 'false', pick: () => this.setState({ w: k }) })),
      rk, ranks: Object.keys(RK).map((k) => ({ v: k, n: RK[k][0] })), setRk: (e) => this.setState({ orank: e.target.value, omore: 25 }), kd: S.ok, kinds: kinds.map((k) => ({ v: k, n: k === 'all' ? 'Everything' : KINDS[k] })), setKd: (e) => this.setState({ ok: e.target.value, omore: 25 }), count: ranked.length.toLocaleString('en-US'), last: this.ln(X.last), more: ranked.length > shown.length, next: () => this.setState({ omore: S.omore + 25 }), total: items.length.toLocaleString('en-US'), test: X.test.sell ? X.test.sell[1] + '%' : '',
      list: shown.map(({ r }, z) => { const t = T(r), h = H(r); return { z: z + 1, n: r[0], pick: () => { set(slugOf(r[0])); document.getElementById('other').scrollIntoView({ behavior: 'instant' }); }, price: money(r[2]), sell: !t ? '\u2013' : t[7] / t[8] >= 0.6 ? d.slots[t[0]][0] : 'No pattern', sellS: t && t[7] / t[8] >= 0.6 ? pct(t[6]) + ', ' + t[7] + ' of ' + t[8] : '', hold: h ? pct(h[4]) : '\u2013', holdS: h ? d.periods[h[0]][0] + ', profit in ' + h[5] + ' of ' + h[6] : '' }; }) };
  }
}
