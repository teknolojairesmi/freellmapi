/* 2D cut-out characters of "Hüseyin ve Mehmet" drawn on canvas (cel shading, IK arms, visemes).
   Units are centimetres; origin = between the feet, y grows downwards; characters face right. */
'use strict';
const INK = '#1d1418';
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const ease = t => { t = clamp(t); return t * t * (3 - 2 * t); };
const easeOut = t => 1 - Math.pow(1 - clamp(t), 3);
const back = t => { t = clamp(t); const c = 1.9; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };

function mix(c1, c2, t) {
  const p = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
  const a = p(c1), b = p(c2);
  return '#' + a.map((v, i) => Math.round(lerp(v, b[i], t)).toString(16).padStart(2, '0')).join('');
}
const dark = (c, t = 0.34) => mix(c, '#1a1030', t);
const light = (c, t = 0.25) => mix(c, '#fff4dc', t);

/* filled shape with a cel shadow on the side away from the light, thin rim light and ink line */
function shape(g, d, color, o = {}) {
  const p = typeof d === 'string' ? new Path2D(d) : d;
  g.save(); g.clip(p);
  g.fillStyle = color; g.fill(p);
  if (o.shade !== 0) {
    const [sx, sy] = o.off || [3.2, -3.4];
    const q = new Path2D(); q.rect(-400, -400, 800, 800);
    const m = new DOMMatrix().translate(sx, sy); q.addPath(p, m);
    g.fillStyle = o.dark || dark(color); g.globalAlpha = o.shade ?? 0.8; g.fill(q, 'evenodd'); g.globalAlpha = 1;
  }
  if (o.rim) {
    const q = new Path2D(); q.rect(-400, -400, 800, 800);
    q.addPath(p, new DOMMatrix().translate(-1.1, 1.0));
    g.fillStyle = o.rim; g.globalAlpha = 0.55; g.fill(q, 'evenodd'); g.globalAlpha = 1;
  }
  if (o.inside) o.inside(g, p);
  g.restore();
  if (o.line !== 0) { g.strokeStyle = o.ink || INK; g.lineWidth = o.line || 0.85; g.lineJoin = 'round'; g.lineCap = 'round'; g.stroke(p); }
}
function line(g, d, w = 0.7, c = INK) {
  g.strokeStyle = c; g.lineWidth = w; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke(typeof d === 'string' ? new Path2D(d) : d);
}

/* limb = thick tapered tube through three points */
function limb(g, a, b, c, w1, w2, w3, color, o = {}) {
  const path = (grow, dx, dy) => {
    const P = [], N = 18;
    const pt = t => { // rounded joint
      const k = 0.16;
      if (t < 0.5 - k) { const u = t / 0.5; return [lerp(a[0], b[0], u), lerp(a[1], b[1], u)]; }
      if (t > 0.5 + k) { const u = (t - 0.5) / 0.5; return [lerp(b[0], c[0], u), lerp(b[1], c[1], u)]; }
      const u = (t - 0.5 + k) / (2 * k), s = (0.5 - k) / 0.5, e = k / 0.5;
      const p0 = [lerp(a[0], b[0], s), lerp(a[1], b[1], s)], p2 = [lerp(b[0], c[0], e), lerp(b[1], c[1], e)];
      return [0, 1].map(i => (1 - u) * (1 - u) * p0[i] + 2 * u * (1 - u) * b[i] + u * u * p2[i]);
    };
    const L = [], R = [];
    for (let i = 0; i <= N; i++) {
      const t = i / N, p = pt(t), q = pt(Math.min(1, t + 0.02)), r = pt(Math.max(0, t - 0.02));
      const dx1 = q[0] - r[0], dy1 = q[1] - r[1], n = Math.hypot(dx1, dy1) || 1;
      const w = (t < 0.5 ? lerp(w1, w2, t * 2) : lerp(w2, w3, t * 2 - 1)) / 2 + grow;
      L.push([p[0] - dy1 / n * w + dx, p[1] + dx1 / n * w + dy]); R.push([p[0] + dy1 / n * w + dx, p[1] - dx1 / n * w + dy]);
    }
    const p = new Path2D(), A = L.concat(R.reverse());
    A.forEach((q, i) => i ? p.lineTo(q[0], q[1]) : p.moveTo(q[0], q[1])); p.closePath();
    const cap = (x, y, r) => { const z = new Path2D(); z.arc(x + dx, y + dy, r, 0, 2 * Math.PI, true); p.addPath(z); };
    cap(a[0], a[1], w1 / 2 + grow); { const m = pt(0.5); cap(m[0], m[1], w2 / 2 + grow); } if (!o.flat) cap(c[0], c[1], w3 / 2 + grow);
    return p;
  };
  g.fillStyle = INK; g.fill(path(0.75, 0, 0));
  const p = path(0, 0, 0);
  g.fillStyle = dark(color); g.fill(p);
  g.save(); g.clip(p); g.fillStyle = color; g.fill(path(-0.4, -w2 * 0.2, -w2 * 0.16)); if (o.inside) o.inside(g); g.restore();
}
function ik(s, h, l1, l2, dir) {
  let dx = h[0] - s[0], dy = h[1] - s[1], d = Math.hypot(dx, dy);
  const m = (l1 + l2) * 0.995; if (d > m) { dx *= m / d; dy *= m / d; d = m; }
  d = Math.max(d, 4);
  const a = Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)), b = Math.atan2(dy, dx) + dir * a;
  return [[s[0] + l1 * Math.cos(b), s[1] + l1 * Math.sin(b)], [s[0] + dx, s[1] + dy]];
}

