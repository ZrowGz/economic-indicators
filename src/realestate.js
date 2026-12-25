// ---------------------------------------------------------------- real estate: the map, its slider and the detail under it
const RE = {files: new Map(), pick: {metric: 'temp', t: null, state: null, area: null, kind: null, playing: null}, base: window.EI_RE || null};
const reGet = (name) => { if (!RE.files.has(name)) RE.files.set(name, fetch(RE.base + name).then((r) => { if (!r.ok) throw new Error(name); return r.json(); })); return RE.files.get(name); };
// what can be mapped. kind: div = two-sided around mid (red is a hotter market), seq = one-sided. flip: a higher number is a cooler market
const reMetrics = [
  {k: 'temp', name: 'Market temperature', unit: '', dec: 0, kind: 'div', lo: -80, mid: 0, hi: 80, ends: ['Buyers’ market', 'Sellers’ market'], what: 'Supply, speed of sale, price cuts and price growth, each against the area’s own normal for the time of year in 2017 to 2019. Zero is normal.'},
  {k: 'ppsf_y', from: 'ppsf', yoy: 1, name: 'Asking price per sq ft, change over a year', unit: '%', dec: 1, kind: 'div', lo: -10, mid: 0, hi: 10, ends: ['Falling', 'Rising'], what: 'Price per square foot is steadier than the median price, which moves when the mix of homes for sale changes.'},
  {k: 'inv', name: 'Homes for sale, against normal', unit: '%', dec: 0, kind: 'div', flip: 1, lo: -60, mid: 0, hi: 60, ends: ['More than normal', 'Fewer than normal'], what: 'Active listings against the same month’s average in 2017 to 2019. Well above normal means buyers have the choice.'},
  {k: 'act_y', from: 'act', yoy: 1, name: 'Homes for sale, change over a year', unit: '%', dec: 0, kind: 'div', flip: 1, lo: -40, mid: 0, hi: 40, ends: ['Rising', 'Falling'], what: 'Rising supply comes before softer prices.'},
  {k: 'dom', name: 'Days on the market', unit: ' days', dec: 0, kind: 'seq', lo: 20, hi: 110, ends: ['Fast', 'Slow'], what: 'The median time a listing has been for sale.'},
  {k: 'cut', name: 'Listings with a price cut', unit: '%', dec: 1, kind: 'seq', lo: 5, hi: 30, ends: ['Few', 'Many'], what: 'The share of listings whose asking price was reduced during the month.'},
  {k: 'pend', name: 'Homes under contract for each 100 for sale', unit: '', dec: 0, kind: 'seq', lo: 10, hi: 120, ends: ['Slow', 'Brisk'], what: 'Pending listings for each 100 active ones: a measure of demand against supply.'},
  {k: 'lp', name: 'Median asking price', unit: 'k', pre: '$', dec: 0, kind: 'seq', lo: 150, hi: 800, ends: ['Lower', 'Higher'], what: 'The middle asking price of homes for sale, in thousands of dollars.'},
  {k: 'aff', name: 'Mortgage payment, share of income', unit: '%', dec: 0, kind: 'seq', lo: 15, hi: 50, ends: ['Affordable', 'Stretched'], level: 'state', what: 'Payments on the median-priced listing (20% down, the month’s 30-year rate) as a share of the state’s median household income.'},
  {k: 'hpi', name: 'House prices since 1976 (FHFA), change over a year', unit: '%', dec: 1, kind: 'div', lo: -12, mid: 0, hi: 12, ends: ['Falling', 'Rising'], level: 'state', quarterly: 1, what: 'The Federal Housing Finance Agency’s index of repeat sales, by quarter. Use the slider to replay 50 years of booms and busts.'},
];
const reM = (k) => reMetrics.find((m) => m.k === k);
const reVal = (a, m, i) => { if (!a) return null; const x = a[m.from || m.k]; if (!x) return null; if (!m.yoy) return x[i] ?? null; return x[i] == null || x[i - 12] == null || !x[i - 12] ? null : 100 * (x[i] / x[i - 12] - 1); };
const reFmt = (m, v) => v == null ? '—' : m.k === 'lp' ? '$' + fmt(Math.round(v) * 1000, '', 0) : fmt(v, m.unit, m.dec);
const reDark = () => matchMedia('(prefers-color-scheme: dark)').matches && document.documentElement.dataset.theme !== 'light' || document.documentElement.dataset.theme === 'dark';
const reColor = (m) => { const dark = reDark();
  if (m.kind === 'div') { const cool = dark ? '#519ced' : '#1b64be', hot = dark ? '#ef6a5b' : '#c8322f', mid = dark ? '#383838' : '#e9e7e1'; const a = d3.scaleLinear([m.lo, m.mid, m.hi], m.flip ? [hot, mid, cool] : [cool, mid, hot]).interpolate(d3.interpolateLab).clamp(true); return a; }
  return d3.scaleLinear([m.lo, (m.lo + m.hi) / 2, m.hi], dark ? ['#15263b', '#257de0', '#cce3fd'] : ['#dcebfd', '#519ced', '#0e3d7e']).interpolate(d3.interpolateLab).clamp(true); };
