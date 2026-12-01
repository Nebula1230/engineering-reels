"""Red supergiant (Betelgeuse-like) cover still, 1080x1920, Blender 4.5 Eevee.

Run:
  blender -b --factory-startup -P supergiant_cover.py -- --out cover.png [--hip path/to/hipparcos.tsv]

Everything is procedural: the star surface is a node-built convection shader,
the extended atmosphere / plumes / dust are additive camera-facing shells,
and the background star field is projected from the real Hipparcos catalogue.
"""
import bpy
import math
import os
import sys

import numpy as np

# ----------------------------------------------------------------- arguments
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    if name in argv:
        return argv[argv.index(name) + 1]
    return default


HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(arg("--out", os.path.join(HERE, "cover.png")))
HIP = os.path.expanduser(arg("--hip", "~/Documents/engineering-reels/voyager/assets/hipparcos.tsv"))
SAMPLES = int(arg("--samples", "64"))
RES_X, RES_Y = 1080, 1920
# sky patch behind the star (RA/Dec deg) and roll so the Milky Way runs diagonally
FIELD_RA, FIELD_DEC, FIELD_ROLL = float(arg("--ra", "290")), float(arg("--dec", "18")), float(arg("--roll", "35"))

# ----------------------------------------------------------------- scene
scene = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)

scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = RES_X
scene.render.resolution_y = RES_Y
scene.render.resolution_percentage = 100
scene.eevee.taa_render_samples = SAMPLES
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "AgX - Punchy", "None"):
    try:
        scene.view_settings.look = look
        break
    except TypeError:
        pass
scene.view_settings.exposure = 0.0

world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0

# ----------------------------------------------------------------- camera
R = 1.0            # star radius (scene units)
D = 5.4            # camera distance from star centre
SENSOR_H = 36.0
LENS = 50.0
SHIFT_Y = 0.09    # push the star into the lower part of the frame (room for a title)

cam_data = bpy.data.cameras.new("Cam")
cam_data.sensor_fit = "VERTICAL"
cam_data.sensor_height = SENSOR_H
cam_data.lens = LENS
cam_data.shift_y = SHIFT_Y
cam_data.clip_start = 0.05
cam_data.clip_end = 500
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0, -D, 0)
cam.rotation_euler = (math.radians(90), 0, 0)  # looks along +Y, Z up
scene.camera = cam

tan_v = (SENSOR_H / 2) / LENS                 # tan(vfov/2)
tan_h = tan_v * RES_X / RES_Y                 # tan(hfov/2)


