// Stands in for the `dash` object the page gets on Claude, so the same page code runs from a plain file.
(() => {
  const FILES = window.FILES, D = {}, draws = new Map(), calcs = new Map(), loaders = new Map();
  const paint = (name) => document.querySelectorAll(`[data-draw="${name}"]`).forEach((el) => { if (!el.closest('[hidden]') && draws.has(name)) draws.get(name)(el); });
  let queued = false;
  const all = () => { if (queued) return; queued = true; queueMicrotask(() => { queued = false; for (const n of draws.keys()) paint(n); }); };
  const get = (id) => {
    if (!(id in D)) {
      if (loaders.has(id)) D[id] = loaders.get(id).fn({answer: id === 'history' ? FILES.history : FILES.tables}).data;
      else if (calcs.has(id)) { const c = calcs.get(id); D[id] = c.fn(...c.inputs.map(get)); }
    }
    return D[id];
  };
  window.dash = {
    colors: [1, 2, 3, 4, 5].map((i) => `var(--series-${i})`),
    data: (id) => { const data = get(id); return data ? {status: 'ok', data} : {status: 'missing', data: []}; },
    loader: (id, def) => { loaders.set(id, def); },
    calc: (id, def) => { calcs.set(id, def); },
    draw(name, fn) { if (fn) { draws.set(name, fn); all(); } else paint(name); },
    setLink: (id) => history.replaceState(null, '', '#' + id),
  };
  // Opening a hidden page draws it; so does a change of width
  for (const page of document.querySelectorAll('.ei-page')) new MutationObserver(all).observe(page, {attributes: true, attributeFilter: ['hidden']});
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => ['chart', 'lanes', 'cycle', 'shape', 'drivers', 'rotation', 'sector', 'wheel', 'thememap', 'remap', 'scorehist', 'volcurve', 'volheat', 'voldays', 'vxcurve'].forEach(paint), 120); });
  addEventListener('beforeprint', () => { for (const n of draws.keys()) paint(n); });
})();
