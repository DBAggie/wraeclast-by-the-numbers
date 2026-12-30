/* <wbn-chart>: every chart with lines, columns or dots on the site. A page sets its .spec, and the chart draws itself as SVG at its real width.
   The values stand above the plot and stay there after a tap. The slider under the plot does the same for the keyboard and for screen readers,
   and the numbers are also there as a table. No libraries.

   Lines    { series: [{ n: name, c: color, w: width, s: values, est: [true where estimated], ctx: true for one of many other leagues, dash: true }],
              unit, xlabel, head: (i) => text for a point, f: (v) => text for a value, ticks: [[i, text]], log, top, h,
              marks: [{ i, t: text, k: number in a ring }], band: { lo, hi, n, c }, others: 'Other leagues', link: address of the full data }
   Columns  { kind: 'cols', bars: [{ x: 0..1, v, n: name, c: color, t: extra text }], eras: [{ a: 0..1, b: 0..1, n }], unit, xlabel, ticks: [[0..1, text]], f }
   Dots     { kind: 'dots', rows: [{ n, mid, pts: [{ v, n }], t: text on the right }], unit, f }: a scale of times, with 1 as the line where nothing changed */
(() => {
  const NS = 'http://www.w3.org/2000/svg', esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const short = (v) => v == null ? 'No data' : v === 0 ? '0' : v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 1e4 ? Math.round(v / 1e3) + 'K' : v >= 10 ? Math.round(v).toLocaleString('en-US') : v >= 1 ? v.toFixed(1) : v.toFixed(v < 0.1 ? 3 : 2);
  const el = (tag, at, text) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (text != null) e.textContent = text; return e; };
  const html = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  let count = 0;

  /* the scale: gridlines at round values, from zero or logarithmic */
  function scale(q, log, top) {
    if (!q.length) return { lo: 0, hi: 1, g: [0, 1] };
    if (log) {
      const p = (x) => Math.pow(10, Math.floor(Math.log10(x) + 1e-9)), mn = Math.min(...q), mx = Math.max(...q), g = []; let lo = [5, 2, 1].map((k) => k * p(mn)).find((k) => k <= mn * 1.0001), hi = [1, 2, 5, 10].map((k) => k * p(mx)).find((k) => k >= mx * 0.9999);
      if (hi <= lo) hi = lo * 10;
      for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) for (const k of hi / lo < 200 ? [1, 3] : [1]) { const v = Number((k * Math.pow(10, e)).toPrecision(2)); if (v >= lo * 0.999 && v <= hi * 1.001) g.push(v); }
      return { lo, hi, g };
    }
    const m = top || Math.max(...q) || 1, p = Math.pow(10, Math.floor(Math.log10(m))), st = [0.2, 0.25, 0.5, 1, 2].map((k) => k * p).find((k) => m / k <= 5.01) || p * 2, hi = Math.ceil(m / st - 1e-9) * st, g = [];
    for (let v = 0; v <= hi + st / 9; v += st) g.push(v);
    return { lo: 0, hi, g };
  }

  class Chart extends HTMLElement {
    connectedCallback() {
      if (Object.prototype.hasOwnProperty.call(this, 'spec')) { const s = this.spec; delete this.spec; this.spec = s; }
      if (!this.seen) { this.seen = new ResizeObserver(() => { const w = this.clientWidth; if (this.S && w && w !== this.W) this.draw(); }); this.seen.observe(this); }
    }
    get spec() { return this.S; }
    set spec(s) { if (!s) return; const n = this.S && this.size(this.S), own = {}; for (const k of ['unit', 'xlabel', 'label', 'noun', 'first']) if (!s[k] && this.getAttribute(k)) own[k] = this.getAttribute(k); s = this.S = { ...s, ...own }; if (n !== this.size(s)) this.at = null; this.frame(); this.draw(); }
    size(s) { return s.kind === 'cols' ? s.bars.length : s.kind === 'dots' ? 0 : s.n || Math.max(1, ...s.series.map((l) => l.s.length)); }

    /* the parts around the plot, built once */
    frame() {
      const S = this.S, n = this.size(S), id = this.uid || (this.uid = 'c' + ++count);
      if (!this.box) {
        this.replaceChildren(); this.box = html('div', 'cbox');
        this.ti = html('p', 'fig-t'); this.unit = html('p', 'ax'); this.read = html('div', 'read'); this.read.id = id; this.plot = html('div', 'cplot'); this.xl = html('p', 'ax x');
        this.slide = html('input', 'slide'); this.slide.type = 'range'; this.slide.min = 0; this.slide.step = 1;
        this.slide.addEventListener('input', () => this.go(+this.slide.value));
        this.tab = html('details', 'ctab'); this.sum = html('summary', '', 'Show these numbers as a table'); this.tab.append(this.sum); this.tab.addEventListener('toggle', () => this.table());
        const move = (e) => { if (!this.X || !this.size(this.S)) return; const r = this.plot.getBoundingClientRect(); this.go(this.near(e.clientX - r.left)); };
        this.plot.addEventListener('pointerdown', move); this.plot.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' || e.pressure > 0) move(e); });
        this.cr = html('p', 'cred'); this.foot = html('div', 'cfoot'); this.foot.append(this.xl, this.cr); this.box.append(this.ti, this.unit, this.read, this.plot, this.slide, this.foot, this.tab); this.append(this.box);
      }
      this.ti.textContent = S.title || ''; this.ti.hidden = !S.title; this.cr.textContent = 'wraeclastbythenumbers.com' + (S.steam ? ' · Steam only' : ''); this.unit.textContent = S.unit ? (S.kind === 'dots' ? S.unit : '↑ ' + S.unit) : ''; this.xl.textContent = S.xlabel ? S.xlabel + ' →' : ''; this.xl.hidden = !S.xlabel;
      this.slide.hidden = this.read.hidden = S.kind === 'dots'; this.slide.max = Math.max(0, n - 1); this.slide.setAttribute('aria-label', 'Read the chart: ' + (S.label || S.unit || 'values')); if (this.at == null) this.slide.value = n - 1;
      if (this.tab.open) this.table();
    }
    val(v, l, i) { const f = this.S.f || short; return v == null ? 'no data' : (l && l.est && l.est[i] ? '≈ ' : '') + f(v); }
    near(px) {
      if (this.S.kind === 'cols') { let b = 0, m = 1e9; this.S.bars.forEach((q, i) => { const k = Math.abs(this.X(q.x) - px); if (k < m) { m = k; b = i; } }); return b; }
      const n = this.size(this.S), a = this.X(0), z = this.X(n - 1); return Math.max(0, Math.min(n - 1, Math.round((px - a) / ((z - a) || 1) * (n - 1))));
    }
    go(i) { if (i === this.at) return; this.at = i; this.slide.value = i; this.say(); this.cursor(); }

    /* the values above the plot. Before the first tap they name the lines */
    say() {
      const S = this.S, i = this.at, box = this.read; box.replaceChildren(); let text = '';
      const item = (c, name, v, dash) => { const s = html('span', 'ri'); const k = html('i', dash ? 'dash' : ''); k.style.color = c; s.append(k, html('span', '', name)); if (v != null) s.append(html('b', '', v)); box.append(s); if (v != null) text += (text ? ', ' : '') + name + ' ' + v; };
      if (S.kind === 'cols') {
        const b = S.bars[i == null ? S.start == null ? S.bars.length - 1 : S.start : i]; if (!b) return;
        box.append(html('strong', 'rh', b.n)); item(b.c, S.noun || S.unit, this.val(b.v)); if (b.t) box.append(html('span', 'rt', b.t)); text = b.n + ': ' + this.val(b.v) + (b.t ? '. ' + b.t : '');
      } else {
        const own = S.series.filter((l) => l.n && !l.ctx), rest = S.series.filter((l) => l.ctx);
        box.append(html('strong', 'rh', i == null ? S.rest || 'Tap or point at the chart to read it' : S.head ? S.head(i) : 'Day ' + i));
        for (const l of own) item(l.c, l.n, i == null ? null : this.val(l.s[i], l, i), l.dash);
        if (S.band) item(S.band.c, S.band.n, i == null || S.band.lo[i] == null ? null : this.val(S.band.lo[i]) + ' to ' + this.val(S.band.hi[i]));
        if (rest.length) { const q = i == null ? [] : rest.map((l) => l.s[i]).filter((v) => v != null && (!S.log || v > 0)); item(rest[0].c, S.others || 'Other leagues', i == null ? null : q.length ? (q.length === 1 ? this.val(q[0]) : this.val(Math.min(...q)) + ' to ' + this.val(Math.max(...q))) : 'no data'); }
        if (i != null) text = (S.head ? S.head(i) : 'Day ' + i) + ': ' + text;
        const m = i != null && (S.marks || []).filter((q) => Math.round(q.i) === i && q.t); if (m && m.length) box.append(html('span', 'rt', m.map((q) => q.t).join('. ')));
      }
      this.slide.setAttribute('aria-valuetext', text || 'Move the slider to read the values');
    }

    draw() {
      const S = this.S, W = this.W = this.plot.clientWidth || this.clientWidth; if (!S || !W) return;
      if (S.kind === 'dots') return this.dots(W);
      const cols = S.kind === 'cols', n = this.size(S), narrow = W < 560, all = cols ? S.bars.map((b) => b.v) : S.series.flatMap((l) => l.s.slice(0, n)).concat(S.band ? S.band.hi : []);
      const q = all.filter((v) => v != null && (!S.log || v > 0)), k = scale(q, S.log, S.top), f = S.axis || S.f || short, named = cols ? [] : S.series.filter((l) => l.n && !l.ctx && l.s.some((v) => v != null)), ends = !narrow && !S.quiet && named.length > 1 && named.length < 6;
      const size = (s) => s.length * 6.9, L = Math.max(30, ...k.g.map((v) => size(f(v)))) + 10, late = named.filter((l) => { let i = Math.min(n, l.s.length) - 1; while (i > 0 && l.s[i] == null) i--; return i > n * 0.8; }), Rm = ends && late.length ? Math.min(150, Math.max(...late.map((l) => size(l.e || l.n) + 14))) : 8, tall = Math.min((S.h || 320) * (narrow ? 0.84 : 1), Math.max(200, innerHeight * 0.62)), rows = []; const LN = (S.marks || []).map((m) => { if (!m.k) return 0; const x = m.i / Math.max(1, n - 1) * (W - L - Rm); let q = 0; while (rows[q] != null && x - rows[q] < 23) q++; rows[q] = x; return q; }), lane = rows.length ? 8 + 24 * rows.length : (S.marks || []).some((m) => m.t) ? 30 : S.eras ? 24 : 10, H = this.H = tall + Math.max(0, lane - 30), B = 24;
      const X = this.X = cols ? (x) => L + 8 + x * (W - L - Rm - 16) : (i) => L + i / Math.max(1, n - 1) * (W - L - Rm), Y = this.Y = (v) => lane + (H - lane) * (1 - (S.log ? Math.log(v / k.lo) / Math.log(k.hi / k.lo) : v / k.hi));
      const svg = el('svg', { viewBox: `0 0 ${W} ${H + B}`, width: W, height: H + B, role: 'img', 'aria-label': S.label || S.unit || 'Chart' });
      for (const v of k.g) { svg.append(el('line', { class: 'g', x1: L, x2: W - Rm, y1: Y(v), y2: Y(v) }), el('text', { class: 'yt', x: L - 8, y: Y(v) + 4 }, f(v))); }
      for (const e of S.eras || []) { const a = X(e.a), z = X(e.b); svg.append(el('rect', { class: 'era', x: a, width: Math.max(0, z - a), y: 0, height: H })); if (z - a > size(e.n) * 0.9) svg.append(el('text', { class: 'et', x: a + 6, y: 15 }, e.n)); }
      let last = -99; for (const [i, t] of S.ticks || []) { const x = X(i), w = size(t); if (x - w / 2 < last + 8 || x > W + 1) continue; const at = x - w / 2 < 0 ? 'start' : x + w / 2 > W ? 'end' : 'middle'; svg.append(el('line', { class: 'tk', x1: x, x2: x, y1: H, y2: H + 5 }), el('text', { class: 'xt', x: at === 'start' ? Math.max(0, x) : at === 'end' ? Math.min(W, x + w / 2) : x, y: H + 19, 'text-anchor': at }, t)); last = at === 'end' ? W : x + w / 2; }
      if (cols) {
        const xs = S.bars.map((b) => X(b.x)), gap = Math.min(...xs.slice(1).map((x, i) => x - xs[i]).filter((d) => d > 1.5), 60), w = Math.max(5, Math.min(26, gap * 0.78));
        this.cells = S.bars.map((b, i) => { const r = el('rect', { x: xs[i] - w / 2, width: w, y: Y(b.v), height: Math.max(1, H - Y(b.v)), rx: Math.min(3, w / 3) }); r.style.fill = b.c; svg.append(r); return r; });
      } else {
        (S.marks || []).forEach((m, q) => { const x = X(m.i), g = el('g', { class: 'mk' }), cy = 12 + 24 * LN[q]; g.append(el('line', { x1: x, x2: x, y1: m.k ? cy + 10 : m.t ? 8 : 0, y2: H })); if (m.k) { const c = el('circle', { cx: x, cy, r: 10 }); g.append(c, el('text', { x, y: cy + 4.5, 'text-anchor': 'middle' }, m.k)); if (m.on) g.classList.add('on'); if (m.pick) { g.classList.add('go'); g.addEventListener('click', m.pick); } } else if (m.s || (m.t && !narrow)) g.append(el('text', { class: 'mt', x: x + (x > W * 0.7 && !m.s ? -6 : 6), y: 16, 'text-anchor': x > W * 0.7 && !m.s ? 'end' : 'start' }, m.s || m.t)); svg.append(g); });
        if (S.band) { let up = '', dn = ''; S.band.lo.forEach((v, i) => { if (v == null || S.band.hi[i] == null) return; up += (up ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(S.band.hi[i]).toFixed(1); dn = 'L' + X(i).toFixed(1) + ' ' + Y(v).toFixed(1) + dn; }); if (up) { const p = el('path', { class: 'band', d: up + dn + 'Z' }); p.style.fill = S.band.c; svg.append(p); } }
        for (const l of S.series) {
          /* solid where measured, dotted where an end of the step is estimated, and nothing across a gap */
          let full = '', est = ''; const s = l.s.slice(0, n), ok = (i) => s[i] != null && (!S.log || s[i] > 0), at = (i) => X(i).toFixed(1) + ' ' + Y(s[i]).toFixed(1), sure = (i) => !(l.est && l.est[i]); let lastF = -1, lastE = -1;
          s.forEach((v, i) => {
            if (!ok(i)) return;
            if (!ok(i - 1)) { if (!ok(i + 1)) { if (sure(i)) full += 'M' + at(i) + 'h.1'; else est += 'M' + at(i) + 'h.1'; } return; }
            if (sure(i) && sure(i - 1)) { full += (lastF === i - 1 ? '' : 'M' + at(i - 1)) + 'L' + at(i); lastF = i; } else { est += (lastE === i - 1 ? '' : 'M' + at(i - 1)) + 'L' + at(i); lastE = i; }
          });
          for (const [d, c] of [[full, 'ln'], [est, 'ln est']]) if (d) { const p = el('path', { class: c + (l.dash ? ' dash' : ''), d }); p.style.stroke = l.c; p.style.strokeWidth = l.w || 2.5; svg.append(p); }
        }
        if (ends) { const z = named.map((l) => { let i = Math.min(n, l.s.length) - 1; while (i > 0 && (l.s[i] == null || (S.log && !(l.s[i] > 0)))) i--; return { l, i, y: Y(l.s[i]) }; }).filter((e) => isFinite(e.y)).sort((a, b) => a.y - b.y); z.forEach((e, i) => { if (i && e.y - z[i - 1].y < 17) e.y = z[i - 1].y + 17; }); const over = z.length ? z[z.length - 1].y - H + 4 : 0; if (over > 0) z.forEach((e) => { e.y -= over; }); for (const e of z) { const t = el('text', { class: 'nm', x: e.i > n * 0.8 ? W - Rm + 10 : X(e.i) + 9, y: e.y + 4 }, e.l.e || e.l.n); t.style.fill = e.l.t || e.l.c; svg.append(t); } }
        this.cur = el('g', { class: 'cur' }); svg.append(this.cur);
      }
      this.plot.replaceChildren(svg); this.slide.style.marginLeft = L - 8 + 'px'; this.slide.style.width = 'calc(100% - ' + (L - 8 + Rm - 8) + 'px)'; this.say(); this.cursor();
    }
    cursor() {
      const S = this.S, i = this.at;
      if (S.kind === 'cols') { const on = i == null ? S.start == null ? S.bars.length - 1 : S.start : i; (this.cells || []).forEach((r, k) => r.classList.toggle('on', k === on)); return; }
      if (!this.cur) return; this.cur.replaceChildren(); if (i == null) return;
      const x = this.X(i); this.cur.append(el('line', { x1: x, x2: x, y1: 0, y2: this.H }));
      for (const l of S.series) if (!l.ctx && l.s[i] != null && (!S.log || l.s[i] > 0)) { const c = el('circle', { cx: x, cy: this.Y(l.s[i]), r: 4.5 }); c.style.fill = l.est && l.est[i] ? 'var(--bg)' : l.c; c.style.stroke = l.est && l.est[i] ? l.c : 'var(--bg)'; this.cur.append(c); }
    }

    /* one dot per league on a scale of times */
    dots(W) {
      const S = this.S, narrow = W < 620, L = narrow ? 0 : Math.max(120, ...S.rows.map((r) => r.n.length * 7.7 + 10)), R = narrow ? 0 : 250, row = narrow ? 74 : 46, top = 26, v = S.rows.flatMap((r) => r.pts.map((p) => p.v)), lo = Math.min(0.5, ...v) * 0.92, hi = Math.max(2, ...v) * 1.08, H = top + row * S.rows.length, X = (x) => L + 10 + (W - L - R - 20) * Math.log(x / lo) / Math.log(hi / lo);
      const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': S.label || S.unit }); let last = -99;
      for (const t of [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200]) if (t >= lo && t <= hi) { const x = X(t); svg.append(el('line', { class: t === 1 ? 'one' : 'g', x1: x, x2: x, y1: top - 6, y2: H })); if (x - last > 34 || t === 1) { svg.append(el('text', { class: 'xt', x, y: 13, 'text-anchor': 'middle' }, '×' + t)); last = x; } }
      S.rows.forEach((r, i) => {
        const y = top + row * i + (narrow ? 34 : row / 2), a = X(Math.min(...r.pts.map((p) => p.v))), z = X(Math.max(...r.pts.map((p) => p.v)));
        svg.append(el('text', { class: 'rn', x: 0, y: narrow ? y - 14 : y + 5 }, r.n)); if (r.t) svg.append(el('text', { class: 'rv', x: W, y: narrow ? y - 14 : y + 5, 'text-anchor': 'end' }, r.t)); svg.append(el('line', { class: 'span', x1: a, x2: z, y1: y, y2: y }));
        for (const p of r.pts) { const c = el('circle', { class: 'pt', cx: X(p.v), cy: y, r: 6 }); c.style.fill = p.c || r.c || 'var(--other)'; c.append(el('title', {}, p.n + ': ×' + p.v)); svg.append(c); }
        if (r.mid) { const x = X(r.mid); svg.append(el('line', { class: 'mid', x1: x, x2: x, y1: y - 11, y2: y + 11 })); }
      });
      this.plot.replaceChildren(svg);
    }

    table() {
      if (this.body) this.body.remove(); if (!this.tab.open) return; const S = this.S, box = this.body = html('div', 'wide'), t = html('table', 't'), row = (cells, tag) => { const r = document.createElement('tr'); cells.forEach((c, i) => { const e = html(tag || (i ? 'td' : 'th'), '', c); if (tag) e.scope = 'col'; else if (!i) e.scope = 'row'; r.append(e); }); return r; }, head = document.createElement('thead'), body = document.createElement('tbody'); let cap = '';
      if (S.kind === 'cols') { head.append(row([S.first || 'League', S.noun || S.unit, S.more || 'Also'], 'th')); S.bars.forEach((b) => body.append(row([b.n, this.val(b.v), b.t || '']))); }
      else if (S.kind === 'dots') { head.append(row([S.first || 'Currency', 'Middle league', 'Lowest', 'Highest'], 'th')); S.rows.forEach((r) => { const q = [...r.pts].sort((a, b) => a.v - b.v), z = q[q.length - 1]; body.append(row([r.n, '×' + r.mid, `×${q[0].v} (${q[0].n})`, `×${z.v} (${z.n})`])); }); }
      else {
        const n = this.size(S), L = S.series.filter((l) => l.n), step = Math.max(1, Math.ceil(n / 60)); head.append(row([S.first || S.xlabel || 'When'].concat(L.map((l) => l.n), S.band ? [S.band.n] : []), 'th'));
        for (let i = 0; i < n; i += step) body.append(row([S.head ? S.head(i) : 'Day ' + i].concat(L.map((l) => l.s[i] == null ? '–' : this.val(l.s[i], l, i)), S.band ? [S.band.lo[i] == null ? '–' : this.val(S.band.lo[i]) + ' to ' + this.val(S.band.hi[i])] : [])));
        if (step > 1) cap = 'Every ' + step + (step === 2 ? 'nd' : step === 3 ? 'rd' : 'th') + ' point is shown.';
      }
      t.append(head, body); box.tabIndex = 0; box.setAttribute('role', 'region'); box.setAttribute('aria-label', 'Table: ' + (S.label || S.unit)); box.append(t); if (cap) box.append(html('p', 'note', cap)); this.tab.append(box);
    }
  }
  customElements.define('wbn-chart', Chart);
  window.wbnShort = short; window.wbnEsc = esc;
})();
