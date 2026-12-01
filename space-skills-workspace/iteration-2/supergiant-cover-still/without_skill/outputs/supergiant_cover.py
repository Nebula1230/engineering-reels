"""Red supergiant cover still (1080x1920) - Blender 4.5 Eevee + numpy post.

Usage:
  blender -b --factory-startup -P supergiant_cover.py -- [--pct 100] [--out DIR]

Pipeline
  1. Eevee renders a linear, transparent-film EXR:
       - star: displaced sphere, emission driven by a procedural temperature
         field (giant convection cells + granulation + hot plumes) fed into a
         Blackbody node, with physical-ish limb darkening and limb reddening.
       - envelope: a volume domain around the star carrying an emissive
         extended atmosphere with irregular plumes and a cold dust shell
         (absorbing + forward-scattering, lit by a point light at the core).
  2. numpy post (inside Blender's python): real Hipparcos starfield behind
     the alpha, multi-scale FFT bloom, ACES tone map, grade, vignette, grain,
     8-bit PNG.
"""
import bpy, sys, os, math, struct, zlib
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return type(default)(argv[argv.index(name) + 1]) if name in argv else default

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = arg("--out", HERE)
PCT = arg("--pct", 100)
SEED = arg("--seed", 7)
HIP = os.path.expanduser("~/Documents/engineering-reels/voyager/assets/hipparcos.tsv")
W, H = 1080, 1920

# ----------------------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = PCT
sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
ee = sc.eevee
ee.taa_render_samples = arg("--samples", 16)
ee.volumetric_tile_size = arg("--vtile", "4")
ee.volumetric_samples = arg("--vsamples", 64)
ee.volumetric_start = 1.2
ee.volumetric_end = 14.0
ee.volumetric_sample_distribution = 0.6
ee.use_volumetric_shadows = True
ee.volumetric_shadow_samples = 8

world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
sc.world = world

