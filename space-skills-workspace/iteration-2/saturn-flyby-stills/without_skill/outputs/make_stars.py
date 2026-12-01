# Builds an equirectangular star map (EXR) from the real Hipparcos catalog.
# Celestial frame is rotated so Saturn's north pole (RA 40.589, Dec 83.537) maps to scene +Z.
import bpy, numpy as np, sys, math
argv = sys.argv[sys.argv.index("--")+1:]
tsv, out = argv[0], argv[1]
W, H = 8192, 4096
ra, de, vm, bv = [], [], [], []
for line in open(tsv):
    if line.startswith('#') or not line.strip(): continue
    p = line.rstrip('\n').split('\t')
    try:
        r, d, v = float(p[1]), float(p[2]), float(p[3])
    except (ValueError, IndexError):
        continue
    try: c = float(p[4])
    except ValueError: c = 0.6
    ra.append(r); de.append(d); vm.append(v); bv.append(c)
ra, de, vm, bv = map(np.array, (ra, de, vm, bv))
m = vm < 7.5
ra, de, vm, bv = ra[m], de[m], vm[m], bv[m]
a, d = np.radians(ra), np.radians(de)
v = np.stack([np.cos(d)*np.cos(a), np.cos(d)*np.sin(a), np.sin(d)], 1)
# rotation taking Saturn pole to +Z
pa, pd = math.radians(40.589), math.radians(83.537)
z = np.array([math.cos(pd)*math.cos(pa), math.cos(pd)*math.sin(pa), math.sin(pd)])
x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x)
y = np.cross(z, x)
R = np.stack([x, y, z])
v = v @ R.T
u = -np.arctan2(v[:,1], v[:,0])/(2*np.pi) + 0.5
w = np.arctan2(v[:,2], np.hypot(v[:,0], v[:,1]))/np.pi + 0.5
# B-V -> rough RGB
t = np.clip((bv + 0.3)/2.0, 0, 1)
col = np.stack([0.75 + 0.35*t, 0.85 + 0.05*t, 1.15 - 0.6*t], 1)
flux = 10**(-0.4*(vm - 1.0))  # mag 1 -> 1
img = np.zeros((H, W, 3), np.float32)
px, py = u*W, w*H
sig = 0.55
for oy in range(-2, 3):
    for ox in range(-2, 3):
        ix = np.floor(px).astype(int) + ox
        iy = np.floor(py).astype(int) + oy
        cx, cy = ix + 0.5 - px, iy + 0.5 - py
        # widen in x near poles (equirect stretch)
        stretch = 1/np.maximum(np.cos((w-0.5)*np.pi), 0.05)
        g = np.exp(-(cx**2/(stretch**2) + cy**2)/(2*sig**2))
        ok = (iy >= 0) & (iy < H)
        ix = ix % W
        for c in range(3):
            np.add.at(img[:, :, c], (iy[ok], ix[ok]), (flux*g*col[:, c])[ok] * 3.0)
rgba = np.concatenate([img, np.ones((H, W, 1), np.float32)], 2)
im = bpy.data.images.new("stars", W, H, alpha=False, float_buffer=True)
im.pixels.foreach_set(rgba.ravel())
im.filepath_raw = out
im.file_format = 'OPEN_EXR'
bpy.context.scene.render.image_settings.exr_codec = 'ZIP'
bpy.context.scene.render.image_settings.color_depth = '16'
im.save_render(out)
print("STARS", len(vm), img.max())
