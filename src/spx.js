// ---------------------------------------------------------------- S&P 500 options (optional: data/sections.json switches it off)
const rankZones = [[0, 10, 'warn'], [10, 90, 'flat'], [90, 100, 'warn']];
const gv = (g, v = g.value) => v === null || v === undefined ? '—' : fmt(+v, g.unit || '', +g.decimals);
Object.assign(names, {o_pcraw: 'Each day', o_pcspx: '10-day average', o_vix: '1 month (VIX)', o_rv: 'Actual, last month', o_vix9d: '9 days', o_vix3m: '3 months', o_vix1y: '1 year'});
dash.draw('spxhead', (el) => {
  const i = find('spx', 'id', 'now'), gs = dash.data('spx_gauges'); if (!i || gs.status !== 'ok') return; const G = Object.fromEntries(gs.data.map((g) => [g.id, g]));
  const cell = (k, t) => G[k] ? [[t || G[k].name, withDial(meter(G[k].rank, rankZones, 46, G[k].name + ' against its past five years'), h('b', '', gv(G[k])))]] : [];
  el.replaceChildren(h('h2', 'ei-lead', tc(i.headline)), strip([['Expected move, 1 month', '±' + fmt(+i.month_move, '%', 1)], ...cell('vix', 'VIX'), ...cell('term'), ...cell('skew', 'SKEW'), ...cell('pcspx', 'Put/call ratio'), ['Unusual states now', String(i.states_on)]], 'hero'), h('p', 'ei-p ei-gap', i.summary),
    h('p', 'ei-src', `Index readings to ${dayOf(i.as_of, '%b %-d, %Y')}` + (i.put_call_to ? `, put/call statistics to ${dayOf(i.put_call_to, '%b %-d')}` : '') + '. The meters show where each reading sits in its own past five years.'));
});
dash.draw('spxgauges', (el) => {
  if (el.closest('[hidden]')) return; const rows = ready(el, 'spx_gauges'); if (!rows) return; const go = [];
  el.replaceChildren(...rows.map((g) => { const c = h('article', 'ei-card ei-gauge'), ch = h('div', 'ei-chart ei-short');
    c.append(h('div', 'ei-top', h('h3', '', g.name)), h('div', 'ei-gaugerow', meter(g.rank, rankZones, 92, g.name + ' against its past five years'), h('div', '', h('b', 'ei-big', gv(g)), h('small', '', `${cap(g.word)} · higher than ${g.rank}% of the past five years`))),
      h('p', 'ei-gap', g.read), h('p', 'ei-def', g.what), ch, h('p', 'ei-src', `A month ago ${gv(g, g.month_ago)} · a year ago ${gv(g, g.year_ago)} · to ${dayOf(g.as_of)}`));
    go.push(() => plot(ch, {id: g.series, s: g.series, name: g.name, unit: (g.unit || '').trim() === 'pts' ? '' : g.unit || '', dec: g.decimals, freq: 'D', ...(g.id === 'term' ? {ref: 1} : g.id === 'vrp' ? {ref: 0} : {})})); return c; }));
  go.forEach((f) => f());
});
dash.draw('spxterm', (el) => {
  if (el.closest('[hidden]')) return; const d = ready(el, 'spx_term'); if (!d) return; const rows = d.map((r) => ({...r, x: r.horizon, title: r.horizon}));
  simple(el, {rows, x: d3.scalePoint().domain(rows.map((r) => r.x)), xt: () => rows.map((r) => r.x), xf: (v) => el.clientWidth < 460 ? ({'1 day': '1d', '9 days': '9d', '1 month': '1m', '3 months': '3m', '6 months': '6m', '1 year': '1y'}[v] || v) : v, unit: '', dec: 1, lines: [{k: 'now', name: 'Now', color: dash.colors[0], w: 2.5}, {k: 'week_ago', name: 'A week ago', color: dash.colors[1]}, {k: 'month_ago', name: 'A month ago', color: dash.colors[2]}, {k: 'year_ago', name: 'A year ago', color: dash.colors[3]}],
    label: 'Implied volatility of the S&P 500 by horizon, from one day to one year: ' + rows.map((r) => `${r.horizon} ${r.now}`).join(', ') + '.'});
});
const versus = (v, all, unit = '%') => h('td', 'r', v === null ? '—' : (v > 0 && unit === '%' && all !== undefined ? '+' : '') + fmt(v, unit, unit === '%' && all !== undefined ? 1 : 0), h('small', 'ei-new', 'all days ' + (all > 0 ? '+' : '') + fmt(all, unit, 1)));
body('spxtests', 'spx_tests', (rows) => [...rows].sort((a, b) => b.on_now - a.on_now).map((r) => { const t = h('tr', '', h('th', '', r.state, r.on_now ? h('small', 'ei-new ei-on', 'True now') : null), cellR(`${d3.format(',')(r.days)} days in ${r.episodes} spells`), cellR(String(r.since)), versus(r.m1, r.m1_all), h('td', 'r', r.m1_up + '%', h('small', 'ei-new', 'all days ' + r.m1_up_all + '%')), versus(r.m1_worst, r.m1_worst_all), versus(r.m3, r.m3_all));
  t.dataset.key = r.id; t.firstChild.scope = 'row'; if (r.on_now) t.dataset.on = ''; return t; }), 7);
dash.draw('spxoi', (el) => { const i = find('spx', 'id', 'now'); if (!i || !i.put_oi) return el.replaceChildren();
  el.textContent = `Open S&P 500 index option contracts: ${d3.format(',.1f')(i.put_oi / 1e6)} million puts and ${d3.format(',.1f')(i.call_oi / 1e6)} million calls, or ${fmt(+i.oi_ratio, '', 2)} puts for each call` + (i.oi_rank !== null ? `, higher than ${i.oi_rank}% of the past five years.` : '.'); });
redraw.push('spxgauges', 'spxterm');
