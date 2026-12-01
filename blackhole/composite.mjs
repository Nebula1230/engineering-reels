// Renders the text layer, adds bloom, composites onto the ray-traced frames -> out/blackhole_reel.mp4
//   node composite.mjs            -> out/fermi_paradox.mp4
//   node composite.mjs --frames 46,331  -> out/comp_<f>.png (preview)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import puppeteer from 'puppeteer-core';
import ffmpeg from 'ffmpeg-static';

const ROOT = path.dirname(new URL(import.meta.url).pathname);
const BL = path.join(ROOT, 'out');  // frames in out/frames
const OV = path.join(BL, 'overlay');
fs.mkdirSync(OV, { recursive: true });
const argv = process.argv;
const only = argv.includes('--frames') ? argv[argv.indexOf('--frames') + 1].split(',').map(Number) : null;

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

  const total = Math.round((await page.evaluate('window.DURATION')) * 30);
  const frames = only || Array.from({ length: total }, (_, i) => i + 1);
  for (const f of frames) {
    await page.evaluate((t) => window.renderFrame(t), (f - 1) / 30);
    await page.screenshot({ path: path.join(OV, `o_${String(f).padStart(4, '0')}.png`), omitBackground: true });
  }
} finally {
  await browser.close();
  server.close();
}

if (only) {
  for (const f of only) {
    const n = String(f).padStart(4, '0');
    execFileSync(ffmpeg, ['-v', 'error', '-y', '-i', path.join(BL, 'frames', `f_${n}.png`), '-i', path.join(OV, `o_${n}.png`),
      '-filter_complex', '[0:v]format=gbrp,split[a][b];[b]gblur=sigma=22[g];[a][g]blend=all_mode=screen:all_opacity=0.32,format=rgba[bl];[bl][1:v]overlay', '-frames:v', '1', path.join(BL, `comp_${f}.png`)]);
  }
  console.log('previews in', BL);
} else {
  const out = path.join(ROOT, 'out', 'blackhole_reel.mp4');
  execFileSync(ffmpeg, ['-v', 'error', '-y',
    '-framerate', '30', '-i', path.join(BL, 'frames', 'f_%04d.png'),
    '-framerate', '30', '-i', path.join(OV, 'o_%04d.png'),
    '-filter_complex', '[0:v]format=gbrp,split[a][b];[b]gblur=sigma=22[g];[a][g]blend=all_mode=screen:all_opacity=0.32,format=rgba[bl];[bl][1:v]overlay=format=auto,format=yuv420p',
    '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '17', '-movflags', '+faststart', out]);
  console.log('wrote', out);
}
