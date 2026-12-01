"""Earth at the terminator - cover still (1080x1920) for a space Reel.

Blender 4.5, Cycles CPU, everything procedural except the NASA-derived
Solar System Scope textures (CC BY 4.0) and the Hipparcos star catalogue.

Usage:
  blender -b --factory-startup -P earth_terminator.py -- \
      --out cover.png --pct 100 --samples 128

Scene (units: 1 = Earth radius, Earth-fixed frame, +Z north, +X lon 0):
  * Earth sphere: day map lit by a sun lamp, ocean/land roughness split for a
    sun-glint, city lights emitted only past the terminator.
  * Cloud shell (r=1.004): alpha from cloud map, casts shadows, hides lights.
  * Atmosphere shell (r=1.05): analytic single-scatter look computed per ray
    from the ray's closest approach to Earth's centre (independent of the
    shell tessellation). Its transparent colour also reddens sunlight passing
    through it (shadow rays), so the ground goes orange at the terminator.
  * Stars: real Hipparcos stars projected through the camera in numpy, added
    in the compositor only where nothing opaque is in front.
"""
import bpy, sys, os, math, argparse
import numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="cover.png")
ap.add_argument("--pct", type=int, default=100)
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--threads", type=int, default=0)
args = ap.parse_args(argv)

HOME = os.path.expanduser("~/Documents/engineering-reels")
ASSETS = os.path.join(HOME, "assets")
STARS_TSV = os.path.join(HOME, "voyager/assets/hipparcos.tsv")
OUTDIR = os.path.dirname(os.path.abspath(args.out))

W, H = 1080, 1920

# ---------------------------------------------------------------- geometry ---
def geo(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    return Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)))

# Evening over Europe, late summer: subsolar point 8N 95W.
SUN_DIR = geo(10.0, -100.0).normalized()

# Camera: ~8,300 km above the western Sahara, pitched north so the limb arcs
# across the upper frame, rolled so the terminator runs diagonally.
CAM_NADIR = (27.0, 6.0)
CAM_DIST = 2.30
CAM_PITCH = 16.0     # deg toward north
CAM_ROLL = -14.0     # deg
CAM_FOCAL = 30.0     # mm with 36 mm vertical sensor

R_CLOUD = 1.004
R_ATM = 1.05
H_SCALE = 0.0055     # artistic scale height (~35 km) so the glow reads on phones
TAU0 = (0.045, 0.11, 0.27)   # vertical optical depth R,G,B (Rayleigh-like)

# ------------------------------------------------------------------ reset ----
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def sphere(name, r, seg, rings):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=r)
    ob = bpy.context.active_object
    ob.name = name
    bpy.ops.object.shade_smooth()
    return ob

# --------------------------------------------------------------- node utils --
class NB:
    """Tiny node-building helper."""
    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes
        self.l = tree.links

    def node(self, kind, **props):
        nd = self.n.new(kind)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.l.new(a, b)

    def _in(self, nd, i, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, nd.inputs[i])
        else:
            nd.inputs[i].default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(nd, 0, a)
        self._in(nd, 1, b)
        if c is not None:
            self._in(nd, 2, c)
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.node("ShaderNodeVectorMath", operation=op)
        self._in(nd, 0, a)
        if b is not None:
            self._in(nd, 1, b)
        if scale is not None:
            self._in(nd, 3, scale)
        out = "Value" if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else "Vector"
        return nd.outputs[out]

    def smooth(self, x, a, b, lo=0.0, hi=1.0):
        nd = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self._in(nd, 0, x)
        nd.inputs[1].default_value = a
        nd.inputs[2].default_value = b
        nd.inputs[3].default_value = lo
        nd.inputs[4].default_value = hi
        return nd.outputs[0]

    def combine(self, x, y, z):
        nd = self.node("ShaderNodeCombineXYZ")
        self._in(nd, 0, x); self._in(nd, 1, y); self._in(nd, 2, z)
        return nd.outputs[0]

    def separate(self, v):
        nd = self.node("ShaderNodeSeparateXYZ")
        self._in(nd, 0, v)
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]


