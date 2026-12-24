/* "Rıfkı sanayide": an old Şahin dies on the road and the mechanic breaks the news. Original characters.
   Uses rig.js and fx.js of the Motorcular series; everything is driven by timeline.json. */
'use strict';
let T;
const L = id => T.lines[id], K = m => T.marks[m];
Object.assign(NAMES, { rifki: ['RIFKI', '#ff9a3c'], usta: ['USTA', '#6fd0ff'] });

/* ---------- cast ---------- */
CAST.rifki = {
  skin: '#d8a077', iris: '#3f5a2a', brow: '#2a1b14', browW: 2.2, nose: 1.22, h: 0.95, shoulder: 24, belly: 2.6, blush: 1,
  face: 'M-13,-10 C-14.4,-3 -14.8,5 -13.4,11 C-11,18.6 -4,22 3,22 C10,22 14,17.6 14.8,11 C15.4,6 14.6,3 13.8,-1 C14,-5 13.4,-9 11.8,-13 C7,-20 -8.8,-20 -13,-10 Z',
  beard: g => { g.fillStyle = 'rgba(60,45,45,.20)'; g.fill(new Path2D('M-15,3 L-11,4 C-9,10 -5,10 -1,10 L11,10 C13,8 14,6 15.6,3 L15,18 L2,25 L-14,17 Z')); line(g, 'M-6,18.4 C-1,21 7,21 11,17.6', 0.6, 'rgba(110,55,35,.7)'); },
  stache: g => shape(g, 'M4.8,7.4 C1,6 -3,7.4 -5.4,10.6 C-7.4,13 -10,12.6 -11,10.4 C-11.4,14.6 -8,17 -4.4,15.4 C-1.4,14 1.6,11.6 4.8,11 C7.4,11.6 9.4,14 11.6,15.2 C14.4,16.6 17,14.4 16.8,10.6 C15.8,12.6 14,12.6 12.6,10.8 C10.6,7.6 8,6.2 4.8,7.4 Z', '#2f1f18', { dark: '#140c0c', rim: '#8a6450', off: [0.8, -1.2], line: 0.7 }),
  hair: g => {
    shape(g, 'M-13,2 C-15,-2 -15.4,-8 -13.6,-13 L-9.6,-12 C-10.2,-7 -11,-2 -13,2 Z', '#2f1f18', { dark: '#140c0c', off: [1.2, -2] });
    shape(g, 'M-15.4,-10.6 C-18,-20 -9,-29 3,-28 C12,-27.4 17,-21 16.4,-13.6 C8,-16.6 -6,-16 -15.4,-10.6 Z', '#7b5a3a', { dark: '#4a3322', off: [3, -3], rim: '#c79a68', inside: () => { g.strokeStyle = 'rgba(40,24,14,.45)'; g.lineWidth = .7; g.beginPath(); for (let i = -30; i < 34; i += 4.4) { g.moveTo(i, -32); g.lineTo(i + 8, -6); g.moveTo(i + 8, -32); g.lineTo(i, -6); } g.stroke(); } });
    shape(g, 'M4,-16.6 C10,-18.6 19,-17.6 22.6,-12.4 C16,-13.8 9,-13.4 3.4,-12 Z', '#674a2f', { dark: '#3b281b', off: [1, -1.6], rim: '#c79a68' });
    line(g, 'M2,-28 l2,0', 2.6, '#4a3322');
  },
  torso: g => {
    shape(g, 'M-23,-50 C-15,-56 -6,-58 0,-58 C7,-58 15,-56 22,-50.5 C27,-40 33,-20 28,-3 C18,8 -12,8 -24,1 C-29,-18 -27,-40 -23,-50 Z', '#e8641e', { dark: '#a03a14', off: [8, -3], rim: '#ffb072' });
    shape(g, 'M-3,-58 C-1,-50 1,-44 4,-40 C8,-46 11,-52 11.4,-57.4 Z', '#f4efe6', { off: [2, -2], line: .7 });
    shape(g, 'M-9,-59 C-8,-51 -1,-44 3.4,-38 L5,-44 C1,-50 -1.6,-54 -2.6,-60 Z', '#1d7f86', { off: [1.6, -2], dark: '#0f4d56' });
    shape(g, 'M13.4,-58.4 C12.6,-51 8,-44 4,-38 L4.6,-45 C8,-50 9.6,-54 9.8,-60 Z', '#1d7f86', { off: [1.6, -2], dark: '#0f4d56' });
    line(g, 'M4,-38 C8,-24 9,-10 7,5', 1.2, '#f3e2c8');
    shape(g, 'M-25.4,-30 C-10,-25 14,-25 28,-31 L29.4,-24 C14,-18 -12,-18 -26.4,-23.4 Z', '#1d7f86', { off: [4, -1.4], dark: '#0f4d56', line: .5 });
  },
  sleeve: '#e8641e', stripe: '#1d7f86', pants: '#2b3350', shoe: '#efe9dc', sole: '#1d7f86', armW: [15, 13, 10.4],
};
CAST.usta = {
  skin: '#c98d62', iris: '#4a3826', brow: '#8d8780', browW: 2, nose: 1.16, h: 1.0, shoulder: 20.5, belly: .4,
  face: 'M-11.4,-10 C-12.4,-3 -12,4 -10.6,10 C-8.6,16 -3.4,20.6 2.4,21 C7.6,21 10.8,16.6 11.8,11 C12.8,6 13.2,3 12.8,-1 C13,-5 12.8,-9 11.2,-13 C7,-20 -8,-20 -11.4,-10 Z',
  beard: g => { g.fillStyle = 'rgba(205,200,196,.72)'; g.fill(new Path2D('M-14,-1 L-10,1 C-9,7 -6,8.6 -2,8 C2,7 7,7 10,8 C12,7 12.8,5 14,2 L13,18 L2,24 L-13,16 Z M.4,10 C0,12.6 2,14.4 4.8,14.4 C8,14.4 9.4,12.6 9,10 C7,9.2 2.4,9.2 .4,10 Z'), 'evenodd');
    g.fillStyle = 'rgba(30,24,28,.5)'; g.beginPath(); g.ellipse(-6, 2.6, 3, 1.3, -.4, 0, 7); g.fill(); line(g, 'M-6,-11.6 C0,-13.4 6,-13.4 10,-11.8', .5, 'rgba(90,45,30,.65)'); },
  hair: g => {
    shape(g, 'M-12,1 C-14,-3 -14.4,-8 -13,-13 L-9,-12 C-9.6,-7 -10.4,-2 -12,1 Z', '#a39d96', { dark: '#5f5a5c', off: [1.2, -2] });
    shape(g, 'M-13.8,-9.6 C-16,-20 -8,-28.6 1.6,-28.6 C11,-28.6 15.6,-21 14.4,-11.6 C6,-14.8 -5,-14.4 -13.8,-9.6 Z', '#27466e', { dark: '#142844', off: [3, -3], rim: '#7ea6d8' });
    shape(g, 'M-14.6,-8 C-6,-13.6 6,-14.4 15,-11 L15,-15.6 C6,-19 -6,-18.4 -15,-13 Z', '#1d3658', { dark: '#102038', off: [1, -1.4] });
  },
  torso: g => {
    shape(g, 'M-20,-50 C-14,-56 -6,-58.5 0,-58.5 C7,-58.5 13,-56.5 18.6,-51 C21,-42 21,-22 19,3 C9,6 -9,6 -18.4,3 C-21,-20 -22.5,-42 -20,-50 Z', '#2f6db0', { dark: '#1a4274', off: [6, -3], rim: '#8cc0f4' });
    shape(g, 'M-6,-59 C-4,-52 0,-48 4,-45 C8,-49 11,-53 11.6,-58.6 Z', '#d8d2c4', { off: [2, -2], line: .7 });
    line(g, 'M4,-45 L5,4', 1, '#1a3354'); line(g, 'M-20,-13 C-8,-10 10,-10 20,-13', 1.1, 'rgba(15,35,65,.7)');
    shape(g, 'M-14,-37 L-3,-36 L-3,-24 L-14,-25 Z', '#295f9b', { off: [1.4, -1.4], line: .7 }); line(g, 'M-11,-37 l-1,-6 M-8,-37 l0.6,-7', 1.4, '#c9ced6');
    g.fillStyle = 'rgba(20,16,22,.42)'; for (const [x, y, r] of [[10, -28, 3.4], [13, -23, 2], [-9, -6, 3], [8, -4, 2.2]]) { g.beginPath(); g.ellipse(x, y, r, r * .7, .5, 0, 7); g.fill(); }
  },
  sleeve: '#2f6db0', pants: '#2a609c', shoe: '#33261f', sole: '#15100e', armW: [12.6, 11, 9.6],
};

