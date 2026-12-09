'use strict';
/* Nexo Shell: masaüstü, pencereler, uygulamalar, Nova orb. Tüm veri nexod API'sinden gelir. */

// ---------- yardımcılar ----------
const $ = (s, r = document) => r.querySelector(s);
function h(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat()) if (c != null) e.append(c.nodeType ? c : document.createTextNode(c));
  return e;
}
async function api(path, body) {
  const opt = body === undefined ? {} : { method: 'POST', headers: { 'X-Nexo': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  const r = await fetch('/api/' + path, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || 'Hata ' + r.status);
  return j;
}
function toast(msg, ms = 2600) {
  const t = $('#toast'); t.textContent = msg; t.classList.remove('hidden');
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.add('hidden'), ms);
}
const safe = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message); } };
const fmtSize = (n) => n > 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n > 1e6 ? (n / 1e6).toFixed(1) + ' MB' : n > 1e3 ? Math.round(n / 1e3) + ' KB' : n + ' B';
const ICON = {
  files: '<svg viewBox="0 0 24 24"><path d="M3 6a2 2 0 012-2h4l2 2h8a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2z"/></svg>',
  settings: '<svg viewBox="0 0 24 24"><path d="M19.4 13a7.5 7.5 0 000-2l2-1.6-2-3.4-2.4 1a7 7 0 00-1.7-1L15 3.4h-4L10.7 6a7 7 0 00-1.7 1l-2.4-1-2 3.4 2 1.6a7.5 7.5 0 000 2l-2 1.6 2 3.4 2.4-1a7 7 0 001.7 1l.3 2.6h4l.3-2.6a7 7 0 001.7-1l2.4 1 2-3.4zM12 15.5A3.5 3.5 0 1112 8.5a3.5 3.5 0 010 7z"/></svg>',
  terminal: '<svg viewBox="0 0 24 24"><path d="M3 4h18a1 1 0 011 1v14a1 1 0 01-1 1H3a1 1 0 01-1-1V5a1 1 0 011-1zm3 4l4 4-4 4 1.4 1.4L12.8 12 7.4 6.6zM12 16h6v-2h-6z"/></svg>',
  nova: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/></svg>',
  doc: '<svg viewBox="0 0 24 24"><path d="M6 2h8l6 6v12a2 2 0 01-2 2H6a2 2 0 01-2-2V4a2 2 0 012-2z"/></svg>',
  app: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="4"/></svg>',
};
const icon = (n, cls = '') => { const s = h('span', { class: cls }); s.innerHTML = ICON[n] || ICON.app; return s; };

// ---------- pencere yöneticisi ----------
const WM = { wins: new Map(), z: 10, n: 0 };
function openWindow(app, arg) {
  if (app.single) for (const w of WM.wins.values()) if (w.app.id === app.id) { focusWin(w); return w; }
  const id = ++WM.n;
  const body = h('div', { class: 'wbody' });
  const titleEl = h('b', {}, app.title);
  const el = h('div', { class: 'win', style: `width:${app.w || 640}px;height:${app.h || 440}px;left:${60 + (id % 6) * 28}px;top:${40 + (id % 6) * 26}px` },
    h('div', { class: 'title' }, icon(app.icon), titleEl,
      h('button', { title: 'Küçült', onclick: (e) => { e.stopPropagation(); minWin(w); } }, '–'),
      h('button', { title: 'Büyüt', onclick: (e) => { e.stopPropagation(); el.classList.toggle('max'); } }, '▢'),
      h('button', { class: 'x', title: 'Kapat', onclick: (e) => { e.stopPropagation(); closeWin(w); } }, '✕')),
    body);
  const tb = h('button', { class: 'tb', title: app.title, onclick: () => (el.classList.contains('min') || !el.classList.contains('focus')) ? focusWin(w) : minWin(w) }, icon(app.icon));
  const w = { id, app, el, tb, body, setTitle: (t) => { titleEl.textContent = t; tb.title = t; } };
  WM.wins.set(id, w);
  $('#windows').append(el); $('#task-items').append(tb);
  el.addEventListener('pointerdown', () => focusWin(w));
  const bar = $('.title', el);
  bar.addEventListener('dblclick', () => el.classList.toggle('max'));
  bar.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button') || el.classList.contains('max')) return;
    const sx = e.clientX - el.offsetLeft, sy = e.clientY - el.offsetTop;
    const mv = (m) => { el.style.left = Math.max(-200, m.clientX - sx) + 'px'; el.style.top = Math.max(0, m.clientY - sy) + 'px'; };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
  focusWin(w);
  app.render(body, w, arg);
  return w;
}
function focusWin(w) {
  for (const o of WM.wins.values()) { o.el.classList.remove('focus'); o.tb.classList.remove('on'); }
  w.el.classList.remove('min'); w.el.classList.add('focus'); w.tb.classList.add('on'); w.el.style.zIndex = ++WM.z;
}
function minWin(w) { w.el.classList.add('min'); w.el.classList.remove('focus'); w.tb.classList.remove('on'); }
function closeWin(w) { w.el.remove(); w.tb.remove(); WM.wins.delete(w.id); }