/* ---------- hands: drawn pointing along +x, thumb up ---------- */
function hand(g, at, ang, kind, skin, flip = 1, s = 1) {
  g.save(); g.translate(at[0], at[1]); g.rotate(ang); g.scale(s, flip * s);
  const F = (list, w = 3) => { for (const pass of [0, 1, 2]) for (const f of list) {
    g.lineCap = 'round'; g.lineJoin = 'round'; g.beginPath(); f.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p));
    if (!pass) { g.strokeStyle = INK; g.lineWidth = w + 1.5; g.stroke(); }
    if (pass === 1) { g.strokeStyle = dark(skin, 0.24); g.lineWidth = w; g.stroke(); }
    if (pass === 2) { g.save(); g.translate(0, -0.5); g.strokeStyle = skin; g.lineWidth = w - 1; g.stroke(); g.restore(); }
  } };
  const palm = () => shape(g, 'M-2,-3.6 C1,-4.8 6,-4.8 7.6,-3.4 C8.8,-1.5 8.8,2 7.4,3.8 C5,5 0,4.6 -2,3.6 Z', skin, { off: [-0.6, -1.6], dark: dark(skin, 0.24) });
  if (kind === 'open') { F([[[6, -3], [12.6, -5.4]], [[7, -1], [14.4, -1.6]], [[7, 1.2], [13.8, 2]], [[6, 3], [11.6, 5]]], 2.9); palm(); F([[[1.5, -3], [4.4, -7.4], [6.6, -8.6]]], 3.1); }
  else if (kind === 'point') { F([[[6, -2.4], [15.2, -3]]], 3.1); palm(); F([[[7, 0], [8.6, 0.4], [6, 1.6]], [[6.6, 2.4], [7.8, 3], [5, 3.6]]], 2.9); F([[[1.5, -2.4], [5, -5.2], [7.4, -4.6]]], 3); }
  else if (kind === 'fist' || kind === 'phone' || kind === 'pen' || kind === 'ear') {
    if (kind === 'ear') { shape(g, 'M-7,-5 L14,-5 Q15.4,-5 15.4,-3.6 L15.4,3.6 Q15.4,5 14,5 L-7,5 Q-8.4,5 -8.4,3.6 L-8.4,-3.6 Q-8.4,-5 -7,-5 Z', '#20242c', { off: [-1, -1], rim: '#8a97ad' }); }
    if (kind === 'phone') { shape(g, 'M-1.5,-13 L5.2,-13 Q6.4,-13 6.4,-11.8 L6.4,7 Q6.4,8.2 5.2,8.2 L-1.5,8.2 Q-2.7,8.2 -2.7,7 L-2.7,-11.8 Q-2.7,-13 -1.5,-13 Z', '#20242c', { off: [-1, -1] }); }
    if (kind === 'pen') { g.save(); g.translate(7, 0); g.rotate(0.9); shape(g, 'M-7,-0.7 L8,-0.7 L10,0 L8,0.7 L-7,0.7 Z', '#2746b8', { line: 0.6 }); g.restore(); }
    palm(); F([[[6.4, -3], [8.8, -2.2], [5.6, -1.4]], [[7, -0.8], [9.2, 0], [6, 0.6]], [[6.8, 1.6], [8.6, 2.2], [5.6, 2.8]]], 2.8); F([[[1.2, -3], [4.6, -5], [6.6, -3.2]]], 3);
  } else if (kind === 'thumb') { palm(); F([[[6.4, -2], [8.8, -1.4], [5.6, -0.6]], [[7, 0.4], [9, 1], [6, 1.6]], [[6.4, 2.6], [8, 3], [5.4, 3.6]]], 2.8); F([[[2, -3], [3, -8], [2.8, -10]]], 3.4); }
  else { F([[[6, -2.6], [11.4, -1.6], [13, 0.4]], [[7, -0.6], [12, 0.6], [13, 2.6]], [[7, 1.4], [11.4, 2.8], [12, 4.4]], [[6, 3], [9.6, 4.8]]], 2.9); palm(); F([[[1.5, -2.6], [5.4, -5], [8.4, -4.4]]], 3); }
  g.restore();
}

