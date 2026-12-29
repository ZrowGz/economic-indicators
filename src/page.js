dash.loader('history', {description: 'Turns the compact file into one row per reading: series, date, value.', fn: ({answer}) => {
  const rows = [], iso = (m) => Math.floor(m / 12) + '-' + String(m % 12 + 1).padStart(2, '0') + '-01';
  for (const h of answer.series) {
    let day = h.t0;
    h.v.forEach((v, i) => {
      if (h.dt && i) day += h.dt[i - 1];
      if (v !== null) rows.push({s: h.s, d: h.dt ? new Date(day * 864e5).toISOString().slice(0, 10) : iso(h.m0 + i * h.step), v});
    });
  }
  return {data: rows, columns: ['s', 'd', 'v'], meta: answer.meta};
}});
dash.calc('colors', {inputs: ['drivers'], title: 'Indicators by color', description: 'How many risk indicators are red, amber and green, and how much of the total weight each color holds.',
  fn: (drivers) => ['All', 'Red', 'Amber', 'Green'].map((color) => { const d = drivers.filter((r) => color === 'All' || r.color === color); return {color, n: d.length, weight: Math.round(d.reduce((t, r) => t + r.weight, 0))}; })});
dash.calc('families', {inputs: ['drivers'], title: 'Weight by group', description: 'The weights of the risk indicators added up by group, and what each group adds to the score now.',
  fn: (drivers) => [...new Set(drivers.map((r) => r.family))].map((family) => { const d = drivers.filter((r) => r.family === family), sum = (k) => Math.round(d.reduce((t, r) => t + r[k], 0) * 10) / 10; return {family, n: d.length, weight: sum('weight'), points: sum('points')}; })});
dash.calc('stages', {inputs: ['models'], title: 'Models by stage', description: 'How many recession models are signaling in each stage.',
  fn: (models) => [...new Set(models.map((r) => r.stage))].map((stage) => { const d = models.filter((r) => r.stage === stage); return {stage, n: d.length, on: d.filter((r) => r.state === 'Signal').length}; })});
dash.calc('signals', {inputs: ['latest'], title: 'Signals by area', description: 'How many indicators in each area read Calm, Watch or Stress.',
  fn: (latest) => {
    const count = (group, rows) => ({group, calm: rows.filter((r) => r.signal === 'Calm').length, watch: rows.filter((r) => r.signal === 'Watch').length, stress: rows.filter((r) => r.signal === 'Stress').length});
    return [count('All', latest), ...[...new Set(latest.map((r) => r.group))].map((g) => count(g, latest.filter((r) => r.group === g)))];
  }});
const $ = (q) => document.querySelectorAll('.ei ' + q);
const find = (src, key, val) => { const d = dash.data(src); return d.status === 'ok' ? d.data.find((r) => r[key] === val) : null; };
const fmt = (v, unit, dec) => {
  if (v === null || v === undefined || v === '') return '—';
  const s = Math.abs(unit === 'k' ? v / 1000 : +v).toLocaleString('en-US', {minimumFractionDigits: dec, maximumFractionDigits: dec});
  const sign = +v < 0 ? '-' : unit === 'mo' && +v > 0 ? '+' : '';
  return sign + (unit[0] === '$' ? '$' : '') + s + (unit === '%' ? '%' : unit === 'k' ? 'k' : unit === '$B' ? 'B' : unit === '' || unit[0] === '$' ? '' : ' ' + unit);
};
const day = d3.utcFormat('%b %-d, %Y'), mon = d3.utcFormat('%b %Y');
const when = (t, f) => { t = new Date(t); return f === 'Q' ? 'Q' + (Math.floor(t.getUTCMonth() / 3) + 1) + ' ' + t.getUTCFullYear() : f === 'M' ? mon(t) : day(t); };
const put = (name, get) => dash.draw(name, (el) => { el.textContent = get(el.dataset) ?? '—'; });
const row = (d) => find('latest', 'id', d.id);
put('num', (d) => { const r = row(d); return r && fmt(r[d.f], r.unit, r.decimals); });
put('cell', (d) => { const [key, val] = d.where.split(/=(.*)/s), f = d.field, r = find(d.source, key, val); return r && (d.u === undefined ? r[f] : fmt(r[f], d.u, +(d.dec || 0))); });      // which table, row and column come from the same attributes that tell readers where a number is from
put('txt', (d) => row(d)?.[d.f]);
put('asof', (d) => { const r = row(d); return r && when(r.as_of, r.freq); });
put('cnt', (d) => find('signals', 'group', d.g)?.[d.f]);
put('wnum', (d) => { const r = find('world', 'economy', d.e); return r && fmt(r[d.f], '%', 1); });
put('fp', (d) => { const r = find('fedproj', 'horizon', d.h); return r && fmt(r.median, '%', 1); });
dash.draw('chip', (el) => { const r = row(el.dataset); el.textContent = r ? r.signal : '—'; if (r) el.dataset.k = r.signal; });

