
// ---------------------------------------------------------------- trade ideas: Claude's, from data/notes/ideas.json. Not advice, and the page says so.
const sideWord = {long: 'Long', short: 'Short', hedge: 'Hedge'}, horizonWord = {short: 'Short term', long: 'Long term'}, horizonNote = {short: 'days to a few weeks', long: 'six months or more'};
let ideaPick = 'all';
const sideTag = (r) => { const s = h('span', 'ei-side', sideWord[r.side] || r.side); s.dataset.side = r.side; return s; };
const sinceLine = (r) => { const s = J(r.since); return s && s.move !== undefined ? `${r.proxy === 'market' ? 'Market' : (document.querySelector(`.ei .ei-tab[data-go="s-${r.proxy}"]`)?.textContent || r.proxy) + ' index'} since it was opened: ${pct(s.move, 1)}, against ${pct(s.market, 1)} for the whole market (to ${dayOf(s.to)})` : null; };
const ideaCard = (r) => {
  const row = (t, v) => v ? [h('dt', '', t), h('dd', '', v)] : [], srcs = J(r.sources), pages = J(r.pages).filter((p) => document.getElementById(p));
  const c = h('article', 'ei-idea', h('p', 'ei-ideatop', sideTag(r), h('span', 'ei-cap', `${horizonWord[r.horizon]}: ${horizonNote[r.horizon]}`), r.trigger ? h('span', 'ei-wait', 'Waiting') : null),
    h('h3', '', r.title), r.trigger ? h('p', 'ei-ideawait', r.trigger) : null, h('p', 'ei-ideatrade', h('strong', '', 'The trade: '), r.trade), h('p', '', r.why),
    h('dl', 'ei-ideadl', ...row('Next test', r.test), ...row('It is working if', r.confirm), ...row('I am wrong if', r.wrong), ...row('Main risk', r.risk)),
    h('p', 'ei-ideafoot', h('span', 'ei-muted', `Opened ${dayOf(r.opened, '%b %-d, %Y')}`), sinceLine(r) ? h('span', 'ei-muted', sinceLine(r)) : null),
    h('p', 'ei-links', h('span', 'ei-muted', 'The data:'), ...pages.map((p) => goTo(p, document.querySelector(`.ei .ei-sub-tabs .ei-tab[data-go="${p}"]`)?.textContent || pageName(p)))),
    srcs.length ? h('details', 'ei-det', h('summary', '', `Sources (${srcs.length})`), h('ol', 'ei-srcs', ...srcs.map((q) => h('li', '', src(q.url, q.title))))) : null);
  c.dataset.side = r.side; return c;
};
dash.draw('ideas', (el) => {
  const all = ready(el, 'ideas'); if (!all) return;
  const rows = all.filter((r) => r.status === 'open' && (ideaPick === 'all' || r.horizon === ideaPick));
  el.replaceChildren(...(rows.length ? rows.map(ideaCard) : [h('p', 'ei-muted', 'No open ideas of this kind right now.')]));
});
dash.draw('ideasclosed', (el) => {
  const all = ready(el, 'ideas'); if (!all) return;
  const rows = all.filter((r) => r.status === 'closed').sort((a, b) => d3.descending(a.closed, b.closed)), first = d3.min(all, (r) => r.opened);
  if (!rows.length) { el.replaceChildren(h('p', 'ei-muted', `None closed yet. The first ideas were opened on ${dayOf(first, '%B %-d, %Y')}.`)); return; }
  const resultWord = {right: 'Right', wrong: 'Wrong', mixed: 'Mixed'};
  el.replaceChildren(h('div', 'ei-scroll', h('table', 'ei-t ei-all', h('thead', '', h('tr', '', ...['Idea', 'Side', 'Opened', 'Closed', 'Result', 'What happened'].map((t) => h('th', '', t)))),
    h('tbody', '', ...rows.map((r) => h('tr', '', h('td', '', r.title), h('td', '', sideTag(r)), h('td', '', dayOf(r.opened)), h('td', '', dayOf(r.closed)), h('td', '', resultWord[r.result] || r.result || '—'), h('td', '', [r.outcome, sinceLine(r)].filter(Boolean).join(' '))))))));
});
// One line on the overview, so the ideas are never more than a click away
dash.draw('idealine', (el) => {
  const all = ready(el, 'ideas'); if (!all) return;
  const rows = all.filter((r) => r.status === 'open'); if (!rows.length) { el.replaceChildren(); return; }
  el.replaceChildren(h('strong', '', 'Trade ideas'), ...rows.map((r) => { const b = h('button', 'ei-ideachip', sideTag(r), r.name); b.type = 'button'; b.title = r.title; b.addEventListener('click', () => show('ideas', true)); return b; }), h('span', 'ei-muted', 'Not financial advice'));
});
$('[data-idea]').forEach((b) => b.addEventListener('click', () => { ideaPick = b.dataset.idea; $('[data-idea]').forEach((c) => c.setAttribute('aria-pressed', c === b)); dash.draw('ideas'); }));