def equirect_uv(nb):
    """Object-space direction -> equirectangular UV (lon 0 at u=0.5)."""
    tc = nb.node("ShaderNodeTexCoord")
    d = nb.vmath("NORMALIZE", tc.outputs["Object"])
    x, y, z = nb.separate(d)
    lon = nb.math("ARCTAN2", y, x)
    u = nb.math("ADD", nb.math("DIVIDE", lon, 2 * math.pi), 0.5)
    lat = nb.math("ARCSINE", z)
    v = nb.math("ADD", nb.math("DIVIDE", lat, math.pi), 0.5)
    return nb.combine(u, v, 0.0)


def image_tex(nb, path, uv, colorspace="sRGB"):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    nd = nb.node("ShaderNodeTexImage", interpolation="Linear", extension="REPEAT")
    nd.image = img
    nb.link(uv, nd.inputs[0])
    return nd


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, NB(m.node_tree)

# ------------------------------------------------------------------ Earth ----
earth = sphere("Earth", 1.0, 512, 256)
mat, nb = new_mat("EarthMat")
uv = equirect_uv(nb)
day = image_tex(nb, os.path.join(ASSETS, "8k_earth_daymap.jpg"), uv)
night = image_tex(nb, os.path.join(ASSETS, "8k_earth_nightmap.jpg"), uv)

geom = nb.node("ShaderNodeNewGeometry")
ndl = nb.vmath("DOT_PRODUCT", geom.outputs["Normal"], tuple(SUN_DIR))

# Ocean mask from the day map (oceans are distinctly blue, land is not).
sep = nb.node("ShaderNodeSeparateColor")
nb.link(day.outputs["Color"], sep.inputs[0])
b_minus_r = nb.math("SUBTRACT", sep.outputs[2], sep.outputs[0])
ocean = nb.smooth(b_minus_r, 0.012, 0.035)
rough = nb.math("ADD", 0.82, nb.math("MULTIPLY", ocean, -0.52))   # land .82, ocean .30
spec = nb.math("ADD", 0.15, nb.math("MULTIPLY", ocean, 0.55))

# Slight grade on the day map: a touch of saturation/contrast.
hsv = nb.node("ShaderNodeHueSaturation")
hsv.inputs["Saturation"].default_value = 1.12
hsv.inputs["Value"].default_value = 1.0
nb.link(day.outputs["Color"], hsv.inputs["Color"])
bc = nb.node("ShaderNodeBrightContrast")
bc.inputs["Contrast"].default_value = 0.08
nb.link(hsv.outputs[0], bc.inputs["Color"])

# City lights: only where the sun is below the horizon; warm sodium tint,
# gamma to kill the faint baseline in the night map.
night_mask = nb.smooth(ndl, -0.10, 0.02, 1.0, 0.0)
gam = nb.node("ShaderNodeGamma")
gam.inputs["Gamma"].default_value = 1.6
nb.link(night.outputs["Color"], gam.inputs["Color"])
tint = nb.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
tint.inputs["Factor"].default_value = 1.0
nb.link(gam.outputs[0], tint.inputs["A"])
tint.inputs["B"].default_value = (1.0, 0.76, 0.48, 1.0)
emis_strength = nb.math("MULTIPLY", night_mask, 6.0)

bsdf = nb.node("ShaderNodeBsdfPrincipled")
nb.link(bc.outputs[0], bsdf.inputs["Base Color"])
nb.link(rough, bsdf.inputs["Roughness"])
nb.link(spec, bsdf.inputs["Specular IOR Level"])
nb.link(tint.outputs["Result"], bsdf.inputs["Emission Color"])
nb.link(emis_strength, bsdf.inputs["Emission Strength"])
out = nb.node("ShaderNodeOutputMaterial")
nb.link(bsdf.outputs[0], out.inputs["Surface"])
earth.data.materials.append(mat)

# ----------------------------------------------------------------- Clouds ----
clouds = sphere("Clouds", R_CLOUD, 512, 256)
cmat, nb = new_mat("CloudMat")
uv = equirect_uv(nb)
ctex = image_tex(nb, os.path.join(ASSETS, "8k_earth_clouds.jpg"), uv, "Non-Color")
c_alpha = nb.math("POWER", nb.smooth(ctex.outputs["Color"], 0.08, 0.95), 1.25)
c_alpha = nb.math("MULTIPLY", c_alpha, 0.97)
cb = nb.node("ShaderNodeBsdfPrincipled")
cb.inputs["Base Color"].default_value = (0.92, 0.93, 0.95, 1.0)
cb.inputs["Roughness"].default_value = 1.0
cb.inputs["Specular IOR Level"].default_value = 0.1
nb.link(c_alpha, cb.inputs["Alpha"])
out = nb.node("ShaderNodeOutputMaterial")
nb.link(cb.outputs[0], out.inputs["Surface"])
clouds.data.materials.append(cmat)
clouds.rotation_euler[2] = math.radians(0.0)