/* ---------- acting ---------- */
const HASH = { rifki: 1, usta: 2 };
function act(name, t, o = {}) {
  const s = HASH[name], f = { ...(o.face || {}) }; let env = 0;
  for (const q of Object.values(T.lines)) if (q.who === name && t >= q.s && t < q.e) { const m = q.mouth[Math.min(q.mouth.length - 1, Math.floor((t - q.s) * T.fps))]; f.open = Math.min(1.1, m[0] * (o.loud || 1)); f.wide = m[1]; f.round = m[2]; env = m[0]; }
  if (!o.stare) { const slot = Math.floor((t + s * .9) / 2.3), bt = (slot + .3 + rnd(slot * 7 + s) * .5) * 2.3 - s * .9, du = Math.abs(t - bt); f.blink = Math.max(f.blink || 0, du < .09 ? 1 - ease(du / .09) * .9 : 0); }
  f.gx = (f.gx || 0) + noise(t * .6, s) * .15; f.browL = (f.browL || 0) + env * .35; f.browR = (f.browR || 0) + env * .3;
  const w = Math.sin(t * 2.3 + s * 2);
  return { ...o, breath: w * .9, tilt: (o.tilt || 0) + noise(t * .9, s + 20) * .035 + env * .03, nod: (o.nod || 0) - env, hx: (o.hx || 0) + noise(t * .8, s + 30) * .7, lean: (o.lean || 0) + noise(t * .5, s + 40) * .012,
    near: o.near || { h: [-27 + w * .4, 7], k: 'relax' }, far: o.far || { h: [30 + w * .4, 7], k: 'relax' }, face: f };
}
function put(g, name, x, y, s, flip, pose) { g.save(); g.translate(x, y); g.scale(s * flip, s); figure(g, name, pose); g.restore(); }
const mid = (a, b, u) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u)];