const reWord = (t) => t == null ? '—' : t >= 50 ? 'Hot' : t >= 20 ? 'Warm' : t > -20 ? 'Balanced' : t > -50 ? 'Cool' : 'Cold';
const reOpacity = (w) => Math.max(.22, Math.min(1, .22 + .78 * Math.log(Math.max(w || 1, 8) / 8) / Math.log(2500 / 8)));
const reRound = (w) => w >= 1e6 ? +(w / 1e6).toFixed(1) + ' million' : fmt(w >= 1000 ? Math.round(w / 100) * 100 : w >= 100 ? Math.round(w / 10) * 10 : w, '', 0);
const reMonth = (s) => d3.utcFormat(s.length > 7 ? '%b %Y' : '%b %Y')(new Date(s + '-01'));
const reQuarter = (s) => 'Q' + (Math.floor((+s.slice(5, 7) - 1) / 3) + 1) + ' ' + s.slice(0, 4);

// a small line chart of one or two series over the months, with a marker at the slider's month
const reLine = (el, o) => { el.replaceChildren(); const W = Math.max(220, el.clientWidth), H = 150, m = {t: 8, r: 8, b: 20, l: 40}, pts = o.series.flatMap((s) => s.v.map((v, i) => v == null ? null : {i, v})).filter(Boolean); if (!pts.length) { el.append(h('p', 'ei-hint', 'No data for this area.')); return; }
  const T = o.times, x = d3.scaleUtc([T[0], T.at(-1)], [m.l, W - m.r]); let [lo, hi] = d3.extent(pts, (p) => p.v); if (o.zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); } const pad = (hi - lo || 1) * .08, y = o.domain ? d3.scaleLinear(o.domain, [H - m.b, m.t]) : d3.scaleLinear([lo >= 0 ? Math.max(0, lo - pad) : lo - pad, hi + pad], [H - m.b, m.t]).nice(4);
  const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', `${o.name}. Latest ${fmt(o.series[0].v.findLast((v) => v != null), o.unit, o.dec)}.`);
  for (const v of y.ticks(4)) { svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).style('stroke', v === 0 && o.zero ? 'var(--cds-chart-reference)' : 'var(--cds-chart-grid)'); svg.append('text').attr('x', m.l - 6).attr('y', y(v)).attr('dy', '.32em').attr('text-anchor', 'end').text(Math.abs(v) >= 1e6 ? +(v / 1e6).toFixed(1) + 'M' : Math.abs(v) >= 1e4 ? Math.round(v / 1000) + 'k' : v); }
  const yrs = (T.at(-1) - T[0]) / 31557600000, step = [1, 2, 5, 10].find((k) => yrs / k <= Math.max(2, Math.floor((W - m.l) / 52))) || 10;
  svg.append('g').selectAll('text').data(d3.utcYear.every(step).range(T[0], T.at(-1)).filter((t) => x(t) > m.l + 10 && x(t) < W - 14)).join('text').attr('x', (t) => x(t)).attr('y', H - 4).attr('text-anchor', 'middle').text(d3.utcFormat('%Y'));
  const line = d3.line().defined((v) => v != null).x((v, i) => x(T[i])).y((v) => y(v));
  o.series.slice().reverse().forEach((s, k) => svg.append('path').attr('d', line(s.v)).style('fill', 'none').style('stroke', s.ref ? 'var(--cds-chart-reference)' : dash.colors[0]).style('stroke-width', s.ref ? 1.25 : 2).style('stroke-dasharray', s.ref ? '3 3' : null));
  const at = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--color-fg)').style('stroke-width', 1).attr('visibility', 'hidden'); el._mark = (i) => { if (i == null || !T[i]) return at.attr('visibility', 'hidden'); at.attr('visibility', 'visible').attr('x1', x(T[i])).attr('x2', x(T[i])); }; if (o.at != null) el._mark(o.at);
  const tip = tipFor(el), bis = d3.bisector((t) => t).center;
  svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).style('fill', 'transparent')
    .on('pointermove', (ev) => { const i = bis(T, x.invert(d3.pointer(ev)[0])); tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').text(o.label(i)); o.series.forEach((s) => tip.append('div').text(`${s.name}: ${s.v[i] == null ? '—' : fmt(s.v[i], o.unit, o.dec)}`)); place(tip, W, x(T[i]), 4); })
    .on('pointerleave', () => tip.attr('hidden', '')); };

dash.draw('remap', (el) => {
  if (el.closest('[hidden]')) return;
  if (!RE.base) { el.replaceChildren(h('p', 'ei-p', 'The map, its slider and the state, county and metro detail are on the website copy of this dashboard. The national figures and charts are below.')); const r = document.getElementById('re-area'); if (r) r.replaceChildren(); return; }
  if (el._built) { el._size && el._size(); return; } el._built = true; el.replaceChildren(h('p', 'ei-hint', 'Loading the map…'));
  Promise.all([reGet('geo.json'), reGet('states.json')]).then(([geo, D]) => reBuild(el, geo, D)).catch(() => { el._built = false; el.replaceChildren(h('p', 'ei-hint', 'The map’s data could not be loaded. Reload the page to try again.')); });
});
redraw.push('remap');

const reBuild = (el, geo, D) => {
  const P = RE.pick, months = D.months.map((s) => new Date(s + '-01')), quarters = D.quarters.map((s) => new Date(s + '-01')), path = d3.geoPath(), proj = d3.geoAlbersUsa().scale(1300).translate([487.5, 305]);
  const stF = topojson.feature(geo, geo.objects.states).features.filter((f) => D.states[f.id]), coF = topojson.feature(geo, geo.objects.counties).features, coBy = d3.group(coF, (f) => f.id.slice(0, 2)), coName = new Map(coF.map((f) => [f.id, f.properties.name]));
  let S = null;                                                                           // the open state's file
  // ---- controls
  const sel = h('select', 'ei-sel'); sel.setAttribute('aria-label', 'What the map shows'); const crumbs = h('div', 'ei-crumbs'); crumbs.setAttribute('role', 'navigation'); crumbs.setAttribute('aria-label', 'Area shown');
  const play = h('button', 'ei-open ei-play', '▶ Play'); play.type = 'button'; const slider = h('input', 'ei-slider'); slider.type = 'range'; slider.setAttribute('aria-label', 'Month shown on the map'); const when = h('output', 'ei-when'), latest = h('button', 'ei-open', 'Latest'); latest.type = 'button';
  const legend = h('div', 'ei-maplegend'), what = h('p', 'ei-def ei-mapwhat'), box = h('div', 'ei-map'), note = h('p', 'ei-src');
  el.replaceChildren(h('div', 'ei-mapbar', crumbs, h('label', 'ei-mapsel', h('span', '', 'Color by'), sel)), what, box, h('div', 'ei-mapbar ei-time', play, slider, when, latest), h('div', 'ei-mapbar', legend, note));
  const svg = d3.select(box).append('svg').attr('viewBox', '0 0 975 610').attr('role', 'img'), g = svg.append('g'), gS = g.append('g'), gC = g.append('g'), gL = g.append('g').attr('class', 'ei-maplines'), gM = g.append('g'), tip = tipFor(box);
  gL.append('path').attr('class', 'ei-stline').attr('d', path(topojson.mesh(geo, geo.objects.states, (a, b) => a !== b)));
  const metric = () => reM(P.metric), times = () => metric().quarterly ? quarters : months, labels = () => metric().quarterly ? D.quarters.map(reQuarter) : D.months.map(reMonth);
  const idx = () => Math.min(P.t == null ? times().length - 1 : P.t, times().length - 1);
  const options = () => { sel.replaceChildren(...reMetrics.filter((m) => !m.level || !P.state || m.level === 'state').map((m) => { const o = h('option', '', m.name + (m.level && P.state ? ' (states only)' : '')); o.value = m.k; o.selected = m.k === P.metric; return o; })); };
  // ---- painting
  const tipOn = (ev, name, a, w) => { const m = metric(), i = idx(), v = reVal(a, m, i); tip.attr('hidden', null).selectAll('*').remove(); tip.append('div').append('strong').text(name); tip.append('div').text(`${m.name}: ${reFmt(m, v)}`); if (m.k !== 'temp' && a && !m.quarterly) tip.append('div').text(`Temperature: ${a.temp?.[i] ?? '—'} (${reWord(a.temp?.[i])})`); if (w) tip.append('div').text(`About ${reRound(w)} homes on the market`); const [px, py] = d3.pointer(ev, box); place(tip, box.clientWidth, px, py + 14); };
  const paint = () => { const m = metric(), c = reColor(m), i = idx(), none = reDark() ? '#2a2a29' : '#f4f2ec';
    gS.selectAll('path').style('fill', (f) => { if (P.state === f.id && !m.level) return 'none'; const v = reVal(D.states[f.id], m, i); return v == null ? none : c(v); }).style('fill-opacity', (f) => P.state && f.id !== P.state ? .22 : 1);
    gC.selectAll('path').style('fill', (f) => { const v = reVal(S?.counties[f.id], m, i); return v == null ? none : c(v); }).style('fill-opacity', (f) => S?.counties[f.id] ? reOpacity(S.counties[f.id].w) : 1);
    gM.selectAll('circle').style('fill', (d) => { const v = reVal(d.a, m.level ? reM('temp') : m, m.level ? months.length - 1 : i); return v == null ? none : c(v); });
    when.textContent = labels()[i]; slider.max = times().length - 1; slider.value = i; latest.hidden = i === times().length - 1;
    const ramp = h('span', 'ei-ramp'); ramp.style.background = `linear-gradient(90deg, ${d3.range(0, 1.01, .1).map((t) => c(m.lo + t * (m.hi - m.lo))).join(',')})`;
    legend.replaceChildren(h('span', '', `${m.ends[0]} (${reFmt(m, m.lo)})`), ramp, h('span', '', `${m.ends[1]} (${reFmt(m, m.hi)})`)); what.textContent = m.what;
    note.textContent = P.state && !m.level ? 'Fainter counties have fewer homes on the market, so they matter less to the picture. Circles are metro areas.' : P.state ? 'This measure is published for whole states only.' : 'Select a state to see its counties and metro areas.';
    document.querySelectorAll('#re-area .ei-rechart').forEach((e) => e._mark && e._mark(metric().quarterly ? null : i)); };
  // ---- zoom
  const fit = (f) => { const [[x0, y0], [x1, y1]] = f ? path.bounds(f) : [[0, 0], [975, 610]], k = Math.min(12, .9 / Math.max((x1 - x0) / 975, (y1 - y0) / 610)), tx = 487.5 - k * (x0 + x1) / 2, ty = 305 - k * (y0 + y1) / 2;
    g.transition().duration(matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 500).attr('transform', f ? `translate(${tx},${ty}) scale(${k})` : null); g.style('--k', f ? k : 1); };
  const centre = (ids) => { const fs = coF.filter((f) => ids.includes(f.id) && f.id.slice(0, 2) === P.state); if (!fs.length) return null; let best = fs[0], bw = -1; for (const f of fs) { const w = S?.counties[f.id]?.w || 0; if (w > bw) { bw = w; best = f; } } return best.id.slice(0, 2) === P.state || bw > 0 ? path.centroid(best) : null; };
  // ---- selection
  const openState = (fp) => { P.state = fp; P.area = null; P.kind = null; S = null; stop(); options(); crumb(); const f = stF.find((s) => s.id === fp); fit(f);
    gC.selectAll('path').remove(); gM.selectAll('*').remove(); gL.selectAll('.ei-colines,.ei-metroline').remove(); paint(); reArea(D, null, months, quarters);
    reGet(`st/${D.states[fp].a}.json`).then((data) => { if (P.state !== fp) return; S = data;
      gC.selectAll('path').data(coBy.get(fp) || []).join('path').attr('d', path).attr('class', 'ei-county').on('pointermove', (ev, c) => tipOn(ev, `${coName.get(c.id)}${fp === '22' ? ' Parish' : fp === '02' ? '' : ' County'}`, S.counties[c.id], S.counties[c.id]?.w)).on('pointerleave', () => tip.attr('hidden', '')).on('click', (ev, c) => pickArea('county', c.id));
      gL.append('path').attr('class', 'ei-colines').attr('d', path(topojson.mesh(geo, {type: 'GeometryCollection', geometries: geo.objects.counties.geometries.filter((q) => q.id.slice(0, 2) === fp)}, (a, b) => a !== b)));
      const ms = Object.entries(S.metros).map(([id, a]) => ({id, a, xy: centre(a.counties || [])})).filter((d) => d.xy).sort((a, b) => b.a.w - a.a.w);
      const r = (d) => Math.max(3.5, Math.min(11, 2.2 * Math.log10(Math.max(d.a.w, 10)))); const kk = +g.style('--k') || 1;
      gM.selectAll('circle').data(ms).join('circle').attr('class', 'ei-metro').attr('cx', (d) => d.xy[0]).attr('cy', (d) => d.xy[1]).attr('r', (d) => r(d) / kk).style('stroke-width', 1.5 / kk).on('pointermove', (ev, d) => tipOn(ev, d.a.n + ' metro area', d.a, d.a.w)).on('pointerleave', () => tip.attr('hidden', '')).on('click', (ev, d) => pickArea('metro', d.id));
      gM.selectAll('text').data(ms.slice(0, 6)).join('text').attr('class', 'ei-metroname').attr('x', (d) => d.xy[0] + (r(d) + 3) / kk).attr('y', (d) => d.xy[1]).attr('dy', '.32em').style('font-size', 11 / kk + 'px').style('stroke-width', 3 / kk + 'px').text((d) => d.a.n.split(/[-,]/)[0]);
      paint(); reArea(D, S, months, quarters); }).catch(() => { note.textContent = 'This state’s county data could not be loaded.'; }); };
  const pickArea = (kind, id) => { P.area = id; P.kind = kind; crumb(); gL.selectAll('.ei-metroline').remove();
    const ids = kind === 'metro' ? (S.metros[id].counties || []) : [id]; if (ids.length) gL.append('path').attr('class', 'ei-metroline').attr('d', path(topojson.merge(geo, geo.objects.counties.geometries.filter((q) => ids.includes(q.id)))));
    reArea(D, S, months, quarters); document.getElementById('re-area')?.scrollIntoView({block: 'nearest', behavior: 'smooth'}); };
  const home = () => { P.state = null; P.area = null; P.kind = null; S = null; stop(); options(); crumb(); fit(null); gC.selectAll('path').remove(); gM.selectAll('*').remove(); gL.selectAll('.ei-colines,.ei-metroline').remove(); paint(); reArea(D, null, months, quarters); };
  const crumb = () => { const b = (t, fn, cur) => { if (cur) { const s = h('strong', '', t); s.setAttribute('aria-current', 'true'); return s; } const x = h('button', 'ei-textbtn', t); x.type = 'button'; x.addEventListener('click', fn); return x; };
    const parts = [b('United States', home, !P.state)]; if (P.state) parts.push('›', b(D.states[P.state].n, () => { P.area = null; P.kind = null; crumb(); gL.selectAll('.ei-metroline').remove(); reArea(D, S, months, quarters); }, !P.area));
    if (P.area && S) parts.push('›', b(P.kind === 'metro' ? S.metros[P.area].n + ' metro area' : coName.get(P.area) + (P.state === '22' ? ' Parish' : P.state === '02' ? '' : ' County'), null, true)); crumbs.replaceChildren(...parts); };
  RE.where = (kind, id) => { const xy = kind === 'metro' ? centre(S?.metros[id]?.counties || []) : path.centroid(coF.find((f) => f.id === id)); return xy ? proj.invert(xy) : null; };
  RE.open = (fp, kind, id) => { if (fp !== P.state) { openState(fp); if (kind) reGet(`st/${D.states[fp].a}.json`).then(() => setTimeout(() => pickArea(kind, id), 0)); } else if (kind) pickArea(kind, id); box.scrollIntoView({block: 'nearest', behavior: 'smooth'}); }; RE.home = home;
  gS.selectAll('path').data(stF).join('path').attr('d', path).attr('class', 'ei-state').attr('tabindex', 0).attr('role', 'button').attr('aria-label', (f) => D.states[f.id].n)
    .on('pointermove', (ev, f) => { if (!P.state || f.id !== P.state || metric().level) tipOn(ev, D.states[f.id].n, D.states[f.id]); }).on('pointerleave', () => tip.attr('hidden', '')).on('click', (ev, f) => { if (f.id !== P.state) openState(f.id); }).on('keydown', (ev, f) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); openState(f.id); } });
  // ---- time
  const stop = () => { if (P.playing) { clearInterval(P.playing); P.playing = null; play.textContent = '▶ Play'; } };
  play.addEventListener('click', () => { if (P.playing) return stop(); if (idx() >= times().length - 1) P.t = 0; play.textContent = '❚❚ Pause'; P.playing = setInterval(() => { if (idx() >= times().length - 1) return stop(); P.t = idx() + 1; paint(); }, metric().quarterly ? 140 : 220); });
  slider.min = 0; slider.addEventListener('input', () => { stop(); P.t = +slider.value; paint(); }); latest.addEventListener('click', () => { stop(); P.t = null; paint(); });
  sel.addEventListener('change', () => { const was = metric().quarterly; P.metric = sel.value; if (!!metric().quarterly !== !!was) P.t = null; stop(); paint(); });
  el._size = () => document.querySelectorAll('#re-area [data-rechart]').forEach((e) => e._draw && e._draw());
  options(); crumb(); paint(); reArea(D, null, months, quarters);
  if (P.state) openState(P.state);
};