# ------------------------------------------------------------- Atmosphere ----
atm = sphere("Atmosphere", R_ATM, 192, 96)
amat, nb = new_mat("AtmMat")
g = nb.node("ShaderNodeNewGeometry")
P = g.outputs["Position"]
I = g.outputs["Incoming"]                      # unit, points back along the ray
t = nb.vmath("DOT_PRODUCT", P, I)              # distance to closest approach
Q = nb.vmath("SUBTRACT", P, nb.vmath("SCALE", I, scale=t))
b = nb.vmath("LENGTH", Q)                      # impact parameter
h = nb.math("MAXIMUM", nb.math("SUBTRACT", b, 1.0), 0.0)
mu = nb.math("SQRT", nb.math("MAXIMUM", nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", b, b)), 0.0))
CMAX = math.sqrt(2 * math.pi / H_SCALE)        # grazing chord / vertical column
column = nb.math("DIVIDE", nb.math("EXPONENT", nb.math("DIVIDE", h, -H_SCALE)),
                 nb.math("MAXIMUM", mu, 1.0 / CMAX))
# rays missing the planet cross the shell twice -> half transmission per face
misses = nb.math("GREATER_THAN", b, 1.0)
DISK_HAZE = 0.38
face_k = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", misses, 0.5))

# sun illumination of the scattering column (direction of closest approach)
# point where the ray meets the ground (or closest approach for limb rays)
X = nb.vmath("ADD", Q, nb.vmath("SCALE", I, scale=mu))
s = nb.vmath("DOT_PRODUCT", nb.vmath("NORMALIZE", X), tuple(SUN_DIR))
lit = nb.math("POWER", nb.smooth(s, -0.20, 0.10), 1.5)
# over the disk the haze is kept subtle so the ground keeps its contrast
disk_k = nb.math("ADD", DISK_HAZE, nb.math("MULTIPLY", misses, 1.0 - DISK_HAZE))
sun_col = nb.math("MINIMUM", nb.math("DIVIDE", 1.0, nb.math("MAXIMUM", nb.math("ADD", s, 0.06), 0.025)), 40.0)

front = nb.math("SUBTRACT", 1.0, g.outputs["Backfacing"])
GAIN = 1.25
em_ch, tr_ch = [], []
for tau in TAU0:
    scat = nb.math("SUBTRACT", 1.0, nb.math("EXPONENT", nb.math("MULTIPLY", column, -tau)))
    sun_t = nb.math("EXPONENT", nb.math("MULTIPLY", sun_col, -tau * 0.9))
    e = nb.math("MULTIPLY", nb.math("MULTIPLY", scat, sun_t), nb.math("MULTIPLY", lit, front))
    em_ch.append(nb.math("MULTIPLY", nb.math("MULTIPLY", e, disk_k), GAIN))
    tr_ch.append(nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("MULTIPLY", column, face_k), -tau * 0.55)))

# faint green airglow line ~100 km up on the night limb
airglow = nb.math("MULTIPLY",
                  nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("ABSOLUTE", nb.math("SUBTRACT", h, 0.0165)), -1.0 / 0.0022)),
                  nb.math("MULTIPLY", nb.smooth(s, -0.05, -0.25), front))
ag = (0.010, 0.030, 0.014)
em_ch = [nb.math("ADD", em_ch[i], nb.math("MULTIPLY", airglow, ag[i])) for i in range(3)]

emis_rgb = nb.node("ShaderNodeCombineColor")
for i in range(3):
    nb.link(em_ch[i], emis_rgb.inputs[i])
tr_rgb = nb.node("ShaderNodeCombineColor")
for i in range(3):
    nb.link(tr_ch[i], tr_rgb.inputs[i])