/* ---------- the car: centimetres, origin on the ground under its middle, nose to the right ---------- */
const BODY = '#f0e6cf', RUST = '#a4562a';
function wheel(g, x, a) {
  g.save(); g.translate(x, -29); g.fillStyle = '#17151a'; g.beginPath(); g.arc(0, 0, 29, 0, 7); g.fill(); g.strokeStyle = '#3a3840'; g.lineWidth = 2; g.beginPath(); g.arc(0, 0, 24, 0, 7); g.stroke();
  g.fillStyle = '#c3c8d2'; g.beginPath(); g.arc(0, 0, 18, 0, 7); g.fill(); g.strokeStyle = INK; g.lineWidth = 1; g.stroke(); g.rotate(a);
  g.fillStyle = '#4a4c57'; for (let i = 0; i < 6; i++) { g.rotate(Math.PI / 3); g.beginPath(); g.ellipse(11, 0, 4, 2.7, 0, 0, 7); g.fill(); }
  g.fillStyle = '#e8ebf0'; g.beginPath(); g.arc(0, 0, 5, 0, 7); g.fill(); g.stroke(); g.restore();
}
function car(g, o = {}) { // roll: wheel angle, bounce, hood 0..1, driver: pose, drop: falling bumper 0..1
  const b = o.bounce || 0, dn = o.nose || 0;
  g.fillStyle = 'rgba(12,8,20,.45)'; g.beginPath(); g.ellipse(0, 0, 212, 9, 0, 0, 7); g.fill();
  g.save(); g.translate(0, b); g.rotate(dn);
  g.fillStyle = '#121016'; g.fillRect(-185, -60, 372, 38);
  // cabin inside
  const glass = new Path2D('M-128,-88 L-90,-131 Q-88,-133 -85,-133 L26,-134 Q30,-134 32,-131 L74,-88 Z');
  g.save(); g.clip(glass); g.fillStyle = '#3b4a5a'; g.fill(glass);
  shape(g, 'M-34,-60 L-40,-112 Q-38,-122 -28,-120 L-20,-116 L-14,-60 Z', '#5b2f2a', { off: [2, -2] }); shape(g, 'M-112,-60 L-112,-104 L-86,-108 L-80,-60 Z', '#5b2f2a', { off: [2, -2] });
  if (o.driver) { g.save(); g.translate(-4, 17); put(g, 'rifki', 0, 0, .83, 1, { ...o.driver, sit: 1 }); g.restore(); }
  g.strokeStyle = '#19171c'; g.lineWidth = 4.4; g.beginPath(); g.ellipse(40, -88, 5, 15, .35, 0, 7); g.stroke();
  // beads on the mirror
  const sw = noise((o.t || 0) * 5, 3) * 5; line(g, `M52,-122 Q${52 + sw * .5},-114 ${52 + sw},-106`, .8, '#e9d9a8'); g.fillStyle = '#1f62d6'; g.beginPath(); g.arc(52 + sw, -103, 4, 0, 7); g.fill(); g.fillStyle = '#fff'; g.beginPath(); g.arc(52 + sw, -103, 2.4, 0, 7); g.fill(); g.fillStyle = '#111'; g.beginPath(); g.arc(52 + sw, -103, 1.1, 0, 7); g.fill();
  g.fillStyle = 'rgba(190,225,245,.16)'; g.fill(glass); g.fillStyle = 'rgba(255,255,255,.18)'; g.fill(new Path2D('M-70,-134 L-52,-134 L-92,-94 L-112,-94 Z M8,-134 L14,-134 L-26,-94 L-34,-94 Z')); g.restore();
  // roof and pillars
  const roof = new Path2D('M-136,-91 L-97,-135 Q-93,-140 -86,-140 L28,-141 Q35,-141 39,-136 L80,-91 L68,-94 L32,-131 Q30,-134 26,-134 L-85,-133 Q-88,-133 -90,-131 L-124,-94 Z');
  shape(g, roof, BODY, { off: [1, -2] }); shape(g, 'M-36,-134 L-28,-134 L-28,-92 L-38,-92 Z', BODY, { off: [1, -1] });
  // engine bay and raised bonnet
  if (o.hood) {
    shape(g, 'M84,-92 L196,-86 L196,-60 L84,-60 Z', '#221f27', { shade: 0 });
    shape(g, 'M104,-88 L104,-104 L118,-104 L118,-110 L150,-110 L150,-102 L164,-102 L164,-84 Z', '#6d727e', { off: [2, -2] }); shape(g, 'M116,-110 a17,6 0 0 1 34,0 Z', '#c23a2a', { off: [1, -1] }); line(g, 'M150,-104 C164,-112 172,-104 178,-88', 3.4, '#17151a');
    g.save(); g.translate(84, -92); g.rotate(-1.02 * o.hood); shape(g, 'M0,0 L112,4 L112,9 L0,5 Z', dark(BODY, .12), { off: [1, -2] }); g.restore(); line(g, `M180,-86 L${84 + Math.cos(1.0) * 104},${-90 - Math.sin(1.0) * 100}`, 1.6, '#55525c');
  }
  const top = o.hood ? 'L84,-91 L84,-76 L194,-76 L203,-76' : 'L80,-91 L196,-86 Q203,-85 203,-78';
  shape(g, `M-203,-42 L-205,-84 Q-205,-88 -200,-89 L-136,-92 ${top} L204,-40 L168,-34 C168,-74 88,-74 88,-32 L-85,-32 C-85,-74 -165,-74 -165,-34 Z`, BODY, { dark: '#b9a583', off: [2, -8], shade: .75, rim: '#fffaf0', inside: () => {
    g.fillStyle = RUST; g.globalAlpha = .8; for (const [x, y, r] of [[-168, -40, 9], [-172, -48, 5], [86, -36, 8], [80, -44, 4], [170, -42, 7], [-60, -33, 7], [10, -34, 9]]) { g.beginPath(); for (let i = 0; i < 9; i++) { const q = i / 9 * 6.283, k = r * (.6 + rnd(i + x) * .7); g.lineTo(x + Math.cos(q) * k, y + Math.sin(q) * k * .7); } g.fill(); } g.globalAlpha = 1;
    g.fillStyle = '#c9402c'; g.fillRect(-206, -64, 410, 3.4); g.fillStyle = '#26222a'; g.fillRect(-206, -58, 410, 5); } });
  line(g, 'M-33,-92 L-33,-36 M74,-91 C76,-70 70,-50 72,-34 M-112,-92 C-114,-80 -100,-68 -88,-58', .9); for (const x of [-98, 10]) shape(g, `M${x + 28},-82 l15,0 l0,4 l-15,0 Z`, '#2a2730', { shade: 0, line: .5 });
  // lamps, bumpers, mirror, name
  shape(g, 'M192,-82 L203,-80 L203.6,-67 L192,-67 Z', '#ffe9a8', { off: [2, -1], dark: '#d9a848' }); shape(g, 'M183,-82 L190,-82 L190,-67 L183,-67 Z', '#ff9b2e', { off: [1, -1] }); shape(g, 'M-204.6,-84 L-196,-84 L-196,-66 L-204,-66 Z', '#d22a22', { off: [1, -1] });
  shape(g, 'M-211,-52 L-172,-52 L-172,-41 L-209,-41 Z', '#8d929d', { off: [1, -4] });
  const d = o.drop || 0; g.save(); g.translate(178, -46); g.rotate(d * .3); g.translate(d * 5, d * 33); shape(g, 'M-6,-6 L32,-6 L31,6 L-6,6 Z', '#8d929d', { off: [1, -4] }); g.restore();
  shape(g, 'M64,-96 L74,-97 L74,-87 L65,-87 Z', '#2a2730', { shade: 0 });
  g.save(); g.font = 'italic 800 15px Inter'; g.fillStyle = '#8c2a1e'; g.textAlign = 'left'; g.fillText('Şahin', -190, -71); g.restore();
  g.restore();
  wheel(g, -125, o.roll || 0); wheel(g, 128, o.roll || 0);
}
function smoke(g, t, x, y, a, o = {}) { // puffs rising from (x, y); a = strength
  if (a <= 0) return; const s = o.s || 1;
  for (let i = 0; i < 20; i++) { const u = ((t * (o.v || .55) + i / 20 + rnd(i) * .03) % 1 + 1) % 1, r = (12 + 58 * u) * s * (.7 + rnd(i + 4) * .6); g.globalAlpha = a * Math.sin(Math.min(1, u * 5) * 1.57) * (1 - u) * .62; g.fillStyle = i % 3 ? (o.c || '#e4e2e8') : '#aaa7b4';
    g.beginPath(); g.arc(x + (Math.sin(u * 5 + i * 2) * 20 + (rnd(i + 9) - .5) * 36 + (o.w || 0) * u) * s, y - u * (o.h || 210) * s, r, 0, 7); g.fill(); } g.globalAlpha = 1;
}