// ---- everything under the map, for the area that is selected
const reArea = (D, S, months, quarters) => { const root = document.getElementById('re-area'), nat = document.getElementById('re-national'); if (!root) return; const P = RE.pick;
  const a = P.area && S ? (P.kind === 'metro' ? S.metros[P.area] : S.counties[P.area]) : P.state ? D.states[P.state] : D.us, parent = P.area ? D.states[P.state] : P.state ? D.us : null, n = D.months.length - 1;
  if (nat) nat.hidden = !!P.state;
  const name = P.area && S ? (P.kind === 'metro' ? S.metros[P.area].n + ' metro area' : document.querySelector('.ei-crumbs [aria-current]')?.textContent) : a.n, pname = parent?.n;
  if (!a) { root.replaceChildren(h('p', 'ei-hint', 'Loading…')); return; }
  const last = (k) => a[k]?.[n], yo = (k) => a[k]?.[n] != null && a[k]?.[n - 12] ? 100 * (a[k][n] / a[k][n - 12] - 1) : null, sg = (v, u, d) => v == null ? '' : `${v > 0 ? '+' : ''}${fmt(v, u, d)}`;
  const t = last('temp'), cells = [['Market temperature', h('span', '', `${t ?? '—'} `, h('small', '', reWord(t))), t == null ? null : t >= 20 ? 'Red' : t <= -20 ? 'Blue' : null], ['Median asking price', h('span', '', last('lp') == null ? '—' : '$' + fmt(last('lp') * 1000, '', 0), h('small', '', ' ' + sg(yo('lp'), '%', 1)))], ['Price per sq ft', h('span', '', last('ppsf') == null ? '—' : '$' + last('ppsf'), h('small', '', ' ' + sg(yo('ppsf'), '%', 1)))],
    ['Homes for sale', h('span', '', fmt(last('act'), '', 0), h('small', '', ' ' + sg(yo('act'), '%', 0)))], ['Against normal', h('span', '', sg(last('inv'), '%', 0) || '—')], ['Days on market', h('span', '', last('dom') ?? '—')], ['With a price cut', h('span', '', last('cut') == null ? '—' : fmt(last('cut'), '%', 1))], a.aff ? ['Payment, share of income', h('span', '', a.aff[n] == null ? '—' : fmt(a.aff[n], '%', 0))] : ['Under contract per 100', h('span', '', last('pend') ?? '—')]];
  const street = P.area && RE.where ? (() => { const ll = RE.where(P.kind, P.area); if (!ll) return null; const l = h('a', 'ei-open', 'Street map ↗'); l.href = `https://www.openstreetmap.org/#map=${P.kind === 'metro' ? 9 : 10}/${ll[1].toFixed(3)}/${ll[0].toFixed(3)}`; l.target = '_blank'; l.rel = 'noopener'; return l; })() : null;
  const head = h('div', 'ei-partshead', h('h2', '', name), h('span', 'ei-muted', `Listings for ${reMonth(D.months[n])}` + (a.w ? ` · about ${reRound(a.w)} homes on the market ` : ' '), street));
  const charts = [['temp', 'Market temperature', '', 0, 1], ['ppsf_y', 'Asking price per sq ft, change over a year', '%', 1, 1], ['act', 'Homes for sale', '', 0, 0], ['inv', 'Homes for sale, against normal', '%', 0, 1], ['dom', 'Days on the market', '', 0, 0], ['cut', 'Listings with a price cut', '%', 1, 0], ['new', 'New listings in the month', '', 0, 0], ['pend', 'Under contract for each 100 for sale', '', 0, 0]];
  const yoyArr = (x) => x ? x.map((v, i) => v == null || x[i - 12] == null || !x[i - 12] ? null : 100 * (v / x[i - 12] - 1)) : [];
  const get = (o, k) => !o ? null : k === 'ppsf_y' ? yoyArr(o.ppsf) : o[k], same = (k) => !['act', 'new'].includes(k);
  const grid = h('div', 'ei-grid ei-three', ...charts.map(([k, title, unit, dec, zero]) => { const c = h('div', 'ei-chart ei-rechart'); c.dataset.rechart = k; c._draw = () => reLine(c, {name: title, times: months, unit, dec, zero, domain: k === 'temp' ? [-100, 100] : null, at: RE.pick.t, label: (i) => reMonth(D.months[i]), series: [{name: name.replace(/ metro area$/, ''), v: get(a, k) || []}, ...(parent && same(k) ? [{name: pname, v: get(parent, k) || [], ref: 1}] : [])]});
    return h('article', 'ei-card', h('h3', '', title), parent && same(k) ? h('p', 'ei-def', `Dashed: ${pname}`) : null, c); }));
  const kids = [head, strip(cells, 'four'), grid];
  // a state's own long history
  if (P.state && !P.area && S?.extra) { const X = S.extra, long = [];
    const one = (k, title, unit, dec, f, sub) => { if (!X[k]?.length) return; const rows = f ? f(X[k]) : X[k], c = h('div', 'ei-chart ei-rechart'), T = rows.map((r) => new Date(r[0] + '-01')); c.dataset.rechart = k; c._draw = () => reLine(c, {name: title, times: T, unit, dec, zero: unit === '%' && k === 'hpi', label: (i) => reMonth(rows[i][0]), series: [{name: a.n, v: rows.map((r) => r[1])}]}); long.push(h('article', 'ei-card', h('h3', '', title), h('p', 'ei-def', sub), c)); };
    one('hpi', 'House prices since 1976, change over a year', '%', 1, (x) => x.map((r, i) => [r[0], i >= 4 ? +(100 * (r[1] / x[i - 4][1] - 1)).toFixed(1) : null]).slice(4), 'FHFA index of repeat sales, quarterly');
    one('ur', 'Unemployment rate', '%', 1, (x) => x.slice(-360), 'Jobs drive housing demand; a rising rate comes before forced sales');
    one('permits', 'Building permits, homes a month', '', 0, (x) => x.slice(-360), 'New supply on its way');
    one('pop', 'Population', 'k', 0, (x) => x.slice(-50), 'Thousands of people, yearly');
    one('income', 'Median household income', '', 0, null, 'Dollars a year');
    one('own', 'Homeownership rate', '%', 1, null, 'Share of households that own');
    one('rvac', 'Rental vacancy rate', '%', 1, null, 'Share of rental homes standing empty');
    if (long.length) kids.push(h('h3', 'ei-subhead', `${a.n} over the Long Run`), h('div', 'ei-grid ei-three', ...long)); }
  // the areas inside this one
  const table = (title, rows, onPick, first) => { const m = reMetrics.filter((q) => ['temp', 'lp', 'ppsf_y', 'inv', 'dom', 'cut'].includes(q.k)), c = reColor(reM('temp'));
    const tb = h('table', 'ei-t ei-all ei-retable', h('thead', '', h('tr', '', h('th', '', first), ...m.map((q) => h('th', 'r', q.k === 'temp' ? 'Temperature' : q.k === 'lp' ? 'Asking price' : q.k === 'ppsf_y' ? 'Price/sq ft, 1 yr' : q.k === 'inv' ? 'Supply vs normal' : q.k === 'dom' ? 'Days' : 'Price cuts')), h('th', 'r', 'Homes listed'))),
      h('tbody', '', ...rows.map((r) => { const b = h('button', 'ei-textbtn', r.name); b.type = 'button'; b.addEventListener('click', () => onPick(r)); const sw = h('i', 'ei-tsw'); const tv = r.a.temp?.[n]; sw.style.background = tv == null ? 'transparent' : c(tv);
        return h('tr', '', h('th', '', b), ...m.map((q) => h('td', 'r', q.k === 'temp' ? h('span', 'ei-tcell', sw, `${tv ?? '—'}`) : reFmt(q, reVal(r.a, q, n)))), h('td', 'r ei-muted', fmt(r.a.w, '', 0))); })));
    return [h('h3', 'ei-subhead', title), h('div', 'ei-scroll', tb)]; };
  if (!P.state) kids.push(...table('Every State, Hottest First', Object.entries(D.states).map(([id, s]) => ({id, name: s.n, a: s})).sort((x, y) => (y.a.temp[n] ?? -999) - (x.a.temp[n] ?? -999)), (r) => RE.open(r.id), 'State'));
  else if (S && !P.area) { const ms = Object.entries(S.metros).map(([id, s]) => ({id, name: s.n, a: s})).sort((x, y) => y.a.w - x.a.w), cs = Object.entries(S.counties).map(([id, s]) => ({id, name: document.querySelector(`.ei-county`) ? (d3.selectAll('.ei-county').data().find((f) => f.id === id)?.properties.name || id) : id, a: s})).sort((x, y) => y.a.w - x.a.w);
    if (ms.length) kids.push(...table(`Metro Areas in ${a.n}, Largest First`, ms.slice(0, 40), (r) => RE.open(P.state, 'metro', r.id), 'Metro area'));
    kids.push(...table(`Counties in ${a.n}, Largest First`, cs.slice(0, 60), (r) => RE.open(P.state, 'county', r.id), 'County')); }
  else if (S && P.kind === 'metro') { const ids = S.metros[P.area].counties || [], cs = ids.filter((id) => S.counties[id]).map((id) => ({id, name: d3.selectAll('.ei-county').data().find((f) => f.id === id)?.properties.name || id, a: S.counties[id]})).sort((x, y) => y.a.w - x.a.w);
    if (cs.length > 1) kids.push(...table('Counties in This Metro Area', cs, (r) => RE.open(P.state, 'county', r.id), 'County')); }
  root.replaceChildren(...kids); root.querySelectorAll('[data-rechart]').forEach((c) => c._draw());
};
dash.draw('rehead', (el) => { const i = find('realestate', 'id', 'now'); if (!i) return;
  const sg = (v, d = 0) => `${v > 0 ? '+' : ''}${fmt(v, '%', d)}`;
  el.replaceChildren(strip([['Market temperature', h('span', '', `${i.temp} `, h('small', '', reWord(i.temp))), i.temp >= 20 ? 'Red' : i.temp <= -20 ? 'Blue' : null], ['A year ago', `${i.temp_year_ago}`], ['Median asking price', '$' + fmt(i.price, '', 0)], ['Price per sq ft, 1 yr', sg(i.ppsf_change, 1)], ['Homes for sale, 1 yr', sg(i.listings_change)], ['Against normal', sg(i.listings_vs_normal)], ['30-year mortgage', fmt(i.rate, '%', 2)], ['Payment, share of income', i.payment_share == null ? '—' : fmt(i.payment_share, '%', 0)]], 'four'),
    h('p', 'ei-p ei-gap', `In ${d3.utcFormat('%B %Y')(new Date(i.month))} the national market read ${i.temp} on a scale from -100 (a deep buyers’ market) to +100 (a frenzied sellers’ market), against ${i.temp_year_ago} a year earlier. ${i.states_cold} of ${i.states} states are cool or cold and ${i.states_hot} are warm or hot. Hottest: ${i.hottest}. Coldest: ${i.coldest}. Homes take ${i.days} days to sell against a normal ${i.days_normal} for the month, and ${fmt(i.cuts, '%', 0)} of listings have had a price cut against a normal ${fmt(i.cuts_normal, '%', 0)}.`)); });