// ---------- Dosyalar ----------
const FilesApp = {
  id: 'files', title: 'Dosyalar', icon: 'files', w: 720, h: 480, single: true,
  render(body, win, arg) {
    let cur = arg || null, hidden = false;
    const path = h('input', { type: 'text', onkeydown: (e) => e.key === 'Enter' && load(path.value) });
    const list = h('div', { class: 'flist' });
    const go = (p) => load(p);
    const bar = h('div', { class: 'fbar' },
      h('button', { class: 'btn', title: 'Yukarı', onclick: () => state.parent && go(state.parent) }, '↑'),
      h('button', { class: 'btn', title: 'Ev', onclick: () => go(state.home) }, '⌂'),
      path,
      h('button', { class: 'btn', onclick: safe(async () => { const n = prompt('Yeni klasör adı'); if (n) { await api('fs/mkdir', { path: state.path + '/' + n }); load(state.path); } }) }, '+ Klasör'),
      h('button', { class: 'btn', onclick: () => { hidden = !hidden; load(state.path); } }, 'Gizli'));
    body.append(bar, list);
    const state = {};
    const load = safe(async (p) => {
      const r = await api('fs/list?hidden=' + (hidden ? 1 : 0) + (p ? '&path=' + encodeURIComponent(p) : ''));
      Object.assign(state, r); path.value = r.path; win.setTitle('Dosyalar — ' + (r.path.split('/').pop() || '/'));
      list.replaceChildren(...r.items.map((it) => {
        const full = r.path + '/' + it.name;
        return h('div', { class: 'frow' + (it.dir ? '' : ' f'), ondblclick: () => it.dir ? go(full) : openWindow(EditorApp, full) },
          icon(it.dir ? 'files' : 'doc', 'ico'), h('span', { class: 'n' }, it.name), h('span', { class: 'm' }, it.dir ? '' : fmtSize(it.size)),
          h('span', { class: 'a' },
            /\.(png|jpe?g|webp|gif)$/i.test(it.name) ? h('button', { onclick: safe(async () => { await patch({ appearance: { wallpaper: 'custom', wallpaper_image: full } }); toast('Duvar kâğıdı değişti'); }) }, 'Duvar') : null,
            h('button', { onclick: safe(async () => { const n = prompt('Yeni ad', it.name); if (n && n !== it.name) { await api('fs/rename', { src: full, dst: r.path + '/' + n }); load(r.path); } }) }, 'Ad'),
            h('button', { onclick: safe(async () => { if (confirm(`"${it.name}" çöp kutusuna taşınsın mı?`)) { await api('fs/trash', { path: full }); load(r.path); } }) }, 'Sil')));
      }));
      if (!r.items.length) list.append(h('p', { class: 'muted', style: 'padding:20px' }, 'Bu klasör boş.'));
    });
    win.navigate = go; load(cur);
  },
};

const EditorApp = {
  id: 'editor', title: 'Metin', icon: 'doc', w: 640, h: 440,
  render(body, win, path) {
    const ta = h('textarea', { class: 'editor', spellcheck: 'false' });
    const save = safe(async () => { await api('fs/write', { path, text: ta.value }); toast('Kaydedildi'); });
    body.append(h('div', { class: 'fbar' }, h('span', { class: 'muted grow' }, path), h('button', { class: 'btn pri', onclick: save }, 'Kaydet')), ta);
    ta.addEventListener('keydown', (e) => { if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); save(); } });
    win.setTitle(path.split('/').pop());
    api('fs/read?path=' + encodeURIComponent(path)).then((r) => { ta.value = r.text; }).catch((e) => { ta.value = ''; ta.placeholder = e.message; ta.disabled = true; });
  },
};

// ---------- Terminal ----------
const TerminalApp = {
  id: 'terminal', title: 'Terminal', icon: 'terminal', w: 680, h: 420,
  render(body) {
    let cwd = null; const hist = []; let hi = 0;
    const out = h('pre', {}, 'Nexo Terminal — komutlar ev klasörüne hapsedilmiş dizinde çalışır.\n');
    const inp = h('input', { type: 'text', autofocus: true, spellcheck: 'false', onkeydown: (e) => {
      if (e.key === 'ArrowUp') { hi = Math.max(0, hi - 1); inp.value = hist[hi] || ''; e.preventDefault(); }
      if (e.key === 'ArrowDown') { hi = Math.min(hist.length, hi + 1); inp.value = hist[hi] || ''; e.preventDefault(); }
    } });
    // Komutlar sırayla çalışır: hızlı yazı/yapıştırmada `cd` sonrası dizin kaybolmasın
    let queue = Promise.resolve();
    const run = safe(async (c) => {
      out.append(`\n$ ${c}\n`);
      const r = await api('exec', { cmd: c + '\n__rc=$?; printf "\\n__NEXOCWD__%s" "$PWD"; exit $__rc', cwd });
      const m = r.out.match(/\n__NEXOCWD__(.*)$/s);
      if (m) { cwd = m[1]; r.out = r.out.slice(0, m.index); }
      out.append(r.out + (r.out.endsWith('\n') || !r.out ? '' : '\n')); out.scrollTop = out.scrollHeight;
    });
    const form = h('form', { onsubmit: (e) => {
      e.preventDefault(); const c = inp.value.trim(); if (!c) return;
      hist.push(c); hi = hist.length; inp.value = '';
      queue = queue.then(() => run(c));
    } }, h('span', {}, '$'), inp);
    body.append(h('div', { class: 'term' }, out, form));
  },
};

