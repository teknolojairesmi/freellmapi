/* "1 TL'den Galeriye", day 1: one lira -> lighter -> old helmet. Characters of the Motorcular series, separate story.
   Uses rig.js and fx.js; everything is driven by timeline.json. */
'use strict';
let T, A, S, MONEY;
const L = id => T.lines[id], K = m => T.marks[m];
const wt = (id, w, n = 0) => L(id).words.filter(q => q.w.toLocaleLowerCase('tr').startsWith(w))[n].s;
Object.assign(NAMES, { cemal: ['CEMAL ABİ', '#ff9a3c'], kurye: ['KURYE', '#4fd8e0'] });

/* ---------- cast ---------- */
CAST.cemal = {
  skin: '#d79a70', iris: '#4a3018', brow: '#3a2a22', browW: 2.3, nose: 1.2, h: 0.97, shoulder: 24, belly: 2.2, blush: 1.2,
  face: 'M-12.8,-10 C-14.2,-3 -14.6,5 -13.2,11 C-11,18 -4,21.6 3,21.6 C10,21.6 13.8,17.4 14.6,11 C15.2,6 14.6,3 13.8,-1 C14,-5 13.4,-10 11.8,-14 C7,-24 -8.8,-24 -12.8,-10 Z',
  beard: g => { g.fillStyle = 'rgba(70,55,52,.24)'; g.fill(new Path2D('M-15,3 L-11,4 C-9,10 -5,10 -1,10 L11,10 C13,8 14,6 15.6,3 L15,18 L2,25 L-14,17 Z')); line(g, 'M-5.8,-12.4 C0,-14 6,-14 10,-12.6 M-4,-15.4 C0,-16.6 5,-16.6 8.6,-15.6', .5, 'rgba(110,55,35,.6)');
    g.fillStyle = 'rgba(255,245,225,.4)'; g.beginPath(); g.ellipse(-2, -18, 4.4, 1.7, -.35, 0, 7); g.fill(); },
  stache: g => shape(g, 'M-5,12.4 C-4,7.6 1,6.2 4.8,7.8 C8.4,6.2 12.4,8 13.2,11.8 C10.4,10.6 7.4,11 4.8,10.4 C2,11.2 -1.8,10.8 -5,12.4 Z', '#3a2a22', { dark: '#1a1210', rim: '#8a6a55', off: [.8, -1], line: .6 }),
  hair: g => shape(g, 'M-12.6,2 C-16,-1 -17,-8 -14.8,-13.6 C-13.6,-16.4 -11.4,-17.6 -9.8,-17 C-11,-12 -10.8,-3 -12.6,2 Z', '#3a2a22', { dark: '#1a1210', off: [1.4, -2], rim: '#8a6a55' }),
  torso: g => {
    shape(g, 'M-23,-50 C-15,-56 -6,-58 0,-58 C7,-58 15,-56 22,-50.5 C27,-40 32,-20 27,-3 C18,8 -12,8 -24,1 C-29,-18 -27,-40 -23,-50 Z', '#c23b32', { dark: '#7c1f26', off: [8, -3], rim: '#ff9a84', inside: () => {
      g.strokeStyle = 'rgba(40,10,20,.35)'; g.lineWidth = 2; g.beginPath(); for (let x = -30; x < 34; x += 7.4) { g.moveTo(x, -62); g.lineTo(x + 1.4, 8); } for (let y = -60; y < 10; y += 7.4) { g.moveTo(-32, y); g.lineTo(34, y); } g.stroke(); } });
    shape(g, 'M-8,-59 C-5,-52 0,-48 4,-46 C9,-49 12,-53 12.6,-58.8 C8,-61.6 -3,-61.6 -8,-59 Z', '#d9594c', { off: [2, -2] });
    line(g, 'M-9,-56 L-5,-38 M13,-56 L15,-38', 2.4, '#e9e2d2');
    shape(g, 'M-6,-40 L17,-40 C18,-34 25,-30 27.6,-26 L26,5 C16,8.6 -6,8.4 -17,4.6 L-18,-26 C-12,-30 -7,-34 -6,-40 Z', '#f3ede0', { dark: '#c3b7a8', off: [4, -2], line: .8 });
    // a sausage on a fork, printed on the apron
    line(g, 'M-1,-24 L14,-29', 1.3, '#6d6a72'); shape(g, 'M2,-30 C6,-33.4 14,-35.4 17,-33 C19,-30.6 17,-28 14,-27 C10,-25.6 5,-24 2.4,-25 C0,-26 0,-28.4 2,-30 Z', '#c8502c', { off: [1, -1.2], line: .7 });
    line(g, 'M-8,-12 L19,-13 L18,-2 L-8,-1.4 Z', .7, 'rgba(90,70,60,.8)');
  },
  sleeve: '#c23b32', pants: '#4b4a55', shoe: '#3a2c26', sole: '#1c1512', armW: [15, 13, 10.6],
};
CAST.kurye = {
  skin: '#e2a67c', iris: '#3d2a18', brow: '#1e1614', browW: 1.5, nose: .94, h: .97, shoulder: 19, blush: .6,
  face: 'M-11,-10 C-12,-3 -11.6,3 -10,8.6 C-8,14 -2.8,18.8 2.6,19 C7.4,18.8 10.6,14.4 11.8,9 C12.8,5 13.2,2 12.8,-2 C13,-6 12.6,-9 11,-13 C7,-20 -7.6,-20 -11,-10 Z',
  stache: g => { g.fillStyle = 'rgba(40,28,26,.30)'; g.fill(new Path2D('M-.6,9.4 C1,7.8 8,7.8 9.4,9.2 C7,8.9 2,8.9 -.6,9.4 Z')); },
  hair: g => { shape(g, 'M-11.8,1.6 C-14.6,-4 -15,-12 -12,-17 C-13,-20 -11,-22 -8.6,-21.4 C-6,-26 0,-28 4,-26 C8,-28 13,-25.6 13.6,-22.4 C17,-20.6 16.6,-15.4 13.4,-12 C13,-14 11.6,-14.6 10,-13 C9.4,-15 6.6,-15.4 5,-12.6 C3,-15 -1,-14.6 -2,-12 C-4.6,-13.8 -8,-12.8 -8.8,-10.4 C-10,-7 -10.4,-1 -11.8,1.6 Z', '#241b1e', { dark: '#100b10', off: [2.6, -3], rim: '#75606a' });
    strands(g, ['M-8,-18 C-4,-22 1,-22.6 4,-20.6', 'M4,-23 C8,-24.4 11,-22.6 12,-20', 'M-10,-13 C-8,-16 -4,-17 -1,-15.6'], 'rgba(160,130,145,.5)', .7); },
  torso: g => {
    shape(g, 'M-47,-60 L-17,-60 L-17,-14 L-47,-14 Z', '#ffb52e', { dark: '#b8721a', off: [5, -3], rim: '#ffe08a' }); shape(g, 'M-47,-50 L-17,-50 L-17,-46 L-47,-46 Z', '#fff3d6', { line: 0, shade: 0 }); // delivery box on the back
    shape(g, 'M-18.4,-49 C-12,-55 -6,-57.4 0,-57.4 C6,-57.4 12,-55.4 17,-50 C19,-40 17.6,-20 16.6,2 C8,5 -8,5 -16.4,2 C-18,-20 -21,-40 -18.4,-49 Z', '#17858d', { dark: '#0d4c57', off: [5, -3], rim: '#7fe3e6' });
    shape(g, 'M-6,-58.6 C-4,-52 0,-49.6 4,-48.6 C8,-50 10.6,-53 11,-58 C7,-60.6 -2,-60.6 -6,-58.6 Z', '#11666f', { off: [2, -2] });
    line(g, 'M4.4,-48.6 C5.6,-30 5.4,-14 5,4', 1.1, '#d6eef0'); shape(g, 'M-19.4,-31 L18.4,-31 L18.2,-26 L-19.2,-26 Z', '#e9f7c0', { off: [3, -1], line: .4, dark: '#a9b878' });
    line(g, 'M-12,-55 C-10,-44 -10,-34 -14,-26', 3, '#2a2430');
  },
  sleeve: '#17858d', stripe: '#e9f7c0', pants: '#2c2b38', shoe: '#f0ece2', sole: '#17858d', armW: [11.6, 10, 8.6],
};
let WEAR = 0; // Mehmet with the helmet: 0..1 = how far it has dropped over his eyes
CAST.mehmet.extra = g => { if (WEAR <= 0) return; g.save(); g.translate(1.2, lerp(-34, -5.4, WEAR)); g.rotate(-.05); g.scale(1.06, 1.06); helmet(g); g.restore(); };