body('recheck', 're_check', (rows) => rows.slice().sort((a, b) => a.order - b.order).map((r) => tr(r.id, [[r.reading], [r.range], [fmt(+r.cases, '', 0), 'r'], [`${r.median > 0 ? '+' : ''}${fmt(+r.median, '%', 1)}`, 'r'], [`${r.low > 0 ? '+' : ''}${fmt(+r.low, '%', 1)}`, 'r'], [`${r.high > 0 ? '+' : ''}${fmt(+r.high, '%', 1)}`, 'r'], [fmt(+r.fell, '%', 0), 'r']])), 7);
body('restates', 're_states', (rows) => rows.map((r) => { const sg = (v, d) => v == null ? '—' : `${v > 0 ? '+' : ''}${fmt(+v, '%', d)}`; return tr(r.id, [[r.state], [`${r.temp ?? '—'} ${reWord(r.temp)}`, 'r'], [r.price == null ? '—' : '$' + fmt(+r.price, '', 0), 'r'], [sg(r.ppsf_change, 1), 'r'], [sg(r.listings_vs_normal, 0), 'r'], [r.days ?? '—', 'r'], [r.cuts == null ? '—' : fmt(+r.cuts, '%', 1), 'r'], [r.payment_share == null ? '—' : fmt(+r.payment_share, '%', 0), 'r']]); }), 8);
dash.draw('reline', (el) => { const i = find('realestate', 'id', 'now'); if (!i) return el.replaceChildren();
  el.replaceChildren(h('span', '', h('strong', '', 'Housing market: '), `temperature ${i.temp} (${reWord(i.temp).toLowerCase()}), against ${i.temp_year_ago} a year ago. ${i.states_cold} of ${i.states} states are cool or cold. `), goTo('realestate', 'See the map')); });