const body = (name, src, make, cols) => dash.draw(name, (el) => {
  const d = dash.data(src);
  if (d.status === 'ok') return el.replaceChildren(...make(d.data));
  const tr = document.createElement('tr'), td = tr.insertCell(); td.colSpan = cols;
  td.textContent = d.status === 'error' ? 'This table could not be loaded.' : '';
  el.replaceChildren(tr);
});
const tr = (key, cells) => {
  const t = document.createElement('tr'); if (key) t.dataset.key = encodeURIComponent(key);
  cells.forEach(([text, cls], i) => { const c = document.createElement(i ? 'td' : 'th'); if (!i) c.scope = 'row';
    if (cls === 'dot') { const s = document.createElement('span'); s.className = 'ei-chip'; s.dataset.k = {Red: 'Stress', Amber: 'Watch', Green: 'Calm'}[tags[text] || text]; s.textContent = text; c.append(s); }
    else if (cls === 'chip') { const s = document.createElement('span'); s.className = 'ei-chip'; s.dataset.k = text; s.textContent = text; c.append(s); }
    else { c.textContent = text; if (cls) c.className = cls; } t.append(c); });
  return t;
};
const tags = {Worse: 'Red', Better: 'Green', Same: 'Amber'};
const num = (r, k) => [fmt(r[k], r.unit, r.decimals), 'r'];
const signed = (v, dec = 1) => (v > 0 ? '+' : '') + fmt(v, '', dec);
const grouped = (rows, cols, make) => [...d3.group(rows, (r) => r.group)].flatMap(([g, rs]) => {
  const h = document.createElement('tr'); h.className = 'ei-gr'; const c = h.insertCell(); c.colSpan = cols; c.textContent = g;
  return [h, ...rs.map(make)];
});
body('all', 'latest', (rows) => grouped(rows, 7, (r) => { const f = (k) => [fmt(r[k], r.unit, r.decimals), 'r'];
  return tr(r.id, [[r.indicator], [r.signal, 'chip'], f('latest'), f('previous'), f('year_ago'), [String(r.pct_rank), 'r'], [when(r.as_of, r.freq)]]); }), 7);
body('rules', 'latest', (rows) => grouped(rows, 3, (r) => tr(r.id, [[r.indicator], [r.calm_if], [r.stress_if]])), 3);
body('cal', 'calendar', (rows) => rows.map((r) => tr(r.event, [[day(new Date(r.date))], [r.event], [r.why]])), 3);
const worldCols = [...document.querySelectorAll('#h-econ ~ .ei-scroll th[data-field]')].map((t) => t.dataset.field).filter((k) => k !== 'economy');
body('world', 'world', (rows) => rows.map((r) => tr(r.economy, [[r.economy], ...worldCols.map((k) => [fmt(r[k], '%', 1), 'r'])])), 6);

body('moves', 'drivers', (rows) => { const d = rows.filter((r) => r.move !== 'Same').sort((a, b) => Math.abs(b.points_change) - Math.abs(a.points_change)).slice(0, 7);
  return d.length ? d.map((r) => tr(r.id, [[r.indicator], num(r, 'month_ago'), num(r, 'reading'), [signed(r.points_change), 'r'], [r.move, 'dot']])) : [tr('', [['Nothing moved the score by 0.1 or more.']])]; }, 5);
body('trip', 'drivers', (rows) => rows.filter((r) => r.next_color && r.weight >= 1.5).sort((a, b) => a.gap - b.gap).slice(0, 7)
  .map((r) => tr(r.id, [[r.indicator], num(r, 'reading'), [r.next_color + ' at ' + fmt(r.next_color === 'Red' ? r.red_at : r.amber_at, r.unit, r.decimals)], [signed(r.if_red), 'r']])), 4);
body('bands', 'bands', (rows) => rows.map((r) => { const t = tr(r.level, [[r.level], [r.low + (r.high === 100 ? '+' : '–' + (r.high - 1))], [r.share + '%', 'r'], [r.within_6m + '%', 'r'], [r.within_12m + '%', 'r']]); if (find('risk', 'id', 'now')?.level === r.level) t.className = 'ei-cur'; return t; }), 5);
let mix = '60 / 40';
body('rulebook', 'rules', (rows) => rows.filter((r) => r.mix === mix && ['Hold', 'Cut half', 'Cut all'].includes(r.rule)).map((r) => tr(r.id, [[{Hold: 'Do nothing', 'Cut half': 'Cut stocks by half', 'Cut all': 'Sell all stocks'}[r.rule]], [r.defensive + '%', 'r'], [fmt(r.cagr, '%', 1), 'r'], [fmt(r.swing, '%', 1), 'r'], [fmt(r.worst, '%', 0), 'r'], [fmt(r.per_risk, '', 2), 'r'], [String(r.turns), 'r']])), 7);
body('falls', 'falls', (rows) => rows.map((r) => tr(r.peak, [[mon(new Date(r.peak))], [mon(new Date(r.low))], [r.recession], ...['hold', 'half', 'all'].map((k) => [r[k] + '%', 'r'])])), 6);
body('gdpparts', 'gdpparts', (rows) => rows.map((r) => tr(r.part, [[r.part], ...[0, 1, 2, 3, 4].map((j) => { const v = r['q' + j], total = r.part === 'GDP growth'; return [total ? fmt(v, '%', 1) : signed(v, 2), v < 0 ? 'r ei-down' : 'r']; })])), 6);