/* ---------- face ---------- */
const FACE0 = { open: 0, wide: 1, round: 0, smile: 0.1, teeth: 0.5, browL: 0, browR: 0, angry: 0, eye: 1, gx: 0, gy: 0, blink: 0, cheek: 0, sweat: 0 };
function eyeball(g, x, y, rx, ry, f, C, near) {
  const o = clamp(f.eye * (1 - f.blink), 0.0, 1.45), h = ry * Math.max(o, 0.06);
  const lid = f.angry * 1.6;
  const p = new Path2D(`M${x - rx},${y + 0.4} C${x - rx * 0.7},${y - h * 1.25 + (near ? 0 : lid)} ${x + rx * 0.7},${y - h * 1.25 + (near ? lid : 0)} ${x + rx},${y + 0.2} C${x + rx * 0.6},${y + h * 0.95} ${x - rx * 0.6},${y + h * 0.95} ${x - rx},${y + 0.4} Z`);
  if (o < 0.14) { line(g, `M${x - rx},${y + 0.6} Q${x},${y + 2} ${x + rx},${y + 0.4}`, 1.0); return; }
  g.save(); g.clip(p); g.fillStyle = '#fdfaf4'; g.fill(p);
  const ix = x + 0.55 + f.gx * rx * 0.48, iy = y - 0.1 + f.gy * ry * 0.45, r = rx * 0.60 * (f.eye > 1.2 ? 0.8 : 1);
  g.fillStyle = C.iris; g.beginPath(); g.arc(ix, iy, r, 0, 7); g.fill();
  g.fillStyle = dark(C.iris, 0.6); g.beginPath(); g.arc(ix, iy, r, 3.3, 6.1); g.fill();
  g.fillStyle = '#0e0a0c'; g.beginPath(); g.arc(ix, iy, r * 0.52, 0, 7); g.fill();
  g.fillStyle = '#fff'; g.beginPath(); g.arc(ix + r * 0.34, iy - r * 0.42, r * 0.30, 0, 7); g.fill(); g.beginPath(); g.arc(ix - r * 0.4, iy + r * 0.4, r * 0.13, 0, 7); g.fill();
  g.fillStyle = 'rgba(60,40,90,.22)'; g.fillRect(x - rx, y - ry * 1.4, rx * 2, ry * 0.85 + (1 - Math.min(o, 1)) * 1.5);
  g.restore();
  line(g, `M${x - rx - 0.2},${y + 0.5} C${x - rx * 0.7},${y - h * 1.25 + (near ? 0 : lid)} ${x + rx * 0.7},${y - h * 1.25 + (near ? lid : 0)} ${x + rx + 0.2},${y + 0.2}`, C.lash || 1.05);
  line(g, `M${x - rx * 0.55},${y + h * 0.76} Q${x},${y + h * 0.95} ${x + rx * 0.6},${y + h * 0.7}`, 0.4, 'rgba(40,20,25,.65)');
  if (C.lash > 1.2) line(g, `M${x - rx},${y + 0.3} l-1.4,-1.3`, 0.8);
}
function brow(g, x, y, w, th, raise, ang, color) {
  g.save(); g.translate(x, y - raise * 2.4); g.rotate(ang);
  const p = new Path2D(`M${-w},${th * 0.5} C${-w * 0.5},${-th * 1.3} ${w * 0.5},${-th * 1.3} ${w},${th * 0.1} C${w * 0.5},${-th * 0.1} ${-w * 0.4},${th * 0.1} ${-w},${th * 0.5} Z`);
  g.fillStyle = color; g.fill(p); g.strokeStyle = color; g.lineWidth = 0.7; g.lineJoin = 'round'; g.stroke(p); g.restore();
}
function mouth(g, x, y, f, C) {
  const w = lerp(4.2, 5.6, clamp(f.wide - 0.5)) * (1 - 0.52 * f.round) + f.smile * 0.8, o = f.open, s = f.smile * 2.1;
  if (o < 0.07) {
    line(g, `M${x - w},${y - s * 0.55} Q${x + 0.4},${y + s * 0.9} ${x + w * 0.86},${y - s * 0.6}`, 1.0, '#3c1418');
    line(g, `M${x - w * 0.45},${y + 2.4 + s * 0.3} Q${x},${y + 2.9 + s * 0.3} ${x + w * 0.4},${y + 2.3 + s * 0.3}`, 0.45, 'rgba(90,30,30,.5)');
    return;
  }
  const up = o * 1.9 + f.round * 0.8, dn = o * 5.6 + f.round * 0.6;
  const p = new Path2D(`M${x - w},${y - s * 0.55} C${x - w * 0.6},${y - up} ${x + w * 0.5},${y - up} ${x + w * 0.9},${y - s * 0.6} C${x + w * 0.75},${y + dn} ${x - w * 0.7},${y + dn} ${x - w},${y - s * 0.55} Z`);
  g.save(); g.clip(p); g.fillStyle = '#4a0f18'; g.fill(p);
  g.fillStyle = '#d5525c'; g.beginPath(); g.ellipse(x, y + dn * 0.82, w * 0.72, dn * 0.42, 0, 0, 7); g.fill();
  g.fillStyle = '#fbf6ee'; const th = Math.min(1.7, 0.5 + o * 2) * (1 - f.round * 0.75) * (f.teeth * 2);
  g.fillRect(x - w, y - up - s, w * 2, up + th - 0.1 + (s > 0.4 ? 0.4 : 0));
  if (f.angry > 0.6 && o > 0.25) { g.fillRect(x - w, y + dn * 0.55, w * 2, 4); }
  g.restore(); line(g, p, 0.95, C.lip || '#5a1c20');
}
function head(g, C, f) {
  const S = C.skin, sd = dark(S, 0.26), t = f.turn || 0;
  C.hairBack && C.hairBack(g, f);
  // ear
  shape(g, 'M-10.5,-3 C-15.5,-5.5 -16.6,1 -14.2,4 C-13,6.4 -10.8,6 -10.4,3 Z', S, { dark: sd, off: [1.2, -1.2] });
  line(g, 'M-14,-1.6 C-13,-3 -11.8,-1.6 -12.4,0.6 C-12.8,2 -12.2,3 -11.6,3', 0.55, 'rgba(90,35,25,.75)');
  // skull and jaw
  shape(g, C.face, S, { dark: sd, off: [4.0, -2.6], shade: 0.62, inside: () => {
    if (f.cheek || C.blush) { g.fillStyle = `rgba(235,80,60,${0.16 * (C.blush || 0) + 0.4 * f.cheek})`; for (const [x, w] of [[-3.8, 4], [11, 2.6]]) { g.beginPath(); g.ellipse(x, 5.2, w, 2.4, 0, 0, 7); g.fill(); } }
    if (f.angry > 0.5) { const gr = g.createLinearGradient(0, -14, 0, 14); gr.addColorStop(0, `rgba(225,30,20,${0.42 * f.angry})`); gr.addColorStop(1, 'rgba(225,30,20,0.08)'); g.fillStyle = gr; g.fillRect(-20, -25, 40, 50); }
    C.beard && C.beard(g, f);
  } });
  g.save(); g.translate(t * 1.5, 0);
  // eyes
  eyeball(g, -1.6, -1.6, 3.7, 3.9, f, C, true);
  eyeball(g, 8.3, -1.7, 2.85, 3.75, f, C, false);
  if (C.glasses) {
    g.strokeStyle = '#3a1f2a'; g.lineWidth = 1.0; g.fillStyle = 'rgba(200,225,245,.16)';
    for (const [x, w] of [[-1.7, 5.4], [8.5, 4]]) { g.beginPath(); g.roundRect(x - w, -6, w * 2, 9.2, 3.2); g.fill(); g.stroke(); }
    line(g, 'M3.7,-2.4 Q4.2,-3.2 4.6,-2.4 M-7.1,-2.6 L-12,-3.4', 1.0, '#3a1f2a');
  }
  // brows
  const an = f.angry * 0.42;
  brow(g, -1.9, -8.0 + f.angry * 1.9, 4.6, C.browW || 1.5, f.browL, 0.02 + an - (f.sad || 0) * 0.32, C.brow);
  brow(g, 8.6, -8.1 + f.angry * 1.9, 3.3, C.browW || 1.5, f.browR, 0.05 - an + (f.sad || 0) * 0.32, C.brow);
  if (f.angry > 0.5) line(g, 'M3.6,-8.4 L4.0,-5.8 M5.5,-8.4 L5.2,-6', 0.6, 'rgba(110,20,20,.8)');
  // nose
  const n = C.nose || 1;
  shape(g, `M4.4,-1.6 C5.2,1 ${8.2 * n},3.4 ${8.0 * n},5.2 C${7.8 * n},6.8 5.4,6.9 4.2,6.3 C3,6 2.6,5.2 3.4,4.2 Z`, S, { dark: sd, off: [1.3, -0.8], line: 0, shade: 0.6 });
  line(g, `M5.0,-0.6 C5.6,1.6 ${8.2 * n},3.4 ${8.0 * n},5.2 C${7.8 * n},6.8 5.6,6.9 4.4,6.4`, 0.8, dark(S, 0.62));
  line(g, 'M3.4,4.6 C2.6,5.2 2.8,6.1 3.6,6.3', 0.6, dark(S, 0.5));
  mouth(g, 4.4, 11.2, f, C);
  C.stache && C.stache(g, f);
  g.restore();
  C.hair && C.hair(g, f);
  C.extra && C.extra(g, f);
  if (f.sweat) { g.save(); g.globalAlpha = clamp(f.sweat); shape(g, 'M-7,-12 C-9,-8.6 -9.4,-6.4 -7.2,-6.2 C-5,-6.4 -5.2,-8.8 -7,-12 Z', '#9fdcff', { off: [0.8, -0.6], line: 0.6 }); g.restore(); }
}

