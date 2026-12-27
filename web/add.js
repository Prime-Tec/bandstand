// The "Add an app" page. Reads the .f3x in the browser, looks the repository up through GitHub's public API and opens a filled-in issue.
{
  const $ = id => document.getElementById(id), REPO = 'Prime-Tec/bandstand';
  const st = {file: null, info: null, repo: null, code: false, assets: [], pics: []};
  const say = (id, text, ok) => { const p = $(id); p.hidden = !text; p.textContent = text || ''; p.className = 'say2 ' + (ok === undefined ? '' : ok ? 'ok' : 'bad'); };

  const crcT = Array.from({length: 256}, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? n >>> 1 ^ 0xEDB88320 : n >>> 1; return n >>> 0; });
  const crc = b => { let c = ~0; for (const x of b) c = crcT[(c ^ x) & 255] ^ c >>> 8; return ~c >>> 0; };
  const FW = crc(new TextEncoder().encode('R390XXU0AZA3')), ICON = 2112;
  function parse(buf) {                                                    // the same checks as tools/f3x.py
    const b = new Uint8Array(buf), v = new DataView(buf), u = o => v.getUint32(o, true);
    if (b.length < 64 + ICON || String.fromCharCode(...b.slice(0, 4)) !== 'F3X1') throw 'This is not an .f3x file.';
    if (v.getUint16(4, true) !== 1 || v.getUint16(6, true)) throw 'This .f3x uses a format version the hub does not know.';
    if (u(8) !== FW) throw 'This app was built for another firmware. The hub only runs apps for R390XXU0AZA3.';
    if (b.length !== 64 + ICON + u(12) + u(20) || u(12) > 32768) throw 'The file is cut off or has extra bytes at the end.';
    if (crc(b.subarray(64)) !== u(24)) throw 'The checksum does not match, the file is damaged. Build or download it again.';
    const name = String.fromCharCode(...b.slice(28, 51)).replace(/\0.*$/s, ''), px = new Uint8ClampedArray(64 * 64 * 4);
    const pal = i => { const o = 64 + i * 4; return [b[o + 2], b[o + 1], b[o], b[o + 3]]; };
    for (let i = 0; i < 2048; i++) { px.set(pal(b[128 + i] >> 4), i * 8); px.set(pal(b[128 + i] & 15), i * 8 + 4); }
    return {name, size: b.length, icon: new ImageData(px, 64, 64)};
  }
  const COLORS = ['#ff6a4d', '#ffa35c', '#ffd34f', '#9be07a', '#4fcdb0', '#7ed3e0', '#6fa8ff', '#a78bff', '#ff9ecb'], HUES = [8, 28, 48, 95, 165, 190, 218, 255, 325];
  function colour(d) {                                                     // the field behind the band takes the icon's strongest hue
    const n = COLORS.map(() => 0);
    for (let i = 0; i < d.length; i += 4) {
      if (d[i + 3] < 128) continue;
      const [r, g, b] = [d[i], d[i + 1], d[i + 2]], M = Math.max(r, g, b), c = M - Math.min(r, g, b); if (c < 40) continue;
      const h = 60 * (M === r ? (g - b) / c + 6 : M === g ? (b - r) / c + 2 : (r - g) / c + 4) % 360;
      let k = 0; HUES.forEach((x, j) => { const f = y => Math.min(Math.abs(y - h), 360 - Math.abs(y - h)); if (f(x) < f(HUES[k])) k = j; }); n[k] += c;
    }
    const m = Math.max(...n); return m ? COLORS[n.indexOf(m)] : '#ffd34f';
  }
  async function take(file) {
    if (!file) return;
    try {
      if (file.size > 60000) throw 'This file is too large for an .f3x app.';
      st.info = parse(await file.arrayBuffer()); st.file = file.name;
      say('filesay', `${st.info.name}, ${Math.max(1, Math.round(st.info.size / 1000))} kB. Complete and built for the right firmware.`, true);
      $('pi').getContext('2d').putImageData(st.info.icon, 0, 0); $('pf').style.setProperty('--f', colour(st.info.icon.data));
      if (!$('name').value || $('name').value === st.auto) $('name').value = st.auto = st.info.name;
      match();
    } catch (x) { st.info = null; say('filesay', typeof x === 'string' ? x : 'The file could not be read.', false); }
    draw();
  }
  $('file').onchange = ev => take(ev.target.files[0]);
  for (const t of ['dragenter', 'dragover']) $('drop').addEventListener(t, ev => { ev.preventDefault(); $('drop').classList.add('over'); });
  for (const t of ['dragleave', 'drop']) $('drop').addEventListener(t, ev => { ev.preventDefault(); $('drop').classList.remove('over'); });
  $('drop').addEventListener('drop', ev => take(ev.dataTransfer.files[0]));

  const api = async p => { const r = await fetch('https://api.github.com/repos/' + p); if (!r.ok) throw r.status; return r.json(); };
  function match() {                                                       // the repository's file that is the dropped one
    const hit = st.info && (st.assets.find(a => a.name === st.file && a.size === st.info.size) || st.assets.find(a => a.size === st.info.size)); if (hit) $('asset').value = hit.url;
  }
  async function find() {
    const m = $('repo').value.trim().replace(/^(https?:\/\/)?(www\.)?github\.com\//, '').match(/^([\w.-]+)\/([\w.-]+?)(\.git)?([/?#].*)?$/);
    if (!m) return say('reposay', 'Paste a link like github.com/you/your-app.', false);
    const repo = m[1] + '/' + m[2]; say('reposay', 'Looking it up…'); $('find').disabled = true;
    try {
      const [info, rels, tree] = await Promise.all([api(repo), api(repo + '/releases?per_page=5'), api(repo + '/git/trees/HEAD?recursive=1')]);
      st.repo = info.full_name; $('repo').value = 'github.com/' + st.repo;
      const raw = p => `https://raw.githubusercontent.com/${st.repo}/${info.default_branch}/${p.split('/').map(encodeURIComponent).join('/')}`;
      const inRel = rels.filter(r => !r.draft).slice(0, 1).flatMap(r => r.assets.map(a => ({name: a.name, size: a.size, url: a.browser_download_url, where: 'release ' + r.tag_name})));
      const inTree = tree.tree.filter(t => t.type === 'blob').map(t => ({name: t.path.split('/').pop(), size: t.size, url: raw(t.path), where: t.path}));
      st.code = inTree.some(t => /\.(c|cc|cpp|cxx|rs|zig|s|asm)$/i.test(t.name));            // the same rule as code() in tools/submission.py
      st.assets = [...inRel, ...inTree].filter(a => /\.f3x$/i.test(a.name));
      $('asset').replaceChildren(...st.assets.map(a => new Option(`${a.name} (${a.where})`, a.url))); $('assetrow').hidden = !st.assets.length; match();
      if (!$('tagline').value && info.description) $('tagline').value = info.description.slice(0, 110);
      pictures(inTree.filter(t => /\.(png|jpe?g|webp)$/i.test(t.name) && t.size > 1500 && t.size < 3e6 && !/icon|ic_launcher|banner|social|logo/i.test(t.where)).slice(0, 40));
      say('reposay', st.assets.length ? `Found ${st.assets.length === 1 ? st.assets[0].name : st.assets.length + ' .f3x files'} by ${info.owner.login}.` : 'There is no .f3x file in the newest release or in the repository. Add it there and press Find again.', !!st.assets.length);
      if (st.assets.length && !st.code) say('reposay', 'The file is there, but the source code of the band app is not. Publish it in the same repository and press Find again.', false);
      if (!st.info && st.assets.length) say('filesay', 'Drop your file too and you see its icon here. You can also skip it, the robot checks the file on GitHub.');
    } catch (x) { say('reposay', x === 404 ? 'GitHub has no public repository there.' : x === 403 || x === 429 ? 'GitHub allows only a few look-ups an hour. Wait a little, or fill in the rest and add the link on the next page.' : 'GitHub did not answer. Check your connection and try again.', false); }
    $('find').disabled = false; draw();
  }
  $('find').onclick = find; $('repo').onkeydown = ev => { if (ev.key === 'Enter') { ev.preventDefault(); find(); } };
  function pictures(list) {
    st.pics = []; $('picsay').textContent = list.length ? 'Pick up to four, the first one becomes the cover.' : 'There are no pictures in the repository yet. Paste links below, or drop pictures into the GitHub form on the next page.';
    $('picks').replaceChildren(...list.map(t => {
      const b = document.createElement('button'), im = new Image(); b.type = 'button'; b.title = t.where; b.setAttribute('aria-pressed', 'false'); b.setAttribute('aria-label', t.where);
      im.src = t.url; im.loading = 'lazy'; im.alt = ''; b.append(im); b.dataset.url = t.url;
      b.onclick = () => { const i = st.pics.indexOf(t.url); if (i >= 0) st.pics.splice(i, 1); else if (st.pics.length < 4) st.pics.push(t.url); draw(); };
      return b;
    }));
  }
  const links = () => $('piclinks').value.split(/\s+/).filter(u => /^https:\/\//.test(u));
  const cat = () => document.querySelector('[name=cat]:checked')?.value || '';
  function draw() {
    for (const b of $('picks').children) {
      const i = st.pics.indexOf(b.dataset.url); b.setAttribute('aria-pressed', i >= 0); b.querySelector('i')?.remove();
      if (i >= 0) { const n = document.createElement('i'); n.textContent = i + 1; b.append(n); }
    }
    const pics = [...st.pics, ...links()]; $('pp').src = pics[0] || '../blank.png';
    $('pn').textContent = $('name').value || 'Your app'; $('pt').textContent = $('tagline').value || 'One line about it'; $('pa').textContent = st.repo ? st.repo.split('/')[0] : 'you';
    const have = {file: !!st.info, asset: !!$('asset').value, code: st.code, tagline: !!$('tagline').value.trim(), cat: !!cat(), pics: !!pics.length};
    for (const li of $('todo').children) li.className = have[li.dataset.k] ? 'ok' : '';
    if (!$('sendsay').hidden) remind(missing(have));
    return have;
  }
  const missing = have => [!have.asset && 'the file\'s place on GitHub (paste the repository and press Find)', have.asset && !have.code && 'the source code in the repository', !$('name').value.trim() && 'a name', !have.tagline && 'one line about it', !have.cat && 'a category'].filter(Boolean);
  const remind = miss => say('sendsay', miss.length ? 'Still missing: ' + miss.join(', ') + '.' : '', false);
  $('f').addEventListener('input', draw);
  $('f').onsubmit = ev => {
    ev.preventDefault(); const miss = missing(draw());
    remind(miss); if (miss.length) return;
    const q = new URLSearchParams({template: 'add-app.yml', title: 'New app: ' + $('name').value.trim(), name: $('name').value.trim(), file: $('asset').value, tagline: $('tagline').value.trim(),
      about: $('about').value.trim(), category: cat(), pictures: [...st.pics, ...links()].slice(0, 4).join('\n'), languages: $('langs').value.trim(), phone: $('phone').value.trim(), tested: $('tested').value});
    location.href = `https://github.com/${REPO}/issues/new?${q}`;
  };
  draw();
}