# ----------------------------------------------------------------------------- node helpers
class NB:
    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0
    def n(self, kind, **props):
        node = self.nt.nodes.new(kind)
        node.location = (self.x, 0); self.x += 40
        for k, v in props.items():
            setattr(node, k, v)
        return node
    def link(self, a, b):
        self.nt.links.new(a, b)
    def math(self, op, a, b=None, c=None):
        m = self.n("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = v
            else: self.link(v, m.inputs[i])
        return m.outputs[0]
    def vmath(self, op, a, b=None):
        m = self.n("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (tuple, list)): m.inputs[i].default_value = v
            else: self.link(v, m.inputs[i])
        return m.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else m.outputs["Vector"]
    def noise(self, vec, scale, detail=4.0, rough=0.5, distortion=0.0, w=None):
        t = self.n("ShaderNodeTexNoise", noise_dimensions="4D" if w is not None else "3D")
        self.link(vec, t.inputs["Vector"])
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
        t.inputs["Roughness"].default_value = rough
        t.inputs["Distortion"].default_value = distortion
        if w is not None: t.inputs["W"].default_value = w
        return t
    def voronoi(self, vec, scale, feature="F1", rand=1.0, w=None):
        t = self.n("ShaderNodeTexVoronoi", feature=feature,
                   voronoi_dimensions="4D" if w is not None else "3D")
        self.link(vec, t.inputs["Vector"])
        t.inputs["Scale"].default_value = scale
        t.inputs["Randomness"].default_value = rand
        if w is not None: t.inputs["W"].default_value = w
        return t
    def smooth(self, v, lo, hi):
        m = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP", clamp=True)
        self.link(v, m.inputs["Value"])
        m.inputs["From Min"].default_value = lo
        m.inputs["From Max"].default_value = hi
        return m.outputs["Result"]
    def warp(self, vec, scale, amount, w):
        t = self.noise(vec, scale, detail=3.0, rough=0.5, w=w)
        off = self.vmath("SUBTRACT", t.outputs["Color"], (0.5, 0.5, 0.5))
        off = self.vmath("SCALE", off); self.nt.nodes[-1].inputs["Scale"].default_value = amount
        return self.vmath("ADD", vec, off)

# ----------------------------------------------------------------------------- star
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=1.0)
star = bpy.context.object
star.name = "Star"
bpy.ops.object.shade_smooth()
tex = bpy.data.textures.new("lumps", "CLOUDS")
tex.noise_scale = 0.9
tex.noise_depth = 2
dm = star.modifiers.new("lumpy", "DISPLACE")
dm.texture = tex
dm.texture_coords = "LOCAL"
dm.strength = 0.045
dm.mid_level = 0.5
star.visible_shadow = False          # let the core light shine out into the dust

sm = bpy.data.materials.new("StarSurface")
b = NB(sm)
tc = b.n("ShaderNodeTexCoord")
P = tc.outputs["Object"]
Pw = b.warp(P, 1.3, 0.85, SEED + 0.1)
Pw2 = b.warp(Pw, 3.0, 0.30, SEED + 0.7)
# giant convection cells (Betelgeuse has only a handful across the disc)
big_edge = b.voronoi(Pw2, 2.4, "DISTANCE_TO_EDGE", 0.9, w=SEED + 0.3).outputs["Distance"]
big_f1 = b.voronoi(Pw2, 2.4, "F1", 0.9, w=SEED + 0.3).outputs["Distance"]
lanes = b.smooth(big_edge, 0.0, 0.16)                      # dark intergranular lanes
centres = b.math("SUBTRACT", 1.0, b.smooth(big_f1, 0.0, 0.75))  # hot upwelling centres
# medium cells
mid_edge = b.voronoi(b.warp(P, 6.0, 0.08, SEED + 1.9), 8.5, "DISTANCE_TO_EDGE", 1.0, w=SEED + 2.2).outputs["Distance"]
mid = b.smooth(mid_edge, 0.0, 0.12)
# fine granulation / turbulence
fine = b.noise(Pw, 22.0, detail=10.0, rough=0.62, w=SEED + 3.3).outputs["Fac"]
# a few large bright plumes (the 'hot spots' seen by interferometry)
hot = b.noise(P, 1.6, detail=2.0, rough=0.4, w=SEED + 5.1).outputs["Fac"]
hot = b.math("POWER", b.smooth(hot, 0.5, 0.78), 1.6)

heat = b.math("MULTIPLY", lanes, 0.30)
heat = b.math("ADD", heat, b.math("MULTIPLY", centres, 0.30))
heat = b.math("ADD", heat, b.math("MULTIPLY", mid, 0.16))
heat = b.math("ADD", heat, b.math("MULTIPLY", b.math("SUBTRACT", fine, 0.5), 0.75))
heat = b.math("ADD", heat, b.math("MULTIPLY", hot, 0.55))
# heat ~[-0.1, 1.4] -> photospheric temperature in K
T = b.math("MULTIPLY_ADD", heat, 1550.0, 1900.0)

# limb darkening / reddening: mu = cos(angle between normal and view)
geo = b.n("ShaderNodeNewGeometry")
mu = b.math("MAXIMUM", b.vmath("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"]), 0.0)
smu = b.math("SQRT", mu)
T = b.math("MULTIPLY", T, b.math("MULTIPLY_ADD", smu, 0.38, 0.62))
bb = b.n("ShaderNodeBlackbody")
b.link(T, bb.inputs["Temperature"])
# brightness ~ T^4, normalised to 3300 K, plus a mild extra limb term
tn = b.math("DIVIDE", T, 3300.0)
lum = b.math("POWER", tn, 4.0)
lum = b.math("MULTIPLY", lum, b.math("MULTIPLY_ADD", mu, 0.75, 0.25))
lum = b.math("MULTIPLY", lum, arg("--stark", 0.85))
em = b.n("ShaderNodeEmission")
b.link(bb.outputs["Color"], em.inputs["Color"])
b.link(lum, em.inputs["Strength"])
out = b.n("ShaderNodeOutputMaterial")
b.link(em.outputs[0], out.inputs["Surface"])
star.data.materials.append(sm)