/* ---------- props (centimetres) ---------- */
function helmet(g) { // open old helmet, origin in the middle of the shell
  shape(g, 'M-17.4,9 C-21.6,-11 -12,-25 2,-25 C15,-25 21,-13 19,5 C12,2.4 3,2 -2,5 C-5,8.6 -4,14 -6,17 C-11,17 -16,14.4 -17.4,9 Z', '#d8572a', { dark: '#8d2f1c', off: [4, -4], rim: '#ffb08a', inside: () => {
    g.fillStyle = '#f2e6cf'; g.fill(new Path2D('M-7,-26 C-15,-12 -14,4 -11,18 L-5,18 C-8,4 -8,-12 0,-26 Z')); g.fillStyle = 'rgba(40,20,20,.30)'; g.fill(new Path2D('M-22,10 C-10,18 -4,12 -2,6 L-3,20 L-20,20 Z'));
    strands(g, ['M6,-18 l6,5', 'M8,-20 l5,4.4', 'M3,-9 l5,1.4', 'M12,-6 l3,4', 'M-14,-4 l-2,6'], 'rgba(255,240,225,.75)', .7);
    g.fillStyle = '#5b2a1c'; for (const [x, y, r] of [[4, -13, 1.6], [13, -9, 1.1], [-3, 0, 1.2]]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); } } });
  shape(g, 'M4,1.4 C10,-.4 20,1 26,6.4 C20,6.8 10,5.6 4,5 Z', '#2a2530', { off: [1, -1], rim: '#8a8494' }); // peak
  g.save(); g.translate(10, -14); g.rotate(.5); g.fillStyle = '#cfd3da'; g.fillRect(-5, -1.6, 10, 3.2); g.strokeStyle = INK; g.lineWidth = .5; g.strokeRect(-5, -1.6, 10, 3.2); g.restore(); // a strip of tape
  line(g, 'M-9,16 C-6,24 2,26 6,22', 1.3, '#2a2530');
}
function lighter(g, lit, t = 0) { // origin at the bottom edge of the body
  if (lit > 0) { const f = 1 + .12 * Math.sin(t * 31) + .08 * Math.sin(t * 47); g.save(); g.translate(0, -13.4); g.scale(lit, lit * f); const q = g.createRadialGradient(0, -5, 1, 0, -5, 22); q.addColorStop(0, 'rgba(255,190,70,.75)'); q.addColorStop(1, 'rgba(255,160,40,0)'); g.fillStyle = q; g.fillRect(-24, -30, 48, 48);
    g.fillStyle = '#ff8a1f'; g.fill(new Path2D('M0,1 C-4.4,-1.6 -3.4,-6.4 0,-13 C3.4,-6.4 4.4,-1.6 0,1 Z')); g.fillStyle = '#ffe66b'; g.fill(new Path2D('M0,.6 C-2.4,-1.4 -1.8,-4.4 0,-8 C1.8,-4.4 2.4,-1.4 0,.6 Z')); g.restore(); }
  shape(g, 'M-2.6,0 L-2.6,-9.4 L2.6,-9.4 L2.6,0 Q0,1 -2.6,0 Z', '#1fa855', { off: [1.2, -1], rim: '#a8ffc4', line: .7 }); shape(g, 'M-2.4,-9.4 L-2.4,-12.4 L1.2,-12.8 L2.4,-11 L2.4,-9.4 Z', '#cfd3da', { off: [.8, -.8], line: .6 }); line(g, 'M-1.4,-13 a1.5,1.5 0 1 1 .1,0', 1, '#4a4652');
}
function fan(g) { shape(g, 'M2,-13 L22,-11 L21,10 L1,8 Z', '#c69a62', { off: [2, -2], dark: '#8d6637' }); line(g, 'M5,-8 L19,-6.6 M5,-3 L19,-1.6', .6, 'rgba(80,50,20,.5)'); }
const hand0 = hand; let LIT = 0, GLOW = 0, NOW = 0;
hand = function (g, at, ang, kind, skin, flip = 1, s = 1) { // eslint-disable-line no-func-assign
  const own = { lighter: () => { g.translate(5.4, 3); if (GLOW > 0) { g.save(); g.translate(0, -9); g.scale(.11, .11); rays(g, NOW, 0, 0, GLOW); g.restore(); } lighter(g, LIT, NOW); }, helmet: () => { g.translate(17, 9); helmet(g); }, fan: () => { g.rotate(ang); g.translate(4, 0); fan(g); } }[kind];
  if (own) { g.save(); g.translate(at[0] + Math.cos(ang) * (kind === 'lighter' ? 2 : 0), at[1] + Math.sin(ang) * 2); own(); g.restore(); }
  hand0(g, at, ang, own ? 'fist' : kind, skin, flip, s);
};
function bicycle(g, t, roll, wob) { // side view, nose to the right, origin on the ground under the middle
  const wheel = (x, r, w) => { g.save(); g.translate(x, -33); g.rotate(w); g.scale(1, 1); g.strokeStyle = INK; g.lineWidth = 6; g.beginPath(); g.ellipse(0, 0, 32, 32, 0, 0, 7); g.stroke(); g.strokeStyle = '#3b3842'; g.lineWidth = 3.6; g.stroke(); g.strokeStyle = '#c9ced8'; g.lineWidth = 1.6; g.beginPath(); g.arc(0, 0, 28.4, 0, 7); g.stroke(); g.lineWidth = .6; g.beginPath(); for (let i = 0; i < 14; i++) { const a = r + i * Math.PI / 7; g.moveTo(0, 0); g.lineTo(Math.cos(a) * 28, Math.sin(a) * 28); } g.stroke(); g.fillStyle = '#8d929d'; g.beginPath(); g.arc(0, 0, 3.4, 0, 7); g.fill(); g.restore(); };
  const tube = (d, w, c) => { line(g, d, w + 1.8, INK); line(g, d, w, c); };
  wheel(-52, roll, 0); g.save(); g.translate(wob * 3, 0); wheel(52, roll, 0); g.restore();
  const c = '#2f7ad0'; tube('M-52,-33 L-10,-31 L-20,-78 L-52,-33 M-20,-74 L32,-78 L-10,-31', 4.4, c); tube('M52,-33 L34,-88', 4, c); line(g, 'M-20,-74 L-23,-88', 3, '#8d929d');
  shape(g, 'M-38,-90 C-32,-95 -18,-93 -9,-90 C-12,-86 -30,-85 -37,-86 Z', '#2a2530', { off: [1, -1] }); tube('M34,-88 L32,-97 L44,-100 C52,-100 52,-92 46,-90', 2.8, '#2a2530');
  g.fillStyle = '#8d929d'; g.beginPath(); g.arc(-10, -31, 8, 0, 7); g.fill(); g.strokeStyle = INK; g.lineWidth = 1; g.stroke(); line(g, 'M-52,-29 L-10,-23 M-52,-36 L-10,-39', 1, '#3b3842'); tube(`M-10,-31 L${-10 + Math.cos(roll) * 16},${-31 + Math.sin(roll) * 16}`, 2.4, '#8d929d');
  line(g, `M44,-92 C64,-84 ${60 + Math.sin(t * 6) * 6},-60 ${70 + Math.sin(t * 6) * 8},-50`, 1.3, '#17151a'); // the loose brake cable gives the problem away
  shape(g, 'M-90,-68 L-42,-68 L-42,-64 L-90,-64 Z', '#c9ced8', { shade: 0, line: .7 });
}
function mangal(g, t, fire) { // on legs, origin on the ground
  line(g, 'M-34,-64 L-46,0 M34,-64 L46,0 M-42,-22 L42,-22', 5, INK); line(g, 'M-34,-64 L-46,0 M34,-64 L46,0 M-42,-22 L42,-22', 3.2, '#5b5762');
  if (fire > 0) for (let i = 0; i < 9; i++) { const x = -38 + i * 9.5, h = (26 + 16 * Math.sin(t * 13 + i * 2.1) + 8 * Math.sin(t * 23 + i)) * fire; for (const [k, c] of [[1, '#ff7a1c'], [.6, '#ffd84a']]) { g.fillStyle = c; g.globalAlpha = .92; g.beginPath(); g.moveTo(x - 8 * k, -84); g.quadraticCurveTo(x - 7 * k, -84 - h * k * .6, x + Math.sin(t * 9 + i) * 3, -84 - h * k * 1.3); g.quadraticCurveTo(x + 7 * k, -84 - h * k * .6, x + 8 * k, -84); g.fill(); } g.globalAlpha = 1; }
  shape(g, 'M-52,-86 L52,-86 L44,-60 L-44,-60 Z', '#2d2a33', { off: [3, -4], rim: '#8a8494' }); for (const x of [-28, 0, 28]) { g.fillStyle = fire ? '#ff8a2a' : '#15131a'; g.beginPath(); g.ellipse(x, -72, 6, 2.6, 0, 0, 7); g.fill(); }
  line(g, 'M-58,-88 L58,-88', 3.4, INK); line(g, 'M-58,-88 L58,-88', 1.8, '#c9ced8');
  const raw = fire > .5 ? '#a8492a' : '#e79a90'; for (let i = 0; i < 4; i++) { const x = -39 + i * 26; shape(g, `M${x - 11},-91 C${x - 12},-96 ${x + 11},-97 ${x + 12},-92.4 C${x + 12},-89.4 ${x - 10},-88.4 ${x - 11},-91 Z`, raw, { off: [1, -1.4], line: .8 }); }
}

