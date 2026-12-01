// Renders the black-hole shader on the Intel GPU (headless Chrome + Vulkan).
//   node render.mjs --stills 2,10,20      -> out/still_<t>.png
//   node render.mjs                       -> out/frames/f_####.png (resumable)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';

const ROOT = path.dirname(new URL(import.meta.url).pathname);
const OUT = path.join(ROOT, 'out'); const FR = path.join(OUT, 'frames');
fs.mkdirSync(FR, { recursive: true });
const FPS = 30;
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404).end(); return; }
  const type = { '.html': 'text/html', '.js': 'text/javascript', '.png': 'image/png' }[path.extname(p)];
  res.writeHead(200, type ? { 'Content-Type': type } : {}); fs.createReadStream(p).pipe(res);
}).listen(0, '127.0.0.1');
await new Promise((r) => server.once('listening', r));
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: true, protocolTimeout: 600000,
  args: ['--use-angle=vulkan', '--enable-features=Vulkan', '--ignore-gpu-blocklist', '--enable-gpu'] });
try {
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGE ERROR:', e.message));
  page.on('console', (m) => m.type() === 'error' && console.error('CONSOLE:', m.text()));
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
  await page.goto(`http://127.0.0.1:${server.address().port}/index.html`, { waitUntil: 'networkidle0' });
  await page.waitForFunction('window.READY === true', { timeout: 120000 });
  const canvas = await page.$('#c');
  const argv = process.argv;
  const stills = argv.includes('--stills') ? argv[argv.indexOf('--stills') + 1].split(',').map(Number) : null;
  const total = Math.round((await page.evaluate('window.DURATION')) * FPS);
  const jobs = stills ? stills.map((t) => [t, path.join(OUT, `still_${t}.png`)])
                      : Array.from({ length: total }, (_, i) => [i / FPS, path.join(FR, `f_${String(i + 1).padStart(4, '0')}.png`)]);
  for (const [t, file] of jobs) {
    if (!stills && fs.existsSync(file)) continue;
    const t0 = Date.now();
    await page.evaluate((t) => window.renderFrame(t), t);
    await canvas.screenshot({ path: file });
    console.log(`FRAME t=${t.toFixed(2)} ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
} finally { await browser.close(); server.close(); }
