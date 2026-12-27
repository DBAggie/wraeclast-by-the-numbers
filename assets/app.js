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
  fetch('data/site_data.json').then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => { page.setState({ d }); const at = !link && want && document.getElementById(want); if (at) at.scrollIntoView(); })
    .catch(() => { const p = document.createElement('p'); p.className = 'load-error'; p.setAttribute('role', 'alert'); p.textContent = "The charts couldn't load. Refresh the page to try again."; document.getElementById('app').prepend(p); });
}
