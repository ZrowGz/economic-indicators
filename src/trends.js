// ---------------------------------------------------------------- trends: themes, how loud they are, and who is listing
const themeTone = {Early: 'up', Building: 'up', Crowded: 'hot', Fading: 'down', Quiet: 'flat'}; Object.assign(arrow, {Early: '↗', Building: '↑', Crowded: '▲', Fading: '↘', Quiet: '→'});
const themeNote = {Early: 'Companies talk about it more; the public doesn’t yet.', Building: 'Evidence and attention are both rising.', Crowded: 'Attention is near its three-year high.', Fading: 'Attention has dropped well below a recent peak.', Quiet: 'Nothing unusual in the measures.'};
const monthOf = (m) => m ? d3.utcFormat('%b %Y')(new Date(m + '-01')) : '—', cap = (s) => s ? s[0].toUpperCase() + s.slice(1) : '';
const themeId = (r) => 'theme-' + r.id, openTheme = (r) => { show('themes', false); themePick.now = 'All'; themeOpen.add(r.id); dash.draw('themecards'); requestAnimationFrame(() => document.getElementById(themeId(r))?.scrollIntoView({block: 'start'})); };
const themeBtn = (r) => { const b = h('button', 'ei-textbtn', r.name); b.type = 'button'; b.addEventListener('click', () => openTheme(r)); return b; };
const crowd = (r, size = 40) => r.crowd === null ? h('span', 'ei-muted', 'no data yet') : withDial(meter(r.crowd, crowdZones, size, 'Public attention against its own past three years'), h('b', '', String(r.crowd)));

dash.draw('trendinfo', (el) => {
  const i = find('trends', 'id', 'now'); if (!i) return; const m = J(i.crowd_measures), word = {wiki: 'Wikipedia page views', news: 'news coverage', x: 'posts on X'};
  el.textContent = !i.updated ? 'The first download of the measures is still running, so the readings by the numbers are blank for now.' : `Measured to the end of ${monthOf(i.month)}. Attention is read from ${m.length ? m.map((k) => word[k]).join(', ') : 'nothing yet: page views and news counts arrive with the next automatic update'}.` + (i.x_on ? '' : ' X isn’t connected yet.');
});
const viewOf = (r) => cap(r.view) || r.stage || 'Quiet', byView = (a, b) => (b.pick - a.pick) || STAGE_ORDER.indexOf(viewOf(a)) - STAGE_ORDER.indexOf(viewOf(b)) || (b.filings_yoy ?? -999) - (a.filings_yoy ?? -999);
body('themes', 'themes', (rows) => [...rows].sort(byView).map((r) => {
  const t = h('tr', '', h('th', '', themeBtn(r), r.pick ? h('small', 'ei-new', 'Claude’s pick') : null), h('td', '', r.view ? pill(cap(r.view), themeTone) : '—'), h('td', 'ei-muted', r.stage || '—', r.changed ? h('small', 'ei-new', `was ${r.stage_before.toLowerCase()}`) : null), h('td', '', crowd(r, 36)), cellR(pct(r.filings_yoy)), cellR(r.heat === null ? '—' : String(r.heat)), cellR(pct(r.heat_yoy)), cellR(pct(r.price_12m)), h('td', 'ei-muted', r.price_name || '—'));
  t.dataset.key = r.id; t.firstChild.scope = 'row'; return t; }), 9);
const STAGE_ORDER = ['Early', 'Building', 'Crowded', 'Fading', 'Quiet'];

