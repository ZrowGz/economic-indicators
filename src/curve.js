
// ---------------------------------------------------------------- the Treasury yield curve over time: every maturity on one day, the days before fading behind, and which end moved
const ycT = [['yc_1mo', '1 month', '1M'], ['yc_3mo', '3 months', '3M'], ['yc_6mo', '6 months', '6M'], ['yc_1y', '1 year', '1Y'], ['yc_2y', '2 years', '2Y'], ['yc_3y', '3 years', '3Y'], ['yc_5y', '5 years', '5Y'], ['yc_7y', '7 years', '7Y'], ['yc_10y', '10 years', '10Y'], ['yc_20y', '20 years', '20Y'], ['yc_30y', '30 years', '30Y']];
const ycPick = {i: null, trail: 13, span: 99, playing: null, on: new Set(['yc_3mo', 'yc_2y', 'yc_5y', 'yc_10y', 'yc_30y']), a: 'yc_2y', b: 'yc_10y'};
const ycName = (k) => ycT.find((q) => q[0] === k), ycBlue = (n) => { const dark = document.documentElement.dataset.theme === 'dark' || (document.documentElement.dataset.theme !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches); return d3.scaleLinear([0, Math.max(1, n - 1)], dark ? ['#1f3a5c', '#9dc8f7'] : ['#cce3fd', '#1757ac']).interpolate(d3.interpolateLab); };
const ycSigned = (v, d = 2) => v == null ? '—' : `${v > 0 ? '+' : ''}${fmt(+v, '', d)}`;
const ycDays = () => { const hs = dash.data('history'); if (hs.status !== 'ok') return null; const all = series(hs.data), by = new Map(ycT.map(([k]) => [k, new Map((all.get(k) || []).map((p) => [+p.t, p.v]))]));
  const days = (all.get('yc_10y') || []).map((p) => +p.t); return days.length < 30 ? null : {days, at: (k, t) => by.get(k).get(t) ?? null}; };
