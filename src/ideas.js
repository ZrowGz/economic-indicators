
// ---------------------------------------------------------------- trade ideas: Claude's, from data/notes/ideas.json, with tracking and ratios from src/ideas.py. Not advice, and the page says so.
const sideWord = {long: 'Long', short: 'Short', hedge: 'Hedge', pair: 'Pair'}, horizonWord = {short: 'Short term', long: 'Long term'}, horizonNote = {short: 'days to a few weeks', long: 'months'};
const PLAN = [['add', 'Add'], ['trim', 'Trim'], ['target', 'Take profit'], ['stop', 'Get out']], statusTone = {'Stop reached': 'bad', 'Target reached': 'ok', 'Trim level reached': 'ok', 'In the add zone': 'warn', Waiting: 'warn'};
let ideaPick = 'all'; const ideaSet = {};                                             // what the reader chose on each card: way, size, prices, currency
const sideTag = (r) => { const s = h('span', 'ei-side', sideWord[r.side] || r.side); s.dataset.side = r.side; return s; };
const lvl = (v, unit) => v === null || v === undefined ? '—' : d3.format(Math.abs(v) >= 1000 ? ',.0f' : ',.2f')(v) + (unit || ''), usd = (v) => (v < 0 ? '−$' : '$') + d3.format(',.0f')(Math.abs(v));
const pctOf = (plan, t, k) => plan[k] === null || plan[k] === undefined ? null : plan.basis === 'level' ? (t ? (plan.dir || 1) * (plan[k] - t.start) * (plan.per_point || 1) : null) : plan[k];   // a level as a percent gain or loss for the trade
const numIn = (label, st, key, redo, ph, mark) => { const i = h('input', 'ei-num'); i.type = 'text'; i.inputMode = 'decimal'; i.value = st[key] ?? ''; i.placeholder = ph || ''; i.dataset.k = key; i.setAttribute('aria-label', label); i.addEventListener('input', () => { st[key] = i.value; if (mark) mark(); redo(); }); return h('label', 'ei-field', h('span', '', label), i); };
const amt = (s) => { const v = parseFloat(String(s ?? '').replace(/[$,\s]/g, '')); return Number.isFinite(v) && v > 0 ? v : null; };
const O = (v) => { const x = J(v); return Array.isArray(x) ? null : x; };                                  // an object, or nothing
// A currency trade set up with futures or funds: what one contract is worth, how many of each side, what is left over, and what to type into a broker's pairs screen
const fxSetup = (r, st, v, plan, redo) => { const Y = O(r.yen); if (!Y) return [];
  const L = v ? O(v.leg) : null, inst = st.inst || 'fut', fund = inst === 'fund', sw = st.match === 'swings' && !!L, f0 = d3.format(',.0f'), f2 = d3.format('.2f');
  const sym = (g) => fund ? g.fund : '/' + (inst === 'micro' ? g.micro : g.future), units = (g) => fund ? 1 : inst === 'micro' ? g.micro_size : g.size, pk = (g) => fund ? 'p_' + g.fund : 'p_fut_' + g.ccy, px = (g) => amt(st[pk(g)]) ?? (fund ? null : g.usd), sig = (x) => d3.format(x < .1 ? '.7f' : x < 10 ? '.4f' : '.2f')(x);
  const stop = plan.stop ? Math.abs(plan.stop) : null;
  const E = amt(st.size), py = px(Y), po = L ? px(L) : null, ny = py ? py * units(Y) : null, no = po ? po * units(L) : null, m = sw ? L.swing / Y.swing : 1, piece = fund ? 'share' : 'contract';
  const set = (key, opts, label) => { const g = h('div', 'ei-range', ...opts.map(([k, t]) => { const b = h('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', (st[key] || opts[0][0]) === k); b.addEventListener('click', () => { st[key] = k; redo(); }); return b; })); g.setAttribute('role', 'group'); g.setAttribute('aria-label', label); return g; };
  const out = [h('p', 'ei-plantop', h('strong', '', 'Set it up')), h('div', 'ei-mix', h('div', 'ei-mix ei-pair', h('span', '', 'With'), set('inst', [['fut', 'Futures'], ['micro', 'Micro futures'], ['fund', 'Funds']], 'Instrument')), ...(L ? [h('div', 'ei-mix ei-pair', h('span', '', 'Match'), set('match', [['dollars', 'Equal dollars'], ['swings', 'Equal swings']], 'How the two sides are matched'))] : [])),
    h('div', 'ei-fields', numIn(L ? 'Each side ($)' : 'Position size ($)', st, 'size', redo, '', () => { st.by = 'size'; }), ...(stop ? [numIn('Or the most to lose at the stop ($)', st, 'risk', redo, '', () => { st.by = 'risk'; })] : []),
      numIn(`${sym(Y)} price`, st, pk(Y), redo, fund ? 'share price' : sig(Y.usd)), ...(L ? [numIn(`${sym(L)} price`, st, pk(L), redo, fund ? 'share price' : sig(L.usd))] : []))];
  const say = (t) => out.push(h('p', 'ei-src', t));
  if (!ny || (L && !no)) { say(`Enter the ${fund ? 'share price of each fund' : 'prices'} to see how many ${piece}s make up each side. The site has no fund prices of its own.`); return out; }
  if (!E) { say('Enter a size, or the most you are willing to lose at the stop.'); return out; }
  const nO = L ? Math.max(1, Math.round(E / no)) : 0, nY = Math.max(1, Math.round((L ? nO * no * m : E) / ny)), vY = nY * ny, vO = nO * no, base = L ? vO : vY, one = (g, n) => fund ? ['$' + d3.format(',.2f')(n)] : [usd(n), h('small', '', `${d3.format(',')(units(g))} ${g.ccy}`)];
  out.push(h('div', 'ei-scroll', h('table', 'ei-t ei-yctable', h('thead', '', h('tr', '', h('th', '', ''), h('th', 'r', `One ${piece}`), h('th', 'r', 'Number'), h('th', 'r', 'Nominal value'))),
    h('tbody', '', h('tr', '', h('th', '', 'Buy ' + sym(Y), h('small', '', 'Japanese yen')), h('td', 'r', ...one(Y, ny)), cellR(f0(nY)), cellR(usd(vY))), ...(L ? [h('tr', '', h('th', '', 'Sell ' + sym(L), h('small', '', v.name)), h('td', 'r', ...one(L, no)), cellR(f0(nO)), cellR(usd(vO)))] : [])))));
  const facts = [], notes = [], lv = PLAN.map(([k, word]) => [word, plan[k]]).filter(([, p]) => typeof p === 'number'), typed = amt(st[pk(Y)]) && (!L || amt(st[pk(L)]));
  if (Math.abs(base / E - 1) > .2) facts.push(['Size', `The nearest whole set is ${usd(base)} a side, not the ${usd(E)} asked for.${fund ? '' : inst === 'micro' ? ' Funds can be sized more finely.' : ' Micro futures or funds get closer.'}`]);
  if (L) { const want = no * m / ny, near = []; for (let a = 1; a <= 8 && near.length < 3; a++) { const b = Math.round(a * want), err = b / (a * want) - 1; if (b && Math.abs(err) < .04 && !near.some((q) => q.b * a === q.a * b)) near.push({a, b, err}); }
    const gap = vY - vO * m;
    facts.push(['Ratio', `${f2(want)} ${sym(Y)} for each ${sym(L)}${fund ? '' : near.length ? '. Close whole sets: ' + near.map((q) => `${q.b} to ${q.a} (${Math.abs(q.err) < .005 ? 'even' : `${d3.format('.1f')(Math.abs(q.err) * 100)}% ${q.err > 0 ? 'heavy' : 'light'} on yen`})`).join(', ') : '. No small whole set is within 4%'}`]);
    facts.push(['Left over', sw ? `${usd(Math.abs(vO - vY))} ${vO > vY ? 'more' : 'less'} ${L.ccy} sold than yen bought, by design` : Math.abs(gap) < base * .002 ? 'Nothing to speak of: the sides are even' : `${usd(Math.abs(gap))} ${gap > 0 ? 'more' : 'less'} yen than ${L.ccy}, which is a plain ${gap > 0 ? 'long' : 'short'}-yen position against the dollar`]);
    notes.push(sw ? `Equal swings holds fewer dollars of the currency that moves more: the yen has swung ${Y.swing}% a year against the dollar and the ${v.name.toLowerCase()} ${L.swing}%. The difference between the two sides is a position ${vO > vY ? 'in favor of' : 'against'} the dollar, so this is no longer purely yen against the ${v.name.toLowerCase()}.`
      : `Equal dollars takes the dollar out of the trade: sell a dollar amount of ${L.ccy}, buy the same dollar amount of yen, and what is left is yen against the ${v.name.toLowerCase()}. That is the standard ratio for a currency pair. The yen has swung ${Y.swing}% a year against the dollar and the ${v.name.toLowerCase()} ${L.swing}%.`,
      `Against the dollar the two have moved with a correlation of ${f2(L.together)} over the past six months (1 is in step, 0 is unrelated). The more they move together, the less the pair swings compared with either side alone.`); }
  if (lv.length) facts.push([`On ${usd(base)}${L ? ' a side' : ''}`, lv.map(([word, p]) => `${word.toLowerCase()} ${p > 0 ? '+' : '−'}${usd(Math.abs(base * p / 100))}`).join(' · ') + ` · each 1% is ${usd(base / 100)}`]);
  const rate = L ? po / py : 1 / py, lvls = (f) => lv.map(([word, p]) => `${word.toLowerCase()} ${f(p)}`).join(' · ');
  if (lv.length) facts.push(['Levels', fund ? (L ? `${sym(Y)} divided by ${sym(L)} is ${sig(py / po)} now: ` + lvls((p) => sig(py / po / (1 - p / 100))) : `${sym(Y)} is ${sig(py)} now: ` + lvls((p) => sig(py / (1 - p / 100))))
    : L ? `These prices make ${f2(rate)} yen per ${L.ccy}: ` + lvls((p) => f2(rate * (1 - p / 100))) : `${sym(Y)} at ${sig(py)} is ${f2(rate)} yen per dollar: ` + lvls((p) => sig(py / (1 - p / 100)))]);
  if (L && !fund) { facts.push(['In Thinkorswim', `Pairs Trader: left side ${sym(L)}, quantity ${nO}; right side ${sym(Y)}, quantity ${nY}; then Sell Pair, which sells the left and buys the right. To chart the rate use the symbol ${sym(L)}/${sym(Y)}, which reads in yen per ${L.ccy} like the levels here.`]);
    notes.push(`A chart formula that subtracts one price from the other, such as ${sym(L)}-12*${sym(Y)}, mixes dollars per ${L.ccy} with dollars per yen, so its number is not the trade’s gain. Dividing one by the other gives the exchange rate. Check the order ticket before sending: it should show ${sym(L)} sold and ${sym(Y)} bought.`); }
  if (typed && L && !fund) notes.push('Futures prices give a rate a little below the one in the plan above, because a future already includes the gap between the two interest rates.');
  notes.push(fund ? 'Nominal value is shares times price. Shorting a fund needs a margin account and costs a borrowing fee.' : `Contract sizes are CME’s. Prices are dollars for one unit of the currency; the faint ones are the Federal Reserve’s rates for ${dayOf(Y.on)}, so type the futures prices from your own screen. Nominal value is the whole position, not the deposit your broker asks for.`);
  out.push(h('dl', 'ei-notes ei-setup', ...facts.flatMap(([a, c]) => [h('dt', '', a), h('dd', '', c)])), (() => { const d = h('details', 'ei-det', h('summary', '', 'How to read this'), ...notes.map((t) => h('p', 'ei-src', t))); d.open = !!st.help; d.addEventListener('toggle', () => { st.help = d.open; }); return d; })());
  return out; };
