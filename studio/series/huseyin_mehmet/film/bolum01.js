/* Episode 1 "Hasarlı Motor": shots, acting and graphics, all driven by timeline.json. */
'use strict';
let T, A; // timeline, set anchors
const L = id => T.lines[id], K = m => T.marks[m];
const wt = (id, w, n = 0) => L(id).words.filter(q => q.w.toLocaleLowerCase('tr').startsWith(w))[n].s;
const HASH = { huseyin: 1, mehmet: 2, kemal: 3, noter: 4 };

function keys(t, list, d = 0.3) { // [[time,[x,y],kind,angle],...] -> eased arm target
  let i = 0; while (i + 1 < list.length && t >= list[i + 1][0]) i++;
  const c = list[i], p = list[Math.max(0, i - 1)], u = i ? back(clamp((t - c[0]) / d) ) : 1, e = i ? ease((t - c[0]) / d) : 1;
  const o = { h: [lerp(p[1][0], c[1][0], u), lerp(p[1][1], c[1][1], u)], k: e > .35 ? c[2] : p[2], ...(c[4] || {}) };
  if (c[4] && c[4].e) { const base = p[4] && p[4].e ? p[4].e : [c[4].e[0], c[4].e[1] + 8]; o.e = [lerp(base[0], c[4].e[0], e), lerp(base[1], c[4].e[1], e)]; }
  if (c[3] !== undefined && p[3] !== undefined) o.a = lerp(p[3], c[3], e); else if (c[3] !== undefined && e > .35) o.a = c[3];
  return o;
}
function act(name, t, o = {}) {
  const s = HASH[name], f = { ...(o.face || {}) }; let env = 0;
  for (const q of Object.values(T.lines)) if (q.who === name && t >= q.s && t < q.e) { const m = q.mouth[Math.min(q.mouth.length - 1, Math.floor((t - q.s) * T.fps))]; f.open = m[0] * (o.loud || 1); f.wide = m[1]; f.round = m[2]; env = m[0]; if (m[0] > .05) f.smile = (f.smile || 0) * .7; }
  const slot = Math.floor((t + s * .9) / 2.6), bt = (slot + .25 + rnd(slot * 7 + s) * .6) * 2.6 - s * .9, du = Math.abs(t - bt); f.blink = du < .09 ? 1 - ease(du / .09) * .9 : 0;
  f.gx = (f.gx || 0) + noise(t * .6, s) * .22; f.gy = (f.gy || 0) + noise(t * .5, s + 9) * .12;
  f.browL = (f.browL || 0) + env * .35; f.browR = (f.browR || 0) + env * .3;
  const w = Math.sin(t * 2.1 + s * 2);
  return { breath: w * .8, tilt: (o.tilt || 0) + noise(t * .9, s + 20) * .035 + env * .025, nod: env * -1.0 + noise(t * 1.4, s + 5) * .4, hx: (o.hx || 0) + noise(t * .8, s + 30) * .7, hy: o.hy, lean: (o.lean || 0) + noise(t * .5, s + 40) * .012, bob: o.bob, walk: o.walk, sit: o.sit, stance: o.stance, nearOverHead: o.nearOverHead, farOverHead: o.farOverHead,
    near: o.near || { h: [-24 + w * .4, 7], k: 'relax' }, far: o.far || { h: [27 + w * .4, 7], k: 'relax' }, face: f };
}
function put(g, name, x, y, s, flip, pose) { window.FLIP = flip; g.save(); g.translate(x, y); g.scale(s * flip, s); figure(g, name, pose); g.restore(); }
const swing = (ph, side) => ({ h: [(side ? 1 : -1) * 8 + Math.sin(ph * 6.283 + (side ? Math.PI : 0)) * -16 + (side ? 8 : -8), 3 - Math.abs(Math.sin(ph * 6.283)) * 4], k: 'fist' });