/* ---------- places ---------- */
function road(g, d) { // d = distance driven in pixels
  let q = g.createLinearGradient(0, 0, 0, 1300); q.addColorStop(0, '#5fb0e6'); q.addColorStop(.7, '#ffe2b4'); g.fillStyle = q; g.fillRect(0, 0, W, H);
  g.fillStyle = '#fff6d8'; g.beginPath(); g.arc(830, 420, 74, 0, 7); g.fill(); g.fillStyle = 'rgba(255,240,190,.3)'; g.beginPath(); g.arc(830, 420, 120, 0, 7); g.fill();
  g.fillStyle = 'rgba(255,255,255,.8)'; for (let i = 0; i < 5; i++) { const x = ((i * 390 - d * .04) % 1900 + 1900) % 1900 - 300, y = 260 + rnd(i) * 330; for (const [a, b, r] of [[0, 0, 44], [48, -18, 58], [106, 0, 46], [54, 14, 50]]) { g.beginPath(); g.arc(x + a, y + b, r, 0, 7); g.fill(); } }
  const row = (k, w, top, col, seed, win) => { const n = Math.floor(d * k / w); for (let i = n - 1; i < n + W / w + 2; i++) { const h = top + rnd(i + seed) * top * .8, x = i * w - d * k, c = col[Math.floor(rnd(i * 3 + seed) * col.length)]; g.fillStyle = c; g.fillRect(x, 1180 - h, w - 8, h); g.fillStyle = dark(c, .3); g.fillRect(x + w - 34, 1180 - h, 26, h); g.fillRect(x, 1180 - h, w - 8, 10);
    if (win) for (let r = 0; r < h / 84 - 1; r++) for (let m = 0; m < 3; m++) { const lx = x + 20 + m * (w - 70) / 3, ly = 1180 - h + 36 + r * 84; g.fillStyle = '#fff4dd'; g.fillRect(lx - 5, ly - 5, 44, 54); g.fillStyle = rnd(i * 9 + r * 3 + m) > .6 ? '#ffdf94' : '#4d6b86'; g.fillRect(lx, ly, 34, 44); } } };
  row(.12, 170, 260, ['#a9c0cf', '#9db5c8'], 3, 0); row(.3, 250, 330, ['#e0a878', '#d98f73', '#c9b48a', '#8fb09c'], 20, 1);
  // tyre shops and a wall
  const n = Math.floor(d * .7 / 520); for (let i = n - 1; i < n + 4; i++) { const x = i * 520 - d * .7, c = ['#b5452f', '#2f7a72', '#3a5a94'][((i % 3) + 3) % 3]; g.fillStyle = '#cfc3ae'; g.fillRect(x, 960, 500, 270); g.fillStyle = '#756d66'; g.fillRect(x + 40, 1040, 270, 190); for (let k = 0; k < 9; k++) { g.fillStyle = 'rgba(0,0,0,.18)'; g.fillRect(x + 40, 1046 + k * 21, 270, 5); } g.fillStyle = c; g.fillRect(x, 960, 500, 62); txt(g, ['LASTİK', 'EGZOZ', 'KAPORTA'][((i % 3) + 3) % 3], x + 175, 993, 40, '#fff', { stroke: 0 });
    for (let k = 0; k < 4; k++) { g.fillStyle = '#1c1a20'; g.beginPath(); g.ellipse(x + 400, 1212 - k * 34, 54, 18, 0, 0, 7); g.fill(); g.fillStyle = '#47434d'; g.beginPath(); g.ellipse(x + 400, 1206 - k * 34, 28, 7, 0, 0, 7); g.fill(); } }
  g.fillStyle = '#b8b0a6'; g.fillRect(0, 1226, W, 60); g.fillStyle = '#8d867e'; g.fillRect(0, 1276, W, 14); for (let i = -1; i < 9; i++) { g.fillRect(((i * 150 - d) % 1350 + 1350) % 1350 - 150, 1226, 4, 50); }
  q = g.createLinearGradient(0, 1290, 0, H); q.addColorStop(0, '#5d5b66'); q.addColorStop(1, '#3b3944'); g.fillStyle = q; g.fillRect(0, 1290, W, H); g.fillStyle = '#f2ead8'; for (let i = -1; i < 6; i++) { const x = ((i * 380 - d * 1.15) % 1900 + 1900) % 1900 - 380; g.beginPath(); g.moveTo(x + 24, 1610); g.lineTo(x + 234, 1610); g.lineTo(x + 210, 1636); g.lineTo(x, 1636); g.fill(); }
}
function paintShop() { // the repair shop, drawn once
  const c = mk(BW, BH), g = c.getContext('2d'), R = (x, y, w, h, f) => { g.fillStyle = f; g.fillRect(x, y, w, h); };
  R(0, 0, BW, BH, '#d8b48a'); for (let i = 0; i < 260; i++) { g.fillStyle = `rgba(${rnd(i) > .5 ? '255,235,200' : '110,70,40'},.05)`; g.beginPath(); g.ellipse(rnd(i) * BW, rnd(i + 300) * 900, 30 + rnd(i + 5) * 90, 14 + rnd(i + 6) * 30, 0, 0, 7); g.fill(); }
  // sign
  R(50, 330, 1196, 210, '#3a1d18'); R(62, 342, 1172, 186, '#c4342a'); R(62, 342, 1172, 18, '#e2675a'); txt(g, 'MOTOR TAMİR', BW / 2, 418, 104, '#ffe27a', { stroke: 16 }); txt(g, 'BİRADERLER OTO  •  SANAYİ 3. BLOK', BW / 2, 498, 38, '#fff', { stroke: 0, w: 800 });
  for (const x of [220, 648, 1076]) { R(x - 5, 250, 10, 60, '#2b2530'); g.fillStyle = '#2b2530'; g.beginPath(); g.moveTo(x - 46, 330); g.lineTo(x + 46, 330); g.lineTo(x + 18, 292); g.lineTo(x - 18, 292); g.fill(); }
  R(0, 160, BW, 26, '#a98660'); R(0, 186, BW, 10, 'rgba(60,30,20,.35)');
  // opening
  R(70, 590, 1156, 1080, '#5b4a45'); let q = g.createLinearGradient(0, 610, 0, 1660); q.addColorStop(0, '#3a3140'); q.addColorStop(1, '#6a5450'); g.fillStyle = q; g.fillRect(96, 610, 1104, 1060);
  R(96, 610, 1104, 66, '#6f7480'); for (let k = 0; k < 4; k++) R(96, 622 + k * 15, 1104, 4, '#4b4f5b');
  // tool board
  R(150, 760, 430, 330, '#8a6a48'); R(150, 760, 430, 12, '#b08a60'); for (let i = 0; i < 9; i++) { const x = 190 + i * 43, h = 90 + rnd(i) * 80; g.lineCap = 'round'; g.strokeStyle = '#c8ccd6'; g.lineWidth = 11; g.beginPath(); g.moveTo(x, 800); g.lineTo(x, 800 + h); g.stroke(); g.lineWidth = 8; g.beginPath(); g.arc(x, 794, 11, .9, 5.4 - 3.1 + 3.6); g.stroke(); }
  for (let i = 0; i < 5; i++) { R(188 + i * 76, 1002, 15, 62, ['#d8342a', '#e8a020', '#2f7ad0', '#3aa060', '#d8342a'][i]); R(193 + i * 76, 1062, 5, 22, '#c8ccd6'); }
  // shelves
  for (const y of [860, 1010, 1160]) { R(690, y, 450, 16, '#7d5a3c'); R(690, y + 16, 450, 6, 'rgba(0,0,0,.35)'); } for (let i = 0; i < 18; i++) { const y = [860, 1010, 1160][i % 3], w = 46 + rnd(i) * 22, h = 50 + rnd(i + 7) * 56, x = 704 + Math.floor(i / 3) * 72, f = ['#c9402c', '#e0a93a', '#3d7f9e', '#5f8f5a', '#b9b2a6'][Math.floor(rnd(i + 20) * 5)]; R(x, y - h, w, h, f); R(x + w - 10, y - h, 10, h, dark(f, .35)); R(x + 7, y - h * .7, w - 20, h * .3, 'rgba(255,255,255,.55)'); }
  // tyres, barrel, calendar, lamp
  for (let k = 0; k < 7; k++) { g.fillStyle = '#17151b'; g.beginPath(); g.ellipse(230, 1630 - k * 60, 116, 38, 0, 0, 7); g.fill(); g.strokeStyle = '#3d3a46'; g.lineWidth = 5; g.beginPath(); g.ellipse(230, 1618 - k * 60, 96, 27, 0, 0, 7); g.stroke(); }
  R(1010, 1390, 160, 270, '#2d6a9c'); R(1140, 1390, 30, 270, '#1c4870'); for (const y of [1390, 1470, 1560, 1648]) R(1002, y, 176, 13, '#4f91c6');
  R(600, 780, 72, 96, '#f4eee0'); R(600, 780, 72, 26, '#c9402c'); for (let i = 0; i < 12; i++) R(608 + (i % 4) * 16, 816 + Math.floor(i / 4) * 18, 9, 9, '#8a8490');
  R(645, 676, 6, 60, '#17151b'); q = g.createRadialGradient(648, 760, 10, 648, 760, 620); q.addColorStop(0, 'rgba(255,225,150,.55)'); q.addColorStop(1, 'rgba(255,225,150,0)'); g.fillStyle = q; g.fillRect(96, 676, 1104, 990); g.fillStyle = '#fff2c4'; g.beginPath(); g.arc(648, 752, 20, 0, 7); g.fill();
  // ground
  q = g.createLinearGradient(0, 1660, 0, BH); q.addColorStop(0, '#8f857e'); q.addColorStop(1, '#6a625f'); g.fillStyle = q; g.fillRect(0, 1660, BW, BH); g.strokeStyle = 'rgba(50,40,45,.35)'; g.lineWidth = 4; for (const y of [1790, 1980]) { g.beginPath(); g.moveTo(0, y); g.lineTo(BW, y); g.stroke(); } for (let i = -4; i < 9; i++) { g.beginPath(); g.moveTo(BW / 2 + (i - 2) * 230, 1660); g.lineTo(BW / 2 + (i - 2) * 420, BH); g.stroke(); }
  g.fillStyle = 'rgba(20,14,24,.5)'; for (const [x, y, r] of [[930, 1850, 120], [1040, 1880, 60], [300, 2060, 90], [700, 2140, 50]]) { g.beginPath(); g.ellipse(x, y, r, r * .22, 0, 0, 7); g.fill(); }
  // late sun across the wall
  g.fillStyle = 'rgba(255,190,90,.13)'; g.beginPath(); g.moveTo(0, 0); g.lineTo(900, 0); g.lineTo(200, BH); g.lineTo(0, BH); g.fill(); return c;
}
const SUN = LIGHT.gun;
const vapour = (g, t, x, y, u) => { for (const k of [-1, 1]) for (let i = 0; i < 9; i++) { const q = ((t * 1.9 + i / 9) % 1); g.globalAlpha = u * (1 - q) * .85; g.fillStyle = '#fff'; g.beginPath(); g.arc(x + k * (165 + q * 330), y - q * 120 + Math.sin(i * 3 + t * 9) * 16, 16 + q * 46, 0, 7); g.fill(); } g.globalAlpha = 1; };