const ideaCard = (r) => {
  const st = ideaSet[r.id] ||= {way: 0, size: '10,000', ccy: 'USD'}, plan = J(r.plan), legs = J(r.legs), ways = J(r.ways), versus = J(r.versus), pair = O(r.pair), srcs = J(r.sources), pages = J(r.pages).filter((p) => document.getElementById(p));
  const isPair = r.kind === 'pair', lng = legs.find((g) => g.side === 'long'), sht = legs.find((g) => g.side === 'short'), box = h('div', 'ei-plan'), waysBox = h('div', 'ei-ways'), row = (t, v) => v ? [h('dt', '', t), h('dd', '', v)] : [];
  const fill = () => { const act = box.contains(document.activeElement) ? document.activeElement : null, ak = act?.dataset?.k, pos = act?.selectionStart, stopPct = plan.stop ? Math.abs(plan.stop) : null;
    if (versus.length && stopPct) { if (st.by === 'risk') { if (amt(st.risk)) st.size = d3.format(',.0f')(amt(st.risk) / stopPct * 100); } else st.risk = amt(st.size) ? d3.format(',.0f')(amt(st.size) * stopPct / 100) : ''; }      // size and risk at the stop are two ways to say the same thing
    const v = versus.find((q) => q.ccy === st.ccy), t = O(v ? v.track : r.track), follows = v ? `Yen per ${v.name.toLowerCase().replace('us ', '').replace('british ', '').replace('australian', 'Australian').replace('swiss', 'Swiss').replace('canadian', 'Canadian')}` : r.follows, size = amt(st.size), entry = amt(st.price), dirOwn = r.side === 'short' ? -1 : 1;
    const head = ['', ...(isPair ? [] : [follows || 'Level']), isPair ? 'The pair' : 'For the trade', ...(entry ? ['Your price'] : []), ...(size ? [`On ${usd(size)}`] : []), 'Reached'];
    const rows = PLAN.filter(([k]) => plan[k] !== null && plan[k] !== undefined).map(([k, word]) => { const p = pctOf(plan, t, k), at = t?.levels?.[k], when = t?.reached?.[k];
      return h('tr', '', h('th', '', word), isPair ? null : h('td', '', t ? lvl(at, r.unit) : 'from your entry'), h('td', '', p === null ? '—' : pct(p, 1)), entry ? h('td', '', p === null ? '—' : lvl(entry * (1 + dirOwn * p / 100))) : null, size ? h('td', '', p === null ? '—' : usd(size * p / 100)) : null, h('td', '', when ? dayOf(when) : '')); });
    const state = r.trigger ? 'Waiting' : t?.status || 'Open', tag = h('span', 'ei-wtag', state + (t?.status_on ? ' ' + dayOf(t.status_on) : '')); if (statusTone[state]) tag.dataset.tone = statusTone[state];
    const line = !t ? 'Not opened yet: the levels count from your own entry.' : isPair ? `${lng.what} ${pct(lng.move, 1)} and ${sht.what.toLowerCase()} ${pct(sht.move, 1)} since ${dayOf(t.start_on)}. The pair: ${t.gain === null ? 'no change yet' : pct(t.gain, 1)}.`
      : `${follows}: ${lvl(t.start, r.unit)} at entry (${dayOf(t.start_on)}), ${lvl(t.now, r.unit)} now${t.gain === null ? '' : `, which is ${pct(t.gain, 1)} for this idea`}.`;
    const pick = versus.length ? h('div', 'ei-mix', h('span', '', 'Long yen against'), h('div', 'ei-range', ...versus.map((q) => { const b = h('button', '', q.ccy); b.type = 'button'; b.title = q.name; b.setAttribute('aria-pressed', q.ccy === st.ccy); b.addEventListener('click', () => { st.ccy = q.ccy; fill(); }); return b; }))) : null;
    const carry = v ? h('p', 'ei-src', `${v.pair}: ${v.note} ${v.carry === null ? '' : v.carry > 0 ? `Holding it costs about ${d3.format('.1f')(v.carry)} points a year in interest.` : `Holding it earns about ${d3.format('.1f')(-v.carry)} points a year in interest.`} It has swung about ${v.swing}% a year lately.${v.fund && v.ccy !== 'USD' ? ` With funds: long FXY and short ${v.fund}.` : ''}`) : null;
    // sizes: one side for a single trade, both sides and the futures count for a pair
    const fields = [numIn(isPair ? 'Long side ($)' : 'Position size ($)', st, 'size', fill)], out = [];
    if (r.kind === 'single') fields.push(numIn('Your entry price', st, 'price', fill, 'optional'));
    if (isPair && pair) {
      out.push(`Ratio: ${d3.format('.2f')(pair.short_per_long)} short for each 1.00 long, so that both sides swing by about the same amount (from ${pair.days} trading days before entry).`);
      if (size) out.push(`Long ${usd(size)} of ${lng.fund || lng.what}; short ${usd(size * pair.short_per_long)} of ${sht.fund || sht.what}.`);
      if (lng.future && sht.future) { fields.push(numIn(`${lng.future.symbol} price`, st, 'pl', fill, 'futures price'), numIn(`${sht.future.symbol} price`, st, 'ps', fill, 'futures price')); const a = amt(st.pl), b = amt(st.ps);
        out.push(a && b && size ? `Futures: one ${lng.future.symbol} is ${usd(a * lng.future.per_point)} and one ${sht.future.symbol} is ${usd(b * sht.future.per_point)}, so about ${d3.format('.1f')(size / (a * lng.future.per_point))} ${lng.future.symbol} long against ${d3.format('.1f')(size * pair.short_per_long / (b * sht.future.per_point))} ${sht.future.symbol} short. Round to whole contracts and keep the proportion.`
          : `Futures: enter both prices for the number of contracts. ${lng.future.symbol} is $${lng.future.per_point} a point and ${sht.future.symbol} is $${sht.future.per_point} a point.`); }
    }
    box.replaceChildren(...[h('p', 'ei-plantop', h('strong', '', 'The plan'), tag), pick, h('div', 'ei-scroll', h('table', 'ei-t ei-yctable ei-plant', h('thead', '', h('tr', '', ...head.map((x) => h('th', '', x)))), h('tbody', '', ...rows))),
      h('p', 'ei-src', line + (plan.until ? ` Time limit: ${dayOf(plan.until, '%B %-d, %Y')}.` : '')), carry, plan.note ? h('p', 'ei-plannote', plan.note) : null, ...(versus.length ? fxSetup(r, st, v, plan, fill) : [h('div', 'ei-fields', ...fields), ...out.map((x) => h('p', 'ei-src', x))])].filter(Boolean));
    if (ak) { const n = [...box.querySelectorAll('input')].find((q) => q.dataset.k === ak); if (n) { n.focus(); try { n.setSelectionRange(pos, pos); } catch (e) { /* not a text field */ } } }
  };
  const showWay = () => { const w = ways[st.way] || ways[0]; if (!w) return waysBox.replaceChildren();
    waysBox.replaceChildren(h('div', 'ei-mix', h('strong', '', 'Ways to do it'), h('div', 'ei-range', ...ways.map((q, i) => { const b = h('button', '', q.label); b.type = 'button'; b.setAttribute('aria-pressed', i === st.way); b.addEventListener('click', () => { st.way = i; showWay(); }); return b; }))), h('p', '', w.how), h('p', 'ei-src', h('strong', '', 'Most you can lose: '), w.loss)); };
  fill(); showWay();
  const c = h('article', 'ei-idea', h('p', 'ei-ideatop', sideTag(r), h('span', 'ei-cap', `${horizonWord[r.horizon]}: ${horizonNote[r.horizon]}`)),
    h('h3', '', r.title), r.trigger ? h('p', 'ei-ideawait', r.trigger) : null, h('p', 'ei-ideatrade', h('strong', '', 'The trade: '), r.trade), h('p', '', r.why),
    h('dl', 'ei-ideadl', ...row('Next test', r.test), ...row('It is working if', r.confirm), ...row('I am wrong if', r.wrong), ...row('Main risk', r.risk)), box, waysBox,
    h('p', 'ei-links', h('span', 'ei-muted', `Opened ${dayOf(r.opened, '%b %-d, %Y')} · the data:`), ...pages.map((p) => goTo(p, document.querySelector(`.ei .ei-sub-tabs .ei-tab[data-go="${p}"]`)?.textContent || pageName(p)))),
    srcs.length ? h('details', 'ei-det', h('summary', '', `Sources (${srcs.length})`), h('ol', 'ei-srcs', ...srcs.map((q) => h('li', '', src(q.url, q.title))))) : null);
  c.dataset.side = r.side; return c;
};
dash.draw('ideas', (el) => {
  const all = ready(el, 'ideas'); if (!all) return;
  const rows = all.filter((r) => r.status === 'open' && (ideaPick === 'all' || (ideaPick === 'pair' ? r.kind === 'pair' : r.horizon === ideaPick)));
  el.replaceChildren(...(rows.length ? rows.map(ideaCard) : [h('p', 'ei-muted', 'No open ideas of this kind right now.')]));
});
dash.draw('ideasclosed', (el) => {
  const all = ready(el, 'ideas'); if (!all) return;
  const rows = all.filter((r) => r.status === 'closed').sort((a, b) => d3.descending(a.closed, b.closed)), first = d3.min(all, (r) => r.opened);
  if (!rows.length) { el.replaceChildren(h('p', 'ei-muted', `None closed yet. The first ideas were opened on ${dayOf(first, '%B %-d, %Y')}.`)); return; }
  const resultWord = {right: 'Right', wrong: 'Wrong', mixed: 'Mixed'};
  el.replaceChildren(h('div', 'ei-scroll', h('table', 'ei-t ei-all ei-wt', h('thead', '', h('tr', '', ...['Idea', 'Side', 'Opened', 'Closed', 'Result', 'On what it followed', 'What happened'].map((t) => h('th', '', t)))),
    h('tbody', '', ...rows.map((r) => { const t = O(r.track); return h('tr', '', h('td', '', r.title), h('td', '', sideTag(r)), h('td', '', dayOf(r.opened)), h('td', '', dayOf(r.closed)), h('td', '', resultWord[r.result] || r.result || '—'), h('td', '', t && t.gain !== null ? pct(t.gain, 1) : '—'), h('td', '', r.outcome)); })))));
});
// Sector pairs found by rule: a screen to start from, not ideas
dash.draw('pairscreen', (el) => {
  const rows = ready(el, 'pairscreen'); if (!rows) return;
  if (!rows.length) { el.replaceChildren(h('p', 'ei-muted', 'The rule finds no pair today: no sector is both rising with room to improve while another is stretched with profits at a peak.')); return; }
  el.replaceChildren(h('div', 'ei-scroll', h('table', 'ei-t ei-all', h('thead', '', h('tr', '', ...['Long', 'Short', '3-month gap', 'Short per 1.00 long', 'Move together', 'Funds', 'Futures'].map((t, i) => h('th', i > 1 && i < 5 ? 'r' : '', t)))),
    h('tbody', '', ...rows.map((r) => h('tr', '', h('td', '', h('strong', '', r.long), h('br'), h('span', 'ei-muted', `${r.long_stage}, ${String(r.long_business).toLowerCase()}`)), h('td', '', h('strong', '', r.short), h('br'), h('span', 'ei-muted', `${r.short_stage}, ${String(r.short_business).toLowerCase()}`)),
      cellR(pct(r.gap_3m, 1)), cellR(d3.format('.2f')(r.ratio)), cellR(d3.format('.2f')(r.together)), h('td', '', `${r.long_fund} / ${r.short_fund}`), h('td', '', `${r.long_future} ($${r.long_per_point}) / ${r.short_future} ($${r.short_per_point})`)))))));
});
// One line on the overview, so the ideas are never more than a click away
dash.draw('idealine', (el) => {
  const all = ready(el, 'ideas'); if (!all) return;
  const rows = all.filter((r) => r.status === 'open'); if (!rows.length) { el.replaceChildren(); return; }
  el.replaceChildren(h('strong', '', 'Trade ideas'), ...rows.map((r) => { const b = h('button', 'ei-ideachip', sideTag(r), r.name); b.type = 'button'; b.title = r.title; b.addEventListener('click', () => show('ideas', true)); return b; }), h('span', 'ei-muted', 'Not financial advice'));
});
$('[data-idea]').forEach((b) => b.addEventListener('click', () => { ideaPick = b.dataset.idea; $('[data-idea]').forEach((c) => c.setAttribute('aria-pressed', c === b)); dash.draw('ideas'); }));
