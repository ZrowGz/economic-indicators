// Counts visits to the website through Umami: which page is open, which part of it is on screen, and what is clicked.
// It is added only to the website (never to the copy on Claude), and only when data/site.json holds a website id.
// It sets no cookies and sends no names. Opening the site once with ?count=off stops counting in that browser; ?count=on resumes.
(() => {
  const tag = document.querySelector('script[data-website-id]'); if (!tag) return;
  const q = new URLSearchParams(location.search).get('count');
  try { if (q === 'off') localStorage.setItem('umami.disabled', '1'); if (q === 'on') localStorage.removeItem('umami.disabled'); } catch {}

  // Umami loads after this script, so early calls wait for it; if it is blocked, they are dropped
  let queue = [];
  const send = (payload) => { try { if (window.umami) window.umami.track(payload); else queue?.push(payload); } catch {} };
  tag.addEventListener('load', () => { const waiting = queue || []; queue = null; waiting.forEach(send); });
  tag.addEventListener('error', () => { queue = null; });

  const clip = (t, n = 80) => (t || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const pages = [...document.querySelectorAll('.ei-page')];
  const name = (id) => {                                                                                   // "Companies: Calendar", from the two rows of the menu
    const sub = document.querySelector(`.ei-sub-tabs [data-go="${id}"]`), own = clip((sub || document.querySelector(`[data-go="${id}"]`))?.textContent) || id;
    const top = sub && clip(document.querySelector(`.ei-tab[data-section="${sub.closest('.ei-sub-tabs').dataset.of}"]`)?.textContent);
    return top && top !== own ? `${top}: ${own}` : own;
  };

  // Each page of the dashboard is counted as a page view of its own, at /<page id>
  let page = null, from = document.referrer, secs = 0;
  const event = (what, data) => { if (page) send((p) => ({...p, url: '/' + page, title: name(page), name: what, data: {page: name(page), ...data}})); };
  const view = () => {
    const open = pages.filter((p) => !p.hidden); if (open.length !== 1 || open[0].id === page) return;      // printing shows every page at once
    page = open[0].id; secs = 0; const url = '/' + page, referrer = from; from = url;
    send((p) => ({...p, url, title: name(page), referrer}));
  };
  let waiting = false;
  const changed = () => { if (!waiting) { waiting = true; queueMicrotask(() => { waiting = false; view(); }); } };
  for (const p of pages) new MutationObserver(changed).observe(p, {attributes: true, attributeFilter: ['hidden']});
  view();

  // Where on the page something is: the heading it sits under, and the card or expandable block around it
  const section = (el) => {
    let top = el; while (top?.parentElement && !top.parentElement.classList.contains('ei-page')) top = top.parentElement;
    if (!top?.parentElement) return '';
    if (top.matches('details.ei-fold')) return clip(top.querySelector('summary h2')?.textContent);          // a folded section carries its own heading
    for (let s = top; s; s = s.previousElementSibling) if (s.tagName === 'H2' && !s.classList.contains('ei-lead')) return clip(s.textContent);
    return 'Top of the page';
  };
  const block = (el) => clip(el.closest('.ei-card')?.querySelector('h3')?.textContent || el.closest('details')?.querySelector('summary')?.textContent);
  const first = (el) => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n; (n = w.nextNode());) if (clip(n.data)) return clip(n.data); return ''; };   // a row's name, without its numbers
  const onScreen = () => {
    let sec = '';
    for (const x of [0.5, 0.25, 0.75]) {
      const el = document.elementFromPoint(innerWidth * x, innerHeight * 0.4); if (!el) continue;
      const s = section(el), b = block(el); sec ||= s;
      if (b) return {section: s || 'Menu or footer', block: b};
    }
    return {section: sec || 'Menu or footer', block: sec || 'Menu or footer'};
  };

  // Time: one "reading" event for every 15 seconds a page is open in a visible tab with the reader active in the last 90 seconds
  let active = Date.now();
  for (const t of ['scroll', 'pointermove', 'pointerdown', 'keydown', 'touchstart', 'wheel']) addEventListener(t, () => { active = Date.now(); }, {passive: true, capture: true});
  setInterval(() => {
    if (!page || document.visibilityState !== 'visible' || Date.now() - active > 90000) return;
    if (++secs % 15 === 0) event('reading', onScreen());
  }, 1000);

  // Clicks: links to other sites, things opened, and buttons. Moving between pages is already counted as a view.
  const GROUP = {y: 'Chart period', stage: 'Theme stage', cal: 'Calendar type', when: 'Calendar dates', mix: 'Portfolio mix', color: 'Colors', idea: 'Idea horizon'};
  addEventListener('click', (e) => {
    const el = e.target.closest?.('a[href], button, summary, [aria-expanded], [role="button"]'); if (!el || !page) return;
    const sec = section(el) || 'Menu or footer', at = {section: sec, block: block(el) || sec}, was = page, key = Object.keys(el.dataset)[0];
    if (el.tagName === 'A') {
      let u; try { u = new URL(el.href); } catch { return; }
      if (u.origin !== location.origin) event('link', {...at, site: u.hostname.replace(/^www\./, ''), url: clip(u.href, 300), text: clip(el.textContent)});
      return;
    }
    if (el.dataset.go) return;
    setTimeout(() => {
      if (page !== was) return;                                                                              // the click opened another page
      if (el.tagName === 'SUMMARY') { if (el.parentElement?.open) event('open', {...at, what: clip(el.textContent)}); return; }
      if (el.hasAttribute('aria-expanded')) { if (el.getAttribute('aria-expanded') === 'true') event('open', {...at, what: first(el)}); return; }
      event('button', {...at, group: GROUP[key] || 'Other', label: clip(key && key !== 'y' ? el.dataset[key] : el.innerText) || clip(el.getAttribute('aria-label'))});
    }, 0);
  }, true);
})();