/* ---------- acting ---------- */
const HASH = { huseyin: 1, mehmet: 2, cemal: 3, kurye: 4 };
function keys(t, list, d = 0.3) { // [[time,[x,y],kind,angle,extra],...] -> eased arm target
  let i = 0; while (i + 1 < list.length && t >= list[i + 1][0]) i++;
  const c = list[i], p = list[Math.max(0, i - 1)], u = i ? back(clamp((t - c[0]) / d)) : 1, e = i ? ease((t - c[0]) / d) : 1;
  const o = { h: [lerp(p[1][0], c[1][0], u), lerp(p[1][1], c[1][1], u)], k: e > .35 ? c[2] : p[2], front: 1, ...(c[4] || {}) };
  if (c[3] !== undefined && p[3] !== undefined) o.a = lerp(p[3], c[3], e); else if (c[3] !== undefined && e > .35) o.a = c[3];
  return o;
}
function act(name, t, o = {}) {
  const s = HASH[name], f = { ...(o.face || {}) }; let env = 0;
  for (const q of Object.values(T.lines)) if (q.who === name && t >= q.s && t < q.e) { const m = q.mouth[Math.min(q.mouth.length - 1, Math.floor((t - q.s) * T.fps))]; f.open = Math.min(1.15, m[0] * (o.loud || 1)); f.wide = m[1]; f.round = m[2]; env = m[0]; if (m[0] > .05) f.smile = (f.smile || 0) * .7; }
  const slot = Math.floor((t + s * .9) / 2.6), bt = (slot + .25 + rnd(slot * 7 + s) * .6) * 2.6 - s * .9, du = Math.abs(t - bt); if (!o.stare) f.blink = du < .09 ? 1 - ease(du / .09) * .9 : 0;
  f.gx = (f.gx || 0) + noise(t * .6, s) * .2; f.gy = (f.gy || 0) + noise(t * .5, s + 9) * .1; f.browL = (f.browL || 0) + env * .35; f.browR = (f.browR || 0) + env * .3;
  const w = Math.sin(t * 2.1 + s * 2);
  return { ...o, breath: w * .8, tilt: (o.tilt || 0) + noise(t * .9, s + 20) * .035 + env * .03, nod: -env + noise(t * 1.4, s + 5) * .4, hx: (o.hx || 0) + noise(t * .8, s + 30) * .7, lean: (o.lean || 0) + noise(t * .5, s + 40) * .012,
    near: o.near || { h: [-25 + w * .4, 7], k: 'relax' }, far: o.far || { h: [28 + w * .4, 7], k: 'relax' }, face: f };
}
function put(g, name, x, y, s, flip, pose) { g.save(); g.translate(x, y); g.scale(s * flip, s); figure(g, name, pose); g.restore(); }