emis = nb.node("ShaderNodeEmission")
nb.link(emis_rgb.outputs[0], emis.inputs["Color"])
emis.inputs["Strength"].default_value = 1.0
transp = nb.node("ShaderNodeBsdfTransparent")
nb.link(tr_rgb.outputs[0], transp.inputs["Color"])
add = nb.node("ShaderNodeAddShader")
nb.link(transp.outputs[0], add.inputs[0])
nb.link(emis.outputs[0], add.inputs[1])
out = nb.node("ShaderNodeOutputMaterial")
nb.link(add.outputs[0], out.inputs["Surface"])
atm.data.materials.append(amat)
atm.visible_diffuse = False
atm.visible_glossy = False

# -------------------------------------------------------------------- Sun ----
sun_data = bpy.data.lights.new("Sun", "SUN")
sun_data.energy = 4.0
sun_data.angle = math.radians(0.53)
sun_data.color = (1.0, 0.98, 0.95)
sun = bpy.data.objects.new("Sun", sun_data)
scene.collection.objects.link(sun)
sun.rotation_euler = SUN_DIR.to_track_quat("Z", "Y").to_euler()

# ----------------------------------------------------------------- Camera ----
cam_data = bpy.data.cameras.new("Cam")
cam_data.sensor_fit = "VERTICAL"
cam_data.sensor_height = 36.0
cam_data.lens = CAM_FOCAL
cam_data.clip_start = 0.01
cam_data.clip_end = 100.0
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

lat0, lon0 = CAM_NADIR
nadir = geo(lat0, lon0)
la, lo = math.radians(lat0), math.radians(lon0)
north = Vector((-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)))
p = math.radians(CAM_PITCH)
fwd = (-nadir * math.cos(p) + north * math.sin(p)).normalized()
up = (north * math.cos(p) + nadir * math.sin(p)).normalized()
roll = Matrix.Rotation(math.radians(CAM_ROLL), 3, fwd)
up = (roll @ up).normalized()
right = fwd.cross(up).normalized()
rot = Matrix((right, up, -fwd)).transposed()
cam.matrix_world = Matrix.Translation(nadir * CAM_DIST) @ rot.to_4x4()

# ---------------------------------------------------------------- Render -----
scene.render.engine = "CYCLES"
cy = scene.cycles
cy.device = "CPU"
cy.samples = args.samples
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces = 3
cy.diffuse_bounces = 1
cy.glossy_bounces = 1
cy.transmission_bounces = 0
cy.transparent_max_bounces = 12
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.filter_width = 1.2
if args.threads:
    scene.render.threads_mode = "FIXED"
    scene.render.threads = args.threads
scene.render.resolution_x = W
scene.render.resolution_y = H
scene.render.resolution_percentage = args.pct
scene.render.film_transparent = True

world = bpy.data.worlds.new("World")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
scene.world = world

scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.5
scene.display_settings.display_device = "sRGB"

