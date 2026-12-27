/* Camera, backgrounds, HUD, subtitles and screen effects. Output frame 1080x1920; sets are 1296x2304. */
'use strict';
const W = 1080, H = 1920, BW = 1296, BH = 2304;
const NAMES = { huseyin: ['HÜSEYİN', '#ffb52e'], mehmet: ['MEHMET', '#7be06a'], kemal: ['KEMAL ABİ', '#6fc3ff'], noter: ['NOTER', '#ff9ec4'] };
const IMG = {}, BLUR = {};
const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
const rnd = n => { const x = Math.sin(n * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };
const noise = (t, s = 0) => { const i = Math.floor(t), f = ease(t - i); return lerp(rnd(i + s * 97), rnd(i + 1 + s * 97), f) * 2 - 1; };

function blurred(name, r) {
  const k = name + r; if (BLUR[k]) return BLUR[k];
  const im = IMG[name], q = mk(im.width / 3 | 0, im.height / 3 | 0), g = q.getContext('2d');
  g.filter = `blur(${r / 3}px)`; g.drawImage(im, -4, -4, q.width + 8, q.height + 8); return BLUR[k] = q;
}
/* cam: {x,y (0..1 of the set), z, r} ; draws bg, then people via cb in set pixels, then the foreground layer */
function scene(g, bg, cam, o = {}) {
  const t = o.t || 0, z = cam.z * (W / BW), sway = o.sway ?? 1;
  let cx = cam.x * BW + noise(t * 0.7, 1) * 4 * sway, cy = cam.y * BH + noise(t * 0.6, 2) * 4 * sway;
  const hw = W / 2 / z, hh = H / 2 / z; cx = clamp(cx, hw, BW - hw); cy = clamp(cy, hh, BH - hh);
  if (o.shake) { cx += noise(t * 22, 3) * o.shake / z; cy += noise(t * 24, 4) * o.shake / z; }
  const view = c => { c.translate(W / 2, H / 2); c.rotate((cam.r || 0) + (o.shake ? noise(t * 20, 5) * 0.0012 * o.shake : 0)); c.scale(z, z); c.translate(-cx, -cy); };
  g.save(); view(g);
  g.imageSmoothingQuality = 'high';
  const im = o.blur ? blurred(bg, o.blur) : IMG[bg]; g.drawImage(im, 0, 0, BW, BH);
  g.restore();
  if (o.people) {
    const L = scene.layer ||= mk(W, H), l = L.getContext('2d');
    l.setTransform(1, 0, 0, 1, 0, 0); l.globalCompositeOperation = 'source-over'; l.clearRect(0, 0, W, H); l.save(); view(l); o.people(l); l.restore();
    if (o.light) { l.save(); l.globalCompositeOperation = 'source-atop'; o.light(l); l.restore(); }
    g.drawImage(L, 0, 0);
  }
  if (o.front && IMG[bg + '-on']) { g.save(); view(g); g.drawImage(o.blurFront ? blurred(bg + '-on', o.blurFront) : IMG[bg + '-on'], 0, 0, BW, BH); g.restore(); }
  if (o.over) { g.save(); view(g); o.over(g); g.restore(); }
}
const LIGHT = {
  oda: l => { let q = l.createLinearGradient(0, 0, W, 0); q.addColorStop(0, 'rgba(255,150,60,.20)'); q.addColorStop(.55, 'rgba(60,40,70,.13)'); q.addColorStop(1, 'rgba(40,70,170,.26)'); l.fillStyle = q; l.fillRect(0, 0, W, H); },
  gun: l => { let q = l.createLinearGradient(0, 0, W, H); q.addColorStop(0, 'rgba(255,214,140,.16)'); q.addColorStop(1, 'rgba(60,60,110,.16)'); l.fillStyle = q; l.fillRect(0, 0, W, H); },
  ofis: l => { l.fillStyle = 'rgba(235,240,255,.07)'; l.fillRect(0, 0, W, H); },
  aksam: l => { let q = l.createLinearGradient(0, 0, W, H); q.addColorStop(0, 'rgba(255,170,90,.22)'); q.addColorStop(1, 'rgba(90,50,110,.18)'); l.fillStyle = q; l.fillRect(0, 0, W, H); },
};
function shadow(g, x, y, w, a = 0.42) { g.save(); g.translate(x, y); g.scale(1, 0.16); const q = g.createRadialGradient(0, 0, 0, 0, 0, w); q.addColorStop(0, `rgba(15,12,30,${a})`); q.addColorStop(.6, `rgba(15,12,30,${a * .6})`); q.addColorStop(1, 'rgba(15,12,30,0)'); g.fillStyle = q; g.beginPath(); g.arc(0, 0, w, 0, 7); g.fill(); g.restore(); }

/* ---------- text ---------- */
function txt(g, s, x, y, size, fill = '#fff', o = {}) {
  g.font = `${o.w || 900} ${size}px ${o.font || 'Inter'}`; g.textAlign = o.align || 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
  if (o.stroke !== 0) { g.strokeStyle = o.sc || '#120c14'; g.lineWidth = o.stroke || size * 0.2; g.strokeText(s, x, y); }
  g.fillStyle = fill; g.fillText(s, x, y);
}
function pill(g, x, y, w, h, r, fill) { g.beginPath(); g.roundRect(x, y, w, h, r); g.fillStyle = fill; g.fill(); }
const tl = n => Math.round(n).toLocaleString('tr-TR');

function subtitles(g, T, t) {
  for (const L of Object.values(T.lines)) {
    if (t < L.s - 0.03 || t > L.e + 0.12) continue;
    L.chunks ||= (() => { const out = []; let cur = [], n = 0; for (const w of L.words) { cur.push(w); n += w.w.length + 1; if (n > 24 || (/[.!?…]$/.test(w.w) && n > 7) || (/,$/.test(w.w) && n > 15)) { out.push(cur); cur = []; n = 0; } } if (cur.length) { if (cur.length === 1 && out.length && n < 9 && out[out.length - 1].map(q => q.w).join(' ').length < 20) out[out.length - 1].push(...cur); else out.push(cur); } return out; })();
    let i = L.chunks.length - 1; while (i > 0 && t < L.chunks[i][0].s - 0.04) i--;
    const ch = L.chunks[i], col = NAMES[L.who][1], y = 1452, k = 0.86 + 0.14 * back((t - ch[0].s + 0.04) / 0.16);
    g.save(); g.translate(W / 2, y); g.scale(k, k);
    g.font = '900 60px Inter'; let words = ch.map(w => ({ ...w, l: g.measureText(w.w).width })), sp = 17, rows = [[]], rw = 0;
    for (const w of words) { if (rw + w.l > 900 && rows[rows.length - 1].length) { rows.push([]); rw = 0; } rows[rows.length - 1].push(w); rw += w.l + sp; }
    g.font = '800 30px Inter'; const nw = g.measureText(NAMES[L.who][0]).width + 40;
    pill(g, -nw / 2, -104, nw, 46, 23, col); txt(g, NAMES[L.who][0], 0, -80, 29, '#17101a', { stroke: 0, w: 900 });
    rows.forEach((r, ri) => { let x = -(r.reduce((a, w) => a + w.l + sp, -sp)) / 2; for (const w of r) { const on = t >= w.s - 0.03 && t < w.e + 0.06; txt(g, w.w, x, -14 + ri * 74, 60, on ? col : '#fff', { align: 'left', stroke: 13 }); x += w.l + sp; } });
    g.restore();
  }
}

/* ---------- money (top left) ---------- */
function coin(g, x, y, r, a) { g.save(); g.translate(x, y); g.scale(Math.max(0.12, Math.abs(Math.cos(a))), 1); g.beginPath(); g.arc(0, 0, r, 0, 7); g.fillStyle = '#c98a12'; g.fill(); g.beginPath(); g.arc(0, -r * .06, r * .86, 0, 7); g.fillStyle = '#ffd34d'; g.fill(); g.lineWidth = r * .1; g.strokeStyle = '#c98a12'; g.beginPath(); g.arc(0, 0, r * .62, 0, 7); g.stroke(); txt(g, '₺', 0, r * .06, r * 1.0, '#a86f08', { stroke: 0 }); g.restore(); }
function hud(g, M, t) { // M: {in, cash:[[t,amount]], tags:[{a,b,text,sub,col}], hits:[t]}
  if (t < M.in || t > M.out) return;
  const p = back((t - M.in) / 0.45) * (1 - ease((t - M.out + 0.3) / 0.3));
  let amt = 0, hit = 0, dirn = 0; for (const [a, v] of M.cash) { if (t >= a) { const prev = amt; amt = lerp(prev, v, easeOut((t - a) / 0.9)); if (t - a < 0.9) { hit = 1 - (t - a) / 0.9; dirn = Math.sign(v - prev); } } }
  const pu = (M.pulse || []).reduce((a, q) => Math.max(a, t > q && t < q + .8 ? Math.sin((t - q) / .8 * Math.PI) : a), 0);
  g.save(); g.translate(44, 176); g.scale(p * (1 + 0.12 * hit + .1 * pu), p * (1 + 0.12 * hit + .1 * pu)); g.rotate(noise(t * 25, 8) * 0.03 * hit);
  g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = 22; g.shadowOffsetY = 8;
  pill(g, 0, 0, 430, 128, 34, 'rgba(18,14,26,.90)'); g.shadowColor = 'transparent';
  g.lineWidth = 5; g.strokeStyle = hit > 0.05 ? (dirn < 0 ? '#ff4438' : '#3ddc6d') : '#ffd34d'; g.stroke();
  coin(g, 64, 64, 40, hit * 12 + pu * 6);
  txt(g, M.label || 'KASA', 122, 36, 27, '#cfc6da', { align: 'left', stroke: 0, w: 800 });
  txt(g, tl(amt) + ' TL', 120, 83, 52, hit > 0.05 ? (dirn < 0 ? '#ff6a5e' : '#5cf08a') : '#fff', { align: 'left', stroke: 0 });
  g.restore();
  let row = 0;
  for (const q of M.tags) {
    if (t < q.a || t > q.b) continue;
    const u = t - q.a, k = back(u / 0.35), out = ease((t - q.b + 0.25) / 0.25), y = 328 + (q.row ?? row) * 116; row++;
    const blink = q.blink && u > .4 ? 1 + 0.05 * Math.sin(u * 11) : 1;
    g.save(); g.translate(44 - out * 520 - (1 - k) * 420, y); g.scale(blink, blink);
    g.shadowColor = 'rgba(0,0,0,.4)'; g.shadowBlur = 18; g.shadowOffsetY = 6;
    g.font = '900 50px Inter'; const w = Math.max(g.measureText(q.text).width + 60, 300);
    pill(g, 0, 0, w, 102, 26, q.col); g.shadowColor = 'transparent';
    g.lineWidth = 4; g.strokeStyle = 'rgba(255,255,255,.85)'; g.stroke();
    txt(g, q.sub, 30, 25, 23, 'rgba(255,255,255,.95)', { align: 'left', stroke: 0, w: 800 });
    txt(g, q.text, 28, 66, 50, '#fff', { align: 'left', stroke: 0 });
    g.restore();
  }
}
/* big amount that drops in mid-screen and flies into the wallet */
function flyMoney(g, t, a, text, col, dur = 1.25) {
  const u = (t - a) / dur; if (u < 0 || u > 1) return;
  const k = back(clamp(u / 0.22)), m = ease((u - 0.55) / 0.42), x = lerp(W / 2, 260, m), y = lerp(1180, 240, m) - Math.sin(m * Math.PI) * 90, s = k * lerp(1, 0.28, m);
  g.save(); if (u < .3) { g.globalAlpha = (1 - u / .3) * .5; const q = g.createRadialGradient(W / 2, 1180, 50, W / 2, 1180, 900); q.addColorStop(0, col); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(0, 0, W, H); g.globalAlpha = 1; }
  g.translate(x, y); g.scale(s, s); g.rotate(-0.05 + noise(t * 20, 6) * 0.02 * (1 - m)); txt(g, text, 0, 0, 148, col, { stroke: 34, sc: '#fff' }); txt(g, text, 0, 0, 148, col, { stroke: 14 }); g.restore();
  for (let i = 0; i < 16; i++) { const q = (u - 0.05 - rnd(i) * .1); if (q < 0) continue; const an = rnd(i + 40) * 6.28, v = 500 + rnd(i + 9) * 700; coin(g, x + Math.cos(an) * v * q, y + Math.sin(an) * v * q * .8 + 1500 * q * q - 200 * q, 22 + rnd(i + 3) * 16, q * 14 + i); }
}
/* ---------- drama ---------- */
function speedLines(g, t, a, col = '#fff', cx = W / 2, cy = 780) {
  g.save(); g.globalAlpha = a; g.fillStyle = col; const s = Math.floor(t * 15);
  for (let i = 0; i < 54; i++) { const an = (i + rnd(i + s * 7)) / 54 * 6.283, r = 560 + rnd(i * 3 + s) * 330, w = 0.007 + rnd(i + s * 3) * 0.016; g.beginPath(); g.moveTo(cx + Math.cos(an) * r, cy + Math.sin(an) * r * 1.35); g.lineTo(cx + Math.cos(an - w) * 2200, cy + Math.sin(an - w) * 2200); g.lineTo(cx + Math.cos(an + w) * 2200, cy + Math.sin(an + w) * 2200); g.fill(); } g.restore();
}
function vignette(g, a = 0.42) { const q = g.createRadialGradient(W / 2, H * .47, H * .32, W / 2, H * .5, H * .68); q.addColorStop(0, 'rgba(8,4,18,0)'); q.addColorStop(1, `rgba(8,4,18,${a})`); g.fillStyle = q; g.fillRect(0, 0, W, H); }
function whip(g, u, dir = 1) { // u 0..1 after the cut: smear + slide
  if (u >= 1) return; const C = whip.c ||= mk(W, H), c = C.getContext('2d'); c.drawImage(g.canvas, 0, 0);
  const k = Math.pow(1 - u, 2), off = dir * k * 760, n = 9; g.save(); g.fillStyle = '#0c0814'; g.fillRect(0, 0, W, H);
  for (let i = 0; i < n; i++) { g.globalAlpha = 1 / (i + 1); const d = off + (i - n / 2) * 46 * k; g.drawImage(C, d, 0); g.drawImage(C, d - dir * W, 0); } g.restore();
}
function flash(g, u, col = '#fff') { if (u >= 0 && u < 1) { g.save(); g.globalAlpha = (1 - u) * .92; g.fillStyle = col; g.fillRect(0, 0, W, H); g.restore(); } }
function mark(g, x, y, r, u, label, lx, ly) { // hand-drawn red ring + label
  g.save(); g.lineCap = 'round'; g.strokeStyle = '#fff'; g.lineWidth = 24; const e = ease(u / .3) * 6.6; const ring = () => { g.beginPath(); for (let i = 0; i <= 60; i++) { const a = -1.2 + e * i / 60, q = r * (1 + .05 * Math.sin(a * 2 + 1) + i * .0012); g.lineTo(x + Math.cos(a) * q * 1.12, y + Math.sin(a) * q); } g.stroke(); }; ring(); g.strokeStyle = '#ff2a1f'; g.lineWidth = 14; ring();
  const k = back((u - .16) / .25); if (u > .16) { g.translate(lx, ly); g.rotate(-.05); g.scale(k, k); g.font = '900 78px Inter'; const w = g.measureText(label).width + 70; g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 24; pill(g, -w / 2, -64, w, 128, 26, '#ff2a1f'); g.shadowColor = 'transparent'; g.lineWidth = 7; g.strokeStyle = '#fff'; g.stroke(); txt(g, label, 0, 4, 78, '#fff', { stroke: 0 }); } g.restore();
}