/* ---------- cast ---------- */
const strands = (g, list, c, w = 0.6) => list.forEach(d => line(g, d, w, c));
const CAST = {
  huseyin: {
    skin: '#d99a6c', iris: '#5a3416', brow: '#1b1210', browW: 1.75, nose: 1.0, h: 1.0, shoulder: 21.5,
    face: 'M-11.6,-10 C-12.6,-3 -12.2,3 -10.6,9 C-8.8,14 -3.4,18.6 2.4,19 C7.4,19 10.6,15.2 11.9,10 C12.8,6 13.4,3 13,-1 C13.2,-5 13,-9 11.4,-13 C7,-20 -8,-20 -11.6,-10 Z',
    beard: g => { g.fillStyle = 'rgba(38,24,22,.80)'; g.fill(new Path2D('M-14,-2 L-10.2,-1 C-9.6,5 -7.6,8.4 -4.4,8.2 C-1,7.4 0.4,7.6 1,8.4 C3,7.4 7,7.4 8.4,8.4 C10,7.6 11.4,7 13.6,3 L13,16 L2,22 L-12,14 Z M0,9.8 C-0.6,12.4 1.4,14.6 4.6,14.6 C8,14.6 9.8,12.4 9.4,9.8 C7,8.8 2.6,8.8 0,9.8 Z', ), 'evenodd'); },
    stache: g => { g.fillStyle = 'rgba(38,24,22,.92)'; g.fill(new Path2D('M-1.4,10 C0,7.6 3,7.0 4.8,7.8 C6.6,7.0 9,7.8 9.8,9.8 C8,9.2 6.2,9.4 4.8,9.5 C3,9.4 0.6,9.2 -1.4,10 Z')); },
    hair: g => {
      shape(g, 'M-12.2,1.4 C-14.4,-4 -15,-12 -11.4,-17.6 C-7,-24.6 4,-27.6 11,-24 C16.4,-21.6 17,-16.6 14.4,-13.4 C15,-16 12.6,-17.4 10.6,-15.6 C11.4,-13.6 12.2,-12 12.4,-9.8 C10,-13 7,-13.8 3,-13 C-1.6,-12 -6,-12.4 -8.6,-13.6 C-9.6,-10 -9.4,-6 -10.6,-3.6 C-11.4,-2 -11.4,0 -12.2,1.4 Z', '#231917', { dark: '#0f0a10', rim: '#7a5a4c', off: [2.6, -3.2] });
      strands(g, ['M-8,-19.4 C-2,-24 6,-24 11.4,-20.4', 'M-9.6,-16.4 C-3,-20.4 5,-20.6 10.4,-17.6', 'M-5,-21.4 C0,-24.6 5,-25 9,-23.4'], 'rgba(150,112,92,.55)', 0.7);
      strands(g, ['M-12.6,-8 l1.6,1', 'M-12.7,-5.4 l1.6,1', 'M-12.2,-2.6 l1.2,0.8'], 'rgba(150,112,92,.5)', 0.5);
    },
    torso: (g) => {
      shape(g, 'M-20.5,-50 C-14,-56 -6,-58.5 0,-58.5 C7,-58.5 13,-56.5 19,-51 C21,-44 18,-26 17,2 C8,5 -8,5 -17,2 C-18,-24 -23,-42 -20.5,-50 Z', '#22252d', { dark: '#101218', off: [6, -3], rim: '#6f7c92' });
      shape(g, 'M-3,-58 C-1,-50 2,-30 3,4 L14,3.4 C14,-20 13.5,-46 9.4,-57 Z', '#f0ede6', { off: [3.4, -2], line: 0.7 });
      line(g, 'M4,-52 C6,-50.6 8,-50.6 9.6,-52', 0.5, 'rgba(60,50,60,.6)');
      shape(g, 'M-6.5,-59 C-8,-55 -9.6,-50 -8.4,-44 L-1,-38 C0.2,-46 -1,-54 -2,-59 Z', '#2c303a', { off: [2, -2], rim: '#8a97ad' });
      shape(g, 'M9,-58.4 C12,-55 14.6,-50 14.6,-45 L12,-39 C12,-46 10.4,-54 7.6,-58.6 Z', '#2c303a', { off: [2, -2] });
      line(g, 'M-1.6,-38 C1,-24 2,-10 2.6,3', 1.1, '#9aa3b2'); line(g, 'M13,-40 C14,-26 14,-10 13.8,2.6', 0.9, '#9aa3b2');
      shape(g, 'M-19.4,-36 L-3,-32 L-2.4,-27.4 L-18.8,-31 Z', '#c22a25', { line: 0, off: [4, -1] });
      line(g, 'M-15,-14 L-7,-12.4', 1.0, '#9aa3b2');
    },
    sleeve: '#22252d', stripe: '#c22a25', pants: '#3a5580', shoe: '#e9e6df', sole: '#b32620', armW: [13, 11, 9.4],
  },
  mehmet: {
    skin: '#ecb890', iris: '#4a7a3a', brow: '#6b3f1f', browW: 1.35, nose: 0.94, h: 0.965, shoulder: 22, blush: 1, belly: 1,
    face: 'M-12.4,-10 C-13.6,-3 -13.8,4 -12.6,9.4 C-10.4,16 -4,19.6 2.6,19.8 C9,19.8 12.6,16 13.6,10.4 C14.2,6 14,3 13.4,-1 C13.6,-5 13.2,-9 11.6,-13 C7,-20 -8.4,-20 -12.4,-10 Z',
    hair: g => {
      shape(g, 'M-12.4,1 C-16.6,0 -17,-5 -15.4,-7.4 C-18.4,-10.6 -16.6,-15.4 -13.6,-16.4 C-14,-21.4 -9,-24.6 -5.4,-23.4 C-3,-27.4 3.4,-27.6 5.6,-24.6 C9.4,-26.6 14.4,-23.6 13.8,-19.6 C17,-18 16.6,-13 13.4,-11.8 C12.4,-14.6 10,-14.2 8.8,-12.4 C6.6,-14.6 3.4,-14.2 2.2,-12 C-0.4,-14 -3.6,-13 -4.6,-10.8 C-6.8,-12 -9.4,-10.4 -9.2,-7.6 C-11,-6.4 -10.6,-3 -10.8,-2 C-11.6,-1 -11.8,0 -12.4,1 Z', '#8a5228', { dark: '#54301c', rim: '#d89a5c', off: [2.6, -3] });
      strands(g, ['M-12,-14.6 C-10.6,-18 -7,-18.4 -5.4,-16', 'M-4,-20.6 C-1,-23 2,-22 2.4,-19.4', 'M4.6,-20.4 C7,-22.4 10,-21 9.8,-18.4', 'M-13.6,-8 C-12,-10.4 -9.6,-10.4 -8.6,-8.4', 'M-7,-13 C-5,-16 -1.4,-15.6 -0.8,-13.6', 'M5,-14.4 C6.4,-17 9.6,-16.8 10.4,-14.6'], 'rgba(60,30,14,.75)', 0.75);
      strands(g, ['M-9,-19.6 C-7.4,-21.4 -5.6,-21.4 -4.6,-20.6', 'M0,-24.4 C1.4,-25.2 3,-25 3.8,-24'], 'rgba(255,205,140,.7)', 0.8);
    },
    torso: g => {
      shape(g, 'M-21,-50 C-14,-56 -6,-58 0,-58 C7,-58 14,-56 20,-50.5 C23,-42 24.5,-22 22,-2 C14,5 -12,5 -21,0 C-25,-18 -24,-40 -21,-50 Z', '#e0a21c', { dark: '#a3661a', off: [7, -3], rim: '#ffe08a' });
      shape(g, 'M-11,-58 C-9,-51 -2,-46.6 4,-46.6 C10,-46.6 14,-51 14,-57.4 C9,-61 -5,-61 -11,-58 Z', '#c98a14', { dark: '#8a5412', off: [2.4, -2] });
      line(g, 'M1,-47 C0.6,-42 1,-38 0.6,-34 M7,-47 C7.4,-43 7,-39 7.4,-36', 1.2, '#f6efe0'); 
      shape(g, 'M-11,-20 L15,-20 C17.4,-15 18.6,-9 18.4,-5 L-14.6,-5 C-14.4,-10 -13,-16 -11,-20 Z', '#d59717', { dark: '#a3661a', off: [2, -1.4], line: 0.7 });
      line(g, 'M-20.6,-1.6 C-10,3.6 12,3.6 21.6,-3.4', 0.7, 'rgba(90,50,10,.8)');
      shape(g, 'M-22,-31 L21.6,-31 L22,-25.6 L-22.6,-25.6 Z', '#fff3d6', { off: [4, -1.4], dark: '#c9a878', line: 0.5 });
    },
    sleeve: '#e0a21c', pants: '#565d49', shoe: '#c8452e', sole: '#f2ede2', armW: [13.6, 12, 10],
  },
  kemal: {
    skin: '#cf9468', iris: '#3c2a1c', brow: '#5e564f', browW: 1.9, nose: 1.14, h: 1.0, shoulder: 21, belly: 0.8,
    face: 'M-11.8,-10 C-12.8,-3 -12.4,3 -11.2,9 C-9.4,14.6 -3.6,18.8 2.4,19.2 C8,19.2 11.4,15.4 12.4,10 C13.2,6 13.6,3 13,-1 C13.2,-5 13,-9 11.4,-13 C7,-20.6 -8,-20.6 -11.8,-10 Z',
    beard: g => { g.fillStyle = 'rgba(90,82,80,.28)'; g.fill(new Path2D('M-14,0 L-10.6,2 C-9,8 -5,9.6 -1,9 L10,9 C11.6,8 12.4,6 13.6,3 L13,16 L2,22 L-12,14 Z')); line(g, 'M-7.6,1.8 C-8,3 -7.6,4.2 -6.8,5 M-5.8,-11.4 C0,-13 6,-13 10,-11.6 M-4.4,-13.8 C0,-15 5,-15 8.6,-14', 0.5, 'rgba(90,45,30,.65)'); },
    stache: g => { shape(g, 'M-3.4,11.6 C-2.4,7.8 1.6,6.4 4.8,7.8 C7.8,6.4 11,8 11.8,11 C9.6,10.4 7,10.6 4.8,10.2 C2.6,10.8 -0.8,10.4 -3.4,11.6 Z', '#5c534e', { dark: '#322c2c', off: [0.8, -1], line: 0.6 }); },
    hair: g => {
      shape(g, 'M-12.2,2 C-14.4,-2 -15.4,-9 -13,-14 C-11.4,-18.6 -8,-20.6 -5.4,-20.4 C-8,-17 -8.6,-12 -9.6,-8.6 C-10.2,-5 -11,-1 -12.2,2 Z', '#7d756f', { dark: '#453f42', off: [1.4, -2], rim: '#d6cec6' });
      shape(g, 'M-7.6,-18.6 C-4,-23 6,-23.4 10.4,-18.6 C11.6,-17 12,-15.4 12,-14 C8,-18 -2,-19 -7.6,-18.6 Z', '#7d756f', { dark: '#453f42', off: [1.4, -2], rim: '#d6cec6' });
      // plaster on the forehead
      g.save(); g.translate(4.6, -12); g.rotate(-0.22); shape(g, 'M-5,-1.8 Q-6,-1.8 -6,0 Q-6,1.8 -5,1.8 L5,1.8 Q6,1.8 6,0 Q6,-1.8 5,-1.8 Z', '#e8c9a0', { off: [1, -0.8], line: 0.6 }); g.fillStyle = '#f7ead4'; g.fillRect(-1.8, -1.4, 3.6, 2.8); g.restore();
    },
    torso: g => {
      shape(g, 'M-20,-50 C-14,-56 -6,-58.5 0,-58.5 C7,-58.5 13,-56.5 19,-51 C22,-42 22.5,-22 20,0 C10,5 -10,5 -19,1 C-22,-20 -22.5,-42 -20,-50 Z', '#5f86a8', { dark: '#36506e', off: [6, -3], inside: () => {
        g.strokeStyle = 'rgba(235,240,245,.5)'; g.lineWidth = 1.1; g.beginPath(); for (let x = -26; x < 28; x += 6.4) { g.moveTo(x, -62); g.lineTo(x + 1.6, 6); } for (let y = -60; y < 8; y += 6.4) { g.moveTo(-28, y); g.lineTo(28, y + 0.6); } g.stroke(); } });
      const vest = 'M-20.4,-50 C-15,-55.6 -11,-57 -7.4,-58 C-6,-48 -1,-36 3,-30 L3,3.4 C-6,4.4 -14,3.4 -19.4,1 C-22.4,-20 -23,-42 -20.4,-50 Z';
      shape(g, vest, '#6d4a30', { dark: '#40291f', off: [5, -3], rim: '#b98b62' });
      shape(g, 'M12.6,-57 C15,-55.6 17.4,-53.4 19.4,-51 C22.4,-42 22.6,-22 20.2,0 C15,3 9,3.8 5.4,3.6 L5.4,-30 C9.6,-38 12.4,-48 12.6,-57 Z', '#6d4a30', { dark: '#40291f', off: [4, -3] });
      shape(g, 'M-7.6,-59 C-6,-54 -2,-50 3,-48.4 C7.6,-50 11,-54 12.4,-58.6 C8,-61.6 -3,-61.6 -7.6,-59 Z', '#7fa3c2', { off: [2, -2], dark: '#4c6c8c' });
      for (const y of [-24, -14, -4]) { g.fillStyle = '#d9b36a'; g.beginPath(); g.arc(4.2, y, 1, 0, 7); g.fill(); }
    },
    sleeve: '#5f86a8', plaid: 1, pants: '#4a4542', shoe: '#3b2a20', sole: '#1c1512', armW: [12.6, 11, 9.4], sling: 1,
  },
  noter: {
    skin: '#e6b08a', iris: '#4a3220', brow: '#3a2018', browW: 1.1, nose: 0.88, h: 0.94, shoulder: 18.5, glasses: 1, lash: 1.35, lip: '#a02638', blush: 0.7,
    face: 'M-10.8,-10 C-11.8,-3 -11.4,3 -10,8.6 C-8,13.6 -2.6,18 2.6,18.2 C7.2,18 10.4,14 11.6,9 C12.6,5 13,2 12.6,-2 C12.8,-6 12.4,-9 11,-13 C7,-20 -7.4,-20 -10.8,-10 Z',
    hairBack: g => { shape(g, 'M-8,-19 C-15,-29 -5,-34 0,-28 C2,-24 0,-20 -3,-18 Z', '#5a2c1c', { dark: '#33161a', rim: '#b06a48' }); shape(g, 'M-12,-14 C-18,-6 -16,6 -11.6,9 L-8,-4 Z', '#4a2418', { dark: '#2a1216' }); },
    hair: g => {
      shape(g, 'M-11.6,4 C-15.4,-2 -15.6,-13 -10,-18.6 C-4,-24.4 8,-24.4 12,-17.6 C13.6,-14.4 13.8,-10.6 13.2,-7.4 C11.6,-12.6 8,-15.6 4.4,-16.2 C2,-12 -4.4,-9 -8.8,-8.4 C-10.2,-5 -10.4,0 -11.6,4 Z', '#5a2c1c', { dark: '#33161a', rim: '#b06a48', off: [2.4, -3] });
      strands(g, ['M-10.6,-12 C-6,-13.6 0,-16 3.6,-19', 'M-9,-16 C-4,-18 0,-20 2,-22', 'M6,-19.6 C9,-18.4 11.4,-15.6 12.2,-12.6'], 'rgba(205,130,95,.6)', 0.6);
      g.fillStyle = '#f0c84a'; g.beginPath(); g.arc(-12.6, 6.2, 1.2, 0, 7); g.fill(); line(g, 'M-12.6,6.2 l0.01,0', 0.1);
    },
    torso: g => {
      shape(g, 'M-17.6,-49 C-12,-54.6 -6,-57 0,-57 C6,-57 11,-55 16.4,-50 C18.4,-40 17,-20 16,2 C8,5 -8,5 -15.6,2 C-17,-20 -20,-40 -17.6,-49 Z', '#27375e', { dark: '#141d3a', off: [5, -3], rim: '#7d93cc' });
      shape(g, 'M-5,-57 L4,-33 L12,-56 C8,-59 -1,-59 -5,-57 Z', '#f5f1ec', { off: [2.4, -2], line: 0.7 });
      shape(g, 'M-6.4,-57.6 C-9,-50 -8,-44 -6,-41 L4,-28 L4,-33 L-3.4,-57 Z', '#31447a', { off: [2, -2], dark: '#1a2548' });
      shape(g, 'M10.4,-57 C13.4,-51 13.4,-45 12,-41 L4,-28 L4,-33 L9.4,-57 Z', '#31447a', { off: [2, -2], dark: '#1a2548' });
      for (const y of [-20, -10]) { g.fillStyle = '#d9b36a'; g.beginPath(); g.arc(4, y, 1.1, 0, 7); g.fill(); }
      shape(g, 'M-14,-37 l7,0.8 l-0.4,4 l-7,-0.8 Z', '#e9d9a8', { line: 0.5, shade: 0 });
    },
    sleeve: '#27375e', pants: '#222', shoe: '#111', sole: '#000', armW: [11, 9.4, 8],
  },
};

