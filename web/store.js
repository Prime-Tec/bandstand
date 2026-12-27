// Search, categories and order on the front page; the picture switcher on an app's page. The page works without it.
{
  const $ = (s, r = document) => [...r.querySelectorAll(s)];
  const grid = document.querySelector('#apps'), q = document.querySelector('#q');
  if (grid && q) {
    const tiles = $('.tile[data-name]', grid), chips = $('.chips button'), sort = document.querySelector('#sort'), none = document.querySelector('.none');
    const plain = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
    let cat = '';
    const by = {
      new: (a, b) => b.dataset.date.localeCompare(a.dataset.date) || a.dataset.name.localeCompare(b.dataset.name),
      name: (a, b) => a.dataset.name.localeCompare(b.dataset.name),
      down: (a, b) => b.dataset.down - a.dataset.down || by.new(a, b),
    };
    const show = () => {
      const words = plain(q.value).split(/\s+/).filter(Boolean); let n = 0;
      for (const t of tiles) { const ok = (!cat || t.dataset.cat === cat) && words.every(w => plain(t.dataset.text).includes(w)); t.hidden = !ok; n += ok; }
      const own = document.querySelector('.own'); if (own) own.hidden = !!words.length;
      none.hidden = n > 0;
      history.replaceState(null, '', location.pathname + (cat ? '#' + cat.toLowerCase() : ''));
    };
    const pick = c => { cat = c; chips.forEach(b => b.setAttribute('aria-pressed', b.value === c)); show(); };
    chips.forEach(b => b.onclick = () => pick(b.value));
    q.oninput = show;
    sort.onchange = () => { tiles.sort(by[sort.value]).forEach(t => grid.insertBefore(t, document.querySelector('.own'))); };
    const fromHash = () => { const c = chips.find(b => b.value && '#' + b.value.toLowerCase() === location.hash); if (c) pick(c.value); };
    addEventListener('hashchange', fromHash); fromHash();
  }
  const big = document.querySelector('#big'), thumbs = $('.shots button');
  thumbs.forEach(b => b.onclick = () => { big.src = b.firstElementChild.src; big.alt = b.firstElementChild.alt; thumbs.forEach(x => x.setAttribute('aria-pressed', x === b)); });
}