/* ---------- places ---------- */
function paintPark() { // picnic lawn, drawn once
  const c = mk(BW, BH), g = c.getContext('2d'); let q = g.createLinearGradient(0, 0, 0, 1250); q.addColorStop(0, '#5da7dc'); q.addColorStop(.75, '#cfe6ea'); q.addColorStop(1, '#ffe9c4'); g.fillStyle = q; g.fillRect(0, 0, BW, BH);
  const blob = (x, y, r, col, seed, n = 26) => { for (let i = 0; i < n; i++) { const a = rnd(i + seed) * 6.283, d = Math.sqrt(rnd(i * 3 + seed)) * r, k = r * (.24 + rnd(i * 5 + seed) * .22), px = x + Math.cos(a) * d, py = y + Math.sin(a) * d * .8; const up = clamp((y + r * .5 - py) / (r * 1.5)); g.fillStyle = mix(dark(col, .42), light(col, .28), up); g.beginPath(); g.arc(px, py, k, 0, 7); g.fill(); } };
  g.fillStyle = 'rgba(255,255,255,.85)'; for (const [x, y, s] of [[260, 330, 1.2], [930, 210, 1.5], [720, 560, .9]]) for (const [a, b, r] of [[-70, 0, 44], [-14, -26, 62], [54, -6, 52], [104, 8, 32]]) { g.beginPath(); g.arc(x + a * s, y + b * s, r * s, 0, 7); g.fill(); }
  for (let i = 0; i < 9; i++) { const h = 210 + rnd(i + 2) * 300, x = -30 + i * 152, col = ['#b9b6bd', '#c9b3a2', '#a9b7c2'][i % 3]; g.fillStyle = col; g.fillRect(x, 1230 - h, 138, h); g.fillStyle = dark(col, .2); g.fillRect(x + 108, 1230 - h, 30, h); for (let r = 0; r < h / 52 - 1; r++) for (let k = 0; k < 3; k++) { g.fillStyle = rnd(i * 31 + r * 7 + k) > .7 ? '#ffe6ae' : '#74879a'; g.fillRect(x + 14 + k * 31, 1250 - h + r * 52, 18, 28); } }
  for (let i = 0; i < 9; i++) blob(i * 165 - 10, 1180 - rnd(i + 60) * 60, 112, '#5f9a4a', i * 40, 20);
  for (const [x, y, r, w] of [[110, 830, 250, 46], [1190, 900, 230, 42]]) { g.fillStyle = '#5b3d28'; g.beginPath(); g.moveTo(x - w * .5, y); g.lineTo(x + w * .5, y); g.quadraticCurveTo(x + w * .5, 1330, x + w * 1.1, 1420); g.lineTo(x - w * 1.1, 1420); g.quadraticCurveTo(x - w * .5, 1330, x - w * .5, y); g.fill(); g.fillStyle = 'rgba(255,200,130,.22)'; g.fillRect(x - w * .4, y, 10, 520); blob(x, y, r, '#4f9a3f', x, 70); }
  q = g.createLinearGradient(0, 1260, 0, BH); q.addColorStop(0, '#9cc75a'); q.addColorStop(.35, '#74ad45'); q.addColorStop(1, '#3f7a34'); g.fillStyle = q; g.beginPath(); g.moveTo(0, 1290); g.quadraticCurveTo(BW / 2, 1225, BW, 1290); g.lineTo(BW, BH); g.lineTo(0, BH); g.fill();
  g.fillStyle = '#dcc79c'; g.beginPath(); g.moveTo(560, 1262); g.bezierCurveTo(700, 1400, 260, 1440, -20, 1560); g.lineTo(-20, 1700); g.bezierCurveTo(420, 1500, 860, 1440, 640, 1262); g.fill();
  // blanket with plates
  g.save(); g.translate(1010, 1500); g.transform(1, 0, -.5, .42, 0, 0); g.fillStyle = '#d8342a'; g.fillRect(-170, -120, 340, 240); g.fillStyle = 'rgba(255,255,255,.75)'; for (let i = 0; i < 6; i++) for (let j = 0; j < 4; j++) if ((i + j) % 2) g.fillRect(-170 + i * 57, -120 + j * 60, 57, 60); g.restore(); for (const [x, y] of [[940, 1495], [1040, 1480], [1090, 1520]]) { g.fillStyle = '#c9c3bb'; g.beginPath(); g.ellipse(x, y + 5, 36, 14, 0, 0, 7); g.fill(); g.fillStyle = '#fbf8f0'; g.beginPath(); g.ellipse(x, y, 36, 14, 0, 0, 7); g.fill(); }
  for (let i = 0; i < 900; i++) { const y = 1300 + Math.pow(rnd(i), .8) * 1000, k = (y - 1200) / 700, x = rnd(i + 2000) * BW; g.strokeStyle = rnd(i + 5) > .5 ? 'rgba(190,225,110,.45)' : 'rgba(30,80,35,.35)'; g.lineWidth = 2 + k * 2; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd(i + 9) - .5) * 14 * k, y - 16 * k - 6); g.stroke(); }
  for (let i = 0; i < 46; i++) { const y = 1330 + rnd(i + 70) * 900, k = (y - 1100) / 700; g.fillStyle = ['#fff', '#ffd34d', '#ff9ec4'][i % 3]; g.beginPath(); g.arc(rnd(i + 90) * BW, y, 5 * k + 2, 0, 7); g.fill(); }
  q = g.createLinearGradient(0, 0, BW, BH); q.addColorStop(0, 'rgba(255,220,140,.26)'); q.addColorStop(.6, 'rgba(255,220,140,0)'); g.fillStyle = q; g.fillRect(0, 0, BW, BH); return c;
}
function cu(g, t, bg, who, x, cam, flip, pose, o = {}) { scene(g, bg, cam, { t, blur: o.blur ?? (bg === 'park' ? 10 : 11), light: LIGHT.gun, shake: o.shake, people: l => { o.behind && o.behind(l); put(l, who, x, o.y || 2160, o.s || 8.2, flip, pose); o.infront && o.infront(l); } }); }
function alley(g, t, cam, list, o = {}) {
  const f = A.mahalle.foot[1] * BH, s = (A.mahalle.foot[1] - A.mahalle.top[1]) * BH / 178;
  scene(g, 'mahalle', cam, { t, light: LIGHT.gun, blur: 5, shake: o.shake, people: l => { for (const c of list) shadow(l, c.x * BW + 40, f, 190); for (const c of list) put(l, c.n, c.x * BW, f, s, c.flip, c.pose); } });
}
const FY = 1850, FS = 5.3;
function park(g, t, cam, list, o = {}) { // list items: {n, x, y, flip, pose} or {draw, x, y, w}
  scene(g, 'park', cam, { t, light: LIGHT.gun, blur: 3, shake: o.shake, people: l => { for (const c of list) shadow(l, c.x + 20, c.y || FY, c.w || 150); for (const c of list) { if (c.n) put(l, c.n, c.x, c.y || FY, c.s || FS, c.flip, c.pose); else { l.save(); l.translate(c.x, c.y || FY); l.scale((c.flip || 1) * FS, FS); c.draw(l); l.restore(); } } } });
}
const grill = (t, fire = 0) => ({ x: 700, y: FY + 70, w: 260, draw: l => mangal(l, t, fire) });
function rays(g, t, x, y, a) { g.save(); g.translate(x, y); g.rotate(t * .5); g.globalAlpha = a; for (let i = 0; i < 14; i++) { g.rotate(Math.PI / 7); const q = g.createLinearGradient(0, 0, 0, -520); q.addColorStop(0, 'rgba(255,232,120,.85)'); q.addColorStop(1, 'rgba(255,232,120,0)'); g.fillStyle = q; g.beginPath(); g.moveTo(-8, 0); g.lineTo(-62, -520); g.lineTo(62, -520); g.lineTo(8, 0); g.fill(); } g.restore(); }
function sticker(g, u, x, y, size, s, col, o = {}) { if (u < 0) return; const k = back(u / .28); g.save(); g.translate(x, y); g.rotate(o.r ?? -.05); g.scale(k, k); txt(g, s, 0, 0, size, col, { stroke: size * .34, sc: o.sc }); if (o.sc) txt(g, s, 0, 0, size, col, { stroke: size * .12 }); g.restore(); }

