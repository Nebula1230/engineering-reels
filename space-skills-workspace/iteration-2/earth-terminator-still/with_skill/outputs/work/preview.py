"""Fast numpy ray-cast preview of the composition (not a render): shares the exact camera/sun maths with earth_cover.py."""
import sys, os, math, numpy as np, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import earth_cover as EC, json, datetime
if len(sys.argv) > 2:
    o = json.loads(sys.argv[2]); o['utc'] = datetime.datetime.fromisoformat(o['utc']) if 'utc' in o else EC.SHOT['utc']; EC.SHOT.update(o)
W, H = 270, 480
def tex(n): return np.fromfile(os.path.join(os.path.dirname(__file__), n + '.raw'), np.uint8).reshape(1024, 2048, 3).astype(np.float32) / 255
day, night, cl = tex('daymap') ** 2.2, tex('nightmap') ** 2.2, tex('clouds')[..., 0]
pos, right, up, fwd = EC.camera_frame(EC.SHOT)
sun = EC.sun_ecef(EC.SHOT['utc'])
f = EC.SHOT['lens']; th = 18 / f; tw = th * W / H
ys, xs = np.mgrid[0:H, 0:W]
sx = ((xs + 0.5) / W * 2 - 1) * tw; sy = (1 - (ys + 0.5) / H * 2) * th
d = fwd + sx[..., None] * right + sy[..., None] * up; d /= np.linalg.norm(d, axis=-1, keepdims=True)
b = d @ pos; c = pos @ pos - EC.R_EARTH ** 2; disc = b * b - c
hit = (disc > 0) & (-b - np.sqrt(np.maximum(disc, 0)) > 0)
t = -b - np.sqrt(np.maximum(disc, 0)); P = pos + t[..., None] * d; Nn = P / EC.R_EARTH
lat = np.arcsin(np.clip(Nn[..., 2], -1, 1)); lon = np.arctan2(Nn[..., 1], Nn[..., 0])
u = ((lon / (2 * np.pi) + 0.5) * 2048).astype(int) % 2048; v = ((0.5 - lat / np.pi) * 1024).astype(int).clip(0, 1023)
ndl = Nn @ sun
cld = cl[v, u][..., None]
img = (day[v, u] * (1 - cld) + cld) * np.clip(ndl, 0, 1)[..., None] * 1.6
img += night[v, u] ** 2 * 6 * (ndl < 0)[..., None] * (1 - 0.75 * cld)
img *= hit[..., None]
# limb glow outside the disc
bimp = np.linalg.norm(pos[None, None] - (pos @ d.reshape(-1, 3).T).reshape(H, W)[..., None] * d, axis=-1)
Q = pos - (d @ pos)[..., None] * d; bimp = np.linalg.norm(Q, axis=-1)
alt = (bimp - EC.R_EARTH) / 0.024
s = (Q / bimp[..., None]) @ sun
glow = np.exp(-np.maximum(alt, 0)) * (alt > 0) * np.clip((s + 0.06) / 0.28, 0, 1)
img += glow[..., None] * np.array([0.1, 0.36, 1.0]) * 2
img = np.clip(img / (1 + img), 0, 1) ** (1 / 2.2) * 255
# guides: text-safe bands
img[200 * H // 1920, :] = [255, 0, 0]; img[1600 * H // 1920, :] = [255, 0, 0]
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'preview.png')
FF = os.path.expanduser('~/Documents/engineering-reels/wankel/node_modules/ffmpeg-static/ffmpeg')
subprocess.run([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-i', '-', out], input=img.astype(np.uint8).tobytes(), check=True)
print('sun', sun, 'subsolar lat %.1f lon %.1f' % (math.degrees(math.asin(sun[2])), math.degrees(math.atan2(sun[1], sun[0]))))