// The map: how loud against how much companies say about it
redraw.push('thememap', 'themecards');
dash.draw('thememap', (el) => {
  if (el.closest('[hidden]')) return; const all = ready(el, 'themes'); if (!all) return; el.replaceChildren(); const rows = all.filter((r) => r.crowd !== null && r.filings_yoy !== null);
  if (rows.length < 3) { el.append(h('p', 'ei-hint', 'This map needs the attention measures. They arrive with the first automatic download.')); return; }
  const W = Math.max(280, el.clientWidth), H = Math.min(520, Math.max(360, W * .55)), m = {t: 14, r: 14, b: 34, l: 64}, yv = (r) => Math.max(-60, Math.min(200, r.filings_yoy));
  const x = d3.scaleLinear([0, 100], [m.l, W - m.r]), y = d3.scaleLinear([-75, 235], [H - m.b, m.t]);
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', 'Themes by public attention and by growth in company filings. ' + rows.map((r) => `${r.name}: attention ${r.crowd} of 100, filings ${pct(r.filings_yoy)}`).join('. '));
  for (const [t, sx, sy, a] of [['Companies talking, crowd quiet', m.l + 8, m.t + 14, 'start'], ['Everyone is here', W - m.r - 8, m.t + 14, 'end'], ['Quiet', m.l + 8, H - m.b - 8, 'start'], ['Loud, but companies aren’t saying more', W - m.r - 8, H - m.b - 8, 'end']]) svg.append('text').attr('class', 'ei-quadname').attr('x', sx).attr('y', sy).attr('text-anchor', a).text(t);
  for (const v of [60, 85]) svg.append('line').attr('x1', x(v)).attr('x2', x(v)).attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--cds-chart-reference)').style('stroke-dasharray', v === 60 ? '2 4' : null);
  svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(25)).attr('y2', y(25)).style('stroke', 'var(--cds-chart-reference)');
  for (const v of [0, 50, 100]) svg.append('text').attr('x', x(v)).attr('y', H - m.b + 14).attr('text-anchor', v === 0 ? 'start' : v === 100 ? 'end' : 'middle').text(v);
  for (const v of [-50, 0, 100, 200]) svg.append('text').attr('x', m.l - 6).attr('y', y(v) + 4).attr('text-anchor', 'end').text((v > 0 ? '+' : '') + v + '%' + '');
  svg.append('text').attr('x', (m.l + W - m.r) / 2).attr('y', H - 4).attr('text-anchor', 'middle').text(W < 560 ? 'quiet  ←  public attention  →  loud' : 'Quiet  ←  public attention against its own past three years  →  loud');
  svg.append('text').attr('transform', `translate(12,${(H - m.b) / 2}) rotate(-90)`).attr('text-anchor', 'middle').text('company filings, on a year ago');
  const tip = tipFor(el), g = svg.append('g').selectAll('g').data(rows).join('g').style('cursor', 'pointer');
  g.append('circle').attr('cx', (r) => x(r.crowd)).attr('cy', (r) => y(yv(r))).attr('r', (r) => r.pick ? 7 : 5.5).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').style('stroke-width', 2);
  const placed = [], labels = g.append('text').attr('class', 'ei-rotname').text((r) => r.name.length > 26 ? r.name.slice(0, 24) + '…' : r.name);
  labels.each(function (r) { const w = this.getComputedTextLength() || 80, px = x(r.crowd), py = y(yv(r)); let best = null; for (const [dx, dy] of [[9, 4], [-9 - w, 4], [-w / 2, -11], [-w / 2, 19], [9, -9], [9, 17], [-9 - w, -9], [-9 - w, 17]]) { const b = {x0: px + dx, x1: px + dx + w, y0: py + dy - 11, y1: py + dy + 3}; if (b.x0 < m.l || b.x1 > W - 2 || b.y0 < 2 || b.y1 > H - m.b) continue; const bad = placed.reduce((s, q) => s + Math.max(0, Math.min(b.x1, q.x1) - Math.max(b.x0, q.x0)) * Math.max(0, Math.min(b.y1, q.y1) - Math.max(b.y0, q.y0)), 0) + rows.reduce((s, e) => { const cx = x(e.crowd), cy = y(yv(e)); return s + (e !== r && cx > b.x0 - 6 && cx < b.x1 + 6 && cy > b.y0 - 4 && cy < b.y1 + 4 ? 60 : 0); }, 0); if (!best || bad < best.bad) best = {...b, bad}; if (!bad) break; } if (best && best.bad < 120) { placed.push(best); d3.select(this).attr('x', best.x0).attr('y', best.y1 - 3); } else d3.select(this).remove(); });
  halo(labels);
  g.on('pointerenter pointerdown', function (ev, r) { g.style('opacity', (e) => e === r ? 1 : .3); tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').text(`${r.name} · ${viewOf(r)}`); tip.append('div').text(`Public attention ${r.crowd} of 100`); tip.append('div').text(`Company filings ${pct(r.filings_yoy)} on a year ago`); place(tip, W, x(r.crowd), Math.max(0, y(yv(r)) - 76)); })
    .on('pointerleave', () => { g.style('opacity', 1); tip.attr('hidden', ''); }).on('click', (ev, r) => openTheme(r));
});