# ----------------------------------------------------------------- node helpers
class NB:
    """Tiny helper around a material node tree."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def n(self, kind, **props):
        node = self.nt.nodes.new(kind)
        node.location = (self.x, 0)
        self.x += 200
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, c=None, clamp=False):
        node = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                node.inputs[i].default_value = v
            else:
                self.link(v, node.inputs[i])
        return node.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        node = self.n("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, list)):
                node.inputs[i].default_value = v
            else:
                self.link(v, node.inputs[i])
        if scale is not None:
            if isinstance(scale, (int, float)):
                node.inputs["Scale"].default_value = scale
            else:
                self.link(scale, node.inputs["Scale"])
        return node.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else node.outputs["Vector"]

    def maprange(self, v, a, b, c=0.0, d=1.0, smooth=False):
        node = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR", clamp=True)
        self.link(v, node.inputs["Value"])
        node.inputs["From Min"].default_value = a
        node.inputs["From Max"].default_value = b
        node.inputs["To Min"].default_value = c
        node.inputs["To Max"].default_value = d
        return node.outputs["Result"]

    def noise(self, vec, scale, detail=4.0, rough=0.55, distortion=0.0, lac=2.0):
        node = self.n("ShaderNodeTexNoise", noise_dimensions="3D")
        self.link(vec, node.inputs["Vector"])
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough
        node.inputs["Lacunarity"].default_value = lac
        node.inputs["Distortion"].default_value = distortion
        return node

    def voronoi(self, vec, scale, feature="DISTANCE_TO_EDGE", rand=1.0):
        node = self.n("ShaderNodeTexVoronoi", voronoi_dimensions="3D", feature=feature)
        self.link(vec, node.inputs["Vector"])
        node.inputs["Scale"].default_value = scale
        node.inputs["Randomness"].default_value = rand
        return node

    def ramp(self, v, stops):
        node = self.n("ShaderNodeValToRGB")
        cr = node.color_ramp
        cr.interpolation = "B_SPLINE"
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*stops[0][1], 1)
        for pos, col in stops[1:]:
            e = cr.elements.new(pos)
            e.color = (*col, 1)
        self.link(v, node.inputs["Fac"])
        return node.outputs["Color"]

    def rgb_scale(self, col, s):
        node = self.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        node.inputs["Factor"].default_value = 1.0
        self.link(col, node.inputs[6])
        if isinstance(s, (int, float)):
            node.inputs[7].default_value = (s, s, s, 1)
        else:
            self.link(s, node.inputs[7])
        return node.outputs[2]

    def rgb_add(self, a, b):
        node = self.n("ShaderNodeMix", data_type="RGBA", blend_type="ADD")
        node.inputs["Factor"].default_value = 1.0
        self.link(a, node.inputs[6])
        self.link(b, node.inputs[7])
        return node.outputs[2]

    def const_col(self, col, s):
        """colour constant times a scalar socket -> colour socket"""
        node = self.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        node.inputs["Factor"].default_value = 1.0
        node.inputs[6].default_value = (*col, 1)
        sv = self.n("ShaderNodeCombineColor")
        for i in range(3):
            self.link(s, sv.inputs[i])
        self.link(sv.outputs[0], node.inputs[7])
        return node.outputs[2]


# ----------------------------------------------------------------- the star
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=R, location=(0, 0, 0))
star = bpy.context.active_object
star.name = "Supergiant"
bpy.ops.object.shade_smooth()
# tilt so the convection pattern is not aligned with anything
star.rotation_euler = (math.radians(23), math.radians(-11), math.radians(40))

m_star = bpy.data.materials.new("Photosphere")
nb = NB(m_star)
tc = nb.n("ShaderNodeTexCoord").outputs["Object"]
# domain warp so cells are irregular, not a Voronoi cookie-cutter
warp = nb.noise(tc, 1.4, detail=5, rough=0.6).outputs["Color"]
warp = nb.vmath("SUBTRACT", warp, (0.5, 0.5, 0.5))
v2 = nb.vmath("MULTIPLY_ADD", warp, (0.75, 0.75, 0.75))
nb.link(tc, v2.node.inputs[2])
warp2 = nb.noise(v2, 4.0, detail=4, rough=0.55).outputs["Color"]
warp2 = nb.vmath("SUBTRACT", warp2, (0.5, 0.5, 0.5))
v3 = nb.vmath("MULTIPLY_ADD", warp2, (0.22, 0.22, 0.22))
nb.link(v2, v3.node.inputs[2])

# giant convection cells (Betelgeuse has only a handful across the disc)
# soft intergranular lanes + hot up-welling cell centres
cellA = nb.maprange(nb.voronoi(v3, 1.9).outputs["Distance"], 0.0, 0.5, 0.0, 1.0, smooth=True)
coreA = nb.maprange(nb.voronoi(v3, 1.9, feature="F1").outputs["Distance"], 0.55, 0.05, 0.0, 1.0, smooth=True)
cellB = nb.maprange(nb.voronoi(v2, 6.0).outputs["Distance"], 0.0, 0.3, 0.0, 1.0, smooth=True)
fine = nb.noise(v3, 16.0, detail=8, rough=0.6).outputs["Fac"]
grain = nb.noise(tc, 70.0, detail=3, rough=0.5).outputs["Fac"]
hot = nb.maprange(nb.noise(tc, 0.8, detail=2).outputs["Fac"], 0.40, 0.70)

T = nb.math("MULTIPLY", cellA, 0.36)
T = nb.math("MULTIPLY_ADD", coreA, 0.22, T)
T = nb.math("MULTIPLY_ADD", cellB, 0.10, T)
T = nb.math("MULTIPLY_ADD", fine, 0.38, T)
T = nb.math("MULTIPLY_ADD", grain, 0.10, T)
T = nb.math("MULTIPLY_ADD", hot, 0.30, T)
T = nb.math("SUBTRACT", T, 0.20)

# limb darkening: mu = cos(angle between normal and view)
lw = nb.n("ShaderNodeLayerWeight")
lw.inputs["Blend"].default_value = 0.5
mu = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"], clamp=True)
limb = nb.math("POWER", mu, 0.95)
# temperature drops toward the limb (limb reddening)
Tl = nb.math("MULTIPLY", T, nb.math("MULTIPLY_ADD", limb, 0.45, 0.62))
col = nb.ramp(Tl, [
    (0.00, (0.012, 0.001, 0.000)),
    (0.20, (0.120, 0.008, 0.002)),
    (0.40, (0.480, 0.040, 0.006)),
    (0.58, (0.900, 0.130, 0.015)),
    (0.76, (1.000, 0.300, 0.045)),
    (0.92, (1.000, 0.580, 0.160)),
])
strength = nb.math("MULTIPLY", nb.math("MULTIPLY_ADD", limb, 0.9, 0.1), 5.2)
em = nb.n("ShaderNodeEmission")
nb.link(col, em.inputs["Color"])
nb.link(strength, em.inputs["Strength"])
out = nb.n("ShaderNodeOutputMaterial")
nb.link(em.outputs[0], out.inputs["Surface"])
star.data.materials.append(m_star)

# ----------------------------------------------------------------- atmosphere / plumes / dust (additive shell)
PLANE_Y = -1.6                                     # in front of the star, facing the camera
d_plane = D + PLANE_Y                              # distance camera -> plane
r_limb = d_plane * math.tan(math.asin(R / D))      # projected limb radius on that plane

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, PLANE_Y, 0), rotation=(math.radians(90), 0, 0))
atmo = bpy.context.active_object
atmo.name = "Atmosphere"
atmo.scale = (12, 12, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

m_atmo = bpy.data.materials.new("Atmosphere")
m_atmo.surface_render_method = "BLENDED"
m_atmo.use_transparency_overlap = False
nb = NB(m_atmo)
tc = nb.n("ShaderNodeTexCoord").outputs["Object"]
rho = nb.math("DIVIDE", nb.vmath("LENGTH", tc), r_limb)
dirv = nb.vmath("NORMALIZE", tc)
sep = nb.n("ShaderNodeSeparateXYZ")
nb.link(dirv, sep.inputs[0])


def radial_noise(ang_scale, rad_scale, scale, detail, rough, offset):
    """noise that is stretched along the radial direction -> plume / filament look"""
    cx = nb.math("MULTIPLY", sep.outputs[0], ang_scale)
    cy = nb.math("MULTIPLY", sep.outputs[1], ang_scale)
    cz = nb.math("MULTIPLY_ADD", rho, rad_scale, offset)
    cv = nb.n("ShaderNodeCombineXYZ")
    nb.link(cx, cv.inputs[0]); nb.link(cy, cv.inputs[1]); nb.link(cz, cv.inputs[2])
    return nb.noise(cv.outputs[0], scale, detail=detail, rough=rough, distortion=0.25).outputs["Fac"]


def shell(k, inner):
    """1 at the limb, exp falloff outside, smooth fade-in just inside the limb"""
    out_ = nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("SUBTRACT", rho, 1.0), -k))
    in_ = nb.maprange(rho, inner, 1.0, 0.0, 1.0, smooth=True)
    return nb.math("MINIMUM", out_, in_)


# asymmetry: a big plume toward upper-left, like the VLT/SPHERE images of Betelgeuse
pd = nb.vmath("DOT_PRODUCT", dirv, (-0.55, 0.835, 0.0))
asym = nb.math("MULTIPLY_ADD", pd, 0.8, 1.0)

n1 = radial_noise(2.2, 0.55, 1.0, 6, 0.6, 0.0)
n2 = radial_noise(7.0, 1.2, 1.0, 6, 0.65, 13.7)
plume = nb.maprange(n1, 0.45, 0.75, 0.0, 1.0, smooth=True)
fil = nb.maprange(n2, 0.35, 0.75, 0.25, 1.0)
mod = nb.math("MULTIPLY", nb.math("MULTIPLY_ADD", plume, 1.3, 0.2), fil)
mod = nb.math("MULTIPLY", mod, asym)

# (1) hot chromospheric rim, thin, orange
c1 = nb.const_col((1.0, 0.30, 0.05), nb.math("MULTIPLY", shell(9.0, 0.975), nb.math("MULTIPLY_ADD", fil, 1.0, 0.6)))
c1 = nb.rgb_scale(c1, 0.55)
# (2) extended molecular envelope (MOLsphere) with plumes, deep red
c2 = nb.const_col((1.0, 0.11, 0.025), nb.math("MULTIPLY", shell(3.2, 0.95), mod))
c2 = nb.rgb_scale(c2, 0.6)
# (3) far dust shell, faint, rusty, large-scale clumps
n3 = nb.noise(nb.vmath("MULTIPLY", tc, (0.9, 0.9, 0.9)), 1.3, detail=7, rough=0.62, distortion=0.4).outputs["Fac"]
clump = nb.maprange(n3, 0.4, 0.75, 0.0, 1.0, smooth=True)
c3 = nb.const_col((0.55, 0.09, 0.03), nb.math("MULTIPLY", nb.math("MULTIPLY", shell(0.55, 0.9), clump), asym))
c3 = nb.rgb_scale(c3, 0.16)

emc = nb.rgb_add(nb.rgb_add(c1, c2), c3)
em = nb.n("ShaderNodeEmission")
nb.link(emc, em.inputs["Color"])
em.inputs["Strength"].default_value = 1.0
# cool dust lanes silhouetted against the limb (multiplicative through the transparent BSDF)
n4 = radial_noise(4.5, 0.9, 1.0, 7, 0.6, 41.3)
dust = nb.maprange(n4, 0.52, 0.72, 0.0, 1.0, smooth=True)
dust = nb.math("MULTIPLY", dust, nb.math("MULTIPLY", shell(1.8, 0.80), 0.75))
inv = nb.math("SUBTRACT", 1.0, dust)
tcol = nb.n("ShaderNodeCombineColor")
for i, w in enumerate((0.25, 0.55, 0.65)):          # dust reddens what it dims
    nb.link(nb.math("MULTIPLY_ADD", dust, -w, 1.0), tcol.inputs[i])
tr = nb.n("ShaderNodeBsdfTransparent")
nb.link(tcol.outputs[0], tr.inputs["Color"])
add = nb.n("ShaderNodeAddShader")
nb.link(tr.outputs[0], add.inputs[0]); nb.link(em.outputs[0], add.inputs[1])
out = nb.n("ShaderNodeOutputMaterial")
nb.link(add.outputs[0], out.inputs["Surface"])
atmo.data.materials.append(m_atmo)


# ----------------------------------------------------------------- star field from Hipparcos
def bv_to_rgb(bv):
    pts = np.array([-0.35, 0.0, 0.3, 0.65, 1.0, 1.4, 2.0])
    cols = np.array([
        [0.62, 0.72, 1.00],
        [0.80, 0.87, 1.00],
        [0.95, 0.96, 1.00],
        [1.00, 0.95, 0.86],
        [1.00, 0.86, 0.68],
        [1.00, 0.76, 0.52],
        [1.00, 0.66, 0.40],
    ])
    bv = np.clip(np.nan_to_num(bv, nan=0.6), pts[0], pts[-1])
    return np.stack([np.interp(bv, pts, cols[:, i]) for i in range(3)], axis=1)


def load_hip(path):
    ra, de, vm, bv = [], [], [], []
    with open(path) as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) < 5:
                continue
            try:
                r_, d_, v_ = float(p[1]), float(p[2]), float(p[3])
            except ValueError:
                continue
            try:
                b_ = float(p[4])
            except ValueError:
                b_ = float("nan")
            ra.append(r_); de.append(d_); vm.append(v_); bv.append(b_)
    return np.array(ra), np.array(de), np.array(vm), np.array(bv)


def gauss_blur(img, sigma):
    rad = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-rad, rad + 1) / sigma) ** 2)
    k /= k.sum()
    out = np.apply_along_axis(lambda r: np.convolve(r, k, mode="same"), 1, img)
    out = np.apply_along_axis(lambda c: np.convolve(c, k, mode="same"), 0, out)
    return out


def starfield():
    ra, de, vm, bv = load_hip(HIP)
    ra0, de0 = math.radians(FIELD_RA), math.radians(FIELD_DEC)
    r, d = np.radians(ra), np.radians(de)
    cosc = np.sin(de0) * np.sin(d) + np.cos(de0) * np.cos(d) * np.cos(r - ra0)
    ok = cosc > 0.2
    x = np.cos(d) * np.sin(r - ra0) / cosc
    y = (np.cos(de0) * np.sin(d) - np.sin(de0) * np.cos(d) * np.cos(r - ra0)) / cosc
    rot = math.radians(FIELD_ROLL)
    xr = x * math.cos(rot) - y * math.sin(rot)
    yr = x * math.sin(rot) + y * math.cos(rot)
    f = (RES_Y / 2) / tan_v                       # focal length in pixels
    px = RES_X / 2 - xr * f                       # sky seen from inside: east to the left
    py = RES_Y / 2 + yr * f
    sel = ok & (px > -10) & (px < RES_X + 10) & (py > -10) & (py < RES_Y + 10)
    px, py, vm, bv = px[sel], py[sel], vm[sel], bv[sel]
    print(f"[stars] {sel.sum()} Hipparcos stars in frame (V {vm.min():.1f}..{vm.max():.1f})")

    img = np.zeros((RES_Y, RES_X, 3), dtype=np.float32)
    # unresolved Milky Way glow: heavily blurred star counts
    dens = np.zeros((RES_Y, RES_X), dtype=np.float32)
    ix = np.clip(px.astype(int), 0, RES_X - 1)
    iy = np.clip(py.astype(int), 0, RES_Y - 1)
    np.add.at(dens, (iy, ix), 1.0)
    small = dens.reshape(RES_Y // 8, 8, RES_X // 8, 8).sum(axis=(1, 3))
    small = gauss_blur(small, 9.0)
    small = small / (small.max() + 1e-6)
    glow = np.kron(small, np.ones((8, 8), dtype=np.float32))
    glow = gauss_blur(glow, 6.0) ** 1.6
    img += glow[..., None] * np.array([0.020, 0.018, 0.022], dtype=np.float32)

    cols = bv_to_rgb(bv)
    flux = 10 ** (-0.4 * (vm - 6.0))
    for x0, y0, fl, c in zip(px, py, flux, cols):
        sigma = 0.62 + 0.38 * math.log10(1 + fl * 3)
        peak = min(fl * 0.55, 6.0)
        if peak < 0.006:
            continue
        rad = int(math.ceil(3.5 * sigma)) + 1
        xi, yi = int(round(x0)), int(round(y0))
        xs = np.arange(xi - rad, xi + rad + 1)
        ys = np.arange(yi - rad, yi + rad + 1)
        g = np.exp(-0.5 * (((xs[None, :] - x0) ** 2 + (ys[:, None] - y0) ** 2) / sigma ** 2))
        x_lo, x_hi = max(xs[0], 0), min(xs[-1], RES_X - 1)
        y_lo, y_hi = max(ys[0], 0), min(ys[-1], RES_Y - 1)
        if x_lo > x_hi or y_lo > y_hi:
            continue
        g = g[y_lo - ys[0]:y_hi - ys[0] + 1, x_lo - xs[0]:x_hi - xs[0] + 1]
        img[y_lo:y_hi + 1, x_lo:x_hi + 1] += (peak * g)[..., None] * c[None, None, :]
    # Blender images are stored bottom-up
    rgba = np.concatenate([img[::-1], np.ones((RES_Y, RES_X, 1), np.float32)], axis=2)
    im = bpy.data.images.new("Hipparcos", RES_X, RES_Y, alpha=False, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709" if "Linear Rec.709" in [
        c.name for c in im.colorspace_settings.bl_rna.properties["name"].enum_items] else "Linear"
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


star_img = starfield()
DIST_BG = 300.0
H_bg = 2 * DIST_BG * tan_v
W_bg = 2 * DIST_BG * tan_h
bpy.ops.mesh.primitive_plane_add(size=1)
bg = bpy.context.active_object
bg.name = "StarField"
bg.parent = cam
bg.location = (0, SHIFT_Y * H_bg, -DIST_BG)   # follow the camera lens shift exactly
bg.rotation_euler = (0, 0, 0)
bg.scale = (W_bg, H_bg, 1)
m_bg = bpy.data.materials.new("StarField")
nb = NB(m_bg)
uv = nb.n("ShaderNodeTexCoord").outputs["UV"]
tex = nb.n("ShaderNodeTexImage", image=star_img, interpolation="Linear", extension="EXTEND")
nb.link(uv, tex.inputs[0])
em = nb.n("ShaderNodeEmission")
nb.link(tex.outputs["Color"], em.inputs["Color"])
em.inputs["Strength"].default_value = 1.0
out = nb.n("ShaderNodeOutputMaterial")
nb.link(em.outputs[0], out.inputs["Surface"])
bg.data.materials.append(m_bg)

# ----------------------------------------------------------------- compositor: bloom, glow, dispersion, vignette
scene.use_nodes = True
ct = scene.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")


def glare(src, kind, **inputs):
    g = ct.nodes.new("CompositorNodeGlare")
    g.glare_type = kind
    g.quality = "HIGH"
    for k, v in inputs.items():
        g.inputs[k].default_value = v
    ct.links.new(src, g.inputs["Image"])
    return g.outputs[0]


img = glare(rl.outputs["Image"], "BLOOM", Threshold=1.1, Smoothness=0.6, Strength=0.35, Size=0.85)
img = glare(img, "FOG_GLOW", Threshold=1.6, Smoothness=0.5, Strength=0.12, Size=0.7)

lens = ct.nodes.new("CompositorNodeLensdist")
lens.use_fit = False
lens.inputs["Distortion"].default_value = 0.0
lens.inputs["Dispersion"].default_value = 0.012
ct.links.new(img, lens.inputs["Image"])

yy, xx = np.mgrid[0:RES_Y, 0:RES_X].astype(np.float32)
rr = np.sqrt(((xx - RES_X / 2) / (RES_X * 0.62)) ** 2 + ((yy - RES_Y * 0.42) / (RES_Y * 0.55)) ** 2)
v = (1.0 - 0.55 * np.clip(rr - 0.55, 0, 1) ** 1.4).astype(np.float32)
vimg = bpy.data.images.new("Vignette", RES_X, RES_Y, alpha=False, float_buffer=True)
vimg.pixels.foreach_set(np.concatenate([np.repeat(v[::-1, :, None], 3, 2),
                                        np.ones((RES_Y, RES_X, 1), np.float32)], 2).ravel())
vimg.pack()
vnode = ct.nodes.new("CompositorNodeImage")
vnode.image = vimg
mul = ct.nodes.new("CompositorNodeMixRGB")
mul.blend_type = "MULTIPLY"
ct.links.new(lens.outputs[0], mul.inputs[1])
ct.links.new(vnode.outputs["Image"], mul.inputs[2])
comp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(mul.outputs[0], comp.inputs[0])

# ----------------------------------------------------------------- render
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("[done]", OUT)