/* ---------- drawn screens ---------- */
function listing(g, t, x, y, w, h) { // second-hand site on the monitor (set pixels)
  g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.translate(x, y); const s = w / 1150; g.scale(s, s); const hh = h / s;
  const zoomAt = wt('e05', 'on') - .1, z = 1 + .0 * ease((t - zoomAt) / .4); g.scale(z, z);
  g.fillStyle = '#f3f4f7'; g.fillRect(0, 0, 1150, hh); g.fillStyle = '#17213c'; g.fillRect(0, 0, 1150, 96);
  txt(g, 'MOTOR PAZARI', 1110, 50, 44, '#ffd34d', { align: 'right', stroke: 0 });
  const scroll = -360 * easeOut((t - wt('e05', 'bak') - .1) / .8) + 360; g.translate(0, scroll);
  g.save(); g.beginPath(); g.roundRect(40, 130, 1070, 560, 22); g.clip(); g.drawImage(IMG['ilan-foto'], 40, 60, 1070, 764); g.restore();
  pill(g, 66, 156, 236, 62, 14, '#e02a20'); txt(g, 'HASARLI', 184, 188, 40, '#fff', { stroke: 0 });
  txt(g, 'Sahibinden kazalı 250’lik motor', 40, 738, 42, '#1b2030', { align: 'left', stroke: 0, w: 800 });
  const k = 1 + .12 * Math.max(0, Math.sin((t - zoomAt) * 9)) * (t > zoomAt ? 1 : 0);
  g.save(); g.translate(40, 826); g.scale(k, k); txt(g, '15.000 TL', 0, 0, 96, '#e02a20', { align: 'left', stroke: 0 }); g.restore();
  txt(g, 'Sağlamı: 50.000 TL', 620, 830, 40, '#6a7288', { align: 'left', stroke: 0, w: 700 });
  g.restore();
  // pointer
  const u = ease((t - wt('e05', 'bak')) / 1.1), px = lerp(x + w * .85, x + w * .40, u), py = lerp(y + h * .4, y + h * .86, u);
  g.save(); g.translate(px, py); g.scale(3, 3); const c = new Path2D('M0,0 L0,17 L4,13.4 L6.6,19.4 L9.4,18.2 L6.8,12.4 L12,12 Z'); g.fillStyle = '#fff'; g.fill(c); g.strokeStyle = '#111'; g.lineWidth = 1.4; g.stroke(c); g.restore();
}
function mapScreen(g, t, a) {
  const u = t - a; g.fillStyle = '#ece6d8'; g.fillRect(0, 0, W, H); g.save(); g.translate(W / 2, H / 2); const z = lerp(1.0, 1.5, ease(u / 1.9)); g.scale(z, z); g.rotate(-.18); g.translate(-W / 2 - lerp(-40, 90, ease(u / 1.9)), -H / 2 + lerp(-60, 120, ease(u / 1.9)));
  for (let i = -3; i < 9; i++) for (let j = -3; j < 13; j++) { const r = rnd(i * 13 + j * 7); pill(g, i * 190 + 14, j * 210 + 14, 162, 182, 16, r < .14 ? '#bfe0a8' : r < .2 ? '#a9d4ee' : '#dcd4c2'); if (r > .3) for (let k = 0; k < 3; k++) pill(g, i * 190 + 28 + k * 48, j * 210 + 30 + rnd(r * 99 + k) * 60, 36, 60, 5, '#cbc1ab'); }
  g.lineCap = 'round'; g.lineJoin = 'round'; const P = [[190, 1470], [190, 1050], [570, 1050], [570, 630], [760, 630], [760, 420]]; const len = P.slice(1).reduce((q, p, i) => q + Math.hypot(p[0] - P[i][0], p[1] - P[i][1]), 0);
  const path = () => { g.beginPath(); P.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); }; path(); g.strokeStyle = '#fff'; g.lineWidth = 34; g.stroke(); const e = ease((u - .25) / 1.2); path(); g.setLineDash([len * e, len]); g.strokeStyle = '#2f7bff'; g.lineWidth = 20; g.stroke(); g.setLineDash([]);
  g.beginPath(); g.arc(190, 1470, 24, 0, 7); g.fillStyle = '#2f7bff'; g.fill(); g.lineWidth = 8; g.strokeStyle = '#fff'; g.stroke();
  const d = back((u - .1) / .35); if (u > .1) { g.save(); g.translate(760, 420 - (1 - Math.min(1, d)) * 500); g.scale(1.5 * Math.min(1.1, d + .3), 1.5 * d); g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(-12, -34, -46, -56, -46, -92); g.arc(0, -92, 46, Math.PI, 0); g.bezierCurveTo(46, -56, 12, -34, 0, 0); g.fillStyle = '#e8261c'; g.fill(); g.lineWidth = 5; g.strokeStyle = '#fff'; g.stroke(); g.beginPath(); g.arc(0, -92, 17, 0, 7); g.fillStyle = '#fff'; g.fill(); g.restore(); }
  g.restore();
  const k = back((u - .05) / .35); g.save(); g.translate(W / 2, 1390); g.scale(k, k); g.shadowColor = 'rgba(0,0,0,.35)'; g.shadowBlur = 30; pill(g, -440, -95, 880, 190, 44, '#fff'); g.shadowColor = 'transparent'; g.beginPath(); g.arc(-340, 0, 58, 0, 7); g.fillStyle = '#6fc3ff'; g.fill(); txt(g, 'K', -340, 4, 64, '#fff', { stroke: 0 }); txt(g, 'Kemal Abi', -255, -32, 46, '#1b2030', { align: 'left', stroke: 0 }); txt(g, 'Konum gönderdi', -255, 32, 42, '#2f7bff', { align: 'left', stroke: 0, w: 700 }); g.restore();
}
function contract(g, t, a) {
  const u = t - a; g.drawImage(blurred('noter', 16), -500, -1500, 2400, 4267); g.fillStyle = 'rgba(30,14,8,.45)'; g.fillRect(0, 0, W, H);
  g.save(); g.translate(W / 2, 955); g.rotate(lerp(-.10, -.035, easeOut(u / .5))); const z = lerp(1.0, 1.1, u / 3) + .04 * Math.max(0, 1 - Math.abs(u - 1.95) * 7); g.scale(z, z); g.translate(0, (1 - easeOut(u / .35)) * 1200);
  g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 50; g.shadowOffsetY = 20; g.fillStyle = '#fbfaf4'; g.fillRect(-430, -600, 860, 1200); g.shadowColor = 'transparent';
  g.strokeStyle = '#9c2430'; g.lineWidth = 5; g.strokeRect(-400, -570, 800, 1140); txt(g, '12. NOTERLİK', 0, -505, 36, '#9c2430', { stroke: 0, w: 800 }); txt(g, 'ARAÇ SATIŞ SÖZLEŞMESİ', 0, -430, 52, '#1c1a22', { stroke: 0 });
  [['Satıcı', 'Kemal'], ['Alıcı', 'Hüseyin'], ['Araç', '250’lik motor (hasarlı)'], ['Satış bedeli', '15.000 TL']].forEach(([p, q], i) => { const y = -330 + i * 92; txt(g, p + ':', -360, y, 36, '#5a5664', { align: 'left', stroke: 0, w: 700 }); txt(g, q, -110, y, i === 3 ? 50 : 38, i === 3 ? '#c4231b' : '#1c1a22', { align: 'left', stroke: 0, w: i === 3 ? 900 : 700 }); g.fillStyle = '#d9d5cb'; g.fillRect(-360, y + 36, 720, 3); });
  g.fillStyle = '#e3dfd4'; for (let i = 0; i < 5; i++) g.fillRect(-360, 60 + i * 34, i === 4 ? 430 : 720, 12);
  txt(g, 'Satıcı imza', -230, 300, 30, '#5a5664', { stroke: 0, w: 700 }); txt(g, 'Alıcı imza', 200, 300, 30, '#5a5664', { stroke: 0, w: 700 }); g.fillStyle = '#8a8694'; g.fillRect(-360, 450, 270, 4); g.fillRect(70, 450, 280, 4);
  g.strokeStyle = '#1d3fb0'; g.lineWidth = 8; g.lineCap = 'round'; const s1 = new Path2D('M-340,420 C-310,330 -290,330 -300,420 C-290,370 -260,360 -250,410 C-235,350 -200,380 -210,420 C-180,360 -150,370 -110,400'); g.stroke(s1);
  const e = clamp((u - .45) / 1.1); g.setLineDash([900 * e, 2000]); g.stroke(new Path2D('M90,430 C90,330 110,320 116,420 M92,378 L140,372 C150,350 170,350 164,410 C190,350 200,420 214,400 C230,350 250,360 246,410 C270,340 300,370 340,380')); g.setLineDash([]);
  if (e > 0 && u < 1.75) { const hx = lerp(100, 345, e), hy = 395 + Math.sin(u * 26) * 26 + (u > 1.55 ? (u - 1.55) * 1500 : 0); g.save(); g.translate(hx + 45, hy + 36); g.scale(11, 11); hand(g, [0, 0], -2.55, 'pen', CAST.huseyin.skin, -1); limb(g, [34, 46], [20, 26], [3, 4], 16, 14, 11, CAST.huseyin.sleeve, { flat: 1 }); g.restore(); }
  if (u > 1.78) { const q = clamp((u - 1.78) / .14), s = lerp(3.2, 1, ease(q)); g.save(); g.globalAlpha = q; g.translate(-10, 190); g.rotate(-.2); g.scale(s, s); g.strokeStyle = '#c4231b'; g.lineWidth = 14; g.beginPath(); g.roundRect(-270, -82, 540, 164, 22); g.stroke(); g.lineWidth = 5; g.beginPath(); g.roundRect(-250, -64, 500, 128, 14); g.stroke(); txt(g, 'ONAYLANDI', 0, 5, 78, '#c4231b', { stroke: 0 }); g.restore(); }
  g.restore(); flash(g, (u - 1.92) / .25);
}
function bubble(g, x, y, k, fn) { if (k <= 0) return; g.save(); g.translate(x, y); g.scale(k, k); g.shadowColor = 'rgba(0,0,0,.35)'; g.shadowBlur = 24; g.fillStyle = '#fff'; g.beginPath(); g.roundRect(-300, -115, 600, 230, 90); g.fill(); g.shadowColor = 'transparent'; for (const [a, b, r] of [[-60, 150, 30], [-20, 205, 18]]) { g.beginPath(); g.arc(a, b, r, 0, 7); g.fill(); } fn(g); g.restore(); }
function confetti(g, t, a, n = 90) { const u = t - a; if (u < 0) return; for (let i = 0; i < n; i++) { const x = rnd(i) * W + Math.sin(u * 3 + i) * 50, y = -80 - rnd(i + 5) * 700 + u * (520 + rnd(i + 8) * 420); if (y > H) continue; g.save(); g.translate(x, y); g.rotate(u * 5 * (rnd(i + 2) - .5) + i); g.scale(1, Math.cos(u * 9 + i)); g.fillStyle = ['#ffb52e', '#ff4438', '#7be06a', '#6fc3ff', '#ff9ec4'][i % 5]; g.fillRect(-11, -18, 22, 36); g.restore(); } }