/* ---------- whole figure ---------- */
function shoeAt(g, C, p, ang) {
  g.save(); g.translate(p[0], p[1]); g.rotate(ang);
  shape(g, 'M-6,-7 C-3,-8 3,-8 4.6,-6.4 C9,-4.4 14.6,-4 15.6,-1 L15.6,1.6 L-6.4,1.6 C-7.4,-1 -7,-5 -6,-7 Z', C.shoe, { off: [1, -2.4] });
  shape(g, 'M-6.8,0.2 L15.8,0.2 L15.6,2.6 L-6.6,2.6 Z', C.sole, { line: 0.6, shade: 0 });
  g.restore();
}
/* pose: walk (phase, undefined = standing), lean, bob, tilt, nod, near/far = {h:[x,y], k:kind, a:hand angle, front, bend}, face */
function figure(g, name, pose) {
  const C = CAST[name], f = { ...FACE0, ...pose.face }, sit = pose.sit;
  g.save(); g.scale(C.h, C.h);
  const bob = (pose.bob || 0);
  const hip = [0, -88 + bob];
  // legs
  if (!sit) {
    const foot = off => {
      if (pose.walk === undefined) return null;
      const p = ((pose.walk + off) % 1 + 1) % 1, st = 19;
      if (p < 0.5) return [lerp(st, -st, p * 2), 0, 0];
      const u = (p - 0.5) * 2; return [lerp(-st, st, ease(u)), -Math.sin(u * Math.PI) * 9, lerp(0.5, -0.25, u)];
    };
    const wide = pose.stance ?? 9;
    const F = foot(0.5) || [wide + 1, 0, 0], N = foot(0) || [-wide, 0, 0];
    for (const [ft, hx, far] of [[F, 6, 1], [N, -7, 0]]) {
      const ank = [ft[0], ft[1] - 7], [kn, ak] = ik([hip[0] + hx, hip[1]], ank, 40.8, 40.6, -1);
      const col = far ? dark(C.pants, 0.25) : C.pants;
      shoeAt(g, C, [ak[0], ak[1] + 4.6], ft[2]);
      limb(g, [hip[0] + hx, hip[1] - 2], kn, [ak[0], ak[1] - 1], 18 + (C.belly || 0) * 2, 14.6, 11.4, col, { flat: 1 });
    }
    shape(g, `M-17,${hip[1] - 5} L18,${hip[1] - 5} L16.6,${hip[1] + 7} C6,${hip[1] + 10} -6,${hip[1] + 10} -16.6,${hip[1] + 7} Z`, C.pants, { off: [4, -2], line: 0 });
  }
  g.translate(hip[0], hip[1]); g.rotate(pose.lean || 0);
  const br = pose.breath || 0, sh = C.shoulder, sy = -47 - br * 0.7;
  const arm = (side, p) => {
    if (!p) return;
    const s = side === 'near' ? [-sh + 4.6, sy] : [sh - 5.4, sy + 0.6];
    const [e, h] = p.e ? [p.e, p.h] : ik(s, p.h, 29, 27, p.bend ?? 1); // p.e = foreshortened arm, elbow given
    const col = side === 'far' && !p.front ? dark(C.sleeve, 0.22) : C.sleeve, w = C.armW;
    const a = p.a ?? Math.atan2(h[1] - e[1], h[0] - e[0]);
    const cast = C.sling && side === 'near';
    const wr = [h[0] - Math.cos(Math.atan2(h[1] - e[1], h[0] - e[0])) * 1.5, h[1] - Math.sin(Math.atan2(h[1] - e[1], h[0] - e[0])) * 1.5];
    hand(g, wr, a, p.k || 'relax', C.skin, p.flip ?? 1, 0.98);
    limb(g, s, e, wr, w[0], w[1], w[2], col, { flat: 1, inside: () => {
      if (C.stripe) { g.strokeStyle = C.stripe; g.lineWidth = 2.6; const d = [e[0] - s[0], e[1] - s[1]], n = Math.hypot(...d), u = [d[0] / n, d[1] / n]; for (const k of [15]) { g.beginPath(); g.moveTo(s[0] + u[0] * k - u[1] * 9, s[1] + u[1] * k + u[0] * 9); g.lineTo(s[0] + u[0] * k + u[1] * 9, s[1] + u[1] * k - u[0] * 9); g.stroke(); } }
      if (C.plaid) { g.strokeStyle = 'rgba(235,240,245,.45)'; g.lineWidth = 1; for (const [A, B] of [[s, e], [e, wr]]) for (let k = 0.1; k < 1; k += 0.24) { const x = lerp(A[0], B[0], k), y = lerp(A[1], B[1], k), n = Math.hypot(B[0] - A[0], B[1] - A[1]), ux = (B[0] - A[0]) / n, uy = (B[1] - A[1]) / n; g.beginPath(); g.moveTo(x - uy * 8, y + ux * 8); g.lineTo(x + uy * 8, y - ux * 8); g.stroke(); } }
    } });
    // cuff
    const d = Math.atan2(wr[1] - e[1], wr[0] - e[0]); g.save(); g.translate(wr[0], wr[1]); g.rotate(d);
    shape(g, `M-4,${-w[2] / 2 - 0.5} L0.6,${-w[2] / 2 - 0.5} L0.6,${w[2] / 2 + 0.5} L-4,${w[2] / 2 + 0.5} Z`, dark(C.sleeve, 0.12), { off: [-0.5, -2], line: 0.7 }); g.restore();
    if (cast) {
      shape(g, `M${e[0] - 6},${e[1] - 6} C${e[0] - 9},${e[1] + 6} ${e[0] - 2},${e[1] + 9} ${wr[0]},${wr[1] + 8} L${wr[0] + 2},${wr[1] - 7} Z`, '#f4f1ea', { off: [2, -3], dark: '#b9b3b6' });
      line(g, `M${e[0] - 3},${e[1] + 3} Q${(e[0] + wr[0]) / 2},${e[1] + 5} ${wr[0] - 3},${wr[1] + 3}`, 0.5, 'rgba(80,70,90,.6)');
    }
  };
  if (pose.far && !pose.far.front && !pose.farOverHead) arm('far', pose.far);
  // neck
  const hx = 1.4 + (pose.hx || 0), hy = -76 - br * 0.9 + (pose.hy || 0);
  shape(g, `M-6.4,-52 L${-6 + hx * 0.5},-66 L${7 + hx * 0.5},-66 L8.6,-52 C4,-49.6 -2,-49.6 -6.4,-52 Z`, dark(C.skin, 0.2), { off: [1, -5], dark: dark(C.skin, 0.42), shade: 0.7 });
  g.save(); g.scale(1 + br * 0.006, 1 + br * 0.008); C.torso(g); g.restore();
  if (C.sling) { line(g, 'M-7,-57 C-14,-44 -17,-34 -17.4,-26', 4.4, INK); line(g, 'M-7,-57 C-14,-44 -17,-34 -17.4,-26', 3, '#e9e5dc'); line(g, 'M10,-57 C11,-46 10,-34 8,-24', 4.2, INK); line(g, 'M10,-57 C11,-46 10,-34 8,-24', 2.8, '#e9e5dc'); }
  if (pose.far && pose.far.front && !pose.farOverHead) arm('far', pose.far);
  const near = () => arm('near', pose.near);
  if (!pose.nearOverHead) near();
  g.save(); g.translate(hx, hy); g.translate(0, 14); g.rotate((pose.tilt || 0)); g.translate(0, -14 + (pose.nod || 0));
  g.scale(1.09, 1.09); head(g, C, f); g.restore();
  if (pose.nearOverHead) near();
  if (pose.farOverHead) arm('far', { ...pose.far, front: 1 });
  g.restore();
}
