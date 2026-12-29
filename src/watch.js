
// ---------------------------------------------------------------- AI and cyber risk: Claude's briefings, from data/notes/ai.json and cyber.json
// One row per item; `kind` says which part of the page it belongs to. Tables and cards are described here once and used by both pages.
const wTag = (r) => { if (!r.tag) return null; const s = h('span', 'ei-wtag', r.tag); if (r.tone) s.dataset.tone = r.tone; return s; };
const wSrc = (r) => { const q = J(r.sources); return q.length ? h('span', 'ei-wsrc', ...q.map((x, i) => src(x.url, q.length > 1 ? `Source ${i + 1}` : 'Source'))) : null; };
const wWhen = (r) => r.when || (r.date ? (r.date.length > 7 ? dayOf(r.date, '%b %-d, %Y') : d3.utcFormat('%B %Y')(new Date(r.date + '-01'))) + (r.exact === false ? ' (expected)' : '') : '');
const wBody = (r) => h('span', '', r.title ? h('strong', '', r.title) : null, r.title && r.detail ? h('br') : null, r.detail);
const W_COLS = {
  incident: [['Date', wWhen], ['Who', (r) => r.who], ['What happened', wBody], ['Was it an attack?', wTag], ['', wSrc]],
  estimate: [['When', wWhen], ['Who', (r) => r.who], ['Machine thought necessary to break RSA-2048', (r) => r.detail], ['', wSrc]],
  deadline: [['By', wWhen], ['What', (r) => r.detail], ['', wSrc]],
  crypto: [['Method', (r) => h('strong', '', r.title)], ['Used for', (r) => r.use], ['State', wTag], ['Why', (r) => r.detail], ['', wSrc]],
  model: [['Model', (r) => h('strong', '', r.title)], ['Maker', (r) => r.who], ['Released', wWhen], ['What it is', (r) => r.detail], ['Price or license', (r) => r.terms], ['', wSrc]],
  timeline: [['In the scenario', wWhen], ['AI 2027 said', (r) => r.said], ['What has happened', (r) => r.detail], ['', wTag], ['', wSrc]],
  coming: [['When', wWhen], ['What', wBody], ['', wSrc]],
};
const wCard = (r) => h('article', 'ei-wcard', r.date ? h('p', 'ei-cap', wWhen(r)) : null, h('h3', '', r.title), h('p', '', r.detail),
  r.why ? h('dl', 'ei-ideadl', h('dt', '', 'Why now'), h('dd', '', r.why), h('dt', '', 'You need'), h('dd', '', r.needs), h('dt', '', 'Effort'), h('dd', '', r.terms)) : null, wSrc(r));
dash.draw('wsec', (el) => {
  const all = ready(el, el.dataset.set); if (!all) return;
  const kind = el.dataset.kind, rows = all.filter((r) => r.kind === kind && (!el.dataset.group || r.group === el.dataset.group)), cols = W_COLS[kind];
  if (!rows.length) { el.replaceChildren(h('p', 'ei-muted', 'Nothing to show here yet.')); return; }
  if (!cols) { el.replaceChildren(h('div', 'ei-wcards', ...rows.map(wCard))); return; }
  el.replaceChildren(h('div', 'ei-scroll', h('table', 'ei-t ei-all ei-wt', h('thead', '', h('tr', '', ...cols.map(([t]) => h('th', '', t)))), h('tbody', '', ...rows.map((r) => h('tr', '', ...cols.map(([, f]) => h('td', '', f(r)))))))));
});
dash.draw('whead', (el) => {
  const rows = ready(el, 'brief'); if (!rows) return;
  const r = rows.find((q) => q.id === el.dataset.set); if (!r) return el.replaceChildren();
  const watch = J(r.watch);
  el.replaceChildren(h('h2', 'ei-lead', r.headline), h('div', 'ei-read', h('p', 'ei-cap ei-by', 'Claude’s read · ' + written(r.written)), h('p', '', r.text)), watch.length ? h('h3', 'ei-sub3', 'What to watch') : null, watch.length ? h('ul', 'ei-wwatch', ...watch.map((w) => h('li', '', w))) : null);
});
