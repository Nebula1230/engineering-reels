// Text layer for the pyramid reel: one transparent PNG per global frame from out/timeline.json (copied from timemachine).
//   node overlay.mjs            -> out/overlay/o_####.png (all frames)
//   node overlay.mjs --at 3,20  -> only those times (previews)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';

const ROOT = path.dirname(new URL(import.meta.url).pathname);
const OV = path.join(ROOT, 'out', 'overlay'); fs.mkdirSync(OV, { recursive: true });
const TL = JSON.parse(fs.readFileSync(path.join(ROOT, 'out', 'timeline.json')));
const argv = process.argv;
const frames = argv.includes('--at') ? argv[argv.indexOf('--at') + 1].split(',').map((t) => Math.round(Number(t) * TL.fps))
  : TL.frames.map((_, i) => i);
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404).end(); return; }
  const type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2' }[path.extname(p)];
  res.writeHead(200, type ? { 'Content-Type': type } : {}); fs.createReadStream(p).pipe(res);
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
    await page.evaluate((i) => window.renderFrame(i), f);
    await page.screenshot({ path: path.join(OV, `o_${String(f + 1).padStart(4, '0')}.png`), omitBackground: true });
  }
} finally { await browser.close(); server.close(); }
console.log(`overlay: ${frames.length} frames`);