// Charts
// The chart period belongs to each group of charts, not to the page: a group is a grid of cards, one card, or whatever a drawing marks with data-pkey (groups with the same key move together and remember the choice).
const PERIODS = [[1, '1Y'], [3, '3Y'], [10, '10Y'], [25, '25Y'], [99, 'All']], periodMem = {};
const periodBar = (scope, label = 'Charts show') => { const bar = document.createElement('div'), tag = document.createElement('span'), set = document.createElement('div'); bar.className = 'ei-mix ei-period'; tag.textContent = label; set.className = 'ei-range'; set.setAttribute('role', 'group'); set.setAttribute('aria-label', 'Chart period');
  const paint = () => set.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.y === +scope.dataset.period));
  for (const [y, name] of PERIODS) { const b = document.createElement('button'); b.type = 'button'; b.dataset.y = y; b.textContent = name; set.append(b);
    b.addEventListener('click', () => { const key = scope.dataset.pkey; if (key) periodMem[key] = y;
      for (const s of key ? document.querySelectorAll(`.ei [data-pkey="${key}"]`) : [scope]) { s.dataset.period = y; s._paint?.(); s.querySelectorAll('.ei-chart').forEach((c) => { if (c._o && !c.classList.contains('ei-mini')) plot(c, c._o); }); } }); }
  scope._bar = bar; scope._paint = paint; bar.append(tag, set); return bar; };
const periodGrid = (key, grid, label) => { grid.dataset.pkey = key; return [periodBar(grid, label), grid]; };
const periodOf = (el) => { let s = el.closest('[data-period],[data-pkey]');
  if (!s) s = el.dataset.draw === 'chart' ? el.closest('.ei-grid') || el.closest('.ei-card') || el.parentElement : el.closest('[data-draw]') || el.parentElement;
  if (!s._bar) { const bar = periodBar(s), lead = el.previousElementSibling?.classList.contains('ei-lg') ? el.previousElementSibling : el; if (s.matches('.ei-card') || s === el.parentElement) lead.before(bar); else s.before(bar); }
  if (!s.dataset.period) s.dataset.period = (s.dataset.pkey && periodMem[s.dataset.pkey]) || (s.closest('.ei-page')?.hasAttribute('data-long') ? 99 : 3);      // long-history pages start on everything, the rest on three years
  s._paint(); return +s.dataset.period; };
let from = null, byS = null;
const series = (rows) => { if (rows !== from) { from = rows; byS = d3.group(rows.map((r) => ({s: r.s, t: new Date(r.d), v: +r.v})), (r) => r.s); } return byS; };
const names = {g_us: 'US', g_uk: 'UK', g_ca: 'Canada', g_de: 'Germany', g_jp: 'Japan', eq_hold: 'Hold', eq_half: 'Cut half', eq_all: 'Cut all', gdp_actual: 'Official', gdp_implied: 'Implied'};
const kinds = {early: 'var(--color-ok)', late: 'var(--color-warn)', false: 'var(--color-bad)', open: 'var(--color-fg)'};
const words = {early: 'Before a recession', late: 'After it began', false: 'False alarm', open: 'On now'};
const halo = (t) => t.style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 3);
const tipFor = (el) => d3.select(el).append('div').attr('class', 'ei-tip').attr('hidden', '');
const place = (tip, W, px, top) => { const w = tip.node().offsetWidth; tip.style('left', Math.max(0, Math.min(W - w, px > W / 2 ? px - w - 10 : px + 10)) + 'px').style('top', (top || 0) + 'px'); };
const shade = (svg, rec, x, start, l, top, h) => svg.append('g').selectAll('rect').data(rec.filter((d) => d.v && d3.utcMonth.offset(d.t, 1) > start)).join('rect').attr('x', (d) => Math.max(l, x(d.t))).attr('width', (d) => x(d3.utcMonth.offset(d.t, 1)) - Math.max(l, x(d.t)) + .5)
  .attr('y', top).attr('height', h).style('fill', 'var(--cds-chart-axis)').style('opacity', .28);