Object.assign(names, Object.fromEntries(ycT.map(([k, n]) => [k, n])));
dash.draw('yccurve', (el) => {
  if (el.closest('[hidden]')) return; const D = ycDays(); if (!D) return; const n = D.days.length, P = ycPick, lo = () => P.span >= 99 ? 0 : Math.max(0, D.days.findIndex((t) => t >= +d3.utcYear.offset(new Date(D.days[n - 1]), -P.span))), i = () => Math.max(lo(), Math.min(P.i == null ? n - 1 : P.i, n - 1));
  if (!el._built) { el._built = true;
    const play = h('button', 'ei-open ei-play', '▶ Play'), slider = h('input', 'ei-slider'), when = h('output', 'ei-when'), latest = h('button', 'ei-open', 'Latest'), box = h('div', 'ei-chart ei-tall'), read = h('div', 'ei-scroll');
    play.type = latest.type = 'button'; slider.type = 'range'; slider.min = 0; slider.setAttribute('aria-label', 'Date shown');
    const pickT = h('div', 'ei-range', ...ycT.map(([k, name, short]) => { const b = h('button', '', short); b.type = 'button'; b.title = name; b.dataset.k = k; b.addEventListener('click', () => { if (P.on.has(k)) { if (P.on.size > 2) P.on.delete(k); } else P.on.add(k); el._paint(); }); return b; })); pickT.setAttribute('role', 'group'); pickT.setAttribute('aria-label', 'Maturities shown');
    const trail = h('div', 'ei-range', ...[[0, 'No trail'], [13, 'Three months before'], [52, 'Year before'], [156, 'Three years before']].map(([k, t]) => { const b = h('button', '', t); b.type = 'button'; b.dataset.k = k; b.addEventListener('click', () => { P.trail = k; el._paint(); }); return b; })); trail.setAttribute('role', 'group'); trail.setAttribute('aria-label', 'Earlier dates shown behind');
    const span = h('div', 'ei-range', ...[[3, '3Y'], [10, '10Y'], [25, '25Y'], [99, 'All']].map(([k, t]) => { const b = h('button', '', t); b.type = 'button'; b.dataset.y = k; b.addEventListener('click', () => { P.span = k; el._paint(); }); return b; })); span.setAttribute('role', 'group'); span.setAttribute('aria-label', 'Dates the slider covers');
    el.replaceChildren(h('div', 'ei-mix', h('span', '', 'Maturities'), pickT), h('div', 'ei-mix', trail), box, h('div', 'ei-mix ei-period', h('span', '', 'Slider covers'), span), h('div', 'ei-mapbar ei-time', play, slider, when, latest), read); el._parts = {play, slider, when, latest, box, read, trail, pickT, span};
    const stop = () => { if (P.playing) { clearInterval(P.playing); P.playing = null; play.textContent = '▶ Play'; } };
    play.addEventListener('click', () => { if (P.playing) return stop(); if (i() >= n - 1) P.i = Math.max(lo(), n - 261); play.textContent = '❚❚ Pause'; P.playing = setInterval(() => { if (i() >= n - 1) return stop(); P.i = i() + 1; el._paint(); }, 90); });
    slider.addEventListener('input', () => { stop(); P.i = +slider.value; el._paint(); }); latest.addEventListener('click', () => { stop(); P.i = null; el._paint(); }); }
  const {slider, when, latest, box, read, trail, pickT, span} = el._parts; slider.max = n - 1;
  el._paint = () => { const k = i(), t = D.days[k], T = ycT.filter((q) => P.on.has(q[0])), W = Math.max(240, box.clientWidth), H = 280, m = {t: 18, r: 30, b: 26, l: 40}; box.replaceChildren(); slider.min = lo(); slider.value = k; span.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.y === P.span));
    const gap = D.at(P.b, t) != null && D.at(P.a, t) != null ? D.at(P.b, t) - D.at(P.a, t) : null, day = d3.utcFormat('%b %-d, %Y')(new Date(t));
    when.textContent = day + (gap === null ? '' : ` · ${ycName(P.b)[2]} less ${ycName(P.a)[2]}: ${ycSigned(gap)}${gap < 0 ? ', inverted' : ''}`); latest.hidden = k === n - 1;
    trail.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.k === P.trail)); pickT.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', P.on.has(b.dataset.k)));
    const back = P.trail ? d3.range(Math.max(0, k - P.trail), k, Math.max(1, Math.round(P.trail / 13))) : [], shown = [...back, k, n - 1], vals = shown.flatMap((q) => T.map(([s]) => D.at(s, D.days[q]))).filter((v) => v != null);
    const y = d3.scaleLinear([Math.floor(d3.min(vals) - .25), Math.ceil(d3.max(vals) + .25)], [H - m.b, m.t]), x = d3.scalePoint(T.map((q) => q[2]), [m.l + 16, W - m.r]);
    const svg = d3.select(box).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', `Treasury yields by maturity on ${day}: ` + T.map((q) => `${q[1]} ${D.at(q[0], t) ?? 'no reading'}`).join(', ') + '.');
    for (const v of y.ticks(6)) { svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).style('stroke', 'var(--cds-chart-grid)'); svg.append('text').attr('x', m.l - 8).attr('y', y(v)).attr('dy', '.32em').attr('text-anchor', 'end').text(v + '%'); }
    svg.append('g').selectAll('text').data(T).join('text').attr('x', (q) => x(q[2])).attr('y', H - 6).attr('text-anchor', 'middle').text((q) => q[2]);
    const line = (q) => d3.line().defined((s) => D.at(s[0], D.days[q]) != null).x((s) => x(s[2])).y((s) => y(D.at(s[0], D.days[q])))(T), c = ycBlue(back.length);
    back.forEach((q, a) => svg.append('path').attr('d', line(q)).style('fill', 'none').style('stroke', c(a)).style('stroke-width', 1.25));
    if (k !== n - 1) svg.append('path').attr('d', line(n - 1)).style('fill', 'none').style('stroke', 'var(--cds-chart-reference)').style('stroke-width', 1.5).style('stroke-dasharray', '4 3');
    svg.append('path').attr('d', line(k)).style('fill', 'none').style('stroke', dash.colors[1]).style('stroke-width', 2.75);
    const g = svg.append('g').selectAll('g').data(T.filter((q) => D.at(q[0], t) != null)).join('g').attr('transform', (q) => `translate(${x(q[2])},${y(D.at(q[0], t))})`); g.append('circle').attr('r', 4).style('fill', dash.colors[1]).style('stroke', 'var(--color-panel)').style('stroke-width', 2);
    halo(g.append('text').attr('y', -10).attr('text-anchor', 'middle').style('font-weight', 600).text((q) => fmt(D.at(q[0], t), '', 2)));
    const prev = (d) => k - d >= 0 ? D.days[k - d] : null, diff = (s, d) => prev(d) && D.at(s, t) != null && D.at(s, prev(d)) != null ? ycSigned(D.at(s, t) - D.at(s, prev(d))) : '—', late = k !== n - 1;
    read.replaceChildren(h('table', 'ei-t ei-yctable', h('thead', '', h('tr', '', h('th', '', day), h('th', 'r', 'Yield, %'), h('th', 'r', '1 mo'), h('th', 'r', '3 mo'), h('th', 'r', '1 yr'), late ? h('th', 'r', 'Latest') : null)),
      h('tbody', '', ...T.map(([s, name, short]) => h('tr', '', (() => { const c = h('th', 'r', short); c.title = name; c.scope = 'row'; return c; })(), h('td', 'r', h('b', '', D.at(s, t) == null ? '—' : fmt(D.at(s, t), '', 2))), h('td', 'r', diff(s, 4)), h('td', 'r', diff(s, 13)), h('td', 'r', diff(s, 52)), late ? h('td', 'r', D.at(s, D.days[n - 1]) == null ? '—' : fmt(D.at(s, D.days[n - 1]), '', 2)) : null)))),
      h('p', 'ei-src', '1 mo, 3 mo and 1 yr are the change in the yield over the month, three months and year before the chosen date, in percentage points.' + (late ? ' Latest is the yield today.' : ''))); };
  el._paint();
});
// Which end moved: for the chosen pair, the change in each yield and in the gap, and a plain reading of it
const ycWhy = (ds, dl) => { const gap = dl - ds; if (Math.abs(gap) < .05) return 'Little change in the gap'; const shortDid = Math.abs(ds) >= Math.abs(dl);
  return gap > 0 ? (shortDid ? (ds < 0 ? 'Steeper, because short rates fell' : 'Steeper') : 'Steeper, because long rates rose') : (shortDid ? (ds > 0 ? 'Flatter, because short rates rose' : 'Flatter') : 'Flatter, because long rates fell'); };