/* ---------- shots ---------- */
let S;
function wide(g, t, P) {
  scene(g, 'sanayi', P.cam, { t, shake: P.shake, light: SUN, people: l => {
    l.save(); l.translate(330, 1790); l.scale(3.7, 3.7); car(l, { hood: 1, t, drop: P.drop }); l.restore();
    if (P.usta) { shadow(l, P.ux || 1130, 1800, 120); put(l, 'usta', P.ux || 1130, 1800, 4.0, -1, P.usta); }
    if (P.rifki) { shadow(l, P.rx || 560, 1870, 150); put(l, 'rifki', P.rx || 560, 1870, 4.3, 1, P.rifki); }
  }, over: l => smoke(l, t, 820, 1410, P.smoke ?? .8, { s: 1.5, h: 260 }) });
}
function close(g, t, who, flip, x, s, pose, o = {}) {
  scene(g, 'sanayi', o.cam || { x: .5, y: .5, z: 1.12 }, { t, blur: 12, shake: o.shake, light: o.light || SUN, people: l => { if (o.car) { l.save(); l.translate(o.car, 2350); l.scale(8.2, 8.2); car(l, { hood: 1, t }); l.restore(); smoke(l, t, o.car + 1050, 1560, .75, { s: 2.6, h: 300 }); } put(l, who, x, o.y || 2560, s, flip, pose); }, over: o.over });
}
function buildShots() {
  S = []; const add = (a, draw, cut) => S.push({ a, draw, cut });
  const die = K('die'), far = t => t < die ? 1150 * t : 1150 * die + 1150 * (1 - Math.exp(-(t - die) * 2.1)) / 2.1, sick = t => clamp((t - die + .35) / .5);
  add(0, (g, t) => { // rolling along, then the bang
    const d = far(t), j = sick(t), kick = j * (1 - clamp((t - die - 1.2) / .6)); road(g, d); g.save(); g.translate(W / 2 + 14 + kick * noise(t * 13, 2) * 26, 1560); const z = 2.42; g.scale(z, z);
    car(g, { t, roll: d / 70, bounce: noise(t * 9, 1) * .8 + kick * Math.abs(Math.sin(t * 17)) * -5, nose: kick * Math.sin(t * 17) * .016, driver: act('rifki', t, { lean: .04, face: { smile: j > .1 ? -.5 : .9, eye: j > .1 ? 1.35 : 1, browL: j, browR: j }, far: { h: [44, -28], k: 'fist', front: 1 }, near: { h: [40, -20], k: 'fist' } }) });
    smoke(g, t, 142, -92, j, { v: 1.1, h: 150, w: -210 * (1 - clamp((t - die) / 1.4)), s: 1.15 }); g.restore();
    const b = (t - die) / .5; if (b > 0 && b < 1.7) { const k = back(b / .4) * (1 - ease((b - 1.3) / .4)); g.save(); g.translate(790, 960); g.rotate(-.12); g.scale(k, k); g.fillStyle = '#ffd23c'; g.beginPath(); for (let i = 0; i < 24; i++) { const r = i % 2 ? 150 : 236, a = i / 24 * 6.283; g.lineTo(Math.cos(a) * r * 1.15, Math.sin(a) * r * .8); } g.closePath(); g.fill(); g.lineWidth = 12; g.strokeStyle = INK; g.stroke(); txt(g, 'PAT!', 0, 6, 128, '#e0301e', { stroke: 24, sc: '#fff' }); g.restore(); } });
  add(K('cam'), (g, t) => { // through the window
    road(g, far(t)); g.fillStyle = 'rgba(20,14,30,.18)'; g.fillRect(0, 0, W, H); const e = t - K('cam'), sh = Math.max(0, 1 - e * .5) * 10; g.save(); g.translate(W / 2 - 60 + noise(t * 19, 1) * sh, 1770 + noise(t * 21, 2) * sh); const z = 8.6 + e * .22; g.scale(z, z);
    const grip = Math.sin(t * 24) * 1.2; car(g, { t, driver: act('rifki', t, { loud: 1.2, lean: .05, face: { eye: 1.3, browL: .8, browR: .9, sad: .9, smile: -.6, sweat: clamp(e * 2), gx: .5 }, far: { h: [45, -34 + grip], k: 'fist', front: 1 }, near: { h: [41, -24 - grip], k: 'fist', front: 1 } }) });
    smoke(g, t, 128, -92, 1, { v: .8, h: 150, w: -150, s: .9 }); g.restore(); vignette(g, .35); });
  add(K('sanayi'), (g, t) => { // the yard
    const e = t - K('sanayi'), u = ease(e / 2.2), sw = Math.sin(t * 5);
    wide(g, t, { cam: { x: lerp(.42, .58, u), y: lerp(.52, .63, u), z: lerp(1.02, 1.22, u) },
      usta: act('usta', t, { lean: .30 + sw * .02, tilt: .12, face: { gy: .8, eye: .8 }, near: { h: [20, -14], k: 'relax' }, far: { h: [44 + sw * 3, -22 + sw * 3], k: 'fist', front: 1 } }),
      rifki: act('rifki', t, { face: { sad: .7, browL: .4, browR: .5, smile: -.3, gx: .6 }, near: { h: [-29, 4], k: 'relax' }, far: { h: mid([30, 4], [47, -34], back((t - L('r2').s) / .35)), k: 'open', a: -.35, front: 1 } }) }); }, 1);
  const say = L('u1').s, broke = () => L('u1').words.find(w => /^Motor/.test(w.w)).s;
  add(K('bak'), (g, t) => { // the verdict
    const e = t - K('bak'), n = t > broke(), rub = Math.sin(t * 9) * 3, sh = Math.sin((t - broke()) * 7) * .05 * (n ? clamp(1 - (t - broke()) / 1.4) : 0), sorry = t > L('u2').s - .15 ? ease((t - L('u2').s + .15) / .3) : 0;
    close(g, t, 'usta', 1, 600, 9.2 + e * .12, act('usta', t, { lean: .02, tilt: sh + (n ? 0 : .08), face: { gx: n ? .5 : -.4, gy: n ? 0 : .5, eye: .82, sad: n ? .5 : 0, smile: -.35, browL: n ? .5 : -.1, browR: n ? .4 : .3 },
      near: { h: mid([2 + rub, -20], [2, -33], sorry), k: sorry > .5 ? 'open' : 'fist', a: sorry > .5 ? -.9 : undefined }, far: { h: mid([20 - rub, -22], [34, -14], sorry), k: sorry > .5 ? 'relax' : 'fist', front: 1 } }), { car: -640 }); vignette(g, .4);
    if (n) { const k = back((t - broke()) / .28); g.save(); g.translate(W / 2, 330); g.rotate(-.04 + noise(t * 20, 3) * .03 * Math.max(0, 1 - (t - broke()) * 2)); g.scale(k, k); txt(g, 'MOTOR BOZUK', 0, 0, 112, '#ff4a34', { stroke: 40, sc: '#fff' }); txt(g, 'MOTOR BOZUK', 0, 0, 112, '#ff4a34', { stroke: 16 }); g.restore(); } }, 1);
  add(K('dus'), (g, t) => { // it sinks in
    const e = t - K('dus'), D = L('r3').s - K('dus'), u = clamp(e / D), tw = u > .5 ? Math.abs(Math.sin(t * 30)) * .22 : 0;
    close(g, t, 'rifki', 1, 540, lerp(8.6, 12.4, ease(u)), act('rifki', t, { stare: 1, face: { eye: 1.2 - tw, browL: tw, smile: -.2, angry: u * .5, gx: .1 } }), { y: lerp(2540, 3030, ease(u)), light: l => { SUN(l); l.fillStyle = `rgba(200,20,10,${.16 * u})`; l.fillRect(0, 0, W, H); } }); vignette(g, .4 + .4 * u); });
  add(L('r3').s - .04, (g, t) => { // boom
    const a = L('r3').s, wy = L('r3').words.find(w => /^Yine/.test(w.w)).s, e = t - a, p1 = t < wy, sh = p1 ? 26 : 9, arms = back(e / .25), sw = Math.sin(t * 13) * 3;
    close(g, t, 'rifki', 1, 540, 8.7, act('rifki', t, { loud: 1.35, stance: 13, lean: p1 ? -.05 : .04, tilt: p1 ? -.12 : .02, face: { angry: 1, eye: p1 ? 1.25 : 1.05, smile: -.4, teeth: .9, cheek: .5 },
      near: { h: mid([-27, 7], [-41, -62 + sw], arms), k: 'open', a: -1.9, bend: 1 }, far: { h: mid([30, 7], [45, -62 - sw], arms), k: 'open', a: -1.2, front: 1, bend: -1 } }), { y: 2500, shake: sh, light: l => { l.fillStyle = 'rgba(255,60,20,.14)'; l.fillRect(0, 0, W, H); }, over: l => vapour(l, t, 560, 1120, clamp(e * 4)) });
    speedLines(g, t, p1 ? .75 : .3, '#fff', W / 2, 860); vignette(g, .45); flash(g, e / .18); });
  const uc = L('r3').words.find(w => /^üçüncü/.test(w.w)).s;
  add(L('r3').words.find(w => /^Bu/.test(w.w)).s - .05, (g, t) => { // yard again, the bumper gives up too
    const f = K('fall'), dr = clamp((t - f) / .22), dz = t > f ? Math.abs(Math.sin((t - f - .22) * 16)) * .12 * Math.max(0, 1 - (t - f - .22) * 3) : 0, look = t > f + .3, sw = Math.sin(t * 14) * 3, three = back((t - uc + .1) / .25);
    wide(g, t, { cam: { x: .56, y: .63, z: 1.2 + ease((t - f) / .8) * .12 }, shake: t < f ? 5 : 22 * Math.max(0, 1 - (t - f) * 4), drop: dr * dr - (dr === 1 ? dz : 0),
      usta: act('usta', t, { lean: 0, tilt: look ? .16 : 0, face: { eye: look ? 1.25 : .9, browL: look ? .8 : 0, browR: look ? .8 : 0, gx: look ? .6 : .3, gy: look ? .9 : 0, sad: .4 }, near: { h: [-22, 5], k: 'relax' }, far: { h: [24, 4], k: 'fist' } }),
      rifki: act('rifki', t, { loud: 1.2, tilt: look ? .16 : 0, lean: look ? .05 : .03, face: { angry: look ? 0 : .9, eye: look ? 1.35 : 1, sad: look ? 1 : 0, browL: look ? .7 : 0, browR: look ? .7 : 0, smile: -.6, gx: .7, gy: look ? .7 : 0 },
        near: { h: t < f ? [-34, -44 + sw] : mid([-34, -44], [-29, 7], ease((t - f) / .5)), k: 'open' }, far: { h: t < f ? [44, -40 - sw] : mid([44, -40], [30, 7], ease((t - f) / .5)), k: t < f ? 'point' : 'relax', front: 1 } }) });
    if (t > uc - .1 && t < f + .1) { g.save(); g.translate(W / 2, 330); g.rotate(-.05); g.scale(three, three); txt(g, 'BU AY 3. MOTOR!', 0, 0, 112, '#ffd34d', { stroke: 34 }); g.restore(); }
    if (t > f + .22) { const u = (t - f - .22) / .7, k = back(u / .35); if (u < 1.2) { g.save(); g.translate(830, 1060); g.rotate(.1); g.scale(k, k); txt(g, 'TANGIR!', 0, 0, 96, '#fff', { stroke: 28 }); g.restore(); } }
    const z = (T.total - t) / .34; if (z < 1) { const r = Math.max(0, z) * 1300; g.save(); g.fillStyle = '#0c0814'; g.beginPath(); g.rect(0, 0, W, H); g.moveTo(560 + r, 1010); g.arc(560, 1010, r, 0, 2 * Math.PI, true); g.closePath(); g.fill(); g.restore(); } }, 1);
}
/* the swear word is spoken in full, written with stars */
function setup(tl) { T = tl; for (const l of Object.values(T.lines)) for (const w of l.words) if (/^Amına/.test(w.w)) w.w = 'A**** g*yim!'; else if (/^goyim/.test(w.w)) w.w = ''; for (const l of Object.values(T.lines)) l.words = l.words.filter((w, i, a) => { if (w.w) return true; a[i - 1].e = w.e; return false; }); IMG.sanayi = paintShop(); buildShots(); }
function frame(g, t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; let i = S.length - 1; while (i > 0 && t < S[i].a) i--;
  S[i].draw(g, t); if (S[i].cut) whip(g, (t - S[i].a) / .2, i % 2 ? 1 : -1);
  if (t < T.total - .34) subtitles(g, T, t);
}