// ---------- Nova sohbet ----------
const NovaApp = {
  id: 'nova', title: 'Nova', icon: 'nova', w: 460, h: 520, single: true,
  render(body) {
    const chat = h('div', { class: 'chat' });
    const add = (role, t) => { chat.append(h('div', { class: 'msg ' + (role === 'user' ? 'user' : '') }, t)); chat.scrollTop = chat.scrollHeight; };
    const inp = h('input', { type: 'text', placeholder: 'Nova ile konuş…', autofocus: true });
    body.append(chat, h('form', { class: 'chatform', onsubmit: safe(async (e) => {
      e.preventDefault(); const t = inp.value.trim(); if (!t) return; inp.value = ''; add('user', t);
      const r = await novaAsk(t); add('assistant', r);
    }) }, inp, h('button', { class: 'btn pri' }, 'Gönder')));
    api('nova/history').then((r) => {
      chat.append(h('p', { class: 'muted', style: 'text-align:center;font-size:12px' }, `Konuşmalar bu bilgisayarda tutulur ve ${r.retention_days} gün sonra silinir.`));
      r.messages.forEach((m) => add(m.role, m.content));
    });
  },
};

async function novaAsk(text) {
  setOrb('thinking');
  try { const r = await api('nova/ask', { text }); return r.reply; }
  finally { setTimeout(() => setOrb('idle'), 4000); }
}

// ---------- Ayarlar ----------
let SETTINGS = {};
function applyAppearance(a) {
  document.documentElement.dataset.theme = a.theme; document.documentElement.dataset.wall = a.wallpaper;
  document.documentElement.style.setProperty('--accent', a.accent);
  Wall.apply(a);
}
const patch = safe(async (p) => { await api('settings', { patch: p }); SETTINGS = await api('settings'); applyAppearance(SETTINGS.appearance); return SETTINGS; });

const CSSWALL = {
  aurora: 'radial-gradient(60% 50% at 20% 25%,rgba(56,189,248,.5),transparent 70%),radial-gradient(50% 45% at 80% 30%,rgba(139,92,246,.45),transparent 70%),#0b0f17',
  midnight: 'linear-gradient(160deg,#0a1020,#05070d 60%,#101a33)', graphite: 'linear-gradient(160deg,#1b1f27,#0d0f14)',
};
const rawUrl = (p) => '/api/fs/raw?path=' + encodeURIComponent(p);
const imagePicker = safe(async (again) => {
  const r = await api('fs/images');
  const body = r.images.length
    ? h('div', { class: 'imgs' }, r.images.map((i) => h('button', { title: i.name, onclick: safe(async () => { closeModal(); await patch({ appearance: { wallpaper: 'custom', wallpaper_image: i.path } }); again(); }) }, h('img', { src: rawUrl(i.path), loading: 'lazy', alt: i.name }))))
    : h('p', { class: 'muted' }, 'Ev klasöründe (3 klasör derinliğe kadar) png, jpg, webp veya gif görsel yok. Görseli Dosyalar\'dan ev klasörüne koyup tekrar dene.');
  modal(h('h3', {}, 'Görsel seç'), body, h('div', { class: 'acts' }, h('button', { class: 'btn', onclick: closeModal }, 'Kapat')));
  $('#modal-box').classList.add('wide');
});
function wallpaperPicker(a, again) {
  const pick = (id) => safe(async () => { await patch({ appearance: { wallpaper: id } }); again(); });
  const tiles = Wall.css.map((id) => h('button', { class: 'wp' + (a.wallpaper === id ? ' on' : ''), onclick: pick(id) }, h('div', { class: 'wpv', style: 'background:' + CSSWALL[id] }), Wall.names[id]));
  for (const w of Wall.list) {
    if (w.custom) continue;
    const cv = h('canvas', { width: 240, height: 150 }); Wall.thumb(w.id, cv, a.accent);
    tiles.push(h('button', { class: 'wp' + (a.wallpaper === w.id ? ' on' : ''), onclick: pick(w.id) }, cv, w.name));
  }
  tiles.push(h('button', { class: 'wp' + (a.wallpaper === 'custom' ? ' on' : ''), onclick: () => imagePicker(again) },
    a.wallpaper === 'custom' && a.wallpaper_image ? h('img', { class: 'wpv', src: rawUrl(a.wallpaper_image), alt: '' }) : h('div', { class: 'wpv plus' }, '+'), 'Kendi görselin'));
  const anim = h('input', { type: 'checkbox', checked: a.animate !== false, onchange: (e) => patch({ appearance: { animate: e.target.checked } }) });
  return h('div', { class: 'field' }, h('label', {}, 'Duvar kâğıdı'), h('div', { class: 'wps' }, tiles), h('label', { class: 'row', style: 'margin-top:6px' }, anim, 'Animasyonlu duvar kâğıtlarını oynat'));
}