# ----------------------------------------------------------------------------- envelope volume
bpy.ops.mesh.primitive_cube_add(size=2.0)
env = bpy.context.object
env.name = "Envelope"
env.scale = (4.2, 4.2, 4.2)
vm = bpy.data.materials.new("Envelope")
b = NB(vm)
tc = b.n("ShaderNodeTexCoord")
tc.object = star
P = tc.outputs["Object"]
r = b.vmath("LENGTH", P)
Pw = b.warp(P, 0.7, 0.9, SEED + 11.0)
Pw = b.warp(Pw, 2.2, 0.25, SEED + 12.0)
# --- hot extended atmosphere (chromosphere / MOLsphere) with ragged plumes
plume = b.noise(Pw, 1.5, detail=7.0, rough=0.58, w=SEED + 13.0).outputs["Fac"]
plume = b.math("POWER", b.smooth(plume, 0.42, 0.80), 2.0)
inner = b.math("EXPONENT", b.math("MULTIPLY", b.math("SUBTRACT", r, 1.0), -9.0))      # tight glow
outer = b.math("EXPONENT", b.math("MULTIPLY", b.math("SUBTRACT", r, 1.0), -2.6))      # long plumes
above = b.smooth(r, 0.97, 1.03)
glow = b.math("ADD", b.math("MULTIPLY", inner, 0.55), b.math("MULTIPLY", b.math("MULTIPLY", outer, plume), 1.6))
glow = b.math("MULTIPLY", glow, above)
emis = b.math("MULTIPLY", glow, arg("--envk", 0.07))
ebb = b.n("ShaderNodeBlackbody"); ebb.inputs["Temperature"].default_value = 2050.0
ve = b.n("ShaderNodeEmission")
b.link(ebb.outputs["Color"], ve.inputs["Color"])
b.link(emis, ve.inputs["Strength"])
# --- cold dust shell: filaments + clumps between ~1.35 and ~3.8 R*
d1 = b.noise(b.warp(P, 0.9, 0.8, SEED + 21.0), 1.1, detail=8.0, rough=0.62, w=SEED + 22.0).outputs["Fac"]
dust = b.math("POWER", b.smooth(d1, 0.54, 0.72), 1.8)
fil = b.voronoi(b.warp(P, 1.4, 0.5, SEED + 23.0), 2.0, "DISTANCE_TO_EDGE", 1.0, w=SEED + 24.0).outputs["Distance"]
fil = b.math("SUBTRACT", 1.0, b.smooth(fil, 0.0, 0.10))
dust = b.math("ADD", dust, b.math("MULTIPLY", fil, b.math("MULTIPLY", b.smooth(d1, 0.40, 0.6), 0.6)))
band = b.math("MULTIPLY", b.smooth(r, 1.25, 1.7), b.math("SUBTRACT", 1.0, b.smooth(r, 2.6, 4.0)))
dust = b.math("MULTIPLY", dust, band)
dens = b.math("MULTIPLY", dust, arg("--dustk", 0.5))
pv = b.n("ShaderNodeVolumeScatter")
pv.inputs["Color"].default_value = (1.0, 0.62, 0.42, 1.0)
pv.inputs["Anisotropy"].default_value = 0.55
b.link(dens, pv.inputs["Density"])
ab = b.n("ShaderNodeVolumeAbsorption")
ab.inputs["Color"].default_value = (0.55, 0.35, 0.25, 1.0)
b.link(b.math("MULTIPLY", dens, 0.9), ab.inputs["Density"])
add1 = b.n("ShaderNodeAddShader"); b.link(ve.outputs[0], add1.inputs[0]); b.link(pv.outputs[0], add1.inputs[1])
add2 = b.n("ShaderNodeAddShader"); b.link(add1.outputs[0], add2.inputs[0]); b.link(ab.outputs[0], add2.inputs[1])
out = b.n("ShaderNodeOutputMaterial")
b.link(add2.outputs[0], out.inputs["Volume"])
env.data.materials.append(vm)

# core light that illuminates the dust (star mesh casts no shadow)
ld = bpy.data.lights.new("Core", "POINT")
ld.energy = arg("--lightk", 70.0)
ld.color = (1.0, 0.55, 0.30)
ld.shadow_soft_size = 0.95
ld.volume_factor = 1.0
lo = bpy.data.objects.new("Core", ld)
sc.collection.objects.link(lo)

# ----------------------------------------------------------------------------- camera
cd = bpy.data.cameras.new("Cam")
cd.lens = 50.0
cd.sensor_fit = "VERTICAL"
cd.sensor_height = 36.0
cd.clip_start = 0.1; cd.clip_end = 100
cam = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0.0, -4.6, 0.0)
cam.rotation_euler = (math.radians(90), 0, math.radians(0))
# star sits low and slightly right; headroom for title above
cd.shift_x = -0.10
cd.shift_y = 0.17
star.rotation_euler = (math.radians(18), math.radians(-12), math.radians(40))

exr = os.path.join(OUT, "_render.exr")
sc.render.image_settings.file_format = "OPEN_EXR"
sc.render.image_settings.color_depth = "32"
sc.render.image_settings.color_mode = "RGBA"
sc.render.filepath = exr
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "_scene.blend"))
bpy.ops.render.render(write_still=True)

# ----------------------------------------------------------------------------- post
img = bpy.data.images.load(exr)
w, h = img.size
buf = np.empty(w * h * 4, np.float32)
img.pixels.foreach_get(buf)
rgba = buf.reshape(h, w, 4)[::-1].astype(np.float64)   # top-down
rgb, alpha = rgba[..., :3], np.clip(rgba[..., 3:4], 0, 1)
s = w / W

