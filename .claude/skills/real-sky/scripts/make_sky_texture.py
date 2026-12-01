"""Equirectangular sky (galactic coordinates) from the real Hipparcos catalogue plus a Milky Way band.
  python make_sky.py -> assets/sky_8k.png (8192x4096, sRGB)
"""
import math, subprocess, numpy as np
W, H = 8192, 4096
rows = []
for line in open(__import__('os').environ.get('HIPPARCOS_TSV', __import__('os').path.expanduser('~/Documents/engineering-reels/voyager/assets/hipparcos.tsv'))):
    p = line.rstrip('\n').split('\t')
    if len(p) < 5 or not p[0].strip().isdigit(): continue
    try: rows.append((float(p[1]), float(p[2]), float(p[3]), float(p[4]) if p[4].strip() else 0.6))
    except ValueError: pass
d = np.array(rows)
ra, de = np.radians(d[:, 0]), np.radians(d[:, 1])
v = np.stack([np.cos(de) * np.cos(ra), np.cos(de) * np.sin(ra), np.sin(de)], -1)
Rg = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],          # ICRS -> galactic (Hipparcos intro, vol. 1)
               [ 0.4941094279, -0.4448296300,  0.7469822445],
               [-0.8676661490, -0.1980763734,  0.4559837762]])
g = v @ Rg.T
l = np.arctan2(g[:, 1], g[:, 0]); b = np.arcsin(np.clip(g[:, 2], -1, 1))
x = ((0.5 - l / (2 * math.pi)) % 1.0) * W; y = (0.5 - b / math.pi) * H
V, BV = d[:, 2], np.clip(d[:, 3], -0.4, 2.0)
T = 4600 * (1 / (0.92 * BV + 1.7) + 1 / (0.92 * BV + 0.62))
def bb(T):                                                            # blackbody -> linear RGB (approximation)
    t = T / 100.0
    r = np.where(t <= 66, 255, 329.7 * (t - 60) ** -0.1332)
    gg = np.where(t <= 66, 99.47 * np.log(t) - 161.1, 288.1 * (t - 60) ** -0.0755)
    bl = np.where(t >= 66, 255, np.where(t <= 19, 0, 138.5 * np.log(t - 10) - 305.0))
    c = np.clip(np.stack([r, gg, bl], -1) / 255.0, 0, 1)
    return c ** 2.2
col = bb(T) * np.clip(10 ** (-0.4 * (V - 1.5)), 0.004, 8)[:, None] * 1.6
img = np.zeros((H, W, 3), np.float32)
xi, yi = np.clip(x.astype(int), 0, W - 1), np.clip(y.astype(int), 0, H - 1)
for dx, dy, w in ((0, 0, 1.0), (1, 0, .35), (-1, 0, .35), (0, 1, .35), (0, -1, .35), (1, 1, .12), (-1, -1, .12), (1, -1, .12), (-1, 1, .12)):
    np.add.at(img, ((yi + dy) % H, (xi + dx) % W), col * w)
# Milky Way: band along b = 0, brighter towards the galactic centre (l = 0 at image centre), with dust lanes
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
bb_ = (0.5 - yy / H) * math.pi; ll = (0.5 - xx / W) * 2 * math.pi
rng = np.random.default_rng(1)
def fbm(shape, octaves=6):
    out = np.zeros(shape, np.float32); amp = 1.0
    for o in range(octaves):
        n = rng.random((4 * 2 ** o, 8 * 2 ** o)).astype(np.float32)
        ys = np.linspace(0, n.shape[0] - 1, shape[0]); xs = np.linspace(0, n.shape[1] - 1, shape[1])
        n = np.array([np.interp(xs, np.arange(n.shape[1]), row) for row in n])
        n = np.array([np.interp(ys, np.arange(n.shape[0]), n[:, j]) for j in range(n.shape[1])]).T
        out += amp * n; amp *= 0.5
    return out / 2.0
small = fbm((512, 1024))
noise = np.kron(small, np.ones((H // 512, W // 1024), np.float32))
band = np.exp(-np.abs(bb_) / math.radians(6.5)) * (0.35 + 1.4 * np.exp(-(((ll + math.pi) % (2 * math.pi) - math.pi) / 1.1) ** 2))
dust = np.clip(1.25 - 1.6 * np.exp(-np.abs(bb_) / math.radians(1.4)) * noise, 0.15, 1.0)
mw = (band * (0.55 + 0.9 * noise) * dust * 0.10)[..., None] * np.array([0.82, 0.85, 1.0], np.float32)
img += mw
img = np.clip(img, 0, 1) ** (1 / 2.2)
raw = (img * 255).astype(np.uint8).tobytes()
subprocess.run([__import__('os').environ.get('FFMPEG', __import__('os').path.expanduser('~/Documents/engineering-reels/wankel/node_modules/ffmpeg-static/ffmpeg')), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                '-s', f'{W}x{H}', '-i', '-', __import__('os').environ.get('SKY_OUT', 'sky_8k.png')], input=raw, check=True)
print('stars', len(d), '-> assets/sky_8k.png')