/* ---------- places ---------- */
const HX = 590, HY = 2420, MX = 985, MY = 2250;
function odaTwo(g, t, cam, h, m, o = {}) {
  scene(g, 'oda', cam, { t, front: 1, light: LIGHT.oda, ...o, people: l => { if (m) put(l, 'mehmet', m.x ?? MX, MY + (m.dy || 0), 8.5, m.flip ?? -1, m.pose); if (h) put(l, 'huseyin', HX, HY, 8.2, h.flip ?? 1, h.pose); } });
}
function cu(g, t, bg, who, x, cam, flip, pose, light, o = {}) { // free close-up in front of a blurred part of a set
  scene(g, bg, cam, { t, blur: o.blur ?? 11, light, shake: o.shake, people: l => { put(l, who, x, o.y, o.s, flip, pose); } });
}
function street(g, t, cam, o = {}) {
  const f = A.sokak.foot[1] * BH, ff = A.sokak.ffoot[1] * BH, s = (A.sokak.foot[1] - A.sokak.top[1]) * BH / 178 * 1.06, sf = (A.sokak.ffoot[1] - A.sokak.ftop[1]) * BH / 178 * 1.06;
  scene(g, 'sokak', cam, { t, front: 1, light: LIGHT.gun, shake: o.shake, people: l => { for (const c of o.behind || []) { shadow(l, c.x * BW + 30, f, 95); put(l, c.n, c.x * BW, f, s, c.flip, c.pose); } },
    over: l => { if (!o.ahead) return; for (const c of o.ahead) { shadow(l, c.x * BW + 30, ff, 100); } for (const c of o.ahead) put(l, c.n, c.x * BW, ff, sf, c.flip, c.pose); } });
}
function alley(g, t, cam, list, o = {}) {
  const f = A.mahalle.foot[1] * BH, s = (A.mahalle.foot[1] - A.mahalle.top[1]) * BH / 178 * 1.0;
  scene(g, 'mahalle', cam, { t, light: LIGHT.gun, blur: o.blur, shake: o.shake, people: l => { for (const c of list) shadow(l, c.x * BW + 40, f, 190); for (const c of list) put(l, c.n, c.x * BW, f, s * (c.s || 1), c.flip, c.pose); } });
}
function outside(g, t, cam, list, o = {}) {
  const N = A['noter-dis'], f = N.foot[1] * BH, s = (N.foot[1] - N.top[1]) * BH / 178 * 1.08;
  scene(g, 'noter-dis', cam, { t, front: 1, light: LIGHT.aksam, people: l => { for (const c of list) shadow(l, c.x * BW + 30, f, 100); for (const c of list) put(l, c.n, c.x * BW, f + (c.dy || 0), s, c.flip, c.pose); } });
}
function customers(g, t, cam, P, o = {}) {
  scene(g, 'noter-musteri', cam, { t, blur: 4, light: LIGHT.ofis, people: l => { const y = 2440; put(l, 'kemal', 1060, y, 8.0, -1, P.kemal); put(l, 'mehmet', 270, y + 10, 8.0, 1, P.mehmet); put(l, 'huseyin', 640, y + 30, 8.3, 1, P.huseyin); }, ...o });
}
function officer(g, t, cam, pose) { scene(g, 'noter', cam, { t, front: 1, light: LIGHT.ofis, people: l => put(l, 'noter', 560, 2470, 8.6, 1, pose) }); }

/* wrong word crossed out, right word slammed next to it */
function duel(g, t, id, bad, good, y = 470) {
  const a = L(id).s, b = L(id).e; if (t < a || t > b + .1) return; const words = L(id).words, hit = words[Math.min(words.length - 1, words.length > 2 ? words.length - 2 : 1)].s, k = back((t - a) / .25), u = ease((t - hit + .12) / .16);
  g.save(); g.translate(W / 2, y); g.save(); g.scale(k, k); g.rotate(.03); txt(g, bad, 0, 0, 104, '#ffd34d', { stroke: 30 }); if (u > 0) { const w = g.measureText(bad).width / 2 + 24; g.strokeStyle = '#ff3226'; g.lineWidth = 20; g.lineCap = 'round'; g.beginPath(); g.moveTo(-w, 16); g.lineTo(-w + 2 * w * u, -16); g.stroke(); } g.restore();
  if (t > hit) { const q = back((t - hit) / .25), j = Math.max(0, 1 - (t - hit) * 4) * 10; g.translate(noise(t * 40, 3) * j, 150 + noise(t * 40, 4) * j); g.rotate(-.04); g.scale(q, q); txt(g, good, 0, 0, 138, '#fff', { stroke: 36, sc: '#1c8a40' }); } g.restore();
}
const SCOLD = (t, id, o = {}) => act('huseyin', t, { lean: .05, loud: 1.15, face: { angry: .8, smile: -.3, browL: -.2, browR: .3, eye: .95 }, near: { h: [-20, 0], k: 'fist' }, far: keys(t, [[0, [30, -30], 'open', -.6, { front: 1 }], [L(id).s + .1, [36, -48], 'open', -.9, { front: 1 }], [(L(id).s + L(id).e) / 2, [40, -42], 'point', -.3, { front: 1 }]]), ...o });

