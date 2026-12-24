
// ---------------------------------------------------------------- companies, flags, calendar and written notes
const h = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids.filter((k) => k !== null && k !== undefined && k !== '')); return e; };
const J = (v) => typeof v === 'string' ? JSON.parse(v) : v ?? [];
const src = (url, text = 'Source') => { if (!/^https?:\/\//.test(url || '')) return null; const a = h('a', 'ei-link', text); a.href = url; a.target = '_blank'; a.rel = 'noopener'; return a; };
const ready = (el, id) => { const d = dash.data(id); if (d.status === 'ok') return d.data; el.textContent = d.status === 'error' ? 'This part could not be loaded.' : ''; return null; };
const pct = (v, dec = 0) => v === null || v === undefined ? '—' : Math.abs(v) < .5 / 10 ** dec ? '0%' : signed(+v, dec) + '%';
const dayOf = (iso, f = '%b %-d') => d3.utcFormat(f)(new Date(iso));
const written = (iso) => iso ? 'Written ' + d3.utcFormat('%b %-d')(new Date(iso.slice(0, 10))) : '';
const stageTone = {'Turning up': 'up', Rising: 'up', Hot: 'hot', 'Turning down': 'down', Falling: 'down'}, bizTone = {Recovering: 'up', Improving: 'up', Steady: 'flat', Weakening: 'down', Depressed: 'down', 'Peak profits': 'hot'};
const arrow = {'Turning up': '↗', Rising: '↑', Hot: '▲', 'Turning down': '↘', Falling: '↓', Recovering: '↗', Improving: '↑', Steady: '→', Weakening: '↘', Depressed: '↓', 'Peak profits': '▲'};
const pill = (s, tones) => { if (!s) return h('span', 'ei-muted', '—'); const p = h('span', 'ei-pill', h('i', '', arrow[s] || ''), s); p.dataset.tone = tones[s]; return p; };
const strip = (cells, cls) => h('dl', 'ei-strip ' + (cls || ''), ...cells.map(([t, v, tone]) => { const d = h('div', '', h('dt', '', t), h('dd', '', v)); if (tone) d.dataset.tone = tone; return d; }));
const goTo = (id, text) => { const b = h('button', 'ei-open', text); b.type = 'button'; b.addEventListener('click', () => show(id, true)); return b; };
const pageFor = (p) => document.getElementById(p) ? p : document.getElementById('s-' + p) ? 's-' + p : 'companies';
const cellR = (t) => h('td', 'r', t);

// Flags: what is worth noticing, most important first
const kindWord = {risk: 'Risk', opportunity: 'Possible opportunity', turning: 'Turning', disagree: 'Doesn’t add up'};
const flagCard = (g, link) => { const c = h('article', 'ei-flag', h('p', 'ei-cap', kindWord[g.kind] || g.kind), h('h3', '', g.title), h('p', '', g.detail), h('p', 'ei-flagfoot', h('span', 'ei-muted', g.source === 'Claude' ? 'Claude’s judgment' : 'Found by rule'), src(g.url), link ? goTo(pageFor(g.page), 'Open') : null)); c.dataset.kind = g.kind; return c; };
const spread = (rows, n) => { const seen = {}, out = [], left = [...rows]; while (out.length < n && left.length) { const i = Math.max(0, left.findIndex((g) => (seen[g.page] || 0) < 2)); const [g] = left.splice(i, 1); seen[g.page] = (seen[g.page] || 0) + 1; out.push(g); } return out; };
const flagOpen = new Set();
dash.draw('flags', (el) => {
  const all = ready(el, 'flags'); if (!all) return;
  const {scope, max} = el.dataset, rows = scope === 'all' ? all : scope === 'companies' ? all.filter((g) => g.page === 'companies' || document.getElementById('s-' + g.page)) : all.filter((g) => g.page === scope), n = +max || 99, open = flagOpen.has(scope);
  if (!rows.length) return el.replaceChildren(h('p', 'ei-hint', 'Nothing stands out here right now.'));
  const kids = [h('div', 'ei-flags', ...(open ? rows : spread(rows, n)).map((g) => flagCard(g, scope === 'all' || scope === 'companies')))];
  if (rows.length > n) { const b = h('button', 'ei-open', open ? 'Show fewer' : `Show all ${rows.length}`); b.type = 'button'; b.addEventListener('click', () => { flagOpen[open ? 'delete' : 'add'](scope); dash.draw('flags'); }); kids.push(h('p', 'ei-links', b)); }
  el.replaceChildren(...kids);
});

// Claude's written reads
dash.draw('brief', (el) => {
  const rows = ready(el, 'brief'); if (!rows) return;
  const r = rows.find((q) => q.id === el.dataset.key); if (!r) return el.replaceChildren();
  if (r.id !== 'overview') return el.replaceChildren(h('p', 'ei-cap ei-by', 'Claude’s read · ' + written(r.written)), h('p', '', r.text));
  const watch = J(r.watch);
  el.replaceChildren(h('p', 'ei-cap ei-by', 'Claude’s read · ' + written(r.written)), h('h2', 'ei-lead', r.headline), ...J(r.parts).map((p) => h('p', '', h('strong', '', p.title + ' '), p.text)), watch.length ? h('h3', '', 'What I’d watch next') : null, watch.length ? h('ul', '', ...watch.map((w) => h('li', '', w))) : null);
});

// Sector board
dash.draw('board', (el) => {
  const rows = ready(el, 'sectors'), ev = dash.data('events'); if (!rows) return;
  el.replaceChildren(...rows.map((r) => {
    const next = ev.data.find((e) => e.sector === r.id && e.type === 'earnings'), b = h('button', 'ei-textbtn', r.name); b.type = 'button'; b.addEventListener('click', () => show('s-' + r.id, true));
    const bar = h('span', 'ei-range2'), dot = h('i'); dot.style.left = (r.margin_rank ?? 0) + '%'; bar.append(dot); bar.setAttribute('role', 'img'); bar.setAttribute('aria-label', `Margin is higher than ${r.margin_rank}% of its own past`);
    const t = h('tr', '', h('th', '', b), h('td', '', pill(r.stage, stageTone), r.changed ? h('small', 'ei-new', 'new this month') : null), cellR(pct(r.m3)), cellR(pct(r.m12)), cellR(pct(r.off_high)), h('td', '', pill(r.business, bizTone)), cellR(pct(r.growth)), h('td', '', bar), h('td', '', next ? `${next.name}, ${dayOf(next.date)}${next.exact ? '' : ' (expected)'}` : '—')); t.dataset.key = r.id; t.firstChild.scope = 'row'; return t;
  }));
});

// Industries sorted into the stages of the cycle
const columns = (el, order, key, tones, notes) => {
  const rows = ready(el, 'industries'); if (!rows) return;
  el.replaceChildren(...order.map((s) => { const mine = rows.filter((r) => r[key] === s).sort((a, b) => (key === 'stage' ? b.m3 - a.m3 : (b.margin_rank ?? 0) - (a.margin_rank ?? 0)));
    const c = h('section', 'ei-stagecol', h('h3', '', pill(s, tones), h('small', '', String(mine.length))), h('p', '', notes[s]), h('ul', '', ...mine.map((r) => { const b = h('button', '', h('span', '', r.name), h('b', '', key === 'stage' ? pct(r.m3) : pct(r.growth))); b.type = 'button'; if (key === 'stage' && r.changed) { b.classList.add('ei-moved'); b.title = `Was “${r.stage_before.toLowerCase()}” last month`; } b.addEventListener('click', () => show('s-' + r.sector, true)); return h('li', '', b); })));
    c.dataset.tone = tones[s]; return c; }));
};
dash.draw('stages', (el) => columns(el, ['Turning up', 'Rising', 'Hot', 'Turning down', 'Falling'], 'stage', stageTone, {'Turning up': 'Just back above trend, and the trend still points down.', Rising: 'Above a rising trend.', Hot: 'Rising, and unusually far above its three-year average.', 'Turning down': 'Slipped below a trend that was rising.', Falling: 'Below a falling trend.'}));
dash.draw('bizstages', (el) => columns(el, ['Recovering', 'Improving', 'Steady', 'Peak profits', 'Weakening', 'Depressed'], 'business', bizTone, {Recovering: 'Margins low, sales trend improving.', Improving: 'Growth speeding up, margins rising.', Steady: 'No clear change.', 'Peak profits': 'Margins near the top of their own range.', Weakening: 'Growth slowing, margins falling.', Depressed: 'Margins near the bottom of their range.'}));
body('record', 'stage_record', (rows) => rows.map((r) => tr(r.id, [[r.stage], [r.kind === 'price' ? 'Share prices' : 'Business results'], [r.beat + '%', 'r'], [(r.beat_early ?? '—') + '%', 'r'], [(r.beat_late ?? '—') + '%', 'r'], [pct(r.typical, 1), 'r'], [r.bad + '%', 'r'], [d3.format(',')(r.cases), 'r']])), 8);

// Which sectors are gaining on the market, and which are losing ground
const rot = {pick: null};
dash.draw('rotation', (el) => {
  const rows = ready(el, 'rotation'); if (!rows) return; el.replaceChildren();
  const W = Math.max(280, el.clientWidth), H = Math.min(520, Math.max(340, W * .55)), m = {t: 12, r: 12, b: 30, l: 40}, by = d3.groups(rows, (r) => r.id), max = (k) => d3.max(rows, (r) => Math.abs(r[k])) * 1.12;
  const x = d3.scaleLinear([-max('strength'), max('strength')], [m.l, W - m.r]), y = d3.scaleLinear([-max('momentum'), max('momentum')], [H - m.b, m.t]);
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', 'Sectors by strength against the market and whether that strength is growing. ' + by.map(([, d]) => d.at(-1)).map((d) => `${d.name}: ${d.strength > 0 ? 'ahead' : 'behind'}, ${d.momentum > 0 ? 'gaining' : 'fading'}`).join('. '));
  for (const [t, sx, sy, a] of [['Behind but gaining', m.l + 8, m.t + 14, 'start'], ['Leading and gaining', W - m.r - 8, m.t + 14, 'end'], ['Behind and fading', m.l + 8, H - m.b - 8, 'start'], ['Leading but fading', W - m.r - 8, H - m.b - 8, 'end']]) svg.append('text').attr('class', 'ei-quadname').attr('x', sx).attr('y', sy).attr('text-anchor', a).text(t);
  svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--cds-chart-reference)'); svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-reference)');
  svg.append('text').attr('x', (m.l + W - m.r) / 2).attr('y', H - 8).attr('text-anchor', 'middle').text(W < 560 ? 'behind the market  ←  →  ahead' : 'Behind the market  ←  strength against its ten-month average  →  ahead of the market');
  svg.append('text').attr('transform', `translate(14,${(H - m.b) / 2}) rotate(-90)`).attr('text-anchor', 'middle').text('fading  ←  →  gaining');
  const tip = tipFor(el), g = svg.append('g').selectAll('g').data(by).join('g').attr('class', 'ei-rot').style('cursor', 'pointer');
  g.append('path').attr('d', ([, d]) => d3.line((q) => x(q.strength), (q) => y(q.momentum)).curve(d3.curveCatmullRom.alpha(1))(d)).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 1.5).style('opacity', .35);
  g.append('circle').attr('cx', ([, d]) => x(d.at(-1).strength)).attr('cy', ([, d]) => y(d.at(-1).momentum)).attr('r', 6).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').style('stroke-width', 2);
  const placed = [], labels = g.append('text').attr('class', 'ei-rotname').text(([, d]) => d[0].name);
  labels.each(function ([, d]) { const w = this.getComputedTextLength() || 80, px = x(d.at(-1).strength), py = y(d.at(-1).momentum); let best = null; for (const [dx, dy] of [[10, 4], [-10 - w, 4], [-w / 2, -12], [-w / 2, 20], [10, -10], [10, 18], [-10 - w, -10], [-10 - w, 18]]) { const b = {x0: px + dx, x1: px + dx + w, y0: py + dy - 11, y1: py + dy + 3}; if (b.x0 < m.l || b.x1 > W - 2 || b.y0 < 2) continue; const bad = placed.reduce((s, q) => s + Math.max(0, Math.min(b.x1, q.x1) - Math.max(b.x0, q.x0)) * Math.max(0, Math.min(b.y1, q.y1) - Math.max(b.y0, q.y0)), 0) + by.reduce((s, [, e]) => { const cx = x(e.at(-1).strength), cy = y(e.at(-1).momentum); return s + (cx > b.x0 - 6 && cx < b.x1 + 6 && cy > b.y0 - 4 && cy < b.y1 + 4 ? 60 : 0); }, 0); if (!best || bad < best.bad) best = {...b, bad}; if (!bad) break; } if (best) { placed.push(best); d3.select(this).attr('x', best.x0).attr('y', best.y1 - 3); } });
  halo(labels);
  g.on('pointerenter pointerdown', function (ev, [, d]) { const q = d.at(-1); g.style('opacity', (e) => e[0] === q.id ? 1 : .3); d3.select(this).select('path').style('opacity', 1).style('stroke-width', 2.5); tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').text(q.name); tip.append('div').text(`${signed(q.strength)}% against its usual ratio to the market`); tip.append('div').text(`${signed(q.momentum)} points in the past three months`); place(tip, W, x(q.strength), Math.max(0, y(q.momentum) - 70)); })
    .on('pointerleave', () => { g.style('opacity', 1).select('path').style('opacity', .35).style('stroke-width', 1.5); tip.attr('hidden', ''); }).on('click', (ev, [id]) => show('s-' + id, true));
});

// Options, forecasts
body('options', 'options', (rows) => rows.map((r) => tr(r.id, [[r.name], ['±' + fmt(r.month_move, '%', 1), 'r'], [fmt(r.implied, '%', 0), 'r'], [r.actual_3m === null ? '—' : fmt(r.actual_3m, '%', 0), 'r'], [fmt(r.month_ago, '%', 0), 'r'], [String(r.rank), 'r'], [r.view]])), 7);
body('forecasts', 'forecasts', (rows) => rows.map((r) => tr(r.id, [[r.what], ...['latest', 'economists', 'fed', 'market'].map((k) => [r[k] === null ? '—' : fmt(r[k], '%', ['funds', 'ten', 'cpi10'].includes(r.id) ? 2 : 1), 'r'])])), 5);

// Calendar
const typeWord = {earnings: 'Results', dividend: 'Dividend', fda: 'FDA', trial: 'Trial data', investor: 'Investor event', product: 'Product', policy: 'Policy', economy: 'Economy', other: 'Other'};
const calPick = {now: 'all'};
const evRow = (e, sector) => { const t = h('li', 'ei-event', h('time', '', h('b', '', dayOf(e.date, '%b %-d')), h('small', '', e.exact ? dayOf(e.date, '%a') : 'expected')), h('div', '', h('p', '', h('span', 'ei-type', typeWord[e.type] || e.type), h('strong', '', e.title)), e.detail ? h('p', 'ei-muted', e.detail) : null, h('p', 'ei-evfoot', e.options_move ? h('span', 'ei-move', `Options imply ±${fmt(e.options_move, '%', 1)}`) : null, sector && document.getElementById('s-' + e.sector) ? goTo('s-' + e.sector, names[e.sector] || 'Sector') : null, src(e.url)))); t.dataset.type = e.type; return t; };
dash.draw('events', (el) => {
  const all = ready(el, 'events'), sc = dash.data('sectors').data; if (!all) return; sc.forEach((s) => { names[s.id] = s.name; });
  const {scope} = el.dataset, pick = calPick.now, today = new Date(find('risk', 'id', 'now')?.built || all[0]?.date), wk = d3.utcMonday(today);
  if (scope !== 'all') { const mine = all.filter((e) => e.sector === scope).slice(0, 14); return el.replaceChildren(mine.length ? h('ul', 'ei-events', ...mine.map((e) => evRow(e))) : h('p', 'ei-hint', 'Nothing scheduled yet.')); }
  const rows = all.filter((e) => pick === 'all' || (pick === 'medicine' ? ['fda', 'trial'].includes(e.type) : pick === 'other' ? ['investor', 'product', 'policy', 'other'].includes(e.type) : e.type === pick));
  const label = (d) => { const n = d3.utcWeek.count(wk, d3.utcMonday(d)); return n <= 0 ? 'This week' : n === 1 ? 'Next week' : 'Week of ' + dayOf(d3.utcMonday(d).toISOString()); };
  const groups = d3.groups(rows, (e) => { const d = new Date(e.date); return d3.utcDay.count(today, d) < 60 ? label(d) : d3.utcFormat('%B %Y')(d); });
  el.replaceChildren(...(rows.length ? groups.flatMap(([g, es]) => [h('h3', 'ei-week', g), h('ul', 'ei-events', ...es.map((e) => evRow(e, true)))]) : [h('p', 'ei-hint', 'Nothing of this kind is scheduled yet.')]));
});
$('[data-cal]').forEach((b) => b.addEventListener('click', () => { calPick.now = b.dataset.cal; $('[data-cal]').forEach((c) => c.setAttribute('aria-pressed', c === b)); dash.draw('events'); }));

// A sector's page
const list = (items) => h('ul', 'ei-points', ...J(items).map((x) => h('li', '', x.text, ' ', src(x.url))));
const spark = (vals) => { const v = J(vals), W = 74, H = 26, max = Math.max(8, ...v.map((q) => Math.min(150, Math.abs(q ?? 0)))), bw = W / v.length, neg = v.some((q) => q < 0), zero = neg ? H * .62 : H - 1; const s = d3.create('svg').attr('width', W).attr('height', H).attr('role', 'img').attr('aria-label', 'Sales growth in the last five quarters: ' + v.map((q) => q === null ? 'not available' : Math.round(q) + '%').join(', '));
  s.selectAll('rect').data(v).join('rect').attr('x', (q, i) => i * bw + 1).attr('width', bw - 3).attr('y', (q) => q >= 0 ? zero - Math.max(1, Math.min(150, q) / max * (zero - 1)) : zero).attr('height', (q) => q === null ? 0 : Math.max(1, Math.min(150, Math.abs(q)) / max * (q >= 0 ? zero - 1 : H - zero - 1))).attr('rx', 1).style('fill', (q) => q < 0 ? 'var(--color-bad)' : dash.colors[0]); return s.node(); };
const later2 = [];
const industryCard = (r) => {
  const c = h('article', 'ei-card', h('div', 'ei-top', h('h3', '', r.name)), h('div', 'ei-dials', h('div', '', h('small', '', 'Shares'), pill(r.stage, stageTone)), r.business ? h('div', '', h('small', '', 'Business'), pill(r.business, bizTone)) : null, r.view ? h('div', '', h('small', '', 'Claude’s view'), h('span', 'ei-view', r.view[0].toUpperCase() + r.view.slice(1))) : null));
  c.id = 'ind-' + r.id.toLowerCase().replace(/[^a-z]+/g, '-');
  c.append(strip([['3 months', pct(r.m3), r.m3 < -10 ? 'Red' : r.m3 > 10 ? 'Green' : ''], ['12 months', pct(r.m12)], ['From high', pct(r.off_high), r.off_high <= -25 ? 'Red' : ''], ...(r.growth !== null ? [['Sales growth', pct(r.growth)], ['Profit margin', fmt(r.margin, '%', 0)], ['Margin vs own past', r.margin_rank === null ? '—' : r.margin_rank + ' / 100', r.margin_rank >= 85 ? 'Amber' : r.margin_rank <= 15 ? 'Red' : '']] : [])], 'six'));
  if (r.why) c.append(h('p', 'ei-gap', r.why, ' ', src(r.url)));
  const ch = h('div', 'ei-chart'); c.append(h('p', 'ei-def ei-gap', r.own_index ? 'Industry share index' : 'Closest share index available (it covers a wider group)'), ch); later2.push(() => plot(ch, {id: 'x_' + r.id, s: 'x_' + r.id, name: r.name + ' share index', dec: 0, freq: 'D'}));
  if (r.growth !== null) { const g = h('div', 'ei-chart ei-short'); c.append(h('p', 'ei-def', 'Sales growth of its leading companies, % on a year earlier'), g); later2.push(() => plot(g, {id: 'g_' + r.id, s: 'g_' + r.id, name: r.name + ' sales growth', unit: '%', dec: 0, freq: 'Q', type: 'bar', ref: 0})); }
  return c;
};
const companyRow = (r) => { const bar = h('span', 'ei-range2'), dot = h('i'); if (r.margin_rank !== null) { dot.style.left = r.margin_rank + '%'; bar.append(dot); } bar.setAttribute('role', 'img'); bar.setAttribute('aria-label', r.margin_rank === null ? 'Not enough history' : `Margin is higher than ${r.margin_rank}% of its own past`);
  return h('article', 'ei-co', h('div', 'ei-cohead', h('div', 'ei-coname', h('strong', '', r.name), h('small', '', `${r.id} · ${r.industry}`)), h('div', '', h('small', '', 'Sales growth'), h('b', '', pct(r.growth)), spark(r.trend)), h('div', '', h('small', '', `${r.margin_basis} margin`), h('b', '', fmt(r.margin, '%', 0)), bar), h('div', '', h('small', '', 'Business'), pill(r.business, bizTone)), h('div', '', h('small', '', 'Next results'), h('b', '', r.next_report ? dayOf(r.next_report) : '—'), h('small', '', r.next_exact ? 'confirmed' : 'expected'))),
    h('p', '', r.line || '', ' ', src(r.url), r.late ? h('span', 'ei-muted', ` Figures are for the quarter to ${dayOf(r.quarter_end, '%b %Y')}; newer ones aren’t in the SEC’s data feed yet.`) : null)); };
dash.draw('sectorhead', (el) => {
  const id = el.dataset.key, s = find('sectors', 'id', id), n = find('notes', 'id', id); if (!s) return;
  el.replaceChildren(h('p', 'ei-q', s.name), h('h2', 'ei-lead', n?.headline || s.name),
    strip([['Shares', pill(s.stage, stageTone)], ['Business', pill(s.business, bizTone)], ['3 months', pct(s.m3)], ['12 months', pct(s.m12)], ['Sales growth', pct(s.growth)], ['Margin vs own past', s.margin_rank === null ? '—' : s.margin_rank + ' / 100']], 'hero'),
    n ? h('div', 'ei-read', h('p', 'ei-cap ei-by', 'Claude’s read · ' + written(n.written)), h('p', '', n.read)) : null);
});
dash.draw('sector', (el) => {
  const id = el.dataset.key, s = find('sectors', 'id', id), n = find('notes', 'id', id), inds = ready(el, 'industries'), cos = dash.data('companies').data; if (!s || !inds) return;
  later2.length = 0; const secs = J(n?.sources);
  el.replaceChildren(
    ...(n ? [h('h2', '', 'What the businesses have been doing'), h('p', 'ei-p', n.doing), h('div', 'ei-winds', h('section', 'ei-tail', h('h3', '', 'Helping'), list(n.tailwinds)), h('section', 'ei-head', h('h3', '', 'Hurting'), list(n.headwinds))), h('h2', '', 'What to watch'), list(n.watch)] : []),
    h('h2', '', 'Where each industry is in its cycle'), h('div', 'ei-grid ei-wide', ...inds.filter((r) => r.sector === id).map(industryCard)),
    h('h2', '', 'Leading companies'), h('p', 'ei-p', 'The five small bars are sales growth over the last five quarters. The marker shows where today’s profit margin sits between the lowest and highest of the company’s past ten years or so.'), h('div', 'ei-cos', ...cos.filter((r) => r.sector === id).map(companyRow)),
    secs.length ? (() => { const d = h('details', 'ei-det', h('summary', '', `Sources for this page (${secs.length})`), h('ol', 'ei-srcs', ...secs.map((q) => h('li', '', src(q.url, q.title) || q.title, q.date ? ` (${q.date})` : '')))); return d; })() : null);
  later2.forEach((f) => f());
});