dash.draw('ycmoves', (el) => {
  if (el.closest('[hidden]')) return; const D = ycDays(); if (!D) return; const P = ycPick, n = D.days.length, t = D.days[n - 1], A = ycName(P.a), B = ycName(P.b);
  const btn = (k, key) => { const q = ycName(k), b = h('button', '', q[2]); b.type = 'button'; b.title = q[1]; b.setAttribute('aria-pressed', P[key] === k); b.addEventListener('click', () => { P[key] = k; dash.draw('ycmoves'); dash.draw('yccurve'); const c = document.querySelector('.ei [data-yc="gap"]'), two = document.querySelector('.ei [data-yc="two"]'); if (c) { c.dataset.s = `ycs_${P.a.slice(3)}_${P.b.slice(3)}`; c.dataset.name = `${ycName(P.b)[1]} less ${ycName(P.a)[1]}`; two.dataset.s = `${P.a},${P.b}`; document.querySelector('.ei [data-yc="la"]').textContent = ycName(P.a)[1]; document.querySelector('.ei [data-yc="lb"]').textContent = ycName(P.b)[1]; dash.draw('chart'); } }); return b; };
  const low = (() => { let best = null; for (let j = Math.max(0, n - 520); j < n; j++) { const a = D.at(P.a, D.days[j]), b = D.at(P.b, D.days[j]); if (a != null && b != null && (best === null || b - a < best.v)) best = {j, v: b - a}; } return best; })();
  const spans = [['One month', n - 5], ['Three months', n - 14], ['Six months', n - 27], ['One year', n - 53], ...(low && low.v < 0 && low.j < n - 1 ? [[`Since the deepest inversion, ${d3.utcFormat('%b %Y')(new Date(D.days[low.j]))} (${ycSigned(low.v)})`, low.j]] : [])].filter(([, j]) => j >= 0);
  const a1 = D.at(P.a, t), b1 = D.at(P.b, t);
  el.replaceChildren(h('div', 'ei-mix', h('div', 'ei-mix ei-pair', h('span', '', 'Short end'), h('div', 'ei-range', ...['yc_3mo', 'yc_2y', 'yc_5y'].map((k) => btn(k, 'a')))), h('div', 'ei-mix ei-pair', h('span', '', 'Long end'), h('div', 'ei-range', ...['yc_10y', 'yc_30y'].map((k) => btn(k, 'b'))))),
    h('p', 'ei-p', `${B[1]} ${fmt(b1, '', 2)}% less ${A[1]} ${fmt(a1, '', 2)}%: a gap of ${ycSigned(b1 - a1)} points${b1 - a1 < 0 ? ', which is an inverted curve' : ''}.`),
    h('div', 'ei-scroll', h('table', 'ei-t ei-yctable', h('thead', '', h('tr', '', h('th', '', 'Over the past'), h('th', 'r', `${A[2]} yield`), h('th', 'r', `${B[2]} yield`), h('th', 'r', 'Gap'))),
      h('tbody', '', ...spans.map(([name, j]) => { const a0 = D.at(P.a, D.days[j]), b0 = D.at(P.b, D.days[j]); if (a0 == null || b0 == null || a1 == null || b1 == null) return h('tr', '', h('td', '', name), h('td', 'r', '—'), h('td', 'r', '—'), h('td', 'r', '—'));
        return h('tr', '', h('td', '', h('b', '', ycWhy(a1 - a0, b1 - b0)), h('small', '', name)), cellR(ycSigned(a1 - a0)), cellR(ycSigned(b1 - b0)), cellR(ycSigned((b1 - a1) - (b0 - a0)))); })))));
});
redraw.push('yccurve');