# ------------------------------------------------------------------ Stars ----
def star_image():
    rw, rh = int(W * args.pct / 100), int(H * args.pct / 100)
    ra, de, vm, bv = [], [], [], []
    with open(STARS_TSV) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            try:
                r_, d_, v_ = float(parts[1]), float(parts[2]), float(parts[3])
            except ValueError:
                continue
            try:
                c_ = float(parts[4])
            except ValueError:
                c_ = 0.6
            if v_ > 6.8:
                continue
            ra.append(r_); de.append(d_); vm.append(v_); bv.append(c_)
    ra, de, vm, bv = map(np.array, (ra, de, vm, bv))
    # arbitrary sidereal rotation into the Earth-fixed frame
    a = np.radians(ra + 140.0); d = np.radians(de)
    dirs = np.stack([np.cos(d) * np.cos(a), np.cos(d) * np.sin(a), np.sin(d)], 1)
    Rm = np.array(cam.matrix_world.to_3x3())
    loc = dirs @ Rm                       # world -> camera (R orthonormal)
    front_ = loc[:, 2] < -1e-3
    loc, vm, bv = loc[front_], vm[front_], bv[front_]
    fpx = CAM_FOCAL / 36.0 * rh
    px = rw / 2 + fpx * loc[:, 0] / -loc[:, 2]
    py = rh / 2 + fpx * loc[:, 1] / -loc[:, 2]   # Blender image rows go bottom->top
    ok = (px > -4) & (px < rw + 4) & (py > -4) & (py < rh + 4)
    px, py, vm, bv = px[ok], py[ok], vm[ok], bv[ok]
    # B-V -> temperature (Ballesteros) -> rough RGB
    T = 4600 * (1 / (0.92 * bv + 1.7) + 1 / (0.92 * bv + 0.62))
    t = np.clip((T - 3000) / 9000, 0, 1)
    col = np.stack([1.0 - 0.25 * t, 0.80 + 0.12 * t, 0.55 + 0.45 * t], 1)
    col /= col.max(1, keepdims=True)
    flux = 10 ** (-0.4 * (vm - 2.0)) * 1.1
    img = np.zeros((rh, rw, 3), np.float32)
    s_px = max(0.55, 0.8 * args.pct / 100)
    for x, y, fl, c, v in zip(px, py, flux, col, vm):
        sig = s_px * (1.0 + 0.25 * max(0.0, 3.0 - v))  # brighter stars: slightly wider core
        rad = 4
        x0, y0 = int(math.floor(x)), int(math.floor(y))
        xs = np.arange(x0 - rad, x0 + rad + 1); ys = np.arange(y0 - rad, y0 + rad + 1)
        gx = np.exp(-0.5 * ((xs + 0.5 - x) / sig) ** 2)
        gy = np.exp(-0.5 * ((ys + 0.5 - y) / sig) ** 2)
        k = np.outer(gy, gx); k /= k.sum()
        xm = (xs >= 0) & (xs < rw); ym = (ys >= 0) & (ys < rh)
        if not xm.any() or not ym.any():
            continue
        img[np.ix_(ys[ym], xs[xm])] += (k[np.ix_(ym, xm)][..., None] * fl * c).astype(np.float32)
    print(f"stars placed: {len(px)}")
    im = bpy.data.images.new("Stars", rw, rh, float_buffer=True, alpha=True)
    rgba = np.concatenate([img, np.ones((rh, rw, 1), np.float32)], 2)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = os.path.join(OUTDIR, "stars_layer.exr")
    im.file_format = "OPEN_EXR"
    im.save()
    bpy.data.images.remove(im)
    im = bpy.data.images.load(os.path.join(OUTDIR, "stars_layer.exr"))
    im.colorspace_settings.name = "Linear Rec.709"
    return im

stars = star_image()

# ------------------------------------------------------------- Compositor ----
scene.use_nodes = True
ct = scene.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
si = ct.nodes.new("CompositorNodeImage"); si.image = stars
inv = ct.nodes.new("CompositorNodeMath"); inv.operation = "SUBTRACT"
inv.inputs[0].default_value = 1.0
ct.links.new(rl.outputs["Alpha"], inv.inputs[1])
mul = ct.nodes.new("CompositorNodeMixRGB"); mul.blend_type = "MULTIPLY"
mul.inputs[0].default_value = 1.0
ct.links.new(si.outputs["Image"], mul.inputs[1])
ct.links.new(inv.outputs[0], mul.inputs[2])
addn = ct.nodes.new("CompositorNodeMixRGB"); addn.blend_type = "ADD"
addn.inputs[0].default_value = 1.0
ct.links.new(rl.outputs["Image"], addn.inputs[1])
ct.links.new(mul.outputs[0], addn.inputs[2])
# alpha back to 1 (we output an opaque RGB frame)
sa = ct.nodes.new("CompositorNodeSetAlpha"); sa.mode = "REPLACE_ALPHA"
ct.links.new(addn.outputs[0], sa.inputs["Image"])
sa.inputs["Alpha"].default_value = 1.0
glare = ct.nodes.new("CompositorNodeGlare")
glare.glare_type = "BLOOM"
glare.quality = "HIGH"
glare.inputs["Threshold"].default_value = 0.9
glare.inputs["Strength"].default_value = 0.35
glare.inputs["Size"].default_value = 0.6
ct.links.new(sa.outputs[0], glare.inputs["Image"])
comp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(glare.outputs[0], comp.inputs["Image"])

scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.filepath = os.path.abspath(args.out)
bpy.ops.render.render(write_still=True)
print("wrote", scene.render.filepath)
