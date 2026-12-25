// ---------------------------------------------------------------- the risk score over time, and what made it up in any month
const scorePick = {span: 20, at: null, all: false};
const levelOf = (B, v) => { let k = 0; B.forEach((b, i) => { if (Math.round(v) >= b.low) k = i; }); return k; };
dash.draw('scorehist', (el) => {
  if (el.closest('[hidden]')) return; const hs = dash.data('history'), bd = dash.data('bands'), dr = dash.data('drivers'); if (hs.status !== 'ok' || bd.status !== 'ok' || dr.status !== 'ok') return;
  const all = series(hs.data), every = all.get('score') || [], B = bd.data; if (!every.length) return;
  const end = every.at(-1).t, start = scorePick.span ? d3.max([every[0].t, d3.utcYear.offset(end, -scorePick.span)]) : every[0].t, pts = every.filter((p) => p.t >= start);
  const spans = h('div', 'ei-range', ...[[5, '5 years'], [20, '20 years'], [0, 'Since 1978']].map(([n, t]) => { const b = h('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', scorePick.span === n); b.addEventListener('click', () => { scorePick.span = n; dash.draw('scorehist'); }); return b; })); spans.setAttribute('role', 'group'); spans.setAttribute('aria-label', 'Years shown');
  const key = h('div', 'ei-lg', ...B.map((b, i) => { const sw = h('i', 'ei-sw'); sw.style.background = `var(--lv${i + 1})`; return h('span', '', sw, b.level); })), box = h('div', 'ei-chart ei-scorehist'), detail = h('div', 'ei-scoreparts');
  el.replaceChildren(h('div', 'ei-mix', spans, key), box, detail);
  const W = Math.max(260, box.clientWidth), H = 180, m = {t: 8, r: 8, b: 22, l: 30}, x = d3.scaleUtc([start, d3.utcMonth.offset(end, 1)], [m.l, W - m.r]), y = d3.scaleLinear([0, Math.max(40, d3.max(pts, (p) => p.v) * 1.08)], [H - m.b, m.t]), bw = Math.max(1, (W - m.l - m.r) / pts.length);
  const svg = d3.select(box).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', `Downturn risk score by month, ${mon(pts[0].t)} to ${mon(end)}. Lowest ${Math.round(d3.min(pts, (p) => p.v))}, highest ${Math.round(d3.max(pts, (p) => p.v))}, latest ${Math.round(pts.at(-1).v)}.`);
  shade(svg, all.get('rec') || [], x, start, m.l, m.t, H - m.t - m.b);
  for (const v of y.ticks(4)) { svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).style('stroke', 'var(--cds-chart-grid)'); svg.append('text').attr('x', m.l - 6).attr('y', y(v)).attr('dy', '.32em').attr('text-anchor', 'end').text(v); }
  const yrs = (end - start) / 31557600000, step = [1, 2, 5, 10].find((k) => yrs / k <= Math.max(3, Math.floor((W - m.l) / 60))) || 10;
  svg.append('g').selectAll('text').data(d3.utcYear.every(step).range(start, end).filter((t) => x(t) > m.l + 10 && x(t) < W - 16)).join('text').attr('x', (t) => x(t)).attr('y', H - 5).attr('text-anchor', 'middle').text(d3.utcFormat('%Y'));
  const bars = svg.append('g').selectAll('rect').data(pts).join('rect').attr('x', (p) => x(p.t)).attr('width', Math.max(1, bw - (bw > 4 ? 1 : 0))).attr('y', (p) => y(p.v)).attr('height', (p) => Math.max(1, y(0) - y(p.v))).style('fill', (p) => `var(--lv${levelOf(B, p.v) + 1})`);
  const mark = svg.append('rect').attr('y', m.t).attr('height', H - m.t - m.b).attr('width', Math.max(2, bw)).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.5).attr('visibility', 'hidden'), tip = tipFor(box);
  const near = (ev) => { const px = d3.pointer(ev, svg.node())[0]; return pts[Math.max(0, Math.min(pts.length - 1, Math.floor((px - m.l) / bw)))]; };
  const parts = (t) => dr.data.map((d) => ({d, p: (all.get('sp_' + d.id) || []).find((q) => +q.t === +t)?.v, v: (all.get('sv_' + d.id) || []).find((q) => +q.t === +t)?.v})).filter((r) => r.p !== undefined).sort((a, b) => b.p - a.p);
  const showParts = () => { const p = pts.find((q) => +q.t === scorePick.at) || every.find((q) => +q.t === scorePick.at); if (!p) { detail.replaceChildren(h('p', 'ei-hint', 'Select a month on the chart to see what made up the score then.')); mark.attr('visibility', 'hidden'); return; }
    mark.attr('visibility', p.t >= start ? 'visible' : 'hidden').attr('x', x(p.t)); const rows = parts(p.t), max = d3.max(rows, (r) => r.p) || 1, i = every.indexOf(p), go = (n, t) => { const b = h('button', 'ei-open', t); b.type = 'button'; b.disabled = !every[i + n]; b.addEventListener('click', () => { scorePick.at = +every[i + n].t; showParts(); }); return b; };
    const close = h('button', 'ei-open', 'Close'); close.type = 'button'; close.addEventListener('click', () => { scorePick.at = null; showParts(); });
    const tb = h('table', 'ei-t ei-all ei-parts', h('thead', '', h('tr', '', h('th', '', 'Indicator'), h('th', 'r', 'Reading then'), h('th', 'r', 'Points'), h('th', '', ''), h('th', 'r', 'Points today'))), h('tbody', '', ...(scorePick.all ? rows : rows.slice(0, 10)).map((r) => { const bar = h('span', 'ei-pbar'), fill = h('i'); fill.style.width = 100 * r.p / max + '%'; bar.append(fill); return h('tr', '', h('th', '', r.d.indicator), h('td', 'r', r.v === undefined ? '—' : fmt(r.v, r.d.unit, +r.d.decimals)), h('td', 'r', fmt(r.p, '', 1)), h('td', '', bar), h('td', 'r ei-muted', fmt(+r.d.points, '', 1))); })));
    detail.replaceChildren(h('div', 'ei-partshead', h('h3', '', `${d3.utcFormat('%B %Y')(p.t)}: ${Math.round(p.v)}, ${B[levelOf(B, p.v)].level}`), h('span', 'ei-evfoot', go(-1, '← Month before'), go(1, 'Month after →'), close)),
      h('p', 'ei-def', `${rows.length} indicators were in the score that month. Their points add up to the score. Readings are today’s revised figures for that month, so a few differ from what was published at the time.`), h('div', 'ei-scroll', tb), rows.length > 10 ? (() => { const b = h('button', 'ei-open', scorePick.all ? 'Show the top 10' : `Show all ${rows.length}`); b.type = 'button'; b.addEventListener('click', () => { scorePick.all = !scorePick.all; showParts(); }); return h('p', 'ei-links', b); })() : null); };
  svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).style('fill', 'transparent').style('cursor', 'pointer')
    .on('pointermove pointerdown', (ev) => { const p = near(ev); bars.style('opacity', (q) => q === p ? 1 : .55); tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').text(mon(p.t)); tip.append('div').text(`Score ${Math.round(p.v)} · ${B[levelOf(B, p.v)].level}`); tip.append('div').text('Select for the detail'); place(tip, W, x(p.t), 4); })
    .on('pointerleave', () => { bars.style('opacity', 1); tip.attr('hidden', ''); }).on('click', (ev) => { scorePick.at = +near(ev).t; showParts(); });
  showParts();
});
redraw.push('scorehist');