function plot(el, o) {
  const h = dash.data('history'), mini = el.classList.contains('ei-mini');
  if (h.status !== 'ok') { el.textContent = h.status === 'error' ? 'This chart could not be loaded.' : ''; return; }
  const all = series(h.data), info = o.name ? {indicator: o.name, unit: o.unit || '', decimals: +o.dec || 0, freq: o.freq || (o.id === 'm_weekly' ? 'D' : 'M')} : row(o) || {unit: '%', decimals: 1, freq: 'M', indicator: '10-year government yields'};
  const keys = o.s.split(','), end = d3.max([...all.values()], (p) => p.at(-1).t), own = d3.min(keys, (k) => all.get(k)?.[0].t);
  el._o = o; let start = d3.utcYear.offset(end, -(mini ? 3 : periodOf(el))); if (own && start < own) start = own;
  const lines = keys.map((k, i) => ({k, i, pts: (all.get(k) || []).filter((d) => d.t >= start)})).filter((l) => l.pts.length);
  el.replaceChildren(); if (!lines.length) return;
  const lane = o.lane ? 16 : 0, tall = el.classList.contains('ei-tall'), W = Math.max(120, el.clientWidth), H = mini ? 44 : (tall ? 240 : 150) + lane, bar = o.type === 'bar', num_ = (v) => v === undefined ? null : +v, ref = num_(o.ref);
  const refs = [[num_(o.amber), 'var(--color-warn)', 'Amber'], [num_(o.red), 'var(--color-bad)', 'Red']].filter((q) => q[0] !== null);
  const vals = lines.flatMap((l) => l.pts.map((d) => d.v)).sort(d3.ascending);
  let [lo, hi] = d3.extent(vals), cut = false;
  const a = d3.quantileSorted(vals, .02), b = d3.quantileSorted(vals, .98);
  if (!o.log && vals.length > 40 && hi - lo > 3 * (b - a) && b > a) { cut = true; lo = Math.max(lo, a - (b - a) * .3); hi = Math.min(hi, b + (b - a) * .3); }
  if (bar || o.levels) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  for (const v of [ref, ...refs.map((q) => q[0])]) if (v !== null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  if (lo === hi) { lo -= 1; hi += 1; }
  const m = mini ? {t: 4, r: 4, b: 4, l: 0} : {t: 10, r: o.levels ? 62 : 8, b: 22 + lane, l: 42};
  const y = o.log ? d3.scaleLog([lo * .95, hi * 1.05], [H - m.b, m.t]) : d3.scaleLinear([lo, hi], [H - m.b, m.t]); if (!mini && !o.log) y.nice(4);
  const x = d3.scaleUtc([start, d3.utcDay.offset(end, bar ? 20 : 0)], [m.l, W - m.r]);
  const L0 = lines[0].pts, f = (v) => fmt(v, info.unit, info.decimals);
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
    .attr('aria-label', `${info.indicator}, ${when(L0[0].t, 'M')} to ${when(L0.at(-1).t, 'M')}. Low ${f(d3.min(L0, (d) => d.v))}, high ${f(d3.max(L0, (d) => d.v))}, latest ${f(L0.at(-1).v)}.`);
  const id = 'c' + Math.random().toString(36).slice(2);
  svg.append('clipPath').attr('id', id).append('rect').attr('x', m.l).attr('y', m.t - 4).attr('width', W - m.l - m.r + 6).attr('height', H - m.t - m.b + 8);
  if (!mini) {
    shade(svg, all.get('rec') || [], x, start, m.l, m.t, H - m.t - m.b);
    const yt = o.log ? [1, 2, 5, 10, 20, 50, 100, 200, 500].filter((v) => v >= y.domain()[0] && v <= y.domain()[1] && (tall || [1, 10, 100].includes(v))) : y.ticks(tall ? 6 : 4);
    const tf = (v) => (o.log ? '$' + v : info.unit === 'k' ? (!v ? '0' : Math.abs(hi) >= 1e6 ? +(v / 1e6).toFixed(2) + 'M' : v / 1000 + 'k') : Math.abs(v) >= 1000 ? d3.format('.3~s')(v) : String(+v.toFixed(2))).replace('−', '-');
    const g = svg.append('g').selectAll('g').data(yt).join('g');
    g.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', (v) => y(v)).attr('y2', (v) => y(v)).style('stroke', 'var(--cds-chart-grid)');
    g.append('text').attr('x', m.l - 8).attr('y', (v) => y(v)).attr('dy', '.32em').attr('text-anchor', 'end').text(tf);
    const span = (end - start) / 31557600000, n = Math.max(2, Math.floor((W - m.l) / 55));
    const xt = span < 1.5 ? d3.utcMonth.every(3).range(start, end) : d3.utcYear.every([1, 2, 5, 10, 20].find((k) => span / k <= n) || 20).range(start, end);
    svg.append('g').selectAll('text').data(xt.filter((t) => x(t) > m.l + 12 && x(t) < W - 20)).join('text').attr('x', (t) => x(t)).attr('y', H - 5).attr('text-anchor', 'middle').text(span < 1.5 ? mon : d3.utcFormat('%Y'));
  }
  if (o.levels) {
    const lv = dash.data('bands').data.slice(1).filter((d) => d.low < y.domain()[1]), g = svg.append('g').selectAll('g').data(lv).join('g');
    g.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', (d) => y(d.low)).attr('y2', (d) => y(d.low)).style('stroke', (d, i) => `var(--lv${i + 2})`).style('stroke-width', 1.5);
    halo(g.append('text').attr('x', W - m.r + 6).attr('y', (d) => y(d.low)).attr('dy', '.32em').text((d) => d.level));
  }
  const area = svg.append('g').attr('clip-path', `url(#${id})`);
  if (bar) {
    const step = info.freq === 'Q' ? 3 : 1;
    area.selectAll('rect').data(L0).join('rect').attr('x', (d) => x(d.t) + .5).attr('width', (d) => Math.max(1, x(d3.utcMonth.offset(d.t, step)) - x(d.t) - (x(d3.utcMonth.offset(d.t, step)) - x(d.t) > 5 ? 2 : .5))).attr('rx', (d) => x(d3.utcMonth.offset(d.t, step)) - x(d.t) > 5 ? 1.5 : 0)
      .attr('y', (d) => y(Math.max(0, d.v))).attr('height', (d) => Math.max(1, Math.abs(y(d.v) - y(0)))).style('fill', dash.colors[0]);
  }
  for (const l of [...lines].reverse()) if (!bar || l.i)
    area.append('path').attr('d', d3.line((d) => x(d.t), (d) => y(d.v)).curve(o.step ? d3.curveStepAfter : d3.curveLinear)(l.pts)).style('fill', 'none').style('stroke', dash.colors[l.i]).style('stroke-width', l.pts.length > 400 && !tall ? 1.5 : 2).style('stroke-linejoin', 'round');
  const rule = (v, color, label) => {
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).style('stroke', color).style('stroke-width', 1.25);
    if (label) halo(svg.append('text').attr('x', m.l + 4).attr('y', y(v) + (y(v) > (H - lane) / 2 && y(v) < H - m.b - 14 ? 13 : -5)).text(label));
  };
  if (!mini && ref !== null) rule(ref, o.lane ? 'var(--color-bad)' : 'var(--cds-chart-reference)', o.reft);
  if (!mini) for (const q of refs) rule(...q);
  if (cut && !mini) halo(svg.append('text').attr('x', W - m.r).attr('y', m.t).attr('text-anchor', 'end').text('Extremes run off the scale'));
  if (o.lane) svg.append('g').selectAll('rect').data(dash.data('episodes').data.filter((e) => e.model === o.lane && new Date(e.end) > start)).join('rect').attr('x', (e) => Math.max(m.l, x(new Date(e.start)))).attr('width', (e) => Math.max(2.5, Math.min(W - m.r, x(new Date(e.end))) - Math.max(m.l, x(new Date(e.start)))))
    .attr('y', H - m.b + 5).attr('height', 8).attr('rx', 1).style('fill', (e) => kinds[e.kind]);
  // Pointer: nearest date on the first line, every line's value at that date
  const tip = tipFor(el), cur = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--cds-chart-axis)').style('display', 'none');
  const dots = svg.append('g').selectAll('circle').data(bar ? [] : lines).join('circle').attr('r', 4).style('fill', (l) => dash.colors[l.i]).style('stroke', 'var(--color-panel)').style('stroke-width', 2).style('display', 'none');
  const near = (pts, t) => pts[d3.bisector((d) => d.t).center(pts, t)];
  const off = () => { tip.attr('hidden', ''); cur.style('display', 'none'); dots.style('display', 'none'); };
  const labels = [...(el.closest('.ei-card')?.querySelectorAll('.ei-lg span') || [])].map((s) => s.textContent);
  svg.on('pointermove pointerdown', (e) => {
    const p = near(lines[0].pts, x.invert(d3.pointer(e, svg.node())[0] - (bar ? 4 : 0))), px = x(p.t);
    tip.attr('hidden', null).selectAll('*').remove();
    tip.append('div').text(when(p.t, info.freq));
    for (const l of lines) { const q = near(l.pts, p.t), r = tip.append('div');
      if (lines.length > 1) r.append('i').attr('class', 'ei-sw').style('background', dash.colors[l.i]);
      r.append('span').text((lines.length > 1 ? (names[l.k] || labels[l.i] || '') + ' ' : '') + f(q.v)); }
    cur.attr('x1', px).attr('x2', px).style('display', bar ? 'none' : null);
    dots.style('display', (l) => { const v = near(l.pts, p.t).v; return v < y.domain()[0] || v > y.domain()[1] ? 'none' : null; }).attr('cx', px).attr('cy', (l) => y(near(l.pts, p.t).v));
    place(tip, W, px);
  }).on('pointerleave', off);
}
dash.draw('chart', (el) => plot(el, el.dataset));