// One card per theme. Charts are drawn when a card is opened.
const themePick = {now: 'All'}, themeOpen = new Set(), themeSeen = {v: false};
const themeChart = (box, r, kind, title, o) => { const c = h('div', 'ei-chart ei-short'); box.append(h('div', '', h('p', 'ei-def', title), c)); return () => plot(c, {id: `t_${r.id}_${kind}`, s: `t_${r.id}_${kind}`, name: title, dec: 0, freq: kind === 'x' ? 'D' : 'M', ...o}); };
// The companies and funds in a theme: small ones built on it first, since those are the ones worth looking up one by one
const NAME_KINDS = [['small', 'Small companies built on it'], ['large', 'Large companies'], ['private', 'Private, not listed'], ['fund', 'Funds']], namesOpen = new Set();
const themeNames = (r) => { const all = J(r.names); if (!all.length) return [];
  const mark = (x) => x.ticker ? (x.exchange ? `${x.ticker} · ${x.exchange}` : x.ticker) : '', order = NAME_KINDS.flatMap(([k]) => all.filter((x) => x.kind === k));
  const d = h('details', 'ei-det ei-namesdet', h('summary', '', `Companies and funds (${all.length})`)); d.open = namesOpen.has(r.id); d.addEventListener('toggle', () => { d.open ? namesOpen.add(r.id) : namesOpen.delete(r.id); });
  d.append(...NAME_KINDS.flatMap(([k, title]) => { const rows = all.filter((x) => x.kind === k); return rows.length ? [h('h4', '', title), h('ul', 'ei-names', ...rows.map((x) => h('li', '', h('p', '', h('strong', '', x.name), mark(x) ? h('span', 'ei-tick', mark(x)) : null), h('p', 'ei-role', x.role),
    h('p', 'ei-evfoot', x.cik ? src(`https://www.sec.gov/edgar/browse/?CIK=${x.cik}`, 'SEC filings') : null, x.page ? goTo(x.page, 'On this site') : null, src(x.url, 'Source')))))] : []; }),
    h('p', 'ei-src', 'Named because they are in the business, not as recommendations. Small companies can fail or be bought; check each one before acting on it.'));
  return [h('p', 'ei-namechips', ...order.slice(0, 12).map((x) => { const s = h('span', 'ei-tick', x.ticker && !x.exchange ? x.ticker : x.name); s.title = x.name; if (x.kind === 'small') s.dataset.k = 'small'; return s; }), order.length > 12 ? h('small', '', `+${order.length - 12} more`) : null), d]; };