const SettingsApp = {
  id: 'settings', title: 'Ayarlar', icon: 'settings', w: 760, h: 520, single: true,
  render(body) {
    const page = h('div', { class: 'page' });
    const tabs = {
      'Görünüm': async () => {
        const a = SETTINGS.appearance;
        const sw = h('div', { class: 'sw' }, ['#38bdf8', '#a78bfa', '#34d399', '#fbbf24', '#fb7185', '#e2e8f0'].map((c) =>
          h('button', { class: c === a.accent ? 'on' : '', style: `background:${c}`, onclick: async () => { await patch({ appearance: { accent: c } }); show('Görünüm'); } })));
        const sel = (key, opts) => { const s = h('select', { onchange: () => patch({ appearance: { [key]: s.value } }) }, opts.map(([v, t]) => h('option', { value: v, selected: v === a[key] }, t))); return s; };
        return [h('h3', {}, 'Görünüm'), h('div', { class: 'field' }, h('label', {}, 'Vurgu rengi'), sw),
          h('div', { class: 'field' }, h('label', {}, 'Tema'), sel('theme', [['dark', 'Koyu'], ['light', 'Açık']])),
          wallpaperPicker(a, () => show('Görünüm'))];
      },
      'Ağ': async () => {
        const box = h('div', { class: 'card' }, h('span', { class: 'muted' }, 'Ağlar taranıyor…'));
        api('wifi').then((r) => {
          box.replaceChildren(...(r.networks.length ? r.networks.map((n) => h('div', { class: 'row' }, h('span', { class: 'grow' }, (n.active ? '● ' : '') + n.ssid), h('span', { class: 'muted' }, n.signal + '%'),
            n.active ? null : h('button', { class: 'btn', onclick: safe(async () => {
              const pw = n.security && n.security !== '--' ? prompt(`${n.ssid} parolası`) : '';
              if (pw === null) return; const c = await api('wifi/connect', { ssid: n.ssid, password: pw }); toast(c.ok ? 'Bağlandı' : c.message);
            }) }, 'Bağlan'))) : [h('span', { class: 'muted' }, 'Wi-Fi bulunamadı (NetworkManager gerekli).')]));
        });
        return [h('h3', {}, 'Ağ'), box];
      },
      'Ses ve Ekran': async () => {
        const s = await api('state');
        const slider = (label, val, path) => h('div', { class: 'field' }, h('label', {}, label + (val == null ? ' (kullanılamıyor)' : '')),
          h('input', { type: 'range', min: 0, max: 100, value: val ?? 50, disabled: val == null, onchange: safe((e) => api(path, { percent: +e.target.value })) }));
        return [h('h3', {}, 'Ses ve Ekran'), slider('Ses', s.volume, 'settings/volume'), slider('Parlaklık', s.brightness, 'settings/brightness')];
      },
      'Nova': async () => {
        const n = SETTINGS.nova;
        const num = h('input', { type: 'number', min: 1, max: 90, value: n.retention_days });
        const key = h('input', { type: 'password', placeholder: SETTINGS.has_key ? '•••• kayıtlı (değiştirmek için yaz)' : 'Claude API anahtarı' });
        const model = h('input', { type: 'text', value: n.model });
        const wake = h('input', { type: 'text', value: n.wake_word });
        const vr = h('input', { type: 'checkbox', checked: n.voice_reply });
        return [h('h3', {}, 'Nova'),
          h('p', { class: 'muted' }, 'Konuşma geçmişi yalnızca bu bilgisayarda tutulur ve süre dolunca otomatik silinir.'),
          h('div', { class: 'field' }, h('label', {}, 'Hafıza süresi (gün)'), num),
          h('div', { class: 'field' }, h('label', {}, 'Claude API anahtarı (yoksa Nova çevrimdışı kipte çalışır)'), key),
          h('div', { class: 'field' }, h('label', {}, 'Model'), model),
          h('div', { class: 'field' }, h('label', {}, 'Uyandırma: "stt" = Hey Nova (varsayılan), ya da openWakeWord model adı'), wake),
          h('label', { class: 'row' }, vr, 'Sesli yanıt ver'),
          h('div', { class: 'row' },
            h('button', { class: 'btn pri', onclick: safe(async () => {
              if (key.value.trim()) await api('settings/key', { key: key.value }); key.value = '';
              await patch({ nova: { retention_days: +num.value, model: model.value, wake_word: wake.value, voice_reply: vr.checked } }); toast('Kaydedildi'); show('Nova');
            }) }, 'Kaydet'),
            h('button', { class: 'btn dng', onclick: safe(async () => { if (confirm('Nova\'nın tüm hafızası silinsin mi?')) { await api('nova/forget', {}); toast('Hafıza silindi'); } }) }, 'Hafızayı şimdi sil'))];
      },
      'Sistem': async () => {
        const s = await api('state');
        const up = Math.floor(s.uptime_s / 3600) + ' sa ' + Math.floor(s.uptime_s % 3600 / 60) + ' dk';
        const kv = [['Sistem', 'Nexo'], ['Bilgisayar', s.host], ['Çekirdek', s.kernel], ['Çalışma süresi', up],
          ['Bellek', s.mem_total ? `${fmtSize(s.mem_total - s.mem_avail)} / ${fmtSize(s.mem_total)}` : '—'], ['Disk boş', fmtSize(s.disk_free) + ' / ' + fmtSize(s.disk_total)],
          ['Pil', s.battery ? s.battery.percent + '% ' + s.battery.status : 'Yok']];
        const reset = (scope, text, extra) => safe(async () => {
          if (scope === 'factory') { const t = prompt(extra + '\nOnaylamak için NEXO yaz:'); if (t !== 'NEXO') return; const r = await api('reset', { scope, confirm: 'NEXO' }); toast(r.message); }
          else if (confirm(text)) { const r = await api('reset', { scope, confirm: true }); toast(r.message); if (scope === 'settings') location.reload(); }
        });
        return [h('h3', {}, 'Sistem'), h('div', { class: 'kv' }, kv.flat().map((x) => h('span', {}, x))),
          h('h3', {}, 'Ekran kilidi'),
          h('div', { class: 'card' }, h('span', { class: 'muted' }, (window.NEXO_ANDROID ? 'Başlat menüsündeki kilit simgesiyle kilitlenir. Telefonun kendi kilidinin yerini tutmaz.' : 'Alt+L ile kilitlenir. Bilgisayar giriş şifresinin yerini tutmaz.')),
            h('div', { class: 'row' },
              h('button', { class: 'btn', onclick: safe(async () => {
                const cur = SETTINGS.has_pin ? prompt('Mevcut PIN') : ''; if (cur === null) return;
                const pin = prompt('Yeni PIN (4-12 rakam)'); if (!pin) return;
                await api('lock/set', { pin, current: cur }); SETTINGS = await api('settings'); toast('PIN kaydedildi'); show('Sistem');
              }) }, SETTINGS.has_pin ? 'PIN\'i değiştir' : 'PIN belirle'),
              SETTINGS.has_pin ? h('button', { class: 'btn dng', onclick: safe(async () => {
                const cur = prompt('PIN\'i kaldırmak için mevcut PIN'); if (cur === null) return;
                await api('lock/clear', { current: cur }); SETTINGS = await api('settings'); toast('PIN kaldırıldı'); show('Sistem');
              }) }, 'Kaldır') : null)),
          h('h3', {}, 'Sıfırlama'),
          h('div', { class: 'card' }, h('div', { class: 'row' }, h('span', { class: 'grow' }, 'Ayarları varsayılana döndür'), h('button', { class: 'btn', onclick: reset('settings', 'Tüm ayarlar varsayılana dönsün mü?') }, 'Sıfırla')),
            h('div', { class: 'row' }, h('span', { class: 'grow' }, 'Nova hafızasını sil'), h('button', { class: 'btn', onclick: reset('nova-memory', 'Nova hafızası silinsin mi?') }, 'Sil'))),
          h('div', { class: 'card warn' }, h('b', {}, 'Nexo\'yu fabrika ayarlarına döndür'),
            h('span', { class: 'muted' }, 'Nexo kullanıcısının ayarları, hafızası ve çöp kutusu silinir. Windows\'a ve diğer disk bölümlerine dokunulmaz.'),
            h('button', { class: 'btn dng', onclick: reset('factory', '', 'Bu işlem geri alınamaz.') }, 'Fabrika ayarları…'))];
      },
      'Güç': async () => [h('h3', {}, 'Güç'), h('div', { class: 'row' },
        [['suspend', 'Uyku'], ['logout', 'Oturumu kapat'], ['reboot', 'Yeniden başlat'], ['shutdown', 'Kapat']].map(([a, t]) => h('button', { class: 'btn', onclick: () => confirmPower(a) }, t)))],
    };
    if (window.NEXO_ANDROID) { delete tabs['Ağ']; delete tabs['Ses ve Ekran']; delete tabs['Güç']; }
    const side = h('div', { class: 'side' });
    const show = async (name) => {
      [...side.children].forEach((b) => b.classList.toggle('on', b.textContent === name));
      page.replaceChildren(...(await tabs[name]().catch((e) => [h('p', {}, e.message)])));
    };
    Object.keys(tabs).forEach((k) => side.append(h('button', { onclick: () => show(k) }, k)));
    body.append(h('div', { class: 'set' }, side, page)); show('Görünüm');
  },
};