// Every model's signals on one time line
dash.draw('lanes', (el) => {
  const e = dash.data('episodes'), md = dash.data('models'), h = dash.data('history');
  if (e.status !== 'ok' || md.status !== 'ok' || h.status !== 'ok') { el.textContent = [e, md, h].some((q) => q.status === 'error') ? 'This chart could not be loaded.' : ''; return; }
  el.replaceChildren();
  const W = Math.max(240, el.clientWidth), narrow = W < 560, l = narrow ? 0 : 190, rowH = narrow ? 32 : 24, all = series(h.data), end = d3.max([...all.values()], (p) => p.at(-1).t), x = d3.scaleUtc([new Date('1967-07-01'), end], [l, W - 4]);
  const rows = md.data, gap = 10, yOf = (i) => 6 + i * rowH + (rows[i].stage_no - 1) * gap, H = yOf(rows.length - 1) + rowH + 26;
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', `Signals of ${rows.length} recession models since 1967, against recession dates.`);
  shade(svg, all.get('rec') || [], x, x.domain()[0], l, 0, H - 24);
  const g = svg.append('g').selectAll('g').data(rows).join('g').attr('transform', (d, i) => `translate(0,${yOf(i)})`), top = narrow ? 17 : 5;
  halo(g.append('text').attr('x', 0).attr('y', narrow ? 11 : 16).text((d) => d.model));
  g.append('line').attr('x1', l).attr('x2', W - 4).attr('y1', top + 6).attr('y2', top + 6).style('stroke', 'var(--cds-chart-grid)');
  const tip = tipFor(el);
  g.selectAll('rect').data((d) => e.data.filter((q) => q.model === d.id).map((q) => ({...q, name: d.model}))).join('rect').attr('x', (q) => x(new Date(q.start))).attr('width', (q) => Math.max(3, x(new Date(q.end)) - x(new Date(q.start)))).attr('y', top).attr('height', 12).attr('rx', 1.5).style('fill', (q) => kinds[q.kind])
    .on('pointerenter pointerdown', (ev, q) => { tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').text(q.name); tip.append('div').text(`${mon(new Date(q.start))} to ${mon(new Date(q.end))}`); tip.append('div').text(words[q.kind]); const [px, py] = d3.pointer(ev, svg.node()); place(tip, W, px, Math.max(0, py - 76)); })
    .on('pointerleave', () => tip.attr('hidden', ''));
  svg.append('g').selectAll('text').data(d3.utcYear.every(10).range(...x.domain())).join('text').attr('x', (t) => x(t)).attr('y', H - 5).attr('text-anchor', 'middle').text(d3.utcFormat('%Y'));
});

// Line charts whose x axis is not a date
const simple = (el, {rows, x, xt, xf, lines, band, y0, unit, dec, label}) => {
  el.replaceChildren();
  const W = Math.max(160, el.clientWidth), H = el.classList.contains('ei-tall') ? 240 : 170, m = {t: 10, r: 14, b: 24, l: 42}, vals = [...lines.flatMap((l) => rows.map((r) => r[l.k])), ...(band ? rows.flatMap((r) => band.map((k) => r[k])) : [])].filter((v) => v !== null);
  const y = d3.scaleLinear(y0 === undefined ? d3.extent(vals) : [y0, d3.max(vals)], [H - m.b, m.t]).nice(5), X = x.range([m.l, W - m.r]), at = (r) => X(r.x);
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', label);
  const g = svg.append('g').selectAll('g').data(y.ticks(5)).join('g');
  g.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y).attr('y2', y).style('stroke', 'var(--cds-chart-grid)');
  g.append('text').attr('x', m.l - 8).attr('y', y).attr('dy', '.32em').attr('text-anchor', 'end').text((v) => String(v).replace('−', '-'));
  svg.append('g').selectAll('text').data(xt(W)).join('text').attr('x', X).attr('y', H - 6).attr('text-anchor', 'middle').text(xf);
  if (band) svg.append('path').attr('d', d3.area(at, (r) => y(r[band[0]]), (r) => y(r[band[1]]))(rows)).style('fill', 'var(--cds-chart-axis)').style('opacity', .22);
  if (X.domain()[0] < 0) svg.append('line').attr('x1', X(0)).attr('x2', X(0)).attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--cds-chart-reference)');
  for (const l of [...lines].reverse()) svg.append('path').attr('d', d3.line(at, (r) => y(r[l.k])).defined((r) => r[l.k] !== null)(rows)).style('fill', 'none').style('stroke', l.color).style('stroke-width', l.w || 2);
  const tip = tipFor(el), cur = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--cds-chart-axis)').style('display', 'none');
  svg.on('pointermove pointerdown', (ev) => {
    const px0 = d3.pointer(ev, svg.node())[0], r = rows[d3.minIndex(rows, (q) => Math.abs(at(q) - px0))], px = at(r);
    tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').text(r.title);
    for (const l of lines) if (r[l.k] !== null) { const q = tip.append('div'); q.append('i').attr('class', 'ei-sw').style('background', l.color); q.append('span').text(`${l.name} ${fmt(r[l.k], unit, dec)}`); }
    if (band) tip.append('div').text(`Range ${fmt(r[band[0]], unit, dec)} to ${fmt(r[band[1]], unit, dec)}`);
    cur.attr('x1', px).attr('x2', px).style('display', null); place(tip, W, px);
  }).on('pointerleave', () => { tip.attr('hidden', ''); cur.style('display', 'none'); });
};
dash.draw('cycle', (el) => {
  const d = dash.data('cycle'); if (d.status !== 'ok') { el.textContent = d.status === 'error' ? 'This chart could not be loaded.' : ''; return; }
  const kind = el.dataset.kind, up = kind === 'expansion', rows = d.data.filter((r) => r.chart === kind).map((r) => ({...r, x: r.month, title: up ? `Month ${r.month}` : r.month < 0 ? `${-r.month} months before` : r.month ? `${r.month} months after` : 'Start of the recession'}));
  simple(el, {rows, x: d3.scaleLinear().domain(d3.extent(rows, (r) => r.x)), xt: () => d3.range(rows[0].x, rows.at(-1).x + 1, up ? 24 : 6), xf: (v) => (v > 0 && !up ? '+' : '') + v, band: ['low', 'high'], y0: 0, unit: '', dec: 0,
    lines: [{k: 'current', name: 'Now', color: dash.colors[0], w: 2.5}, {k: 'average', name: 'Average', color: 'var(--cds-chart-reference)', w: 1.5}], label: up ? 'This expansion against the range of earlier ones.' : 'The risk score before and after earlier recessions, against the past 24 months.'});
});
dash.draw('shape', (el) => {
  const d = dash.data('shape'); if (d.status !== 'ok') { el.textContent = d.status === 'error' ? 'This chart could not be loaded.' : ''; return; }
  const rows = d.data.map((r) => ({...r, x: r.maturity, title: r.maturity}));
  simple(el, {rows, x: d3.scalePoint().domain(rows.map((r) => r.x)), xt: (W) => rows.map((r) => r.x).filter((q, i) => W > 380 || i % 2 === 0), xf: (v) => v, unit: '%', dec: 2, lines: [{k: 'now', name: 'Now', color: dash.colors[0], w: 2.5}, {k: 'three_months', name: '3 months ago', color: dash.colors[1]}, {k: 'year', name: 'Year ago', color: dash.colors[2]}], label: 'Treasury yields by maturity now, three months ago and a year ago.'});
});

