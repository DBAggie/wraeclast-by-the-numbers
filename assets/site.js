/* Runs on every page: the menu and "On this page" panels, the bar that shows where you are, the league finder, and old links. Nothing here is needed to read a page. */
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* old links: the comparison used to be the home page, and moved to 1-vs-2.html */
  const id = location.hash.slice(1); if (document.body.classList.contains('home-page') && ['bigger', 'plan', 'back', 'visit', 'why', 'rivals', 'economy', 'beyond'].includes(id)) { location.replace('1-vs-2.html' + location.hash); return; }

  /* the list of leagues used to show one league behind the #. Those links now go to that league's own page */
  if (id && /\/leagues\.html$/.test(location.pathname)) { const v = decodeURIComponent(id), a = $$('.ll a').find((q) => $('b', q).textContent.split(' ')[0] === v || { Phrecia: 'Legacy of Phrecia', 'Phrecia 2': 'Legacy of Phrecia 2.0', Ancestors: 'Ancestors event' }[v] === $('b', q).textContent); if (a) { location.replace(a.href); return; } }

  /* "On this page" as a panel, for smaller screens. It holds a copy of the list that is already on the page */
  const toc = $('#toc');
  if (toc) {
    const d = document.createElement('dialog'), copy = toc.cloneNode(true); d.className = 'sheet'; d.id = 'otp'; d.setAttribute('aria-label', 'On this page'); copy.removeAttribute('id'); $('h2', copy).remove();
    d.innerHTML = '<div class="shh"><span class="serif">On this page</span><button type="button" class="xb" data-close>Close</button></div><div class="shb"></div>'; $('.shb', d).append(copy); document.body.append(d);
  }
  for (const a of $$('[data-open]')) {
    const d = document.getElementById(a.dataset.open); if (!d || !d.showModal) continue; a.setAttribute('role', 'button');
    const open = (e) => { e.preventDefault(); $$('dialog[open]').forEach((q) => q.close()); d.showModal(); };
    a.addEventListener('click', open); a.addEventListener('keydown', (e) => { if (e.key === ' ') open(e); });
  }
  for (const d of $$('dialog.sheet')) d.addEventListener('click', (e) => { if (e.target === d || e.target.closest('[data-close], a[href*="#"]')) d.close(); });

  /* the row of pages on phones starts at the current one, and fades where there is more */
  const row = $('.pages');
  if (row) {
    const now = $('[aria-current]', row), fade = () => row.parentNode.classList.toggle('end', row.scrollLeft >= row.scrollWidth - row.clientWidth - 4);
    if (now) row.scrollLeft = Math.max(0, now.offsetLeft - row.offsetLeft - row.clientWidth / 2 + now.offsetWidth / 2); row.addEventListener('scroll', fade, { passive: true }); addEventListener('resize', fade); fade();
  }

  /* which section is this? Marks it in the list, and names it in the bar */
  const bar = $('.lbar'), head = $('.mast'), spot = $('.otpw');
  if (toc) {
    const links = $$('.toc a[href^="#"]:not(.totop)'), ids = [...new Set(links.map((a) => a.getAttribute('href').slice(1)))], l1 = $('.l1', bar), l2 = $('.l2', bar), where = l1.textContent; let last = null, wait = false;
    const look = () => {
      wait = false; let at = -1; ids.forEach((q, i) => { const e = document.getElementById(q); if (e && e.getBoundingClientRect().top <= 150) at = i; });
      if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4 && at >= 0 && innerWidth > 1199) { const e = document.getElementById(ids[ids.length - 1]); if (e && e.getBoundingClientRect().top < innerHeight * 0.7) at = ids.length - 1; }
      const on = head.getBoundingClientRect().bottom < 0 && spot.getBoundingClientRect().bottom < 20; bar.classList.toggle('on', on); if (at === last) return; last = at;
      for (const a of links) a.toggleAttribute('aria-current', at >= 0 && a.getAttribute('href') === '#' + ids[at]); for (const a of links) if (a.hasAttribute('aria-current')) a.setAttribute('aria-current', 'true');
      const a = at < 0 ? null : links[at]; l1.textContent = a ? where + ' · ' + (at + 1) + ' of ' + ids.length : where; l2.textContent = a ? a.textContent : l2.dataset.rest;
      const rail = links[Math.max(0, at)]; if (rail && innerWidth > 1199 && toc.scrollHeight > toc.clientHeight) { const y = rail.offsetTop - toc.clientHeight / 2; if (Math.abs(toc.scrollTop - y) > toc.clientHeight / 3) toc.scrollTop = y; }
    };
    const soon = () => { if (!wait) { wait = true; requestAnimationFrame(look); } }; addEventListener('scroll', soon, { passive: true }); addEventListener('resize', soon); look(); setTimeout(look, 800);
  }

  /* pages without charts: go to the section in the address again once the lettering is there. app.js does it on the others */
  if (id && !document.body.dataset.src) {
    let left = false; for (const e of ['wheel', 'touchmove', 'keydown', 'pointerdown']) addEventListener(e, () => { left = true; }, { once: true, passive: true });
    const back = performance.getEntriesByType('navigation')[0], go = () => { const e = document.getElementById(decodeURIComponent(id)); if (e && !left && !(back && back.type === 'back_forward')) e.scrollIntoView(); }; go(); if (document.fonts) document.fonts.ready.then(() => requestAnimationFrame(go)); addEventListener('load', go, { once: true });
  }

  /* the other game's page opens at the same section where it has one */
  for (const a of $$('.sw a')) a.addEventListener('click', () => { const on = $('.toc [aria-current]') || null, own = on ? on.getAttribute('href') : ''; if (own && !a.hash && !a.hasAttribute('aria-current') && !/1-vs-2/.test(a.pathname) && document.body.dataset.src) a.hash = own; });

  /* find a league by name or number */
  for (const f of $$('[data-finder]')) {
    const box = $('input', f), out = $('output', f), all = $$('option', f).map((o) => ({ n: o.value, u: o.dataset.u, k: o.value.toLowerCase().replace(/[^a-z0-9.]/g, '') }));
    const go = (typed) => {
      const v = box.value.trim().toLowerCase().replace(/[^a-z0-9.]/g, ''); out.textContent = ''; if (!v) { if (!typed) { out.textContent = 'Type a name or a number, such as Ritual or 3.13.'; box.focus(); } return; }
      let hit = all.filter((q) => q.k === v); if (typed && !hit.length) return; if (!hit.length) hit = all.filter((q) => /^[\d.]+$/.test(v) && q.n.split(' ')[0] === v); if (!hit.length) hit = all.filter((q) => q.k.includes(v));
      if (hit.length === 1) location.href = hit[0].u; else out.textContent = hit.length ? hit.length + ' leagues match: ' + hit.slice(0, 4).map((q) => q.n).join(', ') + (hit.length > 4 ? ' and more.' : '.') : 'No league by that name. The list further down has all of them.';
    };
    f.addEventListener('submit', (e) => { e.preventDefault(); go(false); }); box.addEventListener('change', () => go(true));
  }
})();