// ---------- güç ----------
const PTXT = { shutdown: ['Bilgisayar kapatılsın mı?', 'Kapat'], reboot: ['Yeniden başlatılsın mı?', 'Yeniden başlat'], suspend: ['Uyku kipine geçilsin mi?', 'Uyut'], logout: ['Oturum kapatılsın mı?', 'Oturumu kapat'] };
function confirmPower(action) {
  const [q, label] = PTXT[action];
  modal(h('h3', {}, q), h('p', { class: 'muted' }, 'Kaydedilmemiş çalışmalar kaybolabilir.'),
    h('div', { class: 'acts' }, h('button', { class: 'btn', onclick: closeModal }, 'Vazgeç'),
      h('button', { class: 'btn pri', onclick: safe(async () => { closeModal(); const r = await api('power', { action, confirm: true }); if (r.dev) toast('Geliştirme kipi: gerçek işlem yapılmadı'); }) }, label)));
}
function modal(...kids) { const b = $('#modal-box'); b.replaceChildren(...kids); $('#modal').classList.remove('hidden'); }
function closeModal() { $('#modal').classList.add('hidden'); $('#modal-box').classList.remove('wide'); }

// ---------- başlat menüsü ----------
const BUILTIN = window.NEXO_ANDROID ? [NovaApp, SettingsApp] : [FilesApp, TerminalApp, NovaApp, SettingsApp];
const appGlyph = (a) => (a.icon ? h('img', { src: a.icon, alt: '' }) : a.name[0].toUpperCase());
const APP_TILES = window.NEXO_ANDROID ? 12 : 8;
let SYSAPPS = [], SHOW_ALL = false, LIVE = false;
const launchSys = (a) => safe(async () => { hideStart(); const r = await api('launch', { id: a.id }); if (!r.ok) toast(r.message); });
function tile(label, glyph, onclick) { return h('button', { class: 'tile', onclick }, h('div', { class: 'tg' }, glyph), h('span', {}, label)); }
function renderStart(q = '') {
  const ql = q.toLowerCase().trim(); const box = $('#start-list');
  const sys = SYSAPPS.filter((a) => a.name.toLowerCase().includes(ql));
  if (ql || SHOW_ALL) {
    const items = [];
    BUILTIN.filter((a) => a.title.toLowerCase().includes(ql)).forEach((a) => items.push(h('button', { class: 'sitem', onclick: () => { openWindow(a); hideStart(); } }, icon(a.icon), a.title, h('small', {}, 'Nexo'))));
    sys.slice(0, 300).forEach((a) => items.push(h('button', { class: 'sitem', onclick: launchSys(a) }, a.icon ? h('img', { class: 'ai', src: a.icon, alt: '' }) : icon('app'), a.name)));
    if (!ql) items.unshift(h('div', { class: 'sec' }, h('span', {}, 'Tüm uygulamalar'), h('button', { onclick: () => { SHOW_ALL = false; renderStart(); } }, '‹ Geri')));
    box.replaceChildren(...(items.length ? items : [h('p', { class: 'muted', style: 'padding:12px' }, 'Sonuç yok')]));
    return;
  }
  box.replaceChildren(
    h('div', { class: 'sec' }, h('span', {}, 'Nexo')),
    h('div', { class: 'tiles' }, [...BUILTIN.map((a) => tile(a.title, icon(a.icon), () => { openWindow(a); hideStart(); })),
      LIVE ? tile('Nexo\'yu Kur', '⤓', safe(async () => { hideStart(); const r = await api('launch', { id: 'nexo-installer.desktop' }); if (!r.ok) toast(r.message); })) : null]),
    h('div', { class: 'sec' }, h('span', {}, 'Uygulamalar'), SYSAPPS.length > APP_TILES ? h('button', { onclick: () => { SHOW_ALL = true; renderStart(); } }, 'Tümü ›') : null),
    h('div', { class: 'tiles' }, SYSAPPS.slice(0, APP_TILES).map((a) => tile(a.name, appGlyph(a), launchSys(a)))));
}
const hideStart = () => { $('#start').classList.add('hidden'); $('#power-menu').classList.add('hidden'); };
function toggleStart() {
  const s = $('#start');
  if (s.classList.contains('hidden')) { if (window.NEXO_ANDROID) api('apps').then((r) => { SYSAPPS = r.apps; renderStart($('#start-search').value); }).catch(() => {}); s.classList.remove('hidden'); SHOW_ALL = false; $('#start-search').value = ''; renderStart(); $('#start-search').focus(); } else hideStart();
}