// The indicators behind the risk score, by color, each opening to its detail
const pickd = {ov: null, risk: 'All'}, open_ = new Set();
const el_ = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const weightBar = (weight, points, color, max) => { const b = el_('span', 'ei-wbar'); b.style.width = 100 * weight / max + '%'; const i = el_('b'); i.dataset.c = color; i.style.width = 100 * points / weight + '%'; b.append(i); return b; };
dash.draw('wbar', (el) => { const d = dash.data('families'), r = find('families', 'family', el.dataset.key); el.replaceChildren(); if (!r) return; const max = d3.max(d.data, (q) => q.weight); el.style.width = 100 * r.weight / max + '%'; const i = el_('b'); i.style.width = 100 * r.points / r.weight + '%'; i.style.background = dash.colors[0]; el.append(i); });
const detail = (r) => {
  const b = el_('div', 'ei-dbody'), f = (k) => fmt(r[k], r.unit, r.decimals);
  b.append(el_('p', '', r.about), el_('p', '', r.why));
  const s = el_('dl', 'ei-strip four');
  for (const [t, v, tone] of [['Now', f('reading'), r.color], ['3 months ago', f('three_months_ago')], ['Amber at', f('amber_at'), 'Amber'], ['Red at', f('red_at'), 'Red'], ['Before recessions', f('before_recessions')], ['In calm times', f('in_calm')], ['Weight', fmt(r.weight, '%', 1)], ['Track record', r.ranking + ' / 100']]) {
    const d = el_('div'); if (tone) d.dataset.tone = tone; d.append(el_('dt', '', t), el_('dd', '', v)); s.append(d); }
  const c = el_('div', 'ei-chart'), src = el_('p', 'ei-src');
  src.append(`Track record: how often a reading before a recession looked worse than a calm one (50 is a coin toss). Data to ${mon(new Date(r.as_of))}. `);
  if (r.fred_series) { src.append('FRED '); r.fred_series.split(' ').forEach((q) => { const a = el_('a', '', q); a.href = 'https://fred.stlouisfed.org/series/' + q; a.target = '_blank'; a.rel = 'noopener'; src.append(a, ' '); }); } else src.append('Philadelphia Fed, Survey of Professional Forecasters');
  b.dataset.pkey = 'drivers'; b.append(s, periodBar(b, 'Chart shows'), c, src);
  return [b, () => plot(c, {id: 'r_' + r.id, s: 'r_' + r.id, name: r.indicator, unit: r.unit, dec: r.decimals, amber: r.amber_at ?? undefined, red: r.red_at ?? undefined})];
};
dash.draw('drivers', (el) => {
  const d = dash.data('drivers'), scope = el.dataset.scope, color = pickd[scope];
  if (d.status !== 'ok') { el.textContent = d.status === 'error' ? 'This list could not be loaded.' : ''; return; }
  if (!color) return el.replaceChildren();
  const rows = d.data.filter((r) => color === 'All' || r.color === color), max = d3.max(d.data, (r) => r.weight);
  if (!rows.length) return el.replaceChildren(el_('p', 'ei-hint', `No indicator is ${color.toLowerCase()} right now.`));
  const later = [];
  el.replaceChildren(...rows.map((r) => {
    const box = el_('div', 'ei-drow'), key = scope + r.id, h = el_('button', 'ei-dhead'), n = el_('span', 'ei-dname', r.indicator), dot = el_('span', 'ei-dot'), pts = el_('span', 'num pts', fmt(r.points, '', 1) + ' / ' + fmt(r.weight, '', 1));
    h.type = 'button'; dot.dataset.c = r.color; dot.setAttribute('role', 'img'); dot.setAttribute('aria-label', r.color); n.append(el_('small', '', r.family)); pts.title = '';
    h.append(dot, n, el_('span', 'num', fmt(r.reading, r.unit, r.decimals)), weightBar(r.weight, r.points, r.color, max), pts, el_('i')); box.append(h);
    const show_ = (on) => { h.setAttribute('aria-expanded', on); box.querySelector('.ei-dbody')?.remove(); if (on) { const [b, go] = detail(r); box.append(b); if (box.isConnected) go(); else later.push(go); } };
    h.addEventListener('click', () => { const on = !open_.has(key); open_[on ? 'add' : 'delete'](key); show_(on); });
    show_(open_.has(key)); return box;
  }));
  later.forEach((go) => go());
});
$('.ei-color').forEach((b) => b.addEventListener('click', () => {
  const s = b.dataset.scope, c = b.dataset.color; pickd[s] = pickd[s] === c && s === 'ov' ? null : c;
  $('.ei-color').forEach((q) => { if (q.dataset.scope === s) q.setAttribute('aria-pressed', q.dataset.color === pickd[s]); }); dash.draw('drivers');
}));
$('[data-mix]').forEach((b) => b.addEventListener('click', () => { mix = b.dataset.mix; $('[data-mix]').forEach((c) => c.setAttribute('aria-pressed', c === b)); dash.draw('rulebook'); }));
// Headings in title case: small joining words stay lower unless first, last or after a colon; words that already have capitals inside (GDP, S&P) are left alone
const SMALL = new Set('a an the and but or nor for so yet of in on at to by as is are be vs per from with into than if'.split(' '));
const tc = (text) => { const w = String(text || '').split(' '); return w.map((word, i) => { const core = word.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g, ''), prev = w[i - 1] || '';
  if (i && i < w.length - 1 && SMALL.has(core.toLowerCase()) && !/[:.?!]$/.test(prev)) return word.toLowerCase() === word || core.length <= 4 ? word.replace(core, core.toLowerCase()) : word;
  if (/[A-Z]/.test(core.slice(1))) return word;
  return word.replace(/(^|[-\/(“"‘])([a-z])/g, (m, a, b, at) => (at && SMALL.has(word.slice(at + 1).replace(/[^A-Za-z].*$/, '').toLowerCase()) && a !== '(' && a !== '“') ? m : a + b.toUpperCase()); }).join(' '); };
const redraw = ['chart'];      // every drawing that depends on width: redone when a page is shown
// @@CORP@@
$('.ei-sw[data-i]').forEach((s) => { s.style.background = dash.colors[+s.dataset.i]; });

// Areas
const current = () => [...$('.ei-page')].find((p) => !p.hidden);
const show = (id, jump) => {
  if (![...$('.ei-page')].some((p) => p.id === id)) return;
  $('.ei-page').forEach((p) => { p.hidden = p.id !== id; });
  const sub = [...$('.ei-sub-tabs')].find((t) => [...t.children].some((b) => b.dataset.go === id)), sec = sub?.dataset.of || id;
  $('.ei-sub-tabs').forEach((t) => { t.hidden = t !== sub; });
  $('.ei-tab').forEach((b) => b.setAttribute('aria-pressed', b.dataset.section ? b.dataset.section === sec : b.dataset.go === id));
  redraw.forEach((n) => dash.draw(n));
  if (jump) { dash.setLink(id); document.querySelector('.ei')?.scrollIntoView({block: 'start'}); }
};
$('[data-go]').forEach((b) => b.addEventListener('click', () => show(b.dataset.go, true)));
if (location.hash) show(location.hash.slice(1));
// Folded sections (history, back-tests, method) are drawn when they are opened, since a closed one has no width
const drawIn = (d) => new Set([...d.querySelectorAll('[data-draw]')].map((el) => el.dataset.draw)).forEach((n) => dash.draw(n));
$('.ei-fold').forEach((d) => d.addEventListener('toggle', () => { if (d.open) drawIn(d); }));
let open = null;
window.addEventListener('beforeprint', () => { open ??= [...$('.ei-page')].find((p) => !p.hidden)?.id; $('.ei-page').forEach((p) => { p.hidden = false; }); $('.ei-fold').forEach((d) => { d.open = true; }); });
window.addEventListener('afterprint', () => { if (open) show(open); open = null; });
