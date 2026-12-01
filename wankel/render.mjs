// Renders the scene headless, frame by frame, and encodes an Instagram-ready MP4.
//   node render.mjs [--page explainer.html]   -> out/<name>.mp4  (1080x1920, 30 fps)
//   node render.mjs [--page ...] --stills 0,2,5 -> out/<name>_still_<t>.png (quick previews)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import puppeteer from 'puppeteer-core';
import ffmpegPath from 'ffmpeg-static';

const ROOT = path.dirname(new URL(import.meta.url).pathname);
const OUT = path.join(ROOT, 'out');
fs.mkdirSync(OUT, { recursive: true });
const FPS = 30;
const argv = process.argv;
const PAGE = argv.includes('--page') ? argv[argv.indexOf('--page') + 1] : 'index.html';
const NAME = PAGE === 'index.html' ? 'wankel_loop_15s' : path.basename(PAGE, '.html');

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.woff2': 'font/woff2' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
}).listen(0, '127.0.0.1');
await new Promise((r) => server.once('listening', r));
const url = `http://127.0.0.1:${server.address().port}/${PAGE}`;

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/google-chrome',
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage();
page.on('pageerror', (e) => console.error('PAGE ERROR:', e.message));
page.on('console', (m) => m.type() === 'error' && console.error('CONSOLE:', m.text()));
await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
await page.goto(url, { waitUntil: 'networkidle0' });
await page.waitForFunction('window.READY === true', { timeout: 60000 });
const DURATION = await page.evaluate('window.DURATION');

const shot = async (t) => {
  await page.evaluate((t) => window.renderFrame(t), t);
  return page.screenshot({ type: 'png', omitBackground: false });
};

const stillsArg = process.argv.indexOf('--stills');
try {
  if (stillsArg > 0) {
    for (const t of process.argv[stillsArg + 1].split(',').map(Number)) {
      fs.writeFileSync(path.join(OUT, `${NAME}_still_${t}.png`), await shot(t));
      console.log('still', t);
    }
  } else {
    const outFile = path.join(OUT, `${NAME}.mp4`);
    const ff = spawn(ffmpegPath, [
      '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '17',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart', outFile,
    ], { stdio: ['pipe', 'ignore', 'inherit'] });
    const frames = FPS * DURATION;
    const t0 = Date.now();
    for (let i = 0; i < frames; i++) {
      const buf = await shot(i / FPS);
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
      if (i % 30 === 0) console.log(`frame ${i}/${frames}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end();
    await new Promise((r) => ff.on('close', r));
    console.log('wrote', outFile);
  }
} finally {
  await browser.close();
  server.close();
}
