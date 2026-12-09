'use strict';
/* Nexo duvar kâğıtları: hepsi özgün, canvas ile çizilir, vurgu rengine uyar. */
const Wall = (() => {
  const hex2rgb = (h) => { const n = parseInt(/^#[0-9a-f]{6}$/i.test(h) ? h.slice(1) : '38bdf8', 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
  const rng = (seed) => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const vgrad = (ctx, w, h, stops) => { const g = ctx.createLinearGradient(0, 0, 0, h); stops.forEach(([o, c]) => g.addColorStop(o, c)); ctx.fillStyle = g; ctx.fillRect(0, 0, w, h); };
  const glow = (ctx, x, y, r, c, a) => { const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, rgba(c, a)); g.addColorStop(1, rgba(c, 0)); ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2); };

  // ---- Nexus Ağı: birbirine bağlanan düğümler ve merkezde parlayan hub ----
  const nexus = {
    id: 'nexus', name: 'Nexus Ağı', animated: true,
    make(w, h) {
      const r = rng(7);
      return { nodes: Array.from({ length: Math.max(24, Math.round(w * h / 15000)) }, () => ({ x: r() * w, y: r() * h, vx: (r() - .5) * .3, vy: (r() - .5) * .3, s: 1 + r() * 1.7 })) };
    },
    draw(ctx, w, h, t, c, st) {
      vgrad(ctx, w, h, [[0, '#04060c'], [1, '#0a1122']]);
      const hub = { x: w * .5, y: h * .46 }, N = st.nodes, D = Math.min(170, w / 7);
      for (const n of N) { n.x += n.vx; n.y += n.vy; if (n.x < -10) n.x = w + 10; if (n.x > w + 10) n.x = -10; if (n.y < -10) n.y = h + 10; if (n.y > h + 10) n.y = -10; }
      glow(ctx, hub.x, hub.y, Math.min(w, h) * .45, c, .22);
      ctx.lineWidth = 1;
      for (let i = 0; i < N.length; i++) for (let j = i + 1; j < N.length; j++) {
        const d = Math.hypot(N[i].x - N[j].x, N[i].y - N[j].y);
        if (d < D) { ctx.strokeStyle = rgba(c, (1 - d / D) * .26); ctx.beginPath(); ctx.moveTo(N[i].x, N[i].y); ctx.lineTo(N[j].x, N[j].y); ctx.stroke(); }
      }
      const near = N.map((n) => [Math.hypot(n.x - hub.x, n.y - hub.y), n]).sort((a, b) => a[0] - b[0]).slice(0, 10);
      for (const [d, n] of near) { ctx.strokeStyle = rgba(c, .38 * (1 - d / (Math.min(w, h) * .7))); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(hub.x, hub.y); ctx.lineTo(n.x, n.y); ctx.stroke(); }
      for (const n of N) { ctx.fillStyle = rgba(c, .75); ctx.beginPath(); ctx.arc(n.x, n.y, n.s, 0, 7); ctx.fill(); }
      for (let k = 0; k < 3; k++) { const p = ((t / 3600) + k / 3) % 1; ctx.strokeStyle = rgba(c, (1 - p) * .32); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(hub.x, hub.y, p * Math.min(w, h) * .42, 0, 7); ctx.stroke(); }
      ctx.fillStyle = rgba(c, .95); ctx.beginPath(); ctx.arc(hub.x, hub.y, 7, 0, 7); ctx.fill();
      ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(hub.x, hub.y, 3, 0, 7); ctx.fill();
    },
  };

  // ---- Neon Izgara: retro oyun ufku, güneş ve perspektif zemin ----
  const grid = {
    id: 'grid', name: 'Neon Izgara', animated: true,
    draw(ctx, w, h, t, c) {
      const hz = h * .58;
      vgrad(ctx, w, hz, [[0, '#05030c'], [.65, '#14082a'], [1, rgba(c, .42)]]);
      const R = Math.min(w, h) * .21;
      ctx.save(); ctx.beginPath(); ctx.rect(0, 0, w, hz); ctx.clip();
      const g = ctx.createLinearGradient(0, hz - R * 2, 0, hz); g.addColorStop(0, 'rgba(255,214,120,.95)'); g.addColorStop(1, rgba(c, .95));
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(w / 2, hz - R * .35, R, 0, 7); ctx.fill();
      ctx.fillStyle = 'rgba(14,6,32,.92)';
      for (let i = 0; i < 7; i++) ctx.fillRect(w / 2 - R, hz - R * .75 + i * (R * .75 / 7), R * 2, 1.5 + i * 1.3);  // alta doğru kalınlaşan çizgiler
      ctx.restore();
      ctx.fillStyle = '#07040f'; ctx.fillRect(0, hz, w, h - hz);
      const gg = ctx.createLinearGradient(0, hz, 0, h); gg.addColorStop(0, rgba(c, .18)); gg.addColorStop(.4, 'rgba(7,4,15,0)'); ctx.fillStyle = gg; ctx.fillRect(0, hz, w, h - hz);
      ctx.lineWidth = 1;
      for (let i = -24; i <= 24; i++) { ctx.strokeStyle = rgba(c, .5 - Math.abs(i) * .012); ctx.beginPath(); ctx.moveTo(w / 2, hz); ctx.lineTo(w / 2 + i * w * .11, h); ctx.stroke(); }
      const N = 14, off = (t / 1500) % 1;
      for (let k = 0; k < N; k++) { const z = (k + off) / N, y = hz + (h - hz) * z * z; ctx.strokeStyle = rgba(c, .12 + .6 * z); ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
      glow(ctx, w / 2, hz, w * .35, c, .25);
      ctx.strokeStyle = rgba(c, .9); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(0, hz); ctx.lineTo(w, hz); ctx.stroke();
    },
  };

  // ---- Hex Arena: oyun HUD'u gibi altıgen hücreler ----
  const hex = {
    id: 'hex', name: 'Hex Arena',
    make(w, h) {
      const r = rng(3), s = 36, cw = Math.sqrt(3) * s, cells = [];
      for (let row = -1; row * s * 1.5 < h + s; row++) for (let col = -1; col * cw < w + cw; col++) {
        const x = col * cw + (row & 1 ? cw / 2 : 0), y = row * s * 1.5, v = r();
        cells.push({ x, y, a: v < .12 ? .06 + r() * .22 : 0, hot: v < .012 });
      }
      return { cells, s };
    },
    draw(ctx, w, h, t, c, st) {
      vgrad(ctx, w, h, [[0, '#05070d'], [1, '#0a0f1c']]);
      const path = (x, y, s) => { ctx.beginPath(); for (let i = 0; i < 6; i++) { const a = Math.PI / 180 * (60 * i - 30); ctx[i ? 'lineTo' : 'moveTo'](x + (s - 1.5) * Math.cos(a), y + (s - 1.5) * Math.sin(a)); } ctx.closePath(); };
      ctx.lineWidth = 1;
      for (const k of st.cells) {
        path(k.x, k.y, st.s);
        if (k.a) { ctx.fillStyle = rgba(c, k.a); ctx.fill(); }
        ctx.strokeStyle = rgba(c, k.a ? Math.min(.55, k.a * 2.2) : .07); ctx.stroke();
        if (k.hot) { ctx.shadowColor = rgba(c, 1); ctx.shadowBlur = 18; ctx.strokeStyle = rgba(c, .95); ctx.lineWidth = 2; ctx.stroke(); ctx.shadowBlur = 0; ctx.lineWidth = 1; }
      }
      const v = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * .25, w / 2, h / 2, Math.max(w, h) * .75);
      v.addColorStop(0, 'rgba(5,7,13,0)'); v.addColorStop(1, 'rgba(5,7,13,.92)'); ctx.fillStyle = v; ctx.fillRect(0, 0, w, h);
    },
  };

  // ---- Portal: dönen halkalar ve parçacıklar ----
  const portal = {
    id: 'portal', name: 'Portal', animated: true,
    make(w, h) {
      const r = rng(11), rings = [];
      for (let i = 0; i < 11; i++) rings.push({ i, arcs: Array.from({ length: 3 + (r() * 4 | 0) }, () => ({ a: r() * 6.283, l: .5 + r() * 1.6 })), sp: (r() - .5) * .00035 * (1 + i * .2), lw: 1 + (i % 3) });
      return { rings, dots: Array.from({ length: 170 }, () => ({ a: r() * 6.283, d: Math.pow(r(), .7), s: .5 + r() * 1.5, al: .2 + r() * .6 })) };
    },
    draw(ctx, w, h, t, c, st) {
      vgrad(ctx, w, h, [[0, '#04050b'], [1, '#080a16']]);
      const cx = w / 2, cy = h / 2, M = Math.min(w, h) * .48;
      glow(ctx, cx, cy, M * 1.25, c, .26); glow(ctx, cx, cy, M * .35, [255, 255, 255], .18);
      for (const g of st.rings) {
        const r = M * (g.i + 1.4) / 11.4; ctx.lineWidth = g.lw; ctx.lineCap = 'round';
        ctx.strokeStyle = rgba(c, .1 + g.i * .045); ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.globalAlpha = .35; ctx.stroke(); ctx.globalAlpha = 1;
        for (const a of g.arcs) { ctx.strokeStyle = rgba(c, .25 + g.i * .06); ctx.beginPath(); ctx.arc(cx, cy, r, a.a + t * g.sp, a.a + t * g.sp + a.l); ctx.stroke(); }
      }
      for (const d of st.dots) { const r = d.d * M * 1.15, a = d.a + t * .00004 * (1.3 - d.d); ctx.fillStyle = rgba(c, d.al * (1 - d.d * .6)); ctx.beginPath(); ctx.arc(cx + Math.cos(a) * r, cy + Math.sin(a) * r, d.s, 0, 7); ctx.fill(); }
    },
  };

  // ---- Piksel Uzay: retro oyun tarzı, düşük çözünürlükten büyütülür ----
  const pixel = {
    id: 'pixel', name: 'Piksel Uzay',
    make(w, h, a) {
      const P = 4, pw = Math.ceil(w / P), ph = Math.ceil(h / P), off = document.createElement('canvas'); off.width = pw; off.height = ph;
      const x = off.getContext('2d'), r = rng(21), c = hex2rgb(a.accent), px = (X, Y, col) => { x.fillStyle = col; x.fillRect(X | 0, Y | 0, 1, 1); };
      ['#06050f', '#08081a', '#0a0b22', '#0d0e2a', '#101132', '#13143a'].forEach((col, i, arr) => { x.fillStyle = col; x.fillRect(0, ph * i / arr.length, pw, ph / arr.length + 1); });
      for (let i = 0; i < pw * ph / 220; i++) { const v = r(); px(r() * pw, r() * ph * .8, v > .9 ? '#ffffff' : v > .6 ? '#9fb4ff' : '#4a5388'); }
      for (let i = 0; i < 7; i++) { const X = r() * pw | 0, Y = r() * ph * .6 | 0; ['#fff', '#cfe0ff'].forEach((col, k) => { px(X, Y, col); if (!k) [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([dx, dy]) => px(X + dx, Y + dy, '#7f93d6')); }); }
      const PX = pw * .72, PY = ph * .3, PR = Math.min(pw, ph) * .17;
      for (let Y = -PR; Y <= PR; Y++) for (let X = -PR; X <= PR; X++) {
        const d = Math.hypot(X, Y); if (d > PR) continue;
        const l = (-X * .6 - Y * .8) / PR, k = l > .45 ? 1 : l > -.1 ? .7 : l > -.6 ? .45 : .25;
        px(PX + X, PY + Y, `rgb(${c[0] * k | 0},${c[1] * k | 0},${c[2] * k | 0})`);
      }
      for (let X = -PR * 1.7; X <= PR * 1.7; X++) { const Y = Math.sqrt(Math.max(0, 1 - (X / (PR * 1.7)) ** 2)) * PR * .38; [Y, -Y].forEach((yy, i) => { if (i === 1 && Math.abs(X) < PR * .85) return; px(PX + X, PY + yy * 1 - PR * .2, 'rgba(220,230,255,.85)'); }); }
      for (const [base, col, rough] of [[.78, '#0b1030', 6], [.86, '#070a20', 4]]) { let y = ph * base; for (let X = 0; X < pw; X++) { y += (r() - .5) * rough * .5; y = Math.max(ph * (base - .06), Math.min(ph * (base + .05), y)); x.fillStyle = col; x.fillRect(X, y | 0, 1, ph - y + 1); } }
      return { off };
    },
    draw(ctx, w, h, t, c, st) { ctx.imageSmoothingEnabled = false; ctx.drawImage(st.off, 0, 0, w, h); },
  };

  // ---- Kendi görselin ----
  const custom = {
    id: 'custom', name: 'Kendi görselin', custom: true,
    make(w, h, a, redraw) { const img = new Image(); const st = { img, ok: false }; img.onload = () => { st.ok = true; redraw(); }; img.src = '/api/fs/raw?path=' + encodeURIComponent(a.wallpaper_image || ''); return st; },
    draw(ctx, w, h, t, c, st) {
      ctx.fillStyle = '#06080e'; ctx.fillRect(0, 0, w, h);
      if (!st.ok) return;
      const s = Math.max(w / st.img.width, h / st.img.height), iw = st.img.width * s, ih = st.img.height * s;
      ctx.drawImage(st.img, (w - iw) / 2, (h - ih) / 2, iw, ih);
      vgrad(ctx, w, h, [[0, 'rgba(4,6,12,.25)'], [1, 'rgba(4,6,12,.55)']]);
    },
  };

  const css = ['aurora', 'midnight', 'graphite'];
  const list = [nexus, grid, hex, portal, pixel, custom];
  const names = { aurora: 'Aurora', midnight: 'Gece', graphite: 'Grafit' };
  let cur = null, st = null, raf = 0, last = 0, accent = hex2rgb('#38bdf8'), lastA = null, tmr = 0;
  const cv = () => document.getElementById('wall');

  function render() { if (cur) cur.draw(cv().getContext('2d'), cv().width, cv().height, performance.now(), accent, st); }
  function loop(ts) { raf = requestAnimationFrame(loop); if (ts - last < 40 || document.hidden) return; last = ts; render(); }

  function apply(a) {
    lastA = a; cancelAnimationFrame(raf); const el = cv();
    cur = list.find((x) => x.id === a.wallpaper) || null;
    if (!cur) { el.style.display = 'none'; return; }
    el.style.display = 'block'; const r = el.parentElement.getBoundingClientRect(); el.width = Math.round(r.width); el.height = Math.round(r.height);
    accent = hex2rgb(a.accent); st = cur.make ? cur.make(el.width, el.height, a, render) : null; render();
    if (cur.animated && a.animate !== false && !matchMedia('(prefers-reduced-motion: reduce)').matches) raf = requestAnimationFrame(loop);
  }
  addEventListener('resize', () => { clearTimeout(tmr); tmr = setTimeout(() => lastA && apply(lastA), 200); });

  // küçük resim: 640x400'de çiz, küçült
  function thumb(id, target, accentHex) {
    const w = list.find((x) => x.id === id); if (!w || w.custom) return;
    const big = document.createElement('canvas'); big.width = 640; big.height = 400; const ctx = big.getContext('2d');
    const s = w.make ? w.make(640, 400, { accent: accentHex }, () => {}) : null; w.draw(ctx, 640, 400, 1500, hex2rgb(accentHex), s);
    target.getContext('2d').drawImage(big, 0, 0, target.width, target.height);
  }
  return { apply, thumb, list, css, names };
})();