/* ---------- shots ---------- */
const HAND = { type: (t, k = 0) => ({ h: [16 + k * 14 + Math.sin(t * 17 + k * 2) * 1.6, -7 + Math.abs(Math.sin(t * 13 + k)) * 2.4], k: 'relax', a: .3, front: 1 }) };
function buildShots() {
  const S = [], add = (a, draw, o = {}) => S.push({ a, draw, ...o });
  const e5b = wt('e05', 'bak'), dur = wt('e07', 'dur');
  // 0 — hook and title
  add(0, (g, t) => {
    scene(g, 'hasar-far', { x: .5, y: .45, z: 1.08 + t * .07, r: -.02 + t * .008 }, { t, shake: 26 * Math.max(0, 1 - t * 2.4) }); vignette(g, .75); g.fillStyle = 'rgba(10,6,18,.25)'; g.fillRect(0, 0, W, H);
    const k = back(t / .3), out = ease((t - 1.5) / .25); g.save(); g.globalAlpha = 1 - out; g.translate(W / 2, 420); g.scale(k, k); txt(g, 'NORMALİ 50.000 TL', 0, 0, 76, '#fff'); const u = ease((t - .45) / .2); if (u > 0) { g.strokeStyle = '#ff3226'; g.lineWidth = 16; g.lineCap = 'round'; g.beginPath(); g.moveTo(-390, 14); g.lineTo(-390 + 780 * u, -14); g.stroke(); } g.restore();
    if (t > .7) { const q = back((t - .7) / .28); g.save(); g.globalAlpha = 1 - out; g.translate(W / 2, 590); g.rotate(-.05); g.scale(q, q); txt(g, 'KAZALI: 15.000 TL!', 0, 0, 100, '#ffd34d', { stroke: 30, sc: '#c4160c' }); g.restore(); }
    if (t > 1.55) { const q = back((t - 1.55) / .35); g.save(); g.translate(W / 2, 640); g.scale(q, q); g.rotate(-.04); txt(g, 'MOTORCULAR', 0, 0, 134, '#ffb52e', { stroke: 38 }); const w = back((t - 1.95) / .3); if (t > 1.95) { g.translate(0, 172); g.scale(w, w); pill(g, -395, -58, 790, 116, 28, '#e02a20'); g.lineWidth = 7; g.strokeStyle = '#fff'; g.stroke(); txt(g, '1. BÖLÜM: HASARLI MOTOR', 0, 4, 54, '#fff', { stroke: 0 }); } g.restore(); }
    flash(g, (t - 1.52) / .22);
  });
  // 1 — room, two-shot
  add(K('oda'), (g, t, u) => {
    const turn = L('e01').s - .12, seen = t > turn && t < L('e01').e + .1 || t > L('e02').s, wk = clamp((t - L('e01').e + .75) / 1.0), x = lerp(1560, MX, easeOut(wk)), mv = wk > 0 && wk < .96;
    const sc = seen && t < L('e01').e + .5 ? 1 : seen ? 1 : -1;
    odaTwo(g, t, { x: .5, y: .49, z: 1.14 + u * .03 }, { flip: sc, pose: act('huseyin', t, { sit: 1, loud: 1.15, lean: seen ? .03 : .06, hy: seen ? 0 : 1, face: seen ? { smile: .9, browL: .7, browR: .7, eye: 1.18, gx: .5 } : { gy: .4, gx: .4, smile: .3 }, near: seen ? undefined : HAND.type(t, 0), far: seen ? keys(t, [[turn - 1, [22, -10], 'relax'], [turn, [38, -52], 'open', -.7], [turn + .55, [30, -58], 'open', -1.3], [turn + .85, [40, -50], 'open', -.6], [turn + 1.15, [30, -58], 'open', -1.3], [L('e02').s, [28, -8], 'relax']].map(q => [...q.slice(0, 3), q[3], { front: 1 }])) : HAND.type(t, 1) }) },
      { x, dy: mv ? -Math.abs(Math.sin(t * 9)) * 14 : 0, pose: act('mehmet', t, { walk: mv ? t * 1.6 : undefined, face: { browL: .5, browR: .5, gy: .2, eye: 1.1 }, near: mv ? swing(t * 1.6, 0) : undefined, far: mv ? swing(t * 1.6, 1) : keys(t, [[0, [26, 6], 'relax'], [wt('e02', 'yine'), [32, -26], 'open', -.2, { front: 1 }], [L('e02').e, [26, 6], 'relax']]) }) });
  });
  // 1b — "motoy"
  add(L('e02b').s - .06, (g, t, u) => { cu(g, t, 'oda', 'huseyin', 610, { x: .51, y: .50, z: 2.12 + u * .05 }, 1, SCOLD(t, 'e02b', { sit: 1 }), LIGHT.oda, { y: HY, s: 8.2, shake: 5 }); duel(g, t, 'e02b', 'MOTOY', 'MOTOR!', 380); });
  add(L('e02c').s - .06, (g, t, u) => cu(g, t, 'oda', 'mehmet', 780, { x: .60, y: .425, z: 2.2 + u * .05 }, -1, act('mehmet', t, { tilt: -.07, face: { smile: 1, browL: 1, browR: .8, eye: 1.1 }, far: { h: [32, -44], k: 'open', a: -.9, front: 1 } }), LIGHT.oda, { y: MY - 20, s: 8.5 }));
  // 2 — money talk
  add(L('e03').s - .08, (g, t, u) => cu(g, t, 'oda', 'huseyin', 610, { x: .51, y: .50, z: 2.12 + u * .03 }, 1, act('huseyin', t, { sit: 1, face: { smile: .6, browL: .3, browR: .55, gx: .4 }, far: keys(t, [[0, [30, -20], 'relax'], [wt('e03', 'topu'), [33, -40], 'open', -.4], [wt('e03', 'elli'), [30, -52], 'open', -1.2], [wt('e03', 'doğru'), [36, -44], 'open', -.7], [wt('e03', 'katl'), [32, -52], 'fist', -1.4]].map(q => [...q.slice(0, 3), q[3], { front: 1 }])) }), LIGHT.oda, { y: HY, s: 8.2 }));
  add(L('e04').s - .06, (g, t, u) => cu(g, t, 'oda', 'mehmet', 780, { x: .60, y: .425, z: 2.2 + u * .06 }, -1, act('mehmet', t, { tilt: .06, face: { sad: .9, eye: 1.15, browL: .5, browR: .5, smile: -.4, sweat: clamp((t - L('e04').s) * 3) }, far: { h: [22, -46], k: 'relax', a: -1.4, front: 1 } }), LIGHT.oda, { y: MY - 20, s: 8.5 }));
  // 3 — "bak şu ilana"
  add(L('e05').s - .06, (g, t, u) => odaTwo(g, t, { x: .54, y: .5, z: 1.28 }, { pose: act('huseyin', t, { sit: 1, lean: .05, face: { angry: .75, smile: -.3, gx: .6 }, far: keys(t, [[0, [30, -30], 'open', -.6, { front: 1 }], [L('e05').s + .15, [40, -48], 'point', -.3, { front: 1 }], [L('e05').s + .8, [43, -40], 'point', -.15, { front: 1 }]]) }) }, { pose: act('mehmet', t, { lean: -.05, face: { eye: 1.2, sad: .6, browL: .5, browR: .5, smile: -.3 }, far: { h: [18, -34], k: 'open', a: -1.3, front: 1 }, near: { h: [2, -34], k: 'open', a: -1.2 } }) }), {});
  add(e5b - .05, (g, t) => { const q = ease((t - wt('e05', 'on') + .15) / .4); scene(g, 'ekran', { x: lerp(.5, .44, q), y: lerp(.42, .44, q), z: lerp(1.03, 1.55, q) + (t - e5b) * .012 }, { t, over: l => { const a = A.ekran.tl, b = A.ekran.br; listing(l, t, a[0] * BW, a[1] * BH, (b[0] - a[0]) * BW, (b[1] - a[1]) * BH); } }); vignette(g, .5); }, { tr: 'whip', dir: 1 });
  add(L('e06').s - .06, (g, t, u) => { const z = wt('e06', 'adam'); cu(g, t, 'oda', 'mehmet', 780, { x: .585, y: .425, z: 2.05 + .12 * back(u / .25) + u * .02 }, -1, act('mehmet', t, { loud: 1.1, tilt: t > z ? -.06 : 0, face: t < z ? { eye: 1.42, browL: 1.3, browR: 1.3 } : { browL: .8, browR: -.2, gx: .5, gy: -.5 }, far: t < z ? { h: [30, -48], k: 'open', a: -1.1, front: 1 } : keys(t, [[0, [30, -48], 'open', -1.1, { front: 1 }], [z, [15, -53], 'point', -1.85, { front: 1, e: [27, -27] }]]) }), LIGHT.oda, { y: MY - 20, s: 8.5 });
    const k = back((t - wt('e06', 'şıfıy') + .1) / .3); if (t > wt('e06', 'şıfıy') - .1) bubble(g, 750, 345, k * .9, c => { txt(c, '15.000', -66, 6, 104, '#1b2030', { stroke: 0 }); if (Math.sin(t * 13) > -.35) txt(c, '0?', 192, 6, 104, '#e02a20', { stroke: 0 }); }); });
  add(L('e06b').s - .06, (g, t, u) => { cu(g, t, 'oda', 'huseyin', 610, { x: .51, y: .50, z: 2.16 + u * .05 }, 1, SCOLD(t, 'e06b', { sit: 1 }), LIGHT.oda, { y: HY, s: 8.2, shake: 6 }); duel(g, t, 'e06b', 'ŞIFIY', 'SIFIR!', 380); });
  add(L('e07').s - .06, (g, t, u) => { const ph = t > dur + .1; odaTwo(g, t, { x: .53, y: .5, z: 1.2 + u * .03 }, { pose: act('huseyin', t, { sit: 1, nearOverHead: ph, tilt: ph ? -.05 : 0, face: { smile: .7, browL: .5, browR: .6, eye: 1.1, gx: .5 }, near: keys(t, [[0, [-22, 4], 'relax'], [dur, [2, -30], 'ear', -.6], [dur + .35, [-16, -66], 'ear', -1.45, { e: [-33, -36] }]]), far: keys(t, [[0, [30, -36], 'open', -.4], [wt('e07', 'kaza'), [36, -44], 'point', -.7], [wt('e07', 'elli'), [28, -56], 'open', -1.4], [dur, [40, -40], 'open', -1.35]].map(q => [...q.slice(0, 3), q[3], { front: 1 }])) }) }, { pose: act('mehmet', t, { face: { eye: 1.15, browL: .6, browR: .6, smile: .5 }, nod: 1 }) }); });
  // 4 — phone call, split screen
  add(K('ring'), (g, t, u) => {
    const on = t > L('t01').s - .15, who = t >= L('t01').s && t < L('t02').s - .05 || t >= L('t03').s - .06 && t < L('t04').s - .05 ? 'k' : 'h';
    const mid = 930 + ease(clamp((who === 'k' ? 1 : -1) * .5 + .5)) * 60, open = easeOut(u / .35);
    const top = g2 => { cu(g2, t, 'sokak', 'kemal', 640, { x: .40, y: .40, z: 1.72 }, -1, act('kemal', t, { far: on ? keys(t, [[0, [26, -10], 'ear', -1], [L('t01').s - .1, [17, -65], 'ear', -1.7, { front: 1, e: [34, -36] }]]) : { h: [26, 2], k: 'relax' }, near: { h: [8, -24], k: 'fist', a: 0 }, face: on ? { browL: .2, browR: .3, smile: t > L('t03').s ? -.1 : .3 } : { gx: .8, gy: .5, browL: .6, browR: .6 } }), LIGHT.gun, { y: 2060, s: 8.0, blur: 16 }); };
    const bot = g2 => { cu(g2, t, 'oda', 'huseyin', 640, { x: .40, y: .52, z: 1.72 }, 1, act('huseyin', t, { sit: 1, nearOverHead: 1, near: { h: [-16, -66], k: 'ear', a: -1.45, e: [-33, -36] }, far: keys(t, [[0, [30, -20], 'relax', 0], [L('t02').s + .3, [34, -40], 'open', -.7], [L('t03').s, [28, -18], 'relax', 0], [L('t04').s, [36, -46], 'open', -1.1]].map(q => [...q.slice(0, 3), q[3], { front: 1 }])), face: { smile: .6, browL: .4, browR: .4, gx: .4 } }), LIGHT.oda, { y: 2330, s: 8.2 }); };
    const C = add.c ||= mk(W, H), c = C.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0);
    top(c); g.drawImage(C, 0, -330 - (1 - open) * 900); bot(c); g.save(); g.beginPath(); g.moveTo(0, mid + 80 + (1 - open) * 1100); g.lineTo(W, mid - 80 + (1 - open) * 1100); g.lineTo(W, H); g.lineTo(0, H); g.clip(); g.drawImage(C, 0, 575 + (1 - open) * 900); g.restore();
    g.lineWidth = 18; g.strokeStyle = '#fff'; g.beginPath(); g.moveTo(-20, mid + 83 + (1 - open) * 1100); g.lineTo(W + 20, mid - 83 + (1 - open) * 1100); g.stroke();
    g.save(); g.translate(W / 2, mid); const r = on ? 0 : Math.sin(t * 60) * .22, k = back(u / .4) * (1 + (on ? .05 * Math.sin(t * 8) : .08)); g.rotate(r); g.scale(k, k); g.beginPath(); g.arc(0, 0, 76, 0, 7); g.fillStyle = on ? '#28b34a' : '#ffb52e'; g.fill(); g.lineWidth = 10; g.strokeStyle = '#fff'; g.stroke(); g.strokeStyle = '#fff'; g.lineWidth = 17; g.lineCap = 'round'; g.beginPath(); g.arc(2, -8, 36, .55, 2.35); g.stroke(); g.lineWidth = 30; for (const a of [.62, 2.28]) { g.beginPath(); g.arc(2, -8, 35, a, a + .02); g.stroke(); } g.restore();
    if (!on) { g.strokeStyle = 'rgba(255,181,46,.8)'; for (let i = 0; i < 3; i++) { const q = (u * 1.3 + i / 3) % 1; g.globalAlpha = 1 - q; g.lineWidth = 9; g.beginPath(); g.arc(W / 2, mid, 90 + q * 170, 0, 7); g.stroke(); } g.globalAlpha = 1; }
  }, { tr: 'whip', dir: -1 });
  add(K('map'), (g, t) => mapScreen(g, t, K('map')), { tr: 'whip', dir: 1 });
  add(K('walk'), (g, t, u) => { const p = t * 1.15; alley(g, t, { x: lerp(.42, .55, u / 2.9), y: .60, z: 1.16 }, [{ n: 'huseyin', x: lerp(.36, .66, u / 2.9), flip: 1, pose: act('huseyin', t, { walk: p, lean: .04, bob: Math.abs(Math.sin(p * 6.28)) * -1.6, face: { smile: .7, browL: .2 }, near: swing(p, 0), far: swing(p, 1) }) }, { n: 'mehmet', x: lerp(.02, .32, u / 2.9), flip: 1, pose: act('mehmet', t, { walk: p + .3, bob: Math.abs(Math.sin(p * 6.28 + 1)) * -2, face: { gx: Math.sin(t * 2), gy: -.4, browL: .6, browR: .6, smile: .5 }, near: swing(p + .3, 0), far: swing(p + .3, 1) }) }]);
    const k = back((u - .2) / .35) * (1 - ease((u - 2.1) / .25)); if (u > .2) { g.save(); g.translate(W / 2, 470); g.scale(k, k); g.rotate(-.03); pill(g, -300, -70, 600, 140, 30, '#ffb52e'); g.lineWidth = 8; g.strokeStyle = '#fff'; g.stroke(); txt(g, 'ERTESİ GÜN', 0, 5, 82, '#1b1220', { stroke: 0 }); g.restore(); } }, { tr: 'whip', dir: -1 });
  const bob = (t, p) => -Math.abs(Math.sin(t * 7.2 + p)) * 2.2;
  add(L('w01').s - .06, (g, t, u) => cu(g, t, 'mahalle', 'mehmet', 600, { x: .40 + u * .022, y: .405, z: 2.15 }, 1, act('mehmet', t, { bob: bob(t, 0), tilt: .05, face: { smile: 1, gx: .5, gy: -.5, browL: .9, browR: .9 }, near: swing(t * 1.15, 0), far: keys(t, [[0, [24, 0], 'relax'], [wt('w01', 'adı') - .1, [36, -56], 'open', -1.0, { front: 1 }]]) }), LIGHT.gun, { y: 2160, s: 8.2 }));
  add(L('w02').s - .06, (g, t, u) => { cu(g, t, 'mahalle', 'huseyin', 690, { x: .52 + u * .02, y: .39, z: 2.14 + u * .03 }, -1, SCOLD(t, 'w02', { bob: bob(t, 1) }), LIGHT.gun, { y: 2160, s: 8.2, shake: 5 }); duel(g, t, 'w02', 'ŞÜKYÜ', 'ŞÜKRÜ!', 380); });
  add(L('w03').s - .06, (g, t, u) => alley(g, t, { x: .48, y: .63, z: 1.42 + u * .04 }, [{ n: 'huseyin', x: .66, flip: -1, pose: act('huseyin', t, { nearOverHead: 0, tilt: .10, hy: 2, face: { eye: .12, sad: .3, smile: -.5, angry: .3 }, farOverHead: 1, far: keys(t, [[0, [34, -40], 'open', -1], [L('w03').s + .5, [16, -77], 'relax', -2.75, { e: [36, -46] }]]) }) }, { n: 'mehmet', x: .30, flip: 1, pose: act('mehmet', t, { face: { smile: 1.1, browL: 1, browR: 1, eye: 1.1 }, bob: bob(t, 0), near: { h: [-24, -70], k: 'open', a: -1.8 }, far: { h: [28, -74], k: 'open', a: -1.3, front: 1 } }) }], { blur: 5 }));
  // 5 — at the bike
  const KEM = (t, o = {}) => act('kemal', t, { near: { h: [8, -24], k: 'fist', a: 0 }, ...o });
  add(K('sokak'), (g, t, u) => { const wk = clamp(u / 1.3), mv = wk < 1, p = t * 1.2; street(g, t, { x: .47, y: .52, z: 1.25 + u * .03 }, { behind: [{ n: 'kemal', x: .74, flip: -1, pose: KEM(t, { face: { smile: .7, browL: .4, browR: .4 }, far: keys(t, [[0, [25, 6], 'relax'], [L('m01').s, [34, -44], 'open', -1.0, { front: 1 }], [wt('m01', 'motor'), [30, -8], 'open', .5, { front: 1 }]]) }) }], ahead: [{ n: 'mehmet', x: lerp(-.16, .13, easeOut(wk)), flip: 1, pose: act('mehmet', t, { walk: mv ? p + .3 : undefined, face: { gx: .5, eye: 1.1 }, near: mv ? swing(p + .3, 0) : undefined, far: mv ? swing(p + .3, 1) : undefined }) }, { n: 'huseyin', x: lerp(.0, .30, easeOut(wk)), flip: 1, pose: act('huseyin', t, { walk: mv ? p : undefined, face: { smile: .5, gx: .4 }, near: mv ? swing(p, 0) : undefined, far: mv ? swing(p, 1) : { h: [24, 5], k: 'relax' } }) }] }); }, { tr: 'whip', dir: 1 });
  add(L('m02').s - .06, (g, t, u) => cu(g, t, 'mahalle', 'mehmet', 600, { x: .47, y: .405, z: 2.15 + u * .05 }, 1, act('mehmet', t, { tilt: .05, face: { sad: .9, browL: .5, browR: .5, gy: .3, gx: .5 }, far: keys(t, [[0, [28, -6], 'relax'], [wt('m02', 'koluna'), [38, -34], 'point', -.15, { front: 1 }]]) }), LIGHT.gun, { y: 2160, s: 8.2 }));
  add(L('m03').s - .06, (g, t, u) => { const w = wt('m03', 'ya'); cu(g, t, 'sokak', 'kemal', 660, { x: .5, y: .395, z: 2.12 + u * .025 + (t > w ? .1 * back((t - w) / .25) : 0) }, -1, KEM(t, { lean: t > w ? .04 : 0, loud: 1.05, face: t > w ? { angry: .45, eye: 1.2, browL: .3, browR: .3 } : { sad: .8, browL: .3, browR: .3, gy: .1 }, far: keys(t, [[0, [30, -16], 'relax', 0, { front: 1 }], [wt('m03', 'geçen'), [33, -36], 'open', -.4, { front: 1 }], [wt('m03', 'hanım'), [36, -48], 'open', -1.1, { front: 1 }], [w, [42, -50], 'point', -.5, { front: 1 }], [wt('m03', 'ya', 1), [24, -40], 'open', -1.7, { front: 1, e: [31, -20] }]]) }), LIGHT.gun, { y: 2160, s: 8.1, blur: 15 }); });
  add(L('m03b').s - .06, (g, t, u) => cu(g, t, 'mahalle', 'mehmet', 600, { x: .47, y: .405, z: 2.15 + u * .05 }, 1, act('mehmet', t, { tilt: -.05, face: { smile: .8, browL: 1, browR: .4, eye: 1.1, gx: .5 }, far: keys(t, [[0, [30, -30], 'open', -.6, { front: 1 }], [wt('m03b', 'motoy'), [36, -50], 'open', -1.1, { front: 1 }]]) }), LIGHT.gun, { y: 2160, s: 8.2 }));
  add(L('m03c').s - .06, (g, t, u) => cu(g, t, 'mahalle', 'huseyin', 690, { x: .52, y: .39, z: 2.2 + .15 * back(u / .2) }, -1, SCOLD(t, 'm03c'), LIGHT.gun, { y: 2160, s: 8.2, shake: 7 }));
  add(L('m04').s - .06, (g, t, u) => street(g, t, { x: .58, y: .60, z: 1.75 + u * .035 }, { behind: [{ n: 'kemal', x: .60, flip: -1, pose: KEM(t, { face: { browL: .2, browR: .4 }, far: keys(t, [[0, [30, -36], 'open', -.7, { front: 1 }], [wt('m04', 'kazalı'), [31, -12], 'open', .4, { front: 1 }], [wt('m04', 'bırak'), [36, -40], 'open', -.4, { front: 1 }]]) }) }] }));
  add(L('m05').s - .06, (g, t, u) => street(g, t, { x: .44, y: .59, z: 1.6 + u * .05 }, { behind: [{ n: 'kemal', x: .76, flip: -1, pose: KEM(t, { far: { h: [25, 5], k: 'relax' }, face: { gx: .4 } }) }], ahead: [{ n: 'mehmet', x: .12, flip: 1, pose: act('mehmet', t, { face: { gx: .7, gy: .5, eye: 1.15 } }) }, { n: 'huseyin', x: .29, flip: 1, pose: act('huseyin', t, { lean: .16 * ease(u / .5), face: { gy: .6, gx: .6, browL: -.2, browR: .4 }, far: keys(t, [[0, [24, 5], 'relax'], [L('m05').s + .2, [38, -30], 'open', .1, { front: 1 }]]) }) }] }));
  add(K('look'), (g, t, u) => scene(g, 'hasar-depo', { x: lerp(.40, .60, ease(u / 1.1)), y: .48, z: 1.35 }, { t }), { tr: 'flash' });
  const pair = (g, t, cam, h, m, o = {}) => alley(g, t, cam, [{ n: 'huseyin', x: o.hx ?? .66, s: 1.0, flip: o.hf ?? -1, pose: h }, { n: 'mehmet', x: o.mx ?? .30, flip: 1, pose: m }], { blur: 5, ...o });
  const panic = t => act('mehmet', t, { lean: .07, loud: 1.1, face: { sad: .9, eye: 1.3, browL: .8, browR: .8, gx: .5, sweat: 1 }, far: keys(t, [[0, [30, -38], 'open', -.9, { front: 1 }], [wt('m06', 'alınmaz'), [38, -44], 'open', -.3, { front: 1 }], [wt('m06', 'naşıl'), [33, -46], 'open', -1.2, { front: 1 }], [wt('m06', 'şatıc'), [38, -34], 'open', -.2, { front: 1 }]]), near: keys(t, [[0, [-6, -30], 'open', -1.2], [wt('m06', 'naşıl'), [6, -40], 'open', -1.3]]) });
  const listen = (t, f) => act('huseyin', t, { face: { angry: f, smile: -.3, eye: .9, gx: .5 }, near: { h: [-18, 2], k: 'fist' }, far: { h: [22, 2], k: 'fist' } });
  add(L('m06').s - .06, (g, t, u) => pair(g, t, { x: .47, y: .63, z: 1.42 + u * .05 }, listen(t, .15), panic(t)));
  const f1 = wt('m06', 'fay') - .05, f2 = wt('m06', 'gidon') - .05, f3 = wt('m06', 'hey') - .05, f4 = wt('m06', 'naşıl') - .1;
  const ins = (at, bg, cam, m) => add(at, (g, t, u) => { scene(g, bg, { ...cam, z: cam.z + u * .1 }, { t, shake: 14 * Math.max(0, 1 - u * 4) }); vignette(g, .5); mark(g, ...m.slice(0, 3), u, ...m.slice(3)); }, { tr: 'flash' });
  ins(f1, 'hasar-far', { x: .5, y: .42, z: 1.12 }, MARKS.far); ins(f2, 'hasar-gidon', { x: .5, y: .42, z: 1.12 }, MARKS.gidon); ins(f3, 'hasar-depo', { x: .5, y: .45, z: 1.12 }, MARKS.depo);
  add(f4, (g, t, u) => pair(g, t, { x: .47, y: .63, z: 1.46 }, listen(t, .3 + u * .3), panic(t)));
  const tam = wt('m07', 'tamir');
  add(L('m07').s - .06, (g, t, u) => { cu(g, t, 'mahalle', 'huseyin', 690, { x: .52, y: .39, z: 2.1 + .28 * back(u / .22) }, -1, act('huseyin', t, { lean: .07, loud: 1.35, face: { angry: 1, eye: 1.05, smile: -.4 }, near: { h: [-20, -8], k: 'fist' }, far: keys(t, [[0, [38, -44], 'point', -.4, { front: 1 }], [wt('m07', 'böyle'), [42, -44], 'point', -.4, { front: 1 }], [wt('m07', 'mal') - .05, [45, -48], 'point', -.2, { front: 1 }]]) }), LIGHT.gun, { y: 2160, s: 8.2, blur: 16, shake: 11 }); g.save(); g.globalCompositeOperation = 'multiply'; g.fillStyle = 'rgba(255,120,90,.45)'; g.fillRect(0, 0, W, H); g.restore(); speedLines(g, t, .85, '#fff', W / 2, 820); }, { tr: 'flash' });
  add(tam - .05, (g, t, u) => { const f = wt('m07', 'sonra'); pair(g, t, { x: .48, y: .63, z: 1.42 }, act('huseyin', t, { lean: .06, loud: 1.3, face: { angry: .9, smile: -.3 }, near: { h: [-19, 0], k: 'fist' }, far: keys(t, [[0, [41, -44], 'point', -.3, { front: 1 }], [f, [36, -52], 'open', -1, { front: 1 }]]) }), act('mehmet', t, { lean: -.09, hy: 2, face: { eye: 1.35, sad: 1, browL: .7, browR: .7, smile: -.5, sweat: 1 }, near: { h: [2, -36], k: 'open', a: -1.1 }, far: { h: [22, -38], k: 'open', a: -1.2, front: 1 } }), { shake: 5 }); });
  add(L('m08').s - .35, (g, t, u) => { const w = wt('m08', 'tamiy'); cu(g, t, 'mahalle', 'mehmet', 600, { x: .47, y: .405, z: 2.15 + u * .03 }, 1, act('mehmet', t, { tilt: t < w ? .07 : -.04, face: t < L('m08').s + .15 ? { eye: 1.2, gy: -.5, browL: .5, browR: .2 } : { eye: 1.15, smile: 1, browL: 1, browR: 1 }, far: keys(t, [[0, [15, -53], 'point', -1.85, { front: 1, e: [27, -27] }], [w, [32, -50], 'open', -1.25, { front: 1, e: [32, -22] }]]) }), LIGHT.gun, { y: 2160, s: 8.2 });
    if (t > w - .15) { const k = back((t - w + .15) / .3); g.save(); g.translate(560, 330); g.scale(k * 1.5, k * 1.5); const q = g.createRadialGradient(0, 0, 10, 0, 0, 190); q.addColorStop(0, 'rgba(255,235,120,.95)'); q.addColorStop(1, 'rgba(255,235,120,0)'); g.fillStyle = q; g.fillRect(-200, -200, 400, 400); g.beginPath(); g.arc(0, 0, 58, .9, 2.24, true); g.lineTo(-24, 74); g.lineTo(24, 74); g.closePath(); g.fillStyle = '#ffe45c'; g.fill(); g.lineWidth = 7; g.strokeStyle = INK; g.stroke(); pill(g, -23, 74, 46, 32, 9, '#8a8f9c'); g.stroke(); g.restore(); } });
  const abi = wt('m09', 'abi');
  add(L('m09').s - .1, (g, t, u) => cu(g, t, 'mahalle', 'huseyin', 690, { x: .52, y: .385, z: 2.1 + u * .04 }, -1, act('huseyin', t, { nearOverHead: 0, tilt: .10, hy: 2, face: { eye: .12, sad: .4, smile: -.5, angry: .2 }, farOverHead: 1, far: keys(t, [[0, [34, -40], 'open', -1], [L('m09').s, [16, -77], 'relax', -2.75, { e: [36, -46] }]]) }), LIGHT.gun, { y: 2160, s: 8.2 }));
  add(abi - .06, (g, t, u) => street(g, t, { x: .46, y: .575, z: 1.62 + u * .03 }, { behind: [{ n: 'kemal', x: .74, flip: -1, pose: KEM(t, { face: { smile: .3, browL: .3, browR: .3 }, far: { h: [25, 5], k: 'relax' } }) }], ahead: [{ n: 'mehmet', x: .10, flip: 1, pose: act('mehmet', t, { face: { smile: .5, gx: .5 } }) }, { n: 'huseyin', x: .29, flip: 1, pose: act('huseyin', t, { face: { smile: .7, browL: .5, browR: .5 }, far: keys(t, [[0, [26, 0], 'relax'], [abi, [40, -34], 'open', -.2, { front: 1 }]]) }) }] }));
  add(L('m10').s - .06, (g, t, u) => cu(g, t, 'sokak', 'kemal', 660, { x: .5, y: .395, z: 2.12 + u * .02 }, -1, KEM(t, { face: { smile: .9, browL: .5, browR: .5 }, far: keys(t, [[0, [28, -10], 'relax', 0, { front: 1 }], [L('m10').s + .1, [36, -44], 'thumb', -.2, { front: 1 }], [wt('m10', 'hadi'), [38, -36], 'open', -.4, { front: 1 }]]) }), LIGHT.gun, { y: 2160, s: 8.1, blur: 15 }));
  add(K('shake'), (g, t, u) => { const p = Math.sin(u * 17) * 3 * Math.max(0, 1 - u); street(g, t, { x: .48, y: .58, z: 1.65 + .1 * back(u / .3) }, { behind: [], ahead: [{ n: 'mehmet', x: .15, flip: 1, pose: act('mehmet', t, { face: { smile: 1, eye: 1.1 }, near: { h: [2, -34], k: 'open', a: -.8 }, far: { h: [10, -34], k: 'open', a: -.9, front: 1 } }) }, { n: 'huseyin', x: .355, flip: 1, pose: act('huseyin', t, { face: { smile: 1, browL: .4, browR: .4 }, far: { h: [38, -24 + p], k: 'open', a: -.1, front: 1 } }) }, { n: 'kemal', x: .615, flip: -1, pose: KEM(t, { face: { smile: 1, browL: .4, browR: .4 }, far: { h: [36, -24 + p], k: 'open', a: -.1, front: 1 } }) }] });
    const k = back((u - .12) / .3); if (u > .12) { g.save(); g.translate(W / 2, 1420); g.rotate(-.05); g.scale(k, k); txt(g, 'ANLAŞTIK!', 0, 0, 150, '#7be06a', { stroke: 38 }); g.restore(); } }, { tr: 'flash' });
  // 6 — notary
  const off = (t, o = {}) => act('noter', t, { sit: 1, near: { h: [-8, -8], k: 'relax', a: .5 }, far: { h: [30, -10 + Math.sin(t * 9) * .6], k: 'pen', a: .6, front: 1 }, ...o });
  add(K('noter'), (g, t, u) => { officer(g, t, { x: .5, y: .5, z: 1.03 + u * .07 }, off(t, { face: t < L('n01').s - .1 ? { gy: .8, eye: .8 } : { browL: .4, browR: .4, gx: .3 } })); const k = back((u - .1) / .3) * (1 - ease((u - 1.5) / .25)); if (u > .1) { g.save(); g.translate(W / 2 + 60, 480); g.scale(k, k); pill(g, -270, -66, 540, 132, 28, '#e02a20'); g.lineWidth = 8; g.strokeStyle = '#fff'; g.stroke(); txt(g, 'NOTERDE', 0, 5, 84, '#fff', { stroke: 0 }); g.restore(); } }, { tr: 'whip', dir: 1 });
  const cust = (t, joy) => ({ kemal: KEM(t, { face: { smile: .5, browL: .3, browR: .3 }, far: { h: [24, 5], k: 'relax' } }), mehmet: act('mehmet', t, { face: { eye: 1.15, gx: Math.sin(t * 3) * .6, gy: -.2, smile: joy ? 1 : .1 }, ...(joy ? { near: { h: [-26, -62], k: 'open', a: -1.8 } } : {}) }), huseyin: act('huseyin', t, { loud: 1.2, face: { smile: 1, browL: .6, browR: .6, eye: 1.1 }, bob: joy ? -Math.abs(Math.sin(t * 9)) * 3 : 0, far: joy ? { h: [21, -98], k: 'fist', a: -1.5, front: 1, e: [31, -70] } : keys(t, [[0, [24, 4], 'relax'], [L('n03').s - .05, [21, -97], 'open', -1.5, { front: 1, e: [31, -70] }]]) }) });
  add(L('n02').s - .06, (g, t, u) => customers(g, t, { x: t > L('n03').s - .05 ? .49 : .66, y: .53, z: 1.3 }, cust(t, 0)));
  add(L('n03b').s - .06, (g, t, u) => customers(g, t, { x: .30, y: .52, z: 1.75 + u * .04 }, { ...cust(t, 0), mehmet: act('mehmet', t, { loud: 1.15, face: { smile: 1, eye: 1.25, browL: 1, browR: 1 }, far: { h: [21, -97], k: 'open', a: -1.5, front: 1, e: [31, -70] } }) }));
  add(L('n03c').s - .06, (g, t, u) => customers(g, t, { x: .46, y: .52, z: 1.75 + u * .04 }, { ...cust(t, 0), mehmet: act('mehmet', t, { face: { sad: .8, eye: 1.1, smile: -.3, gx: .5 } }), huseyin: act('huseyin', t, { tilt: -.05, face: { angry: .6, smile: -.4, gx: -.7, eye: .85 } }) }));
  add(K('doc'), (g, t) => contract(g, t, K('doc')), { tr: 'whip', dir: -1 });
  add(L('n04').s - .06, (g, t, u) => officer(g, t, { x: .46, y: .47, z: 1.4 + u * .03 }, off(t, { face: { smile: .9, browL: .5, browR: .5, gx: .3 }, far: keys(t, [[0, [30, -10], 'pen', .6, { front: 1 }], [wt('n04', 'motor'), [32, -38], 'open', -.6, { front: 1 }]]) })));
  add(K('pay'), (g, t, u) => { customers(g, t, { x: .5, y: .5, z: 1.12 + u * .03 }, cust(t, u > 1.0)); });
  // 7 — outside, evening
  const J = (t, p) => Math.abs(Math.sin(t * 7.2 + p));
  add(K('dis'), (g, t, u) => { outside(g, t, { x: .5, y: .565, z: 1.28 + u * .03 }, [{ n: 'mehmet', x: .27, flip: 1, dy: -J(t, 1) * 26, pose: act('mehmet', t, { face: { smile: 1, eye: 1.2, browL: 1, browR: 1, open: .4 }, near: { h: [-22, -82 + J(t, 1) * 6], k: 'open', a: -1.7 }, far: { h: [26, -84 + J(t, 1) * 6], k: 'open', a: -1.4, front: 1 } }) }, { n: 'huseyin', x: .60, flip: -1, dy: -J(t, 0) * 34, pose: act('huseyin', t, { loud: 1.3, face: { smile: 1, eye: 1.1, browL: .8, browR: .8 }, near: { h: [-24, -80], k: 'fist', a: -1.6 }, far: { h: [28, -84 + J(t, 0) * 6], k: 'fist', a: -1.4, front: 1 } }) }]); confetti(g, t, K('dis') + .1); }, { tr: 'whip', dir: 1 });
  add(L('f02').s - .06, (g, t, u) => { const w = wt('f02', 'peki'); cu(g, t, 'noter-dis', 'mehmet', 610, { x: .47, y: .405, z: 2.12 + u * .03 }, 1, act('mehmet', t, { tilt: t > w ? .08 : 0, face: t > w ? { browL: 1, browR: .1, eye: 1.15, gx: .5 } : { gy: -.5, browL: .5, browR: .5 }, far: keys(t, [[0, [24, -42], 'open', -1.2, { front: 1 }], [wt('f02', 'otuz'), [30, -48], 'open', -1.1, { front: 1 }], [w, [15, -53], 'point', -1.85, { front: 1, e: [27, -27] }], [wt('f02', 'kim'), [36, -40], 'open', -.3, { front: 1 }]]) }), LIGHT.aksam, { y: 2160, s: 8.2, blur: 14 }); });
  const last = (g, t, u) => { const c = wt('f03', 'orasını'); cu(g, t, 'noter-dis', 'huseyin', 680, { x: .52, y: .39, z: 2.12 + .2 * ease((t - c) / 1.2) }, -1, act('huseyin', t, { face: t < c ? { smile: .8, eye: 1.0 } : { eye: 1.35, smile: -.6, sad: .7, browL: 1, browR: 1, sweat: clamp((t - c) * 3), gx: -.2 }, near: { h: [-20, 0], k: 'relax' }, far: keys(t, [[0, [34, -50], 'open', -1.1, { front: 1 }], [c, [27, -34], 'relax', -.6, { front: 1 }]]) }), LIGHT.aksam, { y: 2160, s: 8.2, blur: 14 }); };
  add(L('f03').s - .32, last);
  add(K('freeze'), (g, t, u) => { g.filter = 'none'; const C = add.f ||= mk(W, H); const c = C.getContext('2d'); last(c, K('freeze') - .02, 0); g.save(); const z = 1 + .12 * back(u / .25); g.translate(W / 2, H * .45); g.scale(z, z); g.rotate(-.035 * ease(u / .2)); g.translate(-W / 2, -H * .45); g.filter = 'grayscale(1) contrast(1.15)'; g.drawImage(C, 0, 0); g.filter = 'none'; g.restore(); vignette(g, .6); const k = back((u - .2) / .28); if (u > .2) { g.save(); g.translate(W / 2, 1380); g.rotate(-.05); g.scale(k, k); g.fillStyle = '#e02a20'; g.fillRect(-620, -105, 1240, 210); txt(g, 'TAMİRCİ KİM OLACAK?', 0, 6, 86, '#fff', { stroke: 20 }); g.restore(); } flash(g, u / .2); });
  add(K('end'), (g, t, u) => { scene(g, 'noter-dis', { x: .5, y: .62, z: 1.2 + u * .03 }, { t, blur: 12, front: 0 }); g.fillStyle = 'rgba(14,8,26,.62)'; g.fillRect(0, 0, W, H);
    const pop = (a, x, y, fn) => { if (u < a) return; const k = back((u - a) / .32); g.save(); g.translate(x, y); g.scale(k, k); fn(); g.restore(); };
    g.save(); g.translate(0, 60); const L2 = g; put(L2, 'mehmet', 300, 2290, 5.6, 1, act('mehmet', t, { face: { smile: 1, browL: .6, browR: .6, eye: 1.1 }, far: { h: [30, -66 + Math.sin(t * 7) * 3], k: 'open', a: -1.4 + Math.sin(t * 7) * .25, front: 1 } })); put(L2, 'huseyin', 790, 2320, 5.7, -1, act('huseyin', t, { face: { smile: .9, browL: .3, browR: .5 }, far: { h: [30, -52], k: 'thumb', a: -.1, front: 1 } })); g.restore();
    pop(.05, W / 2, 330, () => { g.rotate(-.03); txt(g, 'DEVAMI', 0, -78, 140, '#fff', { stroke: 38 }); txt(g, '2. BÖLÜMDE', 0, 100, 150, '#ffb52e', { stroke: 38 }); });
    pop(.4, W / 2, 660, () => { txt(g, 'Sence Şükrü’yü kim tamir edecek?', 0, 0, 56, '#fff', { stroke: 14, w: 800 }); });
    pop(.65, W / 2, 870, () => { const b = 1 + .025 * Math.sin(u * 7); g.scale(b, b); pill(g, -470, -145, 940, 290, 48, '#e02a20'); g.lineWidth = 9; g.strokeStyle = '#fff'; g.stroke(); txt(g, '2. bölüm için', 0, -82, 62, '#ffe08a', { stroke: 0 }); txt(g, 'beğenmeyi ve takip', 0, 0, 74, '#fff', { stroke: 0 }); txt(g, 'etmeyi unutma.', 0, 82, 74, '#fff', { stroke: 0 }); });
  }, { tr: 'flash' });
  S.sort((a, b) => a.a - b.a); return S;
}
/* ring position and label for each damage close-up (screen pixels) */
const MARKS = { far: [372, 1010, 215, 'FAR KIRIK', 600, 620], gidon: [690, 950, 270, 'GİDON YAMUK', 540, 520], depo: [440, 960, 320, 'HER YERİ ÇİZİK', 560, 520] };