/* ---------- shots ---------- */
const SCOLD = (t, id, o = {}) => act('huseyin', t, { lean: .05, loud: 1.2, near: { h: [-20, 0], k: 'fist' }, far: keys(t, [[0, [30, -30], 'open', -.6], [L(id).s + .1, [38, -48], 'open', -.9], [(L(id).s + L(id).e) / 2, [41, -42], 'point', -.3]]), ...o, face: { angry: .85, smile: -.3, browL: -.2, browR: .3, eye: 1, ...(o.face || {}) } });
function buildShots() {
  S = []; const add = (a, draw, o = {}) => S.push({ a, draw, ...o });
  const HC = { x: .52, y: .39, z: 2.12 }, MC = { x: .47, y: .405, z: 2.12 }, call = wt('h1', 'mehmet') - .06, gal = wt('h1', 'galeri'), one = L('h1').s;
  // the bet
  add(0, (g, t, u) => { cu(g, t, 'mahalle', 'huseyin', 690, { x: .53, y: .455, z: 1.72 + u * .05 }, -1, act('huseyin', t, { loud: 1.2, lean: .03, face: { smile: .9, browL: .6, browR: .8, eye: 1.12, gx: .2 }, near: { h: [-22, -2], k: 'fist' }, far: keys(t, [[-1, [36, -46], 'point', -1.35], [wt('h1', 'motor'), [40, -52], 'open', -.9], [wt('h1', 'aça'), [34, -56], 'fist', -1.4]]) }), { y: 2330 }); vignette(g, .35);
    const k = back((t + .12) / .3); g.save(); g.translate(235, 455); g.scale(k, k); coin(g, 0, 0, 122, Math.max(0, .9 - t) * 9); g.restore(); sticker(g, t + .1, 235, 640, 104, '1 TL', '#ffd34d', { r: -.04 });
    const v = (t - gal + .12) / .3, a = ease((t - gal + .35) / .25); if (a > 0) { g.save(); g.strokeStyle = '#120c14'; g.lineCap = 'round'; g.lineJoin = 'round'; for (const [w, c2] of [[40, '#120c14'], [22, '#fff']]) { g.lineWidth = w; g.strokeStyle = c2; const e = 392 + 150 * a; g.beginPath(); g.moveTo(392, 455); g.lineTo(e, 455); g.moveTo(e - 42, 412); g.lineTo(e, 455); g.lineTo(e - 42, 498); g.stroke(); } g.restore(); }
    if (v > 0) { const q = back(v); g.save(); g.translate(790, 455); g.scale(q, q); g.beginPath(); g.arc(0, 0, 200, 0, 7); g.lineWidth = 34; g.strokeStyle = '#120c14'; g.stroke(); g.lineWidth = 18; g.strokeStyle = '#ffb52e'; g.stroke(); g.clip(); g.drawImage(IMG.poster, -235, -430, 470, 836); g.restore(); sticker(g, t - gal, 790, 690, 92, 'GALERİ!', '#fff', { r: -.04 }); } });
  add(call, (g, t, u) => alley(g, t, { x: .48, y: .63, z: 1.42 + u * .06 }, [{ n: 'huseyin', x: .66, flip: -1, pose: act('huseyin', t, { loud: 1.2, face: { smile: .4, browL: .5, browR: .5 }, far: keys(t, [[0, [28, -8], 'relax', 0], [call + .15, [42, -36], 'open', -.1]]) }) }, { n: 'mehmet', x: .30, flip: 1, pose: act('mehmet', t, { tilt: -.04, face: { smile: .9, gx: -.4, gy: -.4, browL: .9, browR: .9 }, near: { h: [-8, -8], k: 'fist' }, far: { h: [8, -10], k: 'fist', front: 1 } }) }]));
  const cak = wt('m1', 'çakmak'); // proud of the lighter
  add(L('m1').s - .06, (g, t, u) => { LIT = clamp((t - cak - .1) / .12); GLOW = .8 * LIT; cu(g, t, 'mahalle', 'mehmet', 600, { ...MC, z: 2.0 + u * .06 }, 1, act('mehmet', t, { tilt: -.05, face: { smile: 1.1, browL: 1, browR: .9, eye: 1.12, gx: .4 }, far: keys(t, [[0, [22, -20], 'lighter', 0], [cak - .2, [23, -46], 'lighter', -1.1, { e: [33, -24] }]]) })); LIT = GLOW = 0; });
  const ogl = Math.max(wt('h2', 'oğlum') - .05, L('h2').s + .45);
  add(L('h2').s - .05, (g, t, u) => { cu(g, t, 'mahalle', 'huseyin', 690, { x: .52, y: .375, z: 2.5 + .3 * back(u / .2) }, -1, act('huseyin', t, { loud: 1.4, stare: 1, face: { eye: 1.42, browL: 1.3, browR: 1.3, smile: -.4 } }), { shake: 16 }); speedLines(g, t, .8); }, { tr: 'flash' });
  add(ogl, (g, t, u) => { cu(g, t, 'mahalle', 'huseyin', 690, { ...HC, z: 2.05 + u * .06 }, -1, SCOLD(t, 'h2', { loud: 1.3, face: { angry: 1 } }), { shake: 7 }); });
  // the barbecue
  const mw = wt('c1', 'mangal') - .06, sweat = t => act('cemal', t, { loud: 1.15, lean: .04, face: { sad: .7, eye: 1.2, browL: .7, browR: .7, sweat: 1, gx: .4 }, near: { h: [-8, -20], k: 'open', a: -.3 }, far: keys(t, [[0, [34, -44], 'open', -1], [wt('c1', 'aç'), [22, -26], 'open', 2.4]]) });
  add(K('park') - .05, (g, t, u) => { const fl = Math.sin(t * 17) * 7; park(g, t, { x: .49, y: .58, z: 1.14 + u * .05 }, [{ n: 'cemal', x: 860, y: FY - 30, flip: -1, pose: act('cemal', t, { loud: 1.2, lean: .06, face: { sad: .4, eye: 1.15, browL: .7, browR: .7, sweat: 1 }, near: t > L('c1').s - .1 ? { h: [-30, -84 + fl], k: 'open', a: -1.9 } : { h: [-26, 2], k: 'fist' }, far: { h: [34, -22 + fl], k: 'fan', a: .35, front: 1 } }) }, grill(t), { n: 'huseyin', x: 250, y: FY + 110, flip: 1, pose: act('huseyin', t, { face: { gx: .6, browL: .5, browR: .5 } }) }]); }, { tr: 'whip', dir: 1 });
  add(mw, (g, t, u) => cu(g, t, 'park', 'cemal', 690, { ...HC, z: 2.0 + u * .05 }, -1, sweat(t), { y: 2190 }));
  const oz = wt('h3', 'özel') - .15;
  add(L('h3').s - .06, (g, t, u) => { GLOW = clamp((t - oz) / .3); cu(g, t, 'park', 'huseyin', 590, { x: .46, y: .39, z: 2.02 + u * .05 }, 1, act('huseyin', t, { tilt: -.04, face: { smile: .9, browL: .1, browR: 1.1, eye: .86, gx: .5 }, far: keys(t, [[0, [24, -18], 'lighter', 0], [wt('h3', 'ama'), [23, -46], 'lighter', -1.1, { e: [33, -24] }]]) })); GLOW = 0; if (t > oz) for (let i = 0; i < 7; i++) { const q = (t * 1.4 + rnd(i)) % 1, x = 800 + (rnd(i + 3) - .5) * 460, y = 960 + (rnd(i + 8) - .5) * 460, r = 30 * Math.sin(q * Math.PI); g.fillStyle = '#fff7c4'; g.beginPath(); for (let j = 0; j < 8; j++) { const a = j * Math.PI / 4, k = j % 2 ? r * .22 : r; g.lineTo(x + Math.cos(a) * k, y + Math.sin(a) * k); } g.fill(); } });
  add(L('m2').s - .06, (g, t, u) => { cu(g, t, 'park', 'mehmet', 600, { ...MC, z: 2.05 + u * .06 }, 1, act('mehmet', t, { loud: 1.15, tilt: .05, face: { smile: .9, browL: 1, browR: 1, eye: 1.15, gx: .5 }, far: keys(t, [[0, [28, -30], 'open', -.6], [wt('m2', 'biy') - .1, [30, -54], 'point', -1.45]]) })); sticker(g, t - wt('m2', 'biy') + .05, 760, 400, 150, '1 TL!', '#ffd34d', { r: .08 }); });
  add(L('h4').s - .06, (g, t, u) => { cu(g, t, 'park', 'huseyin', 690, { ...HC, z: 2.2 + .2 * back(u / .2) }, -1, SCOLD(t, 'h4', { loud: 1.35, face: { angry: 1 } }), { shake: 12 }); speedLines(g, t, .5); }, { tr: 'flash' });
  const ver = wt('c2', 'ver');
  add(L('c2').s - .06, (g, t, u) => park(g, t, { x: .49, y: .58, z: 1.2 + u * .05 }, [{ n: 'cemal', x: 890, y: FY - 30, flip: -1, pose: act('cemal', t, { loud: 1.2, lean: .08, face: { angry: .2, eye: 1.15, browL: .6, browR: .6, sweat: 1 }, near: keys(t, [[0, [-26, 0], 'relax', 1.4, { front: 0 }], [ver - .05, [6, -34], 'open', 0, { front: 0 }]]), far: keys(t, [[0, [24, -10], 'helmet', 0], [L('c2').s + .05, [36, -44], 'helmet', -.2]]) }) }, grill(t), { n: 'huseyin', x: 330, y: FY + 40, flip: 1, pose: act('huseyin', t, { face: { smile: .8, eye: 1.1, browL: .7, browR: .7, gx: .5 }, far: { h: [30, -30], k: 'lighter', a: -.3, front: 1 } }) }]));
  // the swap
  add(K('takas') - .04, (g, t, u) => {
    const im = blurred('park', 14); g.drawImage(im, -200, -300, 1480, 2631); g.fillStyle = 'rgba(16,10,30,.35)'; g.fillRect(0, 0, W, H); rays(g, t, W / 2, 940, .75); const m = ease((u - .22) / .4), pk = 1 + .25 * Math.sin(m * Math.PI);
    const at = (x, y, s, r, fn) => { g.save(); g.translate(x, y); g.rotate(r); g.scale(s, s); fn(); g.restore(); };
    at(lerp(240, 850, m), 960 - Math.sin(m * Math.PI) * 230, 23 * back(u / .2) * pk, .1 + m * 6.283, () => { g.translate(0, 7); lighter(g, 1, t); }); at(lerp(820, 330, m), 960 + Math.sin(m * Math.PI) * 230, 11.5 * back(u / .2) * pk, -.05 - m * 6.283, () => helmet(g));
    sticker(g, u - .1, W / 2, 590, 190, 'TAKAS!', '#ffd34d', { r: -.06 }); if (u > .62) sticker(g, u - .62, 330, 1270, 104, '150 TL', '#5cf08a', { r: -.04 }); if (u > .62) confetti(g, t, K('takas') + .6); }, { tr: 'flash' });
  // pride
  add(L('h5').s - .05, (g, t, u) => park(g, t, { x: .47, y: .57, z: 1.2 + u * .04 }, [{ n: 'cemal', x: 1110, y: FY - 60, s: FS * .95, flip: -1, pose: act('cemal', t, { face: { smile: 1, browL: .5, browR: .5 }, near: { h: [-24, -80], k: 'open', a: -1.7 } }) }, { ...grill(t, 1), x: 1010 }, { n: 'mehmet', x: 270, y: FY + 20, flip: 1, pose: act('mehmet', t, { face: { smile: .8, gy: .5, gx: .5, eye: 1.1 }, near: { h: [2, -26], k: 'open', a: -.6 }, far: { h: [22, -30], k: 'helmet', a: -.2, front: 1 } }) }, { n: 'huseyin', x: 670, y: FY + 40, flip: -1, pose: act('huseyin', t, { loud: 1.2, lean: -.03, face: { smile: 1, browL: .6, browR: .9, eye: 1.05 }, near: { h: [-20, -2], k: 'fist' }, far: keys(t, [[0, [30, -40], 'open', -.7], [wt('h5', 'bir'), [31, -58], 'point', -1.4], [wt('h5', 'yüz'), [38, -52], 'open', -1]]) }) }]));
  const isk = wt('m3', 'ışık') - .1; // lights out
  add(L('m3').s - .22, (g, t, u) => { WEAR = u < .3 ? Math.pow(u / .3, 2) : 1 - .06 * Math.max(0, Math.sin((u - .3) * 14)) * Math.max(0, 1 - (u - .3) * 2.5); const gr = Math.sin(t * 6) * 4; cu(g, t, 'park', 'mehmet', 610, { x: .47, y: .40, z: 1.98 + u * .06 }, 1, act('mehmet', t, { tilt: Math.sin(t * 5) * .07, face: { smile: -.1, cheek: .2 }, near: keys(t, [[0, [-26, 0], 'relax', 1.4], [isk, [-14, -44 + gr], 'open', -1]]), far: keys(t, [[0, [24, 0], 'relax', 1.2], [isk, [42, -46 - gr], 'open', -.3]]) })); WEAR = 0; });
  // the next offer
  const ama = L('k2').s - .08;
  add(K('kurye') - .05, (g, t, u) => { const w = clamp(u / .75), x = lerp(1560, 975, easeOut(w)); WEAR = 1; park(g, t, { x: .5, y: .58, z: 1.13 + u * .03 }, [{ n: 'mehmet', x: 190, y: FY - 10, flip: 1, pose: act('mehmet', t, { tilt: Math.sin(t * 4) * .08, near: { h: [-26, -40], k: 'open', a: -1.8 }, far: { h: [36, -44 + Math.sin(t * 6) * 4], k: 'open', a: -.4, front: 1 } }) }, { n: 'huseyin', x: 400, y: FY + 30, flip: 1, pose: act('huseyin', t, { face: { gx: .7, eye: 1.15, browL: .7, browR: .7, smile: .3 } }) },
      { n: 'kurye', x: x + 60, y: FY - 10, flip: -1, pose: act('kurye', t, { walk: w < 1 ? t * 1.7 : undefined, loud: 1.2, lean: .05, face: { smile: 1, browL: .8, browR: .8, eye: 1.12 }, near: { h: [18, -14], k: 'fist' }, far: keys(t, [[0, [30, -12], 'fist', 0], [L('k1').s + .1, [42, -48], 'point', -.2], [wt('k1', 'bisik'), [34, -30], 'open', .5]]) }) }, { x: x, y: FY + 70, w: 330, flip: -1, draw: l => bicycle(l, t, -x / 170, noise(t * 14, 4) * (1 - w * .7)) }]); WEAR = 0; }, { tr: 'whip', dir: -1 });
  add(ama, (g, t, u) => cu(g, t, 'park', 'kurye', 690, { ...HC, z: 2.0 + u * .07 }, -1, act('kurye', t, { tilt: .07, hx: -1, face: { sad: .8, smile: .5, browL: .7, browR: .5, gx: t > wt('k2', 'sorunu') ? -.9 : -.3, gy: .1, sweat: clamp(u * 3) }, near: { h: [-20, 0], k: 'relax' }, far: keys(t, [[0, [30, -30], 'open', -.5], [ama + .2, [27, -50], 'open', -1.5]]) }), { y: 2150 }));
  const last = (g, t, u) => cu(g, t, 'park', 'huseyin', 590, { x: .46, y: .385, z: 2.15 + .35 * ease(u / 1.1) }, 1, act('huseyin', t, { tilt: .05, face: { eye: .95, browL: -.2, browR: 1.3, smile: -.5, gx: .6 }, near: { h: [-22, 2], k: 'fist' }, far: { h: [28, 0], k: 'relax', front: 1 } }));
  add(L('h6').s - .1, last);
  add(K('freeze'), (g, t, u) => { const f = K('freeze') - .02; last(g, f, f - L('h6').s + .1); const C = add.f ||= mk(W, H), c = C.getContext('2d'); c.drawImage(g.canvas, 0, 0); const z = 1 + .12 * back(u / .22); g.save(); g.translate(W / 2, H * .45); g.scale(z, z); g.rotate(-.03 * ease(u / .2)); g.translate(-W / 2, -H * .45); g.filter = 'grayscale(1) contrast(1.15)'; g.drawImage(C, 0, 0); g.restore(); vignette(g, .6); flash(g, u / .18); });
  add(K('end'), (g, t, u) => { scene(g, 'park', { x: .5, y: .56, z: 1.15 + u * .03 }, { t, blur: 14 }); g.fillStyle = 'rgba(14,8,26,.55)'; g.fillRect(0, 0, W, H);
    const pop = (a, x, y, fn) => { if (u < a) return; const k = back((u - a) / .28); g.save(); g.translate(x, y); g.scale(k, k); fn(); g.restore(); };
    WEAR = 1; put(g, 'mehmet', 270, 2350, 5.6, 1, act('mehmet', t, { face: { smile: 1 }, far: { h: [30, -66 + Math.sin(t * 7) * 3], k: 'open', a: -1.4 + Math.sin(t * 7) * .25, front: 1 } })); WEAR = 0; put(g, 'huseyin', 830, 2380, 5.7, -1, act('huseyin', t, { face: { smile: .9, browL: .3, browR: .5 }, far: { h: [30, -52], k: 'thumb', a: -.1, front: 1 } }));
    pop(0, W / 2, 330, () => { g.rotate(-.03); txt(g, 'SEN OLSAN', 0, -66, 104, '#fff', { stroke: 34 }); txt(g, 'TAKAS EDER MİYDİN?', 0, 62, 86, '#ffd34d', { stroke: 32 }); });
    pop(.15, W / 2, 610, () => { g.save(); g.translate(-250, 30); g.scale(5.4, 5.4); helmet(g); g.restore(); g.save(); g.translate(240, 120); g.scale(2.1, 2.1); bicycle(g, t, 0, 0); g.restore(); txt(g, '→', -60, 20, 130, '#fff', { stroke: 26 }); });
    pop(.4, W / 2, 940, () => { const b = 1 + .025 * Math.sin(u * 7); g.scale(b, b); pill(g, -470, -145, 940, 290, 48, '#e02a20'); g.lineWidth = 9; g.strokeStyle = '#fff'; g.stroke(); txt(g, '2. gün için', 0, -82, 62, '#ffe08a', { stroke: 0 }); txt(g, 'beğenmeyi ve takip', 0, 0, 74, '#fff', { stroke: 0 }); txt(g, 'etmeyi unutma.', 0, 82, 74, '#fff', { stroke: 0 }); }); }, { tr: 'flash' });
  S.sort((a, b) => a.a - b.a);
}
function confetti(g, t, a, n = 80) { const u = t - a; if (u < 0) return; for (let i = 0; i < n; i++) { const an = rnd(i) * 6.283, v = 500 + rnd(i + 5) * 900, x = 330 + Math.cos(an) * v * u, y = 960 + Math.sin(an) * v * u + 900 * u * u; g.save(); g.translate(x, y); g.rotate(u * 9 * (rnd(i + 2) - .5) + i); g.scale(1, Math.cos(u * 9 + i)); g.fillStyle = ['#ffb52e', '#ff4438', '#7be06a', '#6fc3ff', '#ff9ec4'][i % 5]; g.fillRect(-11, -18, 22, 36); g.restore(); } }
function setup(timeline, anchors) {
  T = timeline; A = anchors; IMG.park = paintPark(); buildShots(); const red = '#d9271c', green = '#1f9d4a', cak = wt('m1', 'çakmak'), got = K('takas') + .62;
  MONEY = { label: 'SERMAYE', in: wt('h1', 'mehmet') - .1, out: K('freeze'), cash: [[wt('h1', 'mehmet') - .1, 1], [cak + .35, 0], [got + .3, 150]], pulse: [wt('h5', 'yüz')],
    tags: [{ a: cak - .05, b: K('park') - .1, row: 0, text: '−1 TL', sub: 'HARCANDI', col: red }, { a: cak + .15, b: K('park') - .1, row: 1, text: '+1 ÇAKMAK', sub: 'ALINDI', col: green }, { a: got + .3, b: L('h5').e, row: 0, text: '+150 TL', sub: 'ESKİ KASK', col: green, blink: 1 }] };
}
function frame(g, t) {
  NOW = t; let i = S.length - 1; while (i > 0 && t < S[i].a) i--;
  const s = S[i], u = t - s.a; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.filter = 'none';
  s.draw(g, t, u); if (s.tr === 'whip') whip(g, u / .25, s.dir); if (s.tr === 'flash') flash(g, u / .13);
  if (t < K('end')) { g.save(); g.shadowColor = 'rgba(0,0,0,.75)'; g.shadowBlur = 14; txt(g, '1 TL’DEN GALERİYE', W / 2 - 88, 118, 46, '#fff', { stroke: 0, w: 800 }); g.restore(); pill(g, W / 2 + 172, 86, 176, 62, 18, '#e02a20'); txt(g, 'GÜN 1', W / 2 + 260, 119, 42, '#fff', { stroke: 0 }); hud(g, MONEY, t); }
  subtitles(g, T, t);
}