const themeCard = (r) => {
  const has = J(r.has), ev = J(r.evidence), open = themeOpen.has(r.id), c = h('article', 'ei-card ei-theme'); c.id = themeId(r);
  c.append(h('div', 'ei-top', h('h3', '', r.name), r.pick ? h('span', 'ei-badge', 'Claude’s pick') : null), h('div', 'ei-dials', r.view ? h('div', '', h('small', '', 'Claude’s view'), pill(cap(r.view), themeTone)) : null, h('div', '', h('small', '', 'By the numbers'), h('span', 'ei-view', r.stage || '—')), h('div', '', h('small', '', 'Public attention'), crowd(r, 50))));
  c.append(strip([['Company filings', pct(r.filings_yoy), r.filings_yoy >= 25 ? 'Green' : ''], ['Fund and IPO filings', r.heat === null ? '—' : `${r.heat} in 6 months`, r.heat_yoy >= 50 ? 'Amber' : ''], ['Page views', pct(r.wiki_yoy)], ...(r.x_posts ? [['Posts on X a day', d3.format(',')(r.x_posts)]] : []), ...(r.price_name ? [[r.price_name + ', 12 months', pct(r.price_12m)]] : [])], 'six'));
  if (r.read) c.append(h('p', 'ei-gap', r.read));
  c.append(...themeNames(r));
  const d = h('details', 'ei-det'), box = h('div', 'ei-themebody'); d.open = open; d.append(h('summary', '', 'Evidence, what to watch and charts'), box); c.append(d);
  const fill = () => { if (box.childElementCount) return; const go = [];
    if (ev.length) box.append(h('h4', '', 'Evidence'), h('ul', 'ei-points', ...ev.map((e) => h('li', '', e.date ? h('span', 'ei-muted', (e.date.length > 7 ? dayOf(e.date, '%b %-d, %Y') : monthOf(e.date)) + ' · ') : null, e.text, ' ', src(e.url)))));
    if (r.confirm || r.deny) box.append(h('dl', 'ei-notes', ...(r.confirm ? [h('dt', '', 'Would confirm it'), h('dd', '', r.confirm)] : []), ...(r.deny ? [h('dt', '', 'Would end it'), h('dd', '', r.deny)] : [])));
    if (J(r.watch).length) box.append(h('h4', '', 'Coming up'), h('ul', 'ei-points', ...J(r.watch).map((w) => h('li', '', w))));
    if (J(r.plays).length) box.append(h('p', 'ei-def', 'Where it shows up: ' + J(r.plays).join(', ') + '.'));
    const grid = h('div', 'ei-minis'); box.append(...(has.length ? periodGrid('themes', grid) : [grid]));
    if (has.includes('filings')) go.push(themeChart(grid, r, 'filings', 'Company reports that mention it, a month', {type: 'bar'}));
    if (has.includes('wiki')) go.push(themeChart(grid, r, 'wiki', 'Wikipedia page views, per million of all views', {dec: 1}));
    if (has.includes('news')) go.push(themeChart(grid, r, 'news', 'Share of news coverage, %', {dec: 3, unit: '%'}));
    if (has.includes('funds')) go.push(themeChart(grid, r, 'funds', 'Fund filings that mention it, a month', {type: 'bar'}));
    if (has.includes('ipos')) go.push(themeChart(grid, r, 'ipos', 'IPO documents that mention it, a month', {type: 'bar'}));
    if (has.includes('x')) go.push(themeChart(grid, r, 'x', 'Posts on X, a day', {}));
    box.append(h('p', 'ei-src', `Followed since ${dayOf(r.added, '%b %-d, %Y')} · added by ${r.origin === 'You' ? 'you' : 'Claude'}`)); go.forEach((f) => f()); };
  d.addEventListener('toggle', () => { if (d.open) { themeOpen.add(r.id); fill(); } else themeOpen.delete(r.id); }); if (open) later2.push(fill);
  return c;
};
dash.draw('themecards', (el) => {
  if (el.closest('[hidden]')) return; const all = ready(el, 'themes'); if (!all) return; if (!themeSeen.v) { themeSeen.v = true; all.filter((r) => r.pick).forEach((r) => themeOpen.add(r.id)); }
  const rows = all.filter((r) => themePick.now === 'All' || viewOf(r) === themePick.now).sort((a, b) => byView(a, b) || a.name.localeCompare(b.name));
  later2.length = 0; el.replaceChildren(...(rows.length ? rows.map(themeCard) : [h('p', 'ei-hint', 'No theme is at this stage right now.')])); later2.forEach((f) => f()); later2.length = 0;
  $('[data-stage]').forEach((b) => { const n = b.dataset.stage === 'All' ? all.length : all.filter((r) => viewOf(r) === b.dataset.stage).length; b.textContent = `${b.dataset.stage} ${n}`; });
});
$('[data-stage]').forEach((b) => b.addEventListener('click', () => { themePick.now = b.dataset.stage; $('[data-stage]').forEach((c) => c.setAttribute('aria-pressed', c === b)); dash.draw('themecards'); }));