// ---------- ekran kilidi ----------
const lockOpen = () => !$('#lock').classList.contains('hidden');
function lockScreen() {
  if (!SETTINGS.has_pin) { toast('Önce Ayarlar › Sistem bölümünden bir PIN belirle'); return; }
  hideStart(); $('#lock').classList.remove('hidden'); $('#lk-pin').value = ''; $('#lk-err').textContent = ''; $('#lk-pin').focus(); tick();
}
async function unlockSubmit(e) {
  e.preventDefault(); const pin = $('#lk-pin').value; $('#lk-pin').value = '';
  try {
    const r = await api('lock/verify', { pin });
    if (r.ok) { $('#lock').classList.add('hidden'); return; }
    $('#lk-err').textContent = r.wait ? `Çok fazla deneme. ${r.wait} sn bekle.` : 'Yanlış PIN';
    $('#lock').classList.remove('shake'); void $('#lock').offsetWidth; $('#lock').classList.add('shake');
  } catch (err) { $('#lk-err').textContent = err.message; }
}

// ---------- ilk açılış sihirbazı ----------
function showSetup() {
  const el = $('#setup'); el.classList.remove('hidden');
  const d = { name: '', accent: SETTINGS.appearance.accent, api_key: '', pin: '' };
  let step = 0; const TOTAL = 3;
  const dots = () => h('div', { class: 'dots' }, Array.from({ length: TOTAL }, (_, i) => h('i', { class: i <= step ? 'on' : '' })));
  const err = h('div', { class: 'err' });
  const view = (title, text, inputs, next, opts = {}) => {
    const acts = h('div', { class: 'acts' },
      step > 0 && !opts.noBack ? h('button', { class: 'btn', onclick: () => { step--; render(); } }, 'Geri') : null,
      opts.skip ? h('button', { class: 'btn', onclick: typeof opts.skip === 'function' ? opts.skip : () => { step++; render(); } }, 'Şimdilik atla') : null,
      h('button', { class: 'btn pri', onclick: next }, opts.label || 'Devam'));
    el.replaceChildren(h('div', { class: 'su' }, h('div', { class: 'big-orb' }), h('h1', {}, title), h('p', {}, text), inputs, err, acts, dots()));
    const i = el.querySelector('input[type=text],input[type=password]'); if (i) i.focus();
  };
  const go = () => { err.textContent = ''; step++; render(); };
  const fin = () => safe(async () => { await api('setup/complete', { name: d.name, accent: d.accent, api_key: d.api_key, pin: '' }); SETTINGS = await api('settings'); finish(); })();
  function render() {
    err.textContent = '';
    if (step === 0) {
      const n = h('input', { type: 'text', placeholder: 'Adın', maxlength: 40, value: d.name, onkeydown: (e) => e.key === 'Enter' && next() });
      const next = () => { d.name = n.value.trim(); if (!d.name) { err.textContent = 'Adını yazar mısın?'; return; } go(); };
      view('Merhaba.', 'Ben Nova, Nexo\'nun yapay zekâsıyım. Seninle tanışmak istiyorum. Adın ne?', n, next, { noBack: true });
    } else if (step === 1) {
      const sw = h('div', { class: 'sw', style: 'justify-content:center' }, ['#38bdf8', '#a78bfa', '#34d399', '#fbbf24', '#fb7185', '#e2e8f0'].map((c) =>
        h('button', { class: c === d.accent ? 'on' : '', style: `background:${c}`, onclick: () => { d.accent = c; applyAppearance({ ...SETTINGS.appearance, accent: c }); render(); } })));
      view(`Memnun oldum, ${d.name}.`, 'Nexo\'ya bir renk seç. Bunu sonra Ayarlar\'dan değiştirebilirsin.', sw, go);
    } else if (step === 2) {
      const k = h('input', { type: 'password', placeholder: 'Claude API anahtarı (isteğe bağlı)', autocomplete: 'off', value: d.api_key });
      view('Zekâm nereden geliyor?', 'Düşünmem için Claude API anahtarı gerekir. Yoksa şimdilik atlayabilirsin; o zamana kadar yalnızca basit komutları yapabilirim. Konuşmalar bu bilgisayarda kalır, 10 gün sonra silinir.', k, () => { d.api_key = k.value.trim(); fin(); }, { skip: () => { d.api_key = ''; fin(); }, label: 'Bitir' });
    }
  }
  function finish() {
    el.classList.add('hidden'); $('#start-user').textContent = SETTINGS.user.name || 'Nexo';
    $('#nova-reply').textContent = (window.NEXO_ANDROID ? `Hoş geldin ${SETTINGS.user.name}. Sağ alttaki küreye dokunarak beni istediğin an çağırabilirsin.` : `Hoş geldin ${SETTINGS.user.name}. Alt + Boşluk ile beni istediğin an çağırabilirsin.`);
    $('#nova-bar').classList.remove('hidden'); setOrb('speaking');
    setTimeout(() => { $('#nova-bar').classList.add('hidden'); setOrb('idle'); }, 7000);
  }
  render();
}

