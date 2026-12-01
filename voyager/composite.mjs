// Assembles the shots in edit order, renders the HTML text layer, composites both and muxes the voice.
//   node composite.mjs                 -> out/voyager_reel.mp4 (+ out/voyager_reel_voice.mp4 if voice_track.wav exists)
//   node composite.mjs --at 2.0,29.9   -> out/comp_<t>.png previews (needs those shot frames rendered)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import puppeteer from 'puppeteer-core';
import ffmpeg from 'ffmpeg-static';

const ROOT = path.dirname(new URL(import.meta.url).pathname);
const OUT = path.join(ROOT, 'out');
const edit = JSON.parse(fs.readFileSync(path.join(ROOT, 'blender', 'edit.json')));
const FPS = edit.fps;

// global frame -> shot frame
const map = [];
for (const [shot, dur] of edit.shots) {
  for (let i = 1; i <= Math.round(dur * FPS); i++) map.push(path.join(OUT, `shot_${shot}`, `f_${String(i).padStart(4, '0')}.png`));
}
const argv = process.argv;
const at = argv.includes('--at') ? argv[argv.indexOf('--at') + 1].split(',').map(Number) : null;
const upto = argv.includes('--upto') ? Number(argv[argv.indexOf('--upto') + 1]) : null;   // preview the first N seconds
const frames = at ? at.map((t) => Math.round(t * FPS) + 1) : map.map((_, i) => i + 1).slice(0, upto ? Math.round(upto * FPS) : undefined);
const missing = frames.filter((f) => !fs.existsSync(map[f - 1]));
if (missing.length) { console.error(`missing ${missing.length} shot frames, e.g. ${map[missing[0] - 1]}`); process.exit(1); }

const ALL = path.join(OUT, 'frames_all'), OV = path.join(OUT, 'overlay');
fs.mkdirSync(ALL, { recursive: true }); fs.mkdirSync(OV, { recursive: true });
for (const f of frames) {
  const dst = path.join(ALL, `f_${String(f).padStart(4, '0')}.png`);
  fs.rmSync(dst, { force: true }); fs.symlinkSync(map[f - 1], dst);
}

const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404).end(); return; }
  const type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2' }[path.extname(p)];
  res.writeHead(200, type ? { 'Content-Type': type } : {});
  fs.createReadStream(p).pipe(res);
}).listen(0, '127.0.0.1');
await new Promise((r) => server.once('listening', r));
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: true });
try {
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGE ERROR:', e.message));
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
  await page.goto(`http://127.0.0.1:${server.address().port}/overlay.html`, { waitUntil: 'networkidle0' });
  await page.waitForFunction('window.READY === true');
  for (const f of frames) {
    await page.evaluate((t) => window.renderFrame(t), (f - 1) / FPS);
    await page.screenshot({ path: path.join(OV, `o_${String(f).padStart(4, '0')}.png`), omitBackground: true });
  }
} finally { await browser.close(); server.close(); }

if (at) {
  for (const f of frames) {
    const n = String(f).padStart(4, '0');
    execFileSync(ffmpeg, ['-v', 'error', '-y', '-i', path.join(ALL, `f_${n}.png`), '-i', path.join(OV, `o_${n}.png`),
      '-filter_complex', 'overlay', '-frames:v', '1', path.join(OUT, `comp_${((f - 1) / FPS).toFixed(1)}.png`)]);
  }
  console.log('previews in', OUT);
} else {
  const out = path.join(OUT, upto ? 'preview.mp4' : 'voyager_reel.mp4');
  execFileSync(ffmpeg, ['-v', 'error', '-y', '-framerate', String(FPS), '-i', path.join(ALL, 'f_%04d.png'),
    '-framerate', String(FPS), '-i', path.join(OV, 'o_%04d.png'), ...(upto ? ['-frames:v', String(frames.length)] : []),
    '-filter_complex', '[0:v][1:v]overlay=format=auto,format=yuv420p',
    '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '18', '-movflags', '+faststart', out]);
  console.log('wrote', out);
}