// Past themes, replayed through the same rules
body('pastthemes', 'past_themes', (rows) => rows.map((r) => { const t = tr(r.id, [[r.name], [monthOf(r.attention_peak)], [monthOf(r.ipo_peak)], [monthOf(r.filings_peak)], [monthOf(r.price_peak)]]); t.append(h('td', 'ei-muted', r.what || '', ' ', src(r.url))); return t; }), 6);

// Companies filing to sell shares to the public
const ipoOpen = new Set();
const ipoList = (name) => { const all = dash.data('ipo_filings'), rows = all.status === 'ok' ? all.data.filter((f) => f.industry === name) : [];
  if (!rows.length) return h('p', 'ei-hint', all.status === 'ok' && !all.data.length ? 'The list of filings will be here after the next update.' : 'No filings to show for this industry.');
  const docs = d3.sum(rows, (f) => f.docs), fresh = rows.filter((f) => f.new).length;
  return h('div', '', h('p', 'ei-src', `${rows.length} ${rows.length === 1 ? 'company' : 'companies'} filed ${docs} ${docs === 1 ? 'document' : 'documents'} in the 90 days${fresh ? `; ${fresh} of them filed for the first time in that period` : ''}. Each name opens its latest document at the SEC. A ticker means one has been assigned, not that the shares trade yet.`),
    h('ul', 'ei-filings', ...rows.map((f) => h('li', '', h('span', '', src(f.id, f.name), f.new ? h('small', 'ei-fnew', ' first filing') : h('small', '', ' amended filing'), f.ticker ? h('small', '', ` · ticker ${f.ticker}`) : null), h('small', '', `${f.form} · ${dayOf(f.date)}${f.docs > 1 ? ` · ${f.docs} documents` : ''}`))))); };
dash.draw('ipoind', (el) => {
  const d = dash.data('ipo_industries'); if (d.status !== 'ok') return;
  el.replaceChildren(...d.data.flatMap((r) => { const open = ipoOpen.has(r.id), b = h('button', 'ei-rowbtn', h('span', 'ei-caret', open ? '−' : '+'), r.industry); b.type = 'button'; b.setAttribute('aria-expanded', open);
    const row = h('tr', '', h('th', '', b), cellR(String(r.now)), cellR(String(r.before)), cellR((r.change > 0 ? '+' : '') + r.change)); row.dataset.key = encodeURIComponent(r.id);
    b.addEventListener('click', () => { ipoOpen.has(r.id) ? ipoOpen.delete(r.id) : ipoOpen.add(r.id); dash.draw('ipoind'); });
    if (!open) return [row]; const cell = h('td', '', ipoList(r.industry)); cell.colSpan = 4; return [row, h('tr', 'ei-subrow', cell)]; }));
});
dash.draw('ipofilers', (el) => {
  const rows = ready(el, 'ipo_filers'); if (!rows) return;
  el.replaceChildren(rows.length ? h('ul', 'ei-events', ...rows.map((f) => { const li = h('li', 'ei-event', h('time', '', h('b', '', dayOf(f.date)), h('small', '', f.form)), h('div', '', h('p', '', h('strong', '', f.name)), h('p', 'ei-evfoot', h('span', 'ei-muted', f.industry), src(f.url, 'Filing')))); return li; })) : h('p', 'ei-hint', 'No first filings found in the last 45 days.'));
});
dash.draw('ipoinfo', (el) => { const i = find('trends', 'id', 'now'); if (!i || i.ipo_total === null) return; el.textContent = `${i.ipo_total} IPO documents were filed in the 90 days to ${dayOf(i.ipo_as_of, '%b %-d')}, against ${i.ipo_before} in the same days a year earlier.`; });
