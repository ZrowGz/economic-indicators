// Stands in for the `dash` object the page gets on Claude, so the same page code runs from a plain file.
(() => {
  const D = window.DATA, draws = new Map(), calcs = new Map();
  D.history = Object.entries(D.history).flatMap(([s, rows]) => rows.map(([d, v]) => ({s, d, v})));
  const paint = (name) => document.querySelectorAll(`[data-draw="${name}"]`).forEach((el) => {
    if (!el.closest('[hidden]') && draws.has(name)) draws.get(name)(el);
  });
  let queued = false;
  const all = () => { if (queued) return; queued = true; queueMicrotask(() => { queued = false; for (const n of draws.keys()) paint(n); }); };
  window.dash = {
    colors: [1, 2, 3, 4, 5].map((i) => `var(--series-${i})`),
    data(id) {
      if (calcs.has(id)) { const c = calcs.get(id); D[id] = c.fn(...c.inputs.map((k) => D[k])); calcs.delete(id); }
      return D[id] ? {status: 'ok', data: D[id]} : {status: 'missing', data: []};
    },
    calc: (id, def) => { calcs.set(id, def); },
    draw(name, fn) { if (fn) { draws.set(name, fn); all(); } else paint(name); },
    setLink: (id) => history.replaceState(null, '', '#' + id),
  };
  // Opening a hidden area draws it; so does a change of width
  for (const page of document.querySelectorAll('.ei-page')) new MutationObserver(all).observe(page, {attributes: true, attributeFilter: ['hidden']});
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => paint('chart'), 120); });
  addEventListener('beforeprint', () => { for (const n of draws.keys()) paint(n); });
})();
