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
  const sign = +v < 0 ? '-' : '';
  return sign + (unit[0] === '$' ? '$' : '') + s + (unit === '%' ? '%' : unit === 'k' ? 'k' : unit === 'pts' ? ' pts' : '');
};
const day = d3.utcFormat('%b %-d, %Y'), mon = d3.utcFormat('%b %Y');
const when = (t, f) => { t = new Date(t); return f === 'Q' ? 'Q' + (Math.floor(t.getUTCMonth() / 3) + 1) + ' ' + t.getUTCFullYear() : f === 'M' ? mon(t) : day(t); };
const put = (name, get) => dash.draw(name, (el) => { el.textContent = get(el.dataset) ?? '—'; });
const row = (d) => find('latest', 'id', d.id);
put('num', (d) => { const r = row(d); return r && fmt(r[d.f], r.unit, r.decimals); });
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
    if (cls === 'chip') { const s = document.createElement('span'); s.className = 'ei-chip'; s.dataset.k = text; s.textContent = text; c.append(s); }
    else { c.textContent = text; if (cls) c.className = cls; } t.append(c); });
  return t;
};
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

// Charts
let years = 3, from = null, byS = null;
const series = (rows) => { if (rows !== from) { from = rows; byS = d3.group(rows.map((r) => ({s: r.s, t: new Date(r.d), v: +r.v})), (r) => r.s); } return byS; };
const names = {g_us: 'US', g_uk: 'UK', g_ca: 'Canada', g_de: 'Germany', g_jp: 'Japan'};
dash.draw('chart', (el) => {
  const h = dash.data('history'), o = el.dataset, mini = el.classList.contains('ei-mini');
  if (h.status !== 'ok') { el.textContent = h.status === 'error' ? 'This chart could not be loaded.' : ''; return; }
  const all = series(h.data), info = row(o) || {unit: '%', decimals: 1, freq: 'M', indicator: '10-year government yields'};
  const end = d3.max([...all.values()], (p) => p.at(-1).t), first = new Date('2006-01-01');
  let start = d3.utcYear.offset(end, -years); if (start < first) start = first;
  const lines = o.s.split(',').map((k, i) => ({k, i, pts: (all.get(k) || []).filter((d) => d.t >= start)})).filter((l) => l.pts.length);
  el.replaceChildren(); if (!lines.length) return;
  const W = Math.max(120, el.clientWidth), H = mini ? 44 : 150, bar = o.type === 'bar', ref = o.ref === undefined ? null : +o.ref;
  const vals = lines.flatMap((l) => l.pts.map((d) => d.v)).sort(d3.ascending);
  let [lo, hi] = d3.extent(vals), cut = false;
  const a = d3.quantileSorted(vals, .02), b = d3.quantileSorted(vals, .98);
  if (vals.length > 40 && hi - lo > 3 * (b - a)) { cut = true; lo = Math.max(lo, a - (b - a) * .3); hi = Math.min(hi, b + (b - a) * .3); }
  if (bar) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  if (ref !== null) { lo = Math.min(lo, ref); hi = Math.max(hi, ref); }
  if (lo === hi) { lo -= 1; hi += 1; }
  const m = mini ? {t: 4, r: 4, b: 4, l: 0} : {t: 10, r: 8, b: 22, l: 40};
  const y = d3.scaleLinear([lo, hi], [H - m.b, m.t]); if (!mini) y.nice(4);
  const x = d3.scaleUtc([start, d3.utcDay.offset(end, bar ? 20 : 0)], [m.l, W - m.r]);
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
    .attr('aria-label', `${info.indicator}, ${when(lines[0].pts[0].t, 'M')} to ${when(lines[0].pts.at(-1).t, 'M')}. ` + `Low ${fmt(d3.min(lines[0].pts, (d) => d.v), info.unit, info.decimals)}, high ${fmt(d3.max(lines[0].pts, (d) => d.v), info.unit, info.decimals)}, latest ${fmt(lines[0].pts.at(-1).v, info.unit, info.decimals)}.`);
  const id = 'c' + Math.random().toString(36).slice(2);
  svg.append('clipPath').attr('id', id).append('rect').attr('x', m.l).attr('y', m.t - 4).attr('width', W - m.l - m.r + 6).attr('height', H - m.t - m.b + 8);
  if (!mini) {
    const rec = (all.get('rec') || []).filter((d) => d.v && d3.utcMonth.offset(d.t, 1) > start);
    svg.append('g').selectAll('rect').data(rec).join('rect').attr('x', (d) => Math.max(m.l, x(d.t))).attr('width', (d) => x(d3.utcMonth.offset(d.t, 1)) - Math.max(m.l, x(d.t)) + .5)
      .attr('y', m.t).attr('height', H - m.t - m.b).style('fill', 'var(--cds-chart-grid)').style('opacity', .6);
    const yt = y.ticks(4), tf = (v) => (info.unit === 'k' ? (!v ? '0' : Math.abs(hi) >= 1e6 ? +(v / 1e6).toFixed(2) + 'M' : v / 1000 + 'k') : Math.abs(v) >= 1000 ? d3.format('.3~s')(v) : String(+v.toFixed(2))).replace('−', '-');
    const g = svg.append('g').selectAll('g').data(yt).join('g');
    g.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', (v) => y(v)).attr('y2', (v) => y(v)).style('stroke', 'var(--cds-chart-grid)');
    g.append('text').attr('x', m.l - 8).attr('y', (v) => y(v)).attr('dy', '.32em').attr('text-anchor', 'end').text(tf);
    const span = (end - start) / 31557600000, n = Math.max(2, Math.floor((W - m.l) / 55));
    const xt = span < 1.5 ? d3.utcMonth.every(3).range(start, end) : d3.utcYear.every([1, 2, 5, 10].find((k) => span / k <= n) || 10).range(start, end);
    svg.append('g').selectAll('text').data(xt.filter((t) => x(t) > m.l + 12 && x(t) < W - 20)).join('text').attr('x', (t) => x(t)).attr('y', H - 5).attr('text-anchor', 'middle').text(span < 1.5 ? mon : d3.utcFormat('%Y'));
  }
  const plot = svg.append('g').attr('clip-path', `url(#${id})`);
  if (bar) {
    const step = info.freq === 'Q' ? 3 : 1;
    plot.selectAll('rect').data(lines[0].pts).join('rect').attr('x', (d) => x(d.t) + 1).attr('width', (d) => Math.max(1, x(d3.utcMonth.offset(d.t, step)) - x(d.t) - 2)).attr('rx', 1.5)
      .attr('y', (d) => y(Math.max(0, d.v))).attr('height', (d) => Math.max(1, Math.abs(y(d.v) - y(0)))).style('fill', dash.colors[0]);
  } else for (const l of [...lines].reverse())
    plot.append('path').attr('d', d3.line((d) => x(d.t), (d) => y(d.v)).curve(o.step ? d3.curveStepAfter : d3.curveLinear)(l.pts)).style('fill', 'none').style('stroke', dash.colors[l.i]).style('stroke-width', 2).style('stroke-linejoin', 'round');
  if (!mini && ref !== null) {
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(ref)).attr('y2', y(ref)).style('stroke', 'var(--cds-chart-reference)').style('stroke-width', 1.25);
    if (o.reft) svg.append('text').attr('x', m.l + 4).attr('y', y(ref) + (y(ref) > H / 2 && y(ref) < H - m.b - 14 ? 13 : -5)).text(o.reft)
      .style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 3);
  }
  if (cut && !mini) svg.append('text').attr('x', W - m.r).attr('y', m.t).attr('text-anchor', 'end').text('Extremes run off the scale').style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 3);
  // Pointer: nearest date on the first line, every line's value at that date
  const tip = d3.select(el).append('div').attr('class', 'ei-tip').attr('hidden', '');
  const cur = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--cds-chart-axis)').style('display', 'none');
  const dots = svg.append('g').selectAll('circle').data(bar ? [] : lines).join('circle').attr('r', 4).style('fill', (l) => dash.colors[l.i]).style('stroke', 'var(--color-panel)').style('stroke-width', 2).style('display', 'none');
  const near = (pts, t) => pts[d3.bisector((d) => d.t).center(pts, t)];
  const off = () => { tip.attr('hidden', ''); cur.style('display', 'none'); dots.style('display', 'none'); };
  svg.on('pointermove pointerdown', (e) => {
    const p = near(lines[0].pts, x.invert(d3.pointer(e, svg.node())[0] - (bar ? 4 : 0))), px = x(p.t);
    const labels = [...(el.closest('.ei-card')?.querySelectorAll('.ei-lg span') || [])].map((s) => s.textContent);
    tip.attr('hidden', null).selectAll('*').remove();
    tip.append('div').text(when(p.t, info.freq));
    for (const l of lines) { const q = near(l.pts, p.t), r = tip.append('div');
      if (lines.length > 1) r.append('i').attr('class', 'ei-sw').style('background', dash.colors[l.i]);
      r.append('span').text((lines.length > 1 ? (names[l.k] || labels[l.i] || '') + ' ' : '') + fmt(q.v, info.unit, info.decimals)); }
    cur.attr('x1', px).attr('x2', px).style('display', bar ? 'none' : null);
    dots.style('display', (l) => { const v = near(l.pts, p.t).v; return v < y.domain()[0] || v > y.domain()[1] ? 'none' : null; }).attr('cx', px).attr('cy', (l) => y(near(l.pts, p.t).v));
    const w = tip.node().offsetWidth; tip.style('left', Math.max(0, Math.min(W - w, px > W / 2 ? px - w - 10 : px + 10)) + 'px');
  }).on('pointerleave', off);
});
$('.ei-sw').forEach((s) => { s.style.background = dash.colors[+s.dataset.i]; });

// Areas and chart period
const show = (id, jump) => {
  if (![...$('.ei-page')].some((p) => p.id === id)) return;
  $('.ei-page').forEach((p) => { p.hidden = p.id !== id; });
  $('.ei-tab').forEach((b) => b.setAttribute('aria-pressed', b.dataset.go === id));
  dash.draw('chart');
  if (jump) { dash.setLink(id); document.querySelector('.ei')?.scrollIntoView({block: 'start'}); }
};
$('[data-go]').forEach((b) => b.addEventListener('click', () => show(b.dataset.go, true)));
$('.ei-range button').forEach((b) => b.addEventListener('click', () => {
  years = +b.dataset.y; $('.ei-range button').forEach((c) => c.setAttribute('aria-pressed', c === b)); dash.draw('chart');
}));
if (location.hash) show(location.hash.slice(1));
let open = null;
window.addEventListener('beforeprint', () => { open ??= [...$('.ei-page')].find((p) => !p.hidden)?.id; $('.ei-page').forEach((p) => { p.hidden = false; }); });
window.addEventListener('afterprint', () => { if (open) show(open); open = null; });