// ---------- bildirimler ve zamanlayıcılar ----------
let UNREAD = 0, panelTimer = null;
function beep() {
  try {
    const c = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.28, 0.56].forEach((t) => { const o = c.createOscillator(), g = c.createGain(); o.frequency.value = 880; o.connect(g); g.connect(c.destination);
      g.gain.setValueAtTime(0.0001, c.currentTime + t); g.gain.exponentialRampToValueAtTime(0.25, c.currentTime + t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + t + 0.22);
      o.start(c.currentTime + t); o.stop(c.currentTime + t + 0.25); });
  } catch (e) { /* ses izni yoksa sessiz geç */ }
}
function setBadge() { const b = $('#bell-n'); b.textContent = UNREAD > 9 ? '9+' : UNREAD; b.classList.toggle('hidden', !UNREAD); }
function showNotice(n) {
  const card = h('div', { class: 'notice ' + n.level, onclick: () => card.remove() }, h('b', {}, n.title), n.body ? h('span', {}, n.body) : null);
  $('#notice-stack').prepend(card); setTimeout(() => card.remove(), n.level === 'alarm' ? 15000 : 7000);
  if (n.level === 'alarm') beep();
  UNREAD++; setBadge();
}
const fmtLeft = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
const closePanel = () => { $('#notif-panel').classList.add('hidden'); clearInterval(panelTimer); };
const renderPanel = safe(async () => {
  const [t, n] = await Promise.all([api('timers'), api('notifications')]);
  const left = new Map(t.timers.map((x) => [x.id, x.remaining]));
  const min = h('input', { type: 'number', min: 1, max: 1440, value: 5, title: 'dakika' });
  const lab = h('input', { type: 'text', placeholder: 'Etiket (isteğe bağlı)', maxlength: 80 });
  const spans = new Map();
  const rows = t.timers.map((x) => { const sp = h('b', {}, fmtLeft(x.remaining)); spans.set(x.id, sp);
    return h('div', { class: 'nrow' }, sp, h('span', { class: 'grow' }, x.label || 'Zamanlayıcı'), h('button', { class: 'x', title: 'İptal', onclick: safe(async () => { await api('timers/cancel', { id: x.id }); renderPanel(); }) }, '✕')); });
  $('#notif-panel').replaceChildren(
    h('h4', {}, 'Zamanlayıcılar'),
    ...(rows.length ? rows : [h('small', { class: 'muted' }, 'Kurulu zamanlayıcı yok')]),
    h('form', { class: 'tform', onsubmit: safe(async (e) => { e.preventDefault(); await api('timers', { seconds: Math.round(+min.value * 60), label: lab.value }); renderPanel(); }) }, min, lab, h('button', { class: 'btn pri' }, 'Kur')),
    h('h4', {}, 'Bildirimler', n.items.length ? h('button', { onclick: safe(async () => { await api('notifications/clear', {}); renderPanel(); }) }, 'Temizle') : null),
    ...(n.items.length ? n.items.map((i) => h('div', { class: 'nrow' }, h('div', { class: 'grow' }, h('b', {}, i.title), ' ', h('span', { class: 'muted' }, i.body)), h('small', {}, new Date(i.ts * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })))) : [h('small', { class: 'muted' }, 'Bildirim yok')]));
  clearInterval(panelTimer);
  panelTimer = setInterval(() => { for (const [id, sp] of spans) { left.set(id, Math.max(0, left.get(id) - 1)); sp.textContent = fmtLeft(left.get(id)); if (left.get(id) === 0 && !$('#notif-panel').classList.contains('hidden')) setTimeout(renderPanel, 1200); } }, 1000);
});
function toggleNotifPanel() {
  const p = $('#notif-panel');
  if (p.classList.contains('hidden')) { toggleNovaBar(false); p.classList.remove('hidden'); UNREAD = 0; setBadge(); renderPanel(); } else closePanel();
}