let SHOTS, MONEY;
function setup(timeline, anchors) {
  T = timeline; A = anchors; SHOTS = buildShots();
  const red = '#d9271c', green = '#1f9d4a';
  MONEY = { in: wt('e03', 'elli') - .25, out: K('freeze') + .1, cash: [[wt('e03', 'elli') + .55, 50000], [K('pay') + 1.0, 35000]], pulse: [wt('f02', 'otuz')],
    tags: [
      { a: wt('e05', 'on'), b: L('e06').e - .1, text: '−15.000 TL', sub: 'KAZALI MOTOR', col: red, blink: 1 },
      { a: wt('e07', 'elli') - .1, b: K('ring') - .1, text: '+50.000 TL', sub: 'SAĞLAM FİYATI', col: green, blink: 1 },
      { a: wt('m04', 'elli') - .1, b: L('m05').s - .1, row: 0, text: '+50.000 TL', sub: 'NORMAL FİYATI', col: green },
      { a: wt('m04', 'on') - .1, b: L('m05').s - .1, row: 1, text: '−15.000 TL', sub: 'KAZALI FİYATI', col: red, blink: 1 },
      { a: wt('m07', 'tamir') - .05, b: L('m08').e, row: 0, text: '−15.000 TL', sub: 'AL, TAMİR ET', col: red },
      { a: wt('m07', 'satıc') - .05, b: L('m08').e, row: 1, text: '+50.000 TL', sub: 'SONRA SAT', col: green, blink: 1 },
      { a: wt('m09', 'on'), b: L('m10').e, text: '−15.000 TL', sub: 'ANLAŞILAN FİYAT', col: red, blink: 1 },
      { a: K('pay') + 1.1, b: L('f02').e, row: 0, text: '−15.000 TL', sub: 'ÖDENDİ', col: red },
      { a: K('pay') + 1.45, b: L('f02').e, row: 1, text: '+1 MOTOR', sub: 'ALINDI', col: green },
    ] };
}
function frame(g, t) {
  let i = SHOTS.length - 1; while (i > 0 && t < SHOTS[i].a) i--;
  const s = SHOTS[i], u = t - s.a;
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.filter = 'none';
  s.draw(g, t, u); if (i && i < SHOTS.length - 2) vignette(g, .3);
  if (s.tr === 'whip') whip(g, u / .28, s.dir); if (s.tr === 'flash') flash(g, u / .14);
  flyMoney(g, t, wt('e03', 'elli') - .1, '+50.000 TL', '#23b455', 1.1); flyMoney(g, t, K('pay'), '−15.000 TL', '#e3281d', 1.3);
  if (t > K('oda')) { g.save(); g.globalAlpha = ease((t - K('oda')) / .3) * .96; g.shadowColor = 'rgba(0,0,0,.75)'; g.shadowBlur = 14; txt(g, 'MOTORCULAR 1. Bölüm', W / 2, 118, 46, '#fff', { stroke: 0, w: 800 }); g.restore(); }
  hud(g, MONEY, t); subtitles(g, T, t);
}