# real starfield (Hipparcos) - gnomonic projection of a rich Milky Way field
def starfield():
    ra, de, vm_, bv = [], [], [], []
    with open(HIP) as f:
        for line in f:
            if line.startswith("#") or not line.strip(): continue
            p = line.split("\t")
            try:
                ra.append(float(p[1])); de.append(float(p[2])); vm_.append(float(p[3]))
                bv.append(float(p[4]) if p[4].strip() else 0.6)
            except (ValueError, IndexError):
                continue
    ra, de, vm_, bv = map(np.array, (ra, de, vm_, bv))
    ra0, de0 = math.radians(296.0), math.radians(28.0)   # Cygnus / Vulpecula star clouds
    a, d = np.radians(ra), np.radians(de)
    cosc = math.sin(de0) * np.sin(d) + math.cos(de0) * np.cos(d) * np.cos(a - ra0)
    x = np.cos(d) * np.sin(a - ra0) / cosc
    y = (math.cos(de0) * np.sin(d) - math.sin(de0) * np.cos(d) * np.cos(a - ra0)) / cosc
    rot = math.radians(28)
    x, y = x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot)
    fov = math.tan(math.radians(22))                    # half-height of field
    px = (w / 2) + x / fov * (h / 2)
    py = (h / 2) - y / fov * (h / 2)
    m = (cosc > 0) & (px > -5) & (px < w + 5) & (py > -5) & (py < h + 5)
    px, py, vm_, bv = px[m], py[m], vm_[m], bv[m]
    # B-V -> temperature (Ballesteros) -> rough blackbody RGB
    T = 4600 * (1 / (0.92 * bv + 1.7) + 1 / (0.92 * bv + 0.62))
    t = np.clip(T, 2500, 20000)
    col = np.stack([np.clip(1.0 - (t - 6500) / 30000, 0.55, 1.0),
                    np.clip(0.75 + (t - 4500) / 12000, 0.55, 1.0),
                    np.clip(0.35 + (t - 3500) / 6000, 0.30, 1.0)], 1)
    col /= col.max(1, keepdims=True)
    flux = np.minimum(10 ** (-0.4 * (vm_ - 6.0)), 12.0)
    field = np.zeros((h, w, 3))
    ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
    fx, fy = px - ix, py - iy
    for dx, dy, wt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        X, Y = np.clip(ix + dx, 0, w - 1), np.clip(iy + dy, 0, h - 1)
        np.add.at(field, (Y, X), col * (flux * wt)[:, None])
    return field

def gblur(im, sigma):
    """Gaussian blur via FFT with reflect-free zero padding."""
    pad = int(3 * sigma)
    H2, W2 = im.shape[0] + 2 * pad, im.shape[1] + 2 * pad
    fy = np.fft.fftfreq(H2)[:, None]; fx = np.fft.rfftfreq(W2)[None, :]
    k = np.exp(-2 * (math.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))
    outp = np.empty_like(im)
    for c in range(im.shape[2]):
        p = np.zeros((H2, W2)); p[pad:pad + im.shape[0], pad:pad + im.shape[1]] = im[..., c]
        outp[..., c] = np.fft.irfft2(np.fft.rfft2(p) * k, s=(H2, W2))[pad:pad + im.shape[0], pad:pad + im.shape[1]]
    return outp

stars = starfield()
stars = gblur(stars, 0.7 * s) * (2 * math.pi * (0.7 * s) ** 2) ** 0.0
# faint, blurred unresolved-star haze from the same catalogue density
haze = gblur(stars, 40 * s) * 3.0
lin = rgb + (stars + haze * 0.3) * (1.0 - alpha)

# bloom: energy-preserving-ish multi-scale glow
bloom = (gblur(lin, 6 * s) * 0.30 + gblur(lin, 24 * s) * 0.22 +
         gblur(lin, 80 * s) * 0.16 + gblur(lin, 240 * s) * 0.12)
lin = lin * 0.82 + bloom

EXPOSURE = arg("--exposure", 0.85)
x = lin * EXPOSURE
aces = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
# grade: cool, deep shadows against the warm star; gentle S-curve
lum = (aces @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
shadow = np.clip(1 - lum * 4, 0, 1)
aces = aces + shadow * np.array([-0.004, 0.004, 0.016]) * 1.0
aces = np.clip(aces, 0, 1)
aces = aces + 0.06 * (aces - aces ** 2) * (aces - 0.5) * 4  # mild contrast
# vignette
yy, xx = np.mgrid[0:h, 0:w]
vr = np.sqrt(((xx - w * 0.55) / (w * 0.75)) ** 2 + ((yy - h * 0.55) / (h * 0.70)) ** 2)
aces *= np.clip(1.0 - 0.45 * vr ** 2.2, 0.35, 1.0)[..., None]
srgb = np.where(aces <= 0.0031308, aces * 12.92, 1.055 * np.power(np.clip(aces, 0, 1), 1 / 2.4) - 0.055)
rng = np.random.default_rng(SEED)
srgb = srgb + rng.normal(0, 0.008, srgb.shape)
out8 = (np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)

def write_png(path, a):
    hh, ww, _ = a.shape
    raw = b"".join(b"\x00" + a[i].tobytes() for i in range(hh))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", ww, hh, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

name = arg("--name", "cover.png")
write_png(os.path.join(OUT, name), out8)
print("WROTE", os.path.join(OUT, name), w, h)