// ---------- Nova orb ----------
function setOrb(state) { $('#orb').className = state; }
function toggleNovaBar(force) {
  const b = $('#nova-bar'); const show = force ?? b.classList.contains('hidden');
  b.classList.toggle('hidden', !show);
  if (show) { setOrb('listening'); $('#nova-input').focus(); } else setOrb('idle');
}

// ---------- başlangıç ----------
async function tick() {
  const d = new Date(), t = d.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
  $('#clock').textContent = t;
  if (lockOpen()) { $('#lk-time').textContent = t; $('#lk-date').textContent = d.toLocaleDateString('tr-TR', { weekday: 'long', day: 'numeric', month: 'long' }); }
}
const refreshTray = safe(async () => {
  const s = await api('state');
  $('#t-vol').textContent = s.volume != null ? '🔊 ' + s.volume + '%' : '';
  $('#t-bat').textContent = s.battery ? '🔋 ' + s.battery.percent + '%' : '';
});

function listenEvents() {
  const es = new EventSource('/api/events');
  es.onmessage = (m) => {
    const e = JSON.parse(m.data);
    if (e.type === 'nova_state') {
      setOrb(e.state);
      if (e.state === 'speaking' && e.text) { $('#nova-reply').textContent = e.text; $('#nova-bar').classList.remove('hidden'); clearTimeout(listenEvents.t); listenEvents.t = setTimeout(() => { $('#nova-bar').classList.add('hidden'); setOrb('idle'); }, 9000); }
      if (e.state === 'listening') { $('#nova-reply').textContent = ''; }
    }
    if (e.type === 'notify') showNotice(e);
    if (e.type === 'confirm_power') confirmPower(e.action);
    if (e.type === 'open_files') { const w = openWindow(FilesApp); w.navigate && w.navigate(e.path); }
    if (e.type === 'power') { $('#bye-text').textContent = PTXT[e.action][1] + '…'; $('#bye').classList.remove('hidden'); }
  };
}

async function boot() {
  SETTINGS = await api('settings'); applyAppearance(SETTINGS.appearance);
  api('apps').then((r) => { SYSAPPS = r.apps; }).catch(() => {});
  api('state').then((r) => { LIVE = !!r.live; if (LIVE) setTimeout(() => showNotice({ title: 'Canlı oturumdasın', body: 'Nexo henüz kurulu değil. Kalıcı kurmak için Başlat › Nexo\'yu Kur.', level: 'info' }), 2500); }).catch(() => {});
  tick(); setInterval(tick, 1000); refreshTray(); setInterval(refreshTray, 20000);
  listenEvents();
  $('#start-user').textContent = SETTINGS.user.name || 'Nexo';
  if (!SETTINGS.user.setup_done) showSetup();
  $('#lk-form').onsubmit = unlockSubmit;
  $('#t-bell').onclick = (e) => { e.stopPropagation(); toggleNotifPanel(); };
  $('#notif-panel').onclick = (e) => e.stopPropagation();
  $('#start-lock').onclick = (e) => { e.stopPropagation(); lockScreen(); };

  $('#start-btn').onclick = (e) => { e.stopPropagation(); toggleStart(); };
  $('#start-search').oninput = (e) => renderStart(e.target.value);
  $('#start-search').onkeydown = (e) => { if (e.key === 'Enter') $('#start-list .sitem')?.click(); };
  $('#start-power').onclick = (e) => { e.stopPropagation(); $('#power-menu').classList.toggle('hidden'); };
  $('#power-menu').onclick = (e) => { const p = e.target.dataset.p; if (p) { hideStart(); confirmPower(p); } };
  $('#start').onclick = (e) => e.stopPropagation();
  $('#modal').onclick = (e) => { if (e.target.id === 'modal') closeModal(); };
  document.addEventListener('click', (e) => { hideStart(); closePanel(); if (!e.target.closest('#nova-bar,#orb')) { /* Nova çubuğu açık kalır */ } });
  $('#orb').onclick = (e) => { e.stopPropagation(); toggleNovaBar(); };
  $('#nova-bar').onclick = (e) => e.stopPropagation();
  $('#nova-form').onsubmit = safe(async (e) => {
    e.preventDefault(); const t = $('#nova-input').value.trim(); if (!t) return; $('#nova-input').value = '';
    $('#nova-reply').textContent = '…';
    $('#nova-reply').textContent = await novaAsk(t);
  });

  addEventListener('nexo-home', () => { hideStart(); closePanel(); closeModal(); toggleNovaBar(false); for (const o of WM.wins.values()) minWin(o); });
  let metaDown = false;
  addEventListener('keydown', (e) => {
    if (lockOpen()) return;
    if (e.altKey && e.code === 'KeyL') { e.preventDefault(); lockScreen(); return; }
    metaDown = e.key === 'Meta' ? true : false;
    if (e.altKey && e.code === 'Space') { e.preventDefault(); toggleNovaBar(); }
    if (e.key === 'Escape') { hideStart(); closePanel(); closeModal(); toggleNovaBar(false); }
  });
  addEventListener('keyup', (e) => { if (lockOpen()) return; if (e.key === 'Meta' && metaDown) toggleStart(); metaDown = false; });
  addEventListener('contextmenu', (e) => { if (!e.target.closest('input,textarea,pre')) e.preventDefault(); });
}
boot().catch((e) => { document.body.textContent = 'Nexo başlatılamadı: ' + e.message; });
