/* Usage: node render.js <timeline.json> <sets dir> <out.mp4|out dir> [--at 1.2,3.4] [--workers 4] [--from frame] [--to frame] [--film page dir]
   Steps the film page frame by frame; stills with --at, otherwise raw JPEG frames piped to ffmpeg. */
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path'), { spawn } = require('child_process'), http = require('http');
const [tlPath, sets, out] = process.argv.slice(2), arg = k => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; };
const film = arg('--film') || __dirname; // files missing there (rig.js, fx.js) come from this folder
(async () => {
  const T = JSON.parse(fs.readFileSync(tlPath)), files = fs.readdirSync(sets).filter(f => /\.(jpg|png)$/.test(f));
  const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]); const f = u.startsWith('/sets/') ? path.join(sets, path.basename(u)) : [path.join(film, path.basename(u)), path.join(__dirname, path.basename(u))].find(fs.existsSync) || ''; fs.readFile(f, (e, d) => { r.writeHead(e ? 404 : 200, { 'content-type': { '.html': 'text/html', '.js': 'text/javascript', '.jpg': 'image/jpeg', '.png': 'image/png' }[path.extname(f)] || 'text/plain' }); r.end(d); }); }).listen(0);
  const base = `http://127.0.0.1:${srv.address().port}/`, b = await chromium.launch();
  const open = async () => { const p = await b.newPage(); p.on('pageerror', e => console.log('ERR', e.message)); await p.goto(base + 'film.html');
    await p.evaluate(async ([T, A, files]) => { await Promise.all(files.map(f => new Promise((ok, no) => { const i = new Image(); i.onload = () => { IMG[f.replace(/\.\w+$/, '')] = i; ok(); }; i.onerror = no; i.src = 'sets/' + f; }))); await Promise.all(['900', '800', '700', '600'].map(w => document.fonts.load(w + ' 40px Inter'))); setup(T, A); window.G = c.getContext('2d'); }, [T, JSON.parse(fs.readFileSync(path.join(sets, 'sets.json'))), files]); return p; };
  const shot = (p, t) => p.evaluate(t => { frame(G, t); return c.toDataURL('image/jpeg', .94); }, t).then(s => Buffer.from(s.slice(23), 'base64'));
  const at = arg('--at'), n = +(arg('--workers') || 4);
  if (at) { fs.mkdirSync(out, { recursive: true }); const p = await open(); for (const t of at.split(',')) fs.writeFileSync(path.join(out, `t${(+t).toFixed(2).padStart(6, '0')}.jpg`), await shot(p, +t)); }
  else { const N = Math.min(Math.round(T.total * T.fps), +(arg('--to') || 1e9)), F = +(arg('--from') || 0), ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', T.fps, '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-maxrate', '9M', '-bufsize', '18M', '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-pix_fmt', 'yuv420p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const pages = await Promise.all(Array.from({ length: n }, open)), buf = new Map(); let next = F, wr = F;
    await Promise.all(pages.map(async p => { while (next < N) { const i = next++; while (i - wr > 60) await new Promise(r => setTimeout(r, 20)); buf.set(i, await shot(p, i / T.fps)); while (buf.has(wr)) { const d = buf.get(wr); buf.delete(wr); wr++; ff.stdin.write(d); if (wr % 300 === 0) console.log(wr + '/' + N); } } }));
    while (wr < N) { if (buf.has(wr)) { ff.stdin.write(buf.get(wr)); buf.delete(wr); } wr++; } ff.stdin.end(); await new Promise(r => ff.on('close', r)); }
  await b.close(); srv.close();
})();