// ---------------------------------------------------------------- six checks on the financial system
const tone3 = {Calm: 'up', Watch: 'hot', Stress: 'down'}; Object.assign(arrow, {Calm: '●', Watch: '▲', Stress: '■'});
const low = (s) => s.toLowerCase().replace('treasury', 'Treasury');
const chipFor = (s) => { if (!s) return h('span', 'ei-muted', 'Out of date'); const c = h('span', 'ei-chip', s); c.dataset.k = s; return c; };
dash.draw('stressline', (el) => { const i = find('stress', 'id', 'now'); if (!i) return el.replaceChildren();
  const b = goTo('stress', 'See the six checks'); el.replaceChildren(h('span', '', h('strong', '', 'Financial system: '), `${i.calm} of ${i.areas} areas calm` + (i.in_stress ? `. Under stress: ${i.in_stress}` : '') + (i.on_watch ? `. On watch: ${i.on_watch}` : '') + '. '), b); });
dash.draw('stresshead', (el) => { const i = find('stress', 'id', 'now'), rows = dash.data('stress_checks'); if (!i || rows.status !== 'ok') return;
  const areas = d3.groups(rows.data, (r) => r.area); el.replaceChildren(strip(areas.map(([a, rs]) => [a, pill(rs[0].area_status, tone3)]), 'hero'),
    h('p', 'ei-p ei-gap', `${i.calm} of ${i.areas} areas are calm` + (i.on_watch ? `, with ${low(i.on_watch)} on watch` : '') + (i.in_stress ? `, and ${low(i.in_stress)} under stress` : '') + '.' + (i.missing ? ` There is no current reading for the ${i.missing.replace(/ m/, ' m')}: the Treasury’s own feed of auction results is behind.` : ''))); });
body('stressrows', 'stress_checks', (rows) => { const out = []; let area = null;
  for (const r of rows) { const first = r.area !== area; area = r.area; const name = r.card && document.getElementById(r.card) ? (() => { const b = h('button', 'ei-textbtn', r.measure); b.type = 'button'; b.addEventListener('click', () => { show(document.getElementById(r.card).closest('.ei-page').id, true); requestAnimationFrame(() => document.getElementById(r.card).scrollIntoView({block: 'center'})); }); return b; })() : r.measure;
    const t = h('tr', '', h('th', '', first ? h('span', 'ei-areaname', `${r.area_no}. ${r.area}`) : null, h('span', '', name), h('small', 'ei-new', r.what)), h('td', 'r', h('b', '', r.shown), h('small', 'ei-new', `${r.before_word} ${r.before_shown}`)), h('td', '', chipFor(r.status)), h('td', 'ei-muted', r.calm_at || '—'), h('td', 'ei-muted', r.stress_at || '—'), h('td', 'ei-muted', dayOf(r.as_of, r.as_of.length > 7 ? '%b %-d' : '%b %Y')));
    t.dataset.key = r.id; t.firstChild.scope = 'row'; if (first) t.dataset.first = ''; out.push(t); }
  return out; }, 6);
