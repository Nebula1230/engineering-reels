"""Saturn flyby, 5 s vertical reel shot (1080x1920, 30 fps, 150 frames).

Everything is built from code + data:
  * Saturn: 8k_saturn.jpg on an oblate UV sphere (equatorial 60,268 km, polar 54,364 km)
  * Rings: 8k_saturn_ring_alpha.png on an annulus (70,800 .. 138,600 km, fitted so the
    Cassini division lands at ~117,600 km), with transparent shadows -> ring shadow on
    the planet and planet shadow on the rings come out of the renderer.
  * Stars: real Hipparcos catalogue splatted into an equirectangular HDR, rotated so that
    world +Z is Saturn's real north pole (RA 40.589 deg, Dec 83.537 deg).
  * Probe: NASA Voyager glb as a chase-cam foreground element (scale-cheated near the lens).

Scene unit: 1 BU = 1000 km.

Usage (headless):
  blender -b --factory-startup -P saturn_flyby.py -- --frames 15,135 \
          --names still_start,still_end --samples 64
  blender -b --factory-startup -P saturn_flyby.py -- --anim  (full 150-frame render)
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.expanduser("~/Documents/engineering-reels/voyager/assets")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--frames", default="15,135")
ap.add_argument("--names", default="still_start,still_end")
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--pct", type=int, default=100)
ap.add_argument("--no-probe", action="store_true")
ap.add_argument("--anim", action="store_true")
args = ap.parse_args(argv)

FPS, NFRAMES = 30, 150

# ----------------------------------------------------------------------------- scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.resolution_percentage = args.pct
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, NFRAMES
sc.eevee.taa_render_samples = args.samples
sc.eevee.use_shadows = True
sc.eevee.shadow_ray_count = 3
sc.eevee.shadow_resolution_scale = 1.0
sc.eevee.shadow_step_count = 8
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.0
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "8"

# ----------------------------------------------------------------------------- geometry constants
R_EQ, R_POL = 60.268, 54.364
R_IN, R_OUT, NSEG = 70.8, 138.6, 1024
SUN_AZ, SUN_EL = math.radians(-55.0), math.radians(18.0)
to_sun = Vector((math.cos(SUN_EL) * math.cos(SUN_AZ), math.cos(SUN_EL) * math.sin(SUN_AZ), math.sin(SUN_EL)))
RING_IMG = bpy.data.images.load(os.path.join(ASSETS, "8k_saturn_ring_alpha.png"))

# ----------------------------------------------------------------------------- Saturn
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=R_EQ)
saturn = bpy.context.object
saturn.name = "Saturn"
saturn.scale.z = R_POL / R_EQ
bpy.ops.object.shade_smooth()

m = bpy.data.materials.new("SaturnMat")
m.use_nodes = True
nt = m.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Roughness"].default_value = 1.0
bsdf.inputs["Specular IOR Level"].default_value = 0.1
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(os.path.join(ASSETS, "8k_saturn.jpg"))
tex.interpolation = "Cubic"
# gentle limb darkening: colour *= 1 - 0.35 * facing^2
lw = nt.nodes.new("ShaderNodeLayerWeight")
lw.inputs["Blend"].default_value = 0.5
sq = nt.nodes.new("ShaderNodeMath"); sq.operation = "POWER"; sq.inputs[1].default_value = 2.0
mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY_ADD"
mul.inputs[1].default_value = -0.35; mul.inputs[2].default_value = 1.0
cm = nt.nodes.new("ShaderNodeMix"); cm.data_type = "RGBA"; cm.blend_type = "MULTIPLY"
cm.inputs["Factor"].default_value = 1.0
nt.links.new(lw.outputs["Facing"], sq.inputs[0])
nt.links.new(sq.outputs[0], mul.inputs[0])
nt.links.new(tex.outputs["Color"], cm.inputs[6])
nt.links.new(mul.outputs[0], cm.inputs[7])
# ring shadow: cast a ray from the shading point toward the sun, intersect the ring plane
# z = 0, look up ring opacity at that radius, darken by it.
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(geo.outputs["Position"], sep.inputs[0])
sdist = nt.nodes.new("ShaderNodeMath"); sdist.operation = "DIVIDE"
sdist.inputs[1].default_value = -to_sun.z
nt.links.new(sep.outputs["Z"], sdist.inputs[0])
lvec = nt.nodes.new("ShaderNodeVectorMath"); lvec.operation = "SCALE"
lvec.inputs[0].default_value = to_sun
nt.links.new(sdist.outputs[0], lvec.inputs["Scale"])
hit = nt.nodes.new("ShaderNodeVectorMath"); hit.operation = "ADD"
nt.links.new(geo.outputs["Position"], hit.inputs[0])
nt.links.new(lvec.outputs[0], hit.inputs[1])
hsep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(hit.outputs[0], hsep.inputs[0])
hxy = nt.nodes.new("ShaderNodeCombineXYZ")
nt.links.new(hsep.outputs["X"], hxy.inputs["X"])
nt.links.new(hsep.outputs["Y"], hxy.inputs["Y"])
hlen = nt.nodes.new("ShaderNodeVectorMath"); hlen.operation = "LENGTH"
nt.links.new(hxy.outputs[0], hlen.inputs[0])
mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = True
mr.inputs["From Min"].default_value = R_IN
mr.inputs["From Max"].default_value = R_OUT
nt.links.new(hlen.outputs["Value"], mr.inputs["Value"])
uvc = nt.nodes.new("ShaderNodeCombineXYZ"); uvc.inputs["Y"].default_value = 0.5
nt.links.new(mr.outputs["Result"], uvc.inputs["X"])
rst = nt.nodes.new("ShaderNodeTexImage"); rst.image = RING_IMG
rst.extension = "EXTEND"; rst.interpolation = "Linear"
nt.links.new(uvc.outputs[0], rst.inputs[0])
front = nt.nodes.new("ShaderNodeMath"); front.operation = "GREATER_THAN"
front.inputs[1].default_value = 0.0
nt.links.new(sdist.outputs[0], front.inputs[0])
occ = nt.nodes.new("ShaderNodeMath"); occ.operation = "MULTIPLY"
nt.links.new(rst.outputs["Alpha"], occ.inputs[0])
nt.links.new(front.outputs[0], occ.inputs[1])
trans = nt.nodes.new("ShaderNodeMath"); trans.operation = "MULTIPLY_ADD"
trans.inputs[1].default_value = -0.95; trans.inputs[2].default_value = 1.0
nt.links.new(occ.outputs[0], trans.inputs[0])
shade = nt.nodes.new("ShaderNodeMix"); shade.data_type = "RGBA"; shade.blend_type = "MULTIPLY"
shade.inputs["Factor"].default_value = 1.0
nt.links.new(cm.outputs[2], shade.inputs[6])
nt.links.new(trans.outputs[0], shade.inputs[7])
nt.links.new(shade.outputs[2], bsdf.inputs["Base Color"])
nt.links.new(bsdf.outputs[0], out.inputs[0])
saturn.data.materials.append(m)

# ----------------------------------------------------------------------------- rings
verts, faces, uvs = [], [], []
for i in range(NSEG):
    a = 2 * math.pi * i / NSEG
    verts.append((R_IN * math.cos(a), R_IN * math.sin(a), 0.0))
    verts.append((R_OUT * math.cos(a), R_OUT * math.sin(a), 0.0))
for i in range(NSEG):
    j = (i + 1) % NSEG
    faces.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
me = bpy.data.meshes.new("RingsMesh")
me.from_pydata(verts, [], faces)
uvl = me.uv_layers.new(name="UVMap")
for poly in me.polygons:
    for li in poly.loop_indices:
        vi = me.loops[li].vertex_index
        uvl.data[li].uv = (0.0 if vi % 2 == 0 else 1.0, 0.5)
rings = bpy.data.objects.new("Rings", me)
sc.collection.objects.link(rings)

rm = bpy.data.materials.new("RingMat")
rm.use_nodes = True
rm.use_backface_culling = False
rm.use_transparent_shadow = True
rm.surface_render_method = "DITHERED"
nt = rm.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
rt = nt.nodes.new("ShaderNodeTexImage")
rt.image = RING_IMG
rt.extension = "EXTEND"
rt.interpolation = "Linear"
uvn = nt.nodes.new("ShaderNodeUVMap")
nt.links.new(uvn.outputs[0], rt.inputs[0])
diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
trl = nt.nodes.new("ShaderNodeBsdfTranslucent")
bright = nt.nodes.new("ShaderNodeMix"); bright.data_type = "RGBA"; bright.blend_type = "MULTIPLY"
bright.inputs["Factor"].default_value = 1.0
bright.inputs[7].default_value = (2.1, 2.0, 1.9, 1.0)
# analytic planet shadow on the rings: does the ray ring-point -> sun hit the oblate
# planet? (spheroid -> unit-ish sphere by scaling z; soft edge ~ solar penumbra)
KZ = R_EQ / R_POL
Ls = Vector((to_sun.x, to_sun.y, to_sun.z * KZ))
rgeo = nt.nodes.new("ShaderNodeNewGeometry")
bdot = nt.nodes.new("ShaderNodeVectorMath"); bdot.operation = "DOT_PRODUCT"
bdot.inputs[1].default_value = Ls
nt.links.new(rgeo.outputs["Position"], bdot.inputs[0])
cdot = nt.nodes.new("ShaderNodeVectorMath"); cdot.operation = "DOT_PRODUCT"
nt.links.new(rgeo.outputs["Position"], cdot.inputs[0])
nt.links.new(rgeo.outputs["Position"], cdot.inputs[1])
b2 = nt.nodes.new("ShaderNodeMath"); b2.operation = "POWER"; b2.inputs[1].default_value = 2.0
nt.links.new(bdot.outputs["Value"], b2.inputs[0])
b2a = nt.nodes.new("ShaderNodeMath"); b2a.operation = "DIVIDE"; b2a.inputs[1].default_value = Ls.length_squared
nt.links.new(b2.outputs[0], b2a.inputs[0])
d2 = nt.nodes.new("ShaderNodeMath"); d2.operation = "SUBTRACT"
nt.links.new(cdot.outputs["Value"], d2.inputs[0])
nt.links.new(b2a.outputs[0], d2.inputs[1])
dd = nt.nodes.new("ShaderNodeMath"); dd.operation = "SQRT"
nt.links.new(d2.outputs[0], dd.inputs[0])
edge = nt.nodes.new("ShaderNodeMapRange"); edge.interpolation_type = "SMOOTHSTEP"
edge.inputs["From Min"].default_value = R_EQ - 0.4
edge.inputs["From Max"].default_value = R_EQ + 0.4
nt.links.new(dd.outputs[0], edge.inputs["Value"])
away = nt.nodes.new("ShaderNodeMath"); away.operation = "GREATER_THAN"; away.inputs[1].default_value = 0.0
nt.links.new(bdot.outputs["Value"], away.inputs[0])
litf = nt.nodes.new("ShaderNodeMath"); litf.operation = "MAXIMUM"
nt.links.new(edge.outputs["Result"], litf.inputs[0])
nt.links.new(away.outputs[0], litf.inputs[1])
pshadow = nt.nodes.new("ShaderNodeMix"); pshadow.data_type = "RGBA"; pshadow.blend_type = "MULTIPLY"
pshadow.inputs["Factor"].default_value = 1.0
nt.links.new(rt.outputs["Color"], pshadow.inputs[6])
nt.links.new(litf.outputs[0], pshadow.inputs[7])
nt.links.new(pshadow.outputs[2], bright.inputs[6])
nt.links.new(bright.outputs[2], diff.inputs["Color"])
nt.links.new(bright.outputs[2], trl.inputs["Color"])
mixl = nt.nodes.new("ShaderNodeMixShader"); mixl.inputs[0].default_value = 0.25
nt.links.new(diff.outputs[0], mixl.inputs[1])
nt.links.new(trl.outputs[0], mixl.inputs[2])
trn = nt.nodes.new("ShaderNodeBsdfTransparent")
mixa = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(rt.outputs["Alpha"], mixa.inputs[0])
nt.links.new(trn.outputs[0], mixa.inputs[1])
nt.links.new(mixl.outputs[0], mixa.inputs[2])
nt.links.new(mixa.outputs[0], out.inputs[0])
rings.data.materials.append(rm)
rings.visible_shadow = False  # ring shadow on Saturn is analytic (see SaturnMat)
saturn.visible_shadow = False  # planet shadow on the rings is analytic (see RingMat); night side = N.L

# ----------------------------------------------------------------------------- sun
sund = bpy.data.lights.new("Sun", "SUN")
sund.energy = 4.0
sund.angle = math.radians(0.1)
sund.use_shadow_jitter = False
sund.shadow_jitter_overblur = 0.0
sund.color = (1.0, 0.98, 0.95)
sun = bpy.data.objects.new("Sun", sund)
sc.collection.objects.link(sun)
sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()

# ----------------------------------------------------------------------------- stars
STAR_W, STAR_H = 8192, 4096
STAR_GAIN = 0.45  # 1.0 = V6 star peak ~0.15
star_cache = os.path.join(HERE, "starmap_hipparcos_8k.npz")


def bv_to_rgb(bv):
    bv = np.clip(bv, -0.4, 2.0)
    t = 4600.0 * (1.0 / (0.92 * bv + 1.7) + 1.0 / (0.92 * bv + 0.62))
    t = t / 100.0
    r = np.where(t <= 66, 255.0, 329.698727446 * np.power(np.maximum(t - 60, 1e-3), -0.1332047592))
    g = np.where(t <= 66, 99.4708025861 * np.log(np.maximum(t, 1e-3)) - 161.1195681661,
                 288.1221695283 * np.power(np.maximum(t - 60, 1e-3), -0.0755148492))
    b = np.where(t >= 66, 255.0, np.where(t <= 19, 0.0,
                 138.5177312231 * np.log(np.maximum(t - 10, 1e-3)) - 305.0447927307))
    rgb = np.clip(np.stack([r, g, b], 1) / 255.0, 0, 1)
    rgb = rgb / rgb.max(1, keepdims=True)
    return 0.45 * rgb + 0.55  # keep the tint subtle


def build_starmap():
    ra, de, vm, bvl = [], [], [], []
    with open(os.path.join(ASSETS, "hipparcos.tsv")) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) < 5:
                continue
            try:
                a, d, v = float(p[1]), float(p[2]), float(p[3])
            except ValueError:
                continue
            try:
                b = float(p[4])
            except ValueError:
                b = 0.6
            ra.append(a); de.append(d); vm.append(v); bvl.append(b)
    ra, de, vm, bvl = map(np.array, (ra, de, vm, bvl))
    print(f"[stars] {len(ra)} Hipparcos stars, V {vm.min():.2f}..{vm.max():.2f}")
    # Blender equirect: u = atan2(y, -x)/2pi + 0.5 ; v = asin(z)/pi + 0.5
    a = np.radians(ra); d = np.radians(de)
    x, y, z = np.cos(d) * np.cos(a), np.cos(d) * np.sin(a), np.sin(d)
    u = (np.arctan2(y, -x) / (2 * np.pi) + 0.5) % 1.0
    v = np.arcsin(z) / np.pi + 0.5
    px, py = u * STAR_W, v * STAR_H
    flux = 110.0 * np.power(10.0, -0.4 * vm)
    col = bv_to_rgb(bvl) * flux[:, None]
    img = np.zeros((STAR_H, STAR_W, 3), np.float32)
    sig = 0.75
    stretch = 1.0 / np.maximum(np.cos(d), 0.05)
    ix0, iy0 = np.floor(px).astype(int), np.floor(py).astype(int)
    for dy in range(-2, 3):
        for dx in range(-3, 4):
            ix, iy = ix0 + dx, iy0 + dy
            cx, cy = ix + 0.5 - px, iy + 0.5 - py
            w = np.exp(-0.5 * ((cx / (sig * stretch)) ** 2 + (cy / sig) ** 2))
            w /= (2 * np.pi * sig * sig * stretch)
            ok = (iy >= 0) & (iy < STAR_H)
            np.add.at(img, (iy[ok], ix[ok] % STAR_W), col[ok] * w[ok, None])
    np.savez_compressed(star_cache, img=img.astype(np.float16))
    return img


def starmap_image():
    if os.path.exists(star_cache):
        img = np.load(star_cache)["img"].astype(np.float32)
    else:
        img = build_starmap()
    img = img * STAR_GAIN
    rgba = np.concatenate([img, np.ones((STAR_H, STAR_W, 1), np.float32)], 2)
    im = bpy.data.images.new("Starmap", STAR_W, STAR_H, alpha=False, float_buffer=True)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


star_img = starmap_image()

world = bpy.data.worlds.new("Space")
sc.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
wo = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 1.0
env = nt.nodes.new("ShaderNodeTexEnvironment")
env.image = star_img
env.interpolation = "Linear"
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.vector_type = "VECTOR"
# world frame (Z = Saturn north pole) -> ICRS
pra, pde = math.radians(40.589), math.radians(83.537)
zp = Vector((math.cos(pde) * math.cos(pra), math.cos(pde) * math.sin(pra), math.sin(pde)))
xp = Vector((0, 0, 1)).cross(zp).normalized()
yp = zp.cross(xp)
M = Matrix((xp, yp, zp)).transposed()  # columns = world axes in ICRS
mp.inputs["Rotation"].default_value = M.to_euler("XYZ")
nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
nt.links.new(mp.outputs[0], env.inputs[0])
nt.links.new(env.outputs[0], bg.inputs[0])
nt.links.new(bg.outputs[0], wo.inputs[0])

# ----------------------------------------------------------------------------- camera path
camd = bpy.data.cameras.new("Cam")
camd.lens = 26.0
camd.sensor_fit = "VERTICAL"
camd.sensor_height = 36.0
camd.clip_start = 0.05
camd.clip_end = 4000.0
cam = bpy.data.objects.new("Cam", camd)
sc.collection.objects.link(cam)
sc.camera = cam

# straight-line flyby (a coasting spacecraft), parallel to the ring plane, 125 BU above it
INC = math.radians(0.0)
C = Vector((195.0, 0.0, 125.0))      # closest approach 232 BU = 3.8 R_sat, reached at t = T_CA
DIR = Vector((0.0, math.cos(INC), -math.sin(INC)))
PATH_LEN, T_CA = 500.0, 0.85


def smooth(t):
    return t * t * (3 - 2 * t)


def cam_pose(f):
    t = (f - 1) / (NFRAMES - 1)
    pos = C + DIR * (PATH_LEN * (t - T_CA))  # constant speed: a coasting spacecraft
    look = (-pos).normalized()
    q = look.to_track_quat("-Z", "Y")
    # framing offsets (camera-local): pitch down so Saturn rides in the upper part of the
    # frame, plus a slow banking roll for a spacecraft feel
    pitch = math.radians(-9.0 + 3.0 * t)
    yaw = math.radians(4.0 - 8.0 * smooth(t))
    roll = math.radians(-14.0 + 22.0 * smooth(t))
    q = q @ Quaternion((0, 0, 1), roll) @ Quaternion((0, 1, 0), yaw) @ Quaternion((1, 0, 0), pitch)
    return pos, q


cam.rotation_mode = "QUATERNION"
for f in range(1, NFRAMES + 1):
    p, q = cam_pose(f)
    cam.location = p
    cam.rotation_quaternion = q
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)

# ----------------------------------------------------------------------------- probe
if not args.no_probe:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, "Voyager_NASA.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    root = None
    for o in new:
        if o.name.split(".")[0] in ("Cube", "_root") or o.type in ("CAMERA", "LIGHT"):
            o.hide_render = True
            o.hide_viewport = True
        if o.name.split(".")[0] == "_root":
            root = o
    rig = bpy.data.objects.new("ProbeRig", None)
    sc.collection.objects.link(rig)
    for o in new:
        if o.parent is None:
            o.parent = rig
    rig.parent = cam
    rig.scale = (0.11, 0.11, 0.11)
    rig.rotation_mode = "XYZ"
    for f in range(1, NFRAMES + 1):
        t = (f - 1) / (NFRAMES - 1)
        # chase-cam: the probe drifts slowly forward and turns a little (parallax)
        rig.location = (0.55 - 0.25 * t, -1.25 + 0.1 * t, -3.6 - 0.5 * t)
        rig.rotation_euler = (math.radians(70 + 6 * t), math.radians(-25 + 12 * t), math.radians(35 - 10 * t))
        rig.keyframe_insert("location", frame=f)
        rig.keyframe_insert("rotation_euler", frame=f)
    # faint fill so the probe's shadow side is not pure black (Saturn-shine)
    filld = bpy.data.lights.new("SaturnShine", "SUN")
    filld.energy = 0.25
    filld.color = (1.0, 0.85, 0.6)
    fill = bpy.data.objects.new("SaturnShine", filld)
    sc.collection.objects.link(fill)
    fill.rotation_euler = (-C).to_track_quat("-Z", "Y").to_euler()
    # light-link the fill to the probe only, so Saturn/rings stay sun-lit only
    probe_col = bpy.data.collections.new("ProbeReceivers")
    for o in new:
        if o.type == "MESH" and not o.hide_render:
            probe_col.objects.link(o)
    try:
        fill.light_linking.receiver_collection = probe_col
    except Exception as e:  # pragma: no cover
        print("[warn] light linking unavailable:", e)

# ----------------------------------------------------------------------------- render
if args.anim:
    sc.render.filepath = os.path.join(HERE, "anim", "frame_")
    bpy.ops.render.render(animation=True)
else:
    frames = [int(x) for x in args.frames.split(",")]
    names = args.names.split(",")
    for f, n in zip(frames, names):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(HERE, n + ".png")
        bpy.ops.render.render(write_still=True)
        print(f"[render] frame {f} -> {sc.render.filepath}  cam {tuple(round(c,1) for c in cam.location)} dist {cam.location.length:.1f}")
