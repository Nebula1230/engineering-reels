# Saturn flyby — 5 s vertical shot (1080x1920, 30 fps, 150 frames), Eevee.
# Usage:
#   blender -b --factory-startup -P saturn_flyby.py -- --frame 8 --out still_start.png [--samples 64]
#   blender -b --factory-startup -P saturn_flyby.py -- --anim --out /path/frame_####.png   (full shot)
import bpy, bmesh, math, sys, os, argparse
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.expanduser("~/Documents/engineering-reels")
SATURN_TEX = f"{ROOT}/assets/8k_saturn.jpg"
RING_TEX = f"{ROOT}/assets/8k_saturn_ring_alpha.png"
VOYAGER = f"{ROOT}/voyager/assets/Voyager_NASA.glb"
STARS = os.path.join(HERE, "stars_8k.exr")  # built by make_stars.py from hipparcos.tsv

ap = argparse.ArgumentParser()
ap.add_argument("--frame", type=int, default=1)
ap.add_argument("--out", default=os.path.join(HERE, "still.png"))
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--anim", action="store_true")
ap.add_argument("--res", type=float, default=100)
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

FPS, NFRAMES = 30, 150
# ---------------- scale: Saturn equatorial radius = 100 units ----------------
R_EQ, R_POL = 100.0, 100.0 * 54364 / 60268
RING_IN, RING_OUT = 100.0 * 74500 / 60268, 100.0 * 139100 / 60268   # texture span C-ring .. A-ring edge
SUN_AZ, SUN_EL = math.radians(0), math.radians(18)
SUN_DIR = Vector((math.cos(SUN_EL) * math.cos(SUN_AZ), math.cos(SUN_EL) * math.sin(SUN_AZ), math.sin(SUN_EL)))

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS
scn.frame_start, scn.frame_end = 1, NFRAMES


def sph(dist, az_deg, el_deg):
    a, e = math.radians(az_deg), math.radians(el_deg)
    return Vector((dist * math.cos(e) * math.cos(a), dist * math.cos(e) * math.sin(a), dist * math.sin(e)))


def node(nt, kind, loc=(0, 0), **props):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


# ---------------- Saturn ----------------
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=1)
saturn = bpy.context.object
saturn.name = "Saturn"
saturn.scale = (R_EQ, R_EQ, R_POL)
bpy.ops.object.shade_smooth()
m = bpy.data.materials.new("Saturn")
m.use_nodes = True
nt = m.node_tree
nt.nodes.clear()
out = node(nt, "ShaderNodeOutputMaterial", (900, 0))
tex = node(nt, "ShaderNodeTexImage", (-600, 200))
tex.image = bpy.data.images.load(SATURN_TEX)
tex.interpolation = 'Cubic'
# gentle saturation/contrast lift: the source map is quite flat
hsv = node(nt, "ShaderNodeHueSaturation", (-300, 200))
hsv.inputs["Saturation"].default_value = 1.3
hsv.inputs["Value"].default_value = 0.95
nt.links.new(tex.outputs["Color"], hsv.inputs["Color"])
# Analytic ring shadow: march from the surface point toward the Sun to the ring plane (z=0),
# look up the ring opacity at that radius. Cleaner than Eevee's stochastic transparent shadows.
gp = node(nt, "ShaderNodeNewGeometry", (-1400, 600))
sp = node(nt, "ShaderNodeSeparateXYZ", (-1200, 600))
nt.links.new(gp.outputs["Position"], sp.inputs[0])
tpar = node(nt, "ShaderNodeMath", (-1000, 650), operation='MULTIPLY')
tpar.inputs[1].default_value = -1.0 / SUN_DIR.z
nt.links.new(sp.outputs["Z"], tpar.inputs[0])
hx = node(nt, "ShaderNodeMath", (-800, 700), operation='MULTIPLY_ADD')
hx.inputs[1].default_value = SUN_DIR.x
nt.links.new(tpar.outputs[0], hx.inputs[0]); nt.links.new(sp.outputs["X"], hx.inputs[2])
hy = node(nt, "ShaderNodeMath", (-800, 550), operation='MULTIPLY_ADD')
hy.inputs[1].default_value = SUN_DIR.y
nt.links.new(tpar.outputs[0], hy.inputs[0]); nt.links.new(sp.outputs["Y"], hy.inputs[2])
hv = node(nt, "ShaderNodeCombineXYZ", (-650, 620))
nt.links.new(hx.outputs[0], hv.inputs["X"]); nt.links.new(hy.outputs[0], hv.inputs["Y"])
hr = node(nt, "ShaderNodeVectorMath", (-500, 620), operation='LENGTH')
nt.links.new(hv.outputs[0], hr.inputs[0])
hu = node(nt, "ShaderNodeMapRange", (-350, 620), clamp=False)
hu.inputs["From Min"].default_value = RING_IN
hu.inputs["From Max"].default_value = RING_OUT
nt.links.new(hr.outputs["Value"], hu.inputs["Value"])
huv = node(nt, "ShaderNodeCombineXYZ", (-200, 620))
huv.inputs["Y"].default_value = 0.5
nt.links.new(hu.outputs["Result"], huv.inputs["X"])
rimg = node(nt, "ShaderNodeTexImage", (-50, 620))
rimg.image = bpy.data.images.load(RING_TEX, check_existing=True)
rimg.extension = 'CLIP'
rimg.interpolation = 'Cubic'
nt.links.new(huv.outputs[0], rimg.inputs["Vector"])
below = node(nt, "ShaderNodeMath", (-50, 450), operation='LESS_THAN')
below.inputs[1].default_value = 0.0
nt.links.new(sp.outputs["Z"], below.inputs[0])
occ = node(nt, "ShaderNodeMath", (150, 550), operation='MULTIPLY')
nt.links.new(rimg.outputs["Alpha"], occ.inputs[0]); nt.links.new(below.outputs[0], occ.inputs[1])
lit = node(nt, "ShaderNodeMath", (300, 550), operation='SUBTRACT', use_clamp=True)
lit.inputs[0].default_value = 1.0
nt.links.new(occ.outputs[0], lit.inputs[1])
shad = node(nt, "ShaderNodeMix", (450, 400), data_type='RGBA', blend_type='MULTIPLY')
shad.inputs["Factor"].default_value = 1.0
nt.links.new(hsv.outputs["Color"], shad.inputs["A"])
nt.links.new(lit.outputs[0], shad.inputs["B"])
bsdf = node(nt, "ShaderNodeBsdfPrincipled", (0, 200))
bsdf.inputs["Roughness"].default_value = 0.95
bsdf.inputs["Specular IOR Level"].default_value = 0.15
nt.links.new(shad.outputs["Result"], bsdf.inputs["Base Color"])
# thin atmospheric limb glow on the day side: facing^k * smoothstep(N.L)
geo = node(nt, "ShaderNodeNewGeometry", (-600, -200))
lw = node(nt, "ShaderNodeLayerWeight", (-300, -150))
lw.inputs["Blend"].default_value = 0.35
pw = node(nt, "ShaderNodeMath", (-100, -150), operation='POWER')
pw.inputs[1].default_value = 3.0
nt.links.new(lw.outputs["Facing"], pw.inputs[0])
dot = node(nt, "ShaderNodeVectorMath", (-300, -350), operation='DOT_PRODUCT')
dot.inputs[1].default_value = SUN_DIR
nt.links.new(geo.outputs["Normal"], dot.inputs[0])
ss = node(nt, "ShaderNodeMapRange", (-100, -350), interpolation_type='SMOOTHSTEP')
ss.inputs["From Min"].default_value = -0.1
ss.inputs["From Max"].default_value = 0.5
nt.links.new(dot.outputs["Value"], ss.inputs["Value"])
mul = node(nt, "ShaderNodeMath", (100, -250), operation='MULTIPLY')
nt.links.new(pw.outputs[0], mul.inputs[0])
nt.links.new(ss.outputs["Result"], mul.inputs[1])
mul2 = node(nt, "ShaderNodeMath", (200, -300), operation='MULTIPLY')
nt.links.new(mul.outputs[0], mul2.inputs[0]); nt.links.new(lit.outputs[0], mul2.inputs[1])
em = node(nt, "ShaderNodeEmission", (300, -250))
em.inputs["Color"].default_value = (1.0, 0.86, 0.62, 1)
emst = node(nt, "ShaderNodeMath", (300, -400), operation='MULTIPLY')
emst.inputs[1].default_value = 0.6
nt.links.new(mul2.outputs[0], emst.inputs[0])
nt.links.new(emst.outputs[0], em.inputs["Strength"])
add = node(nt, "ShaderNodeAddShader", (600, 0))
nt.links.new(bsdf.outputs[0], add.inputs[0])
nt.links.new(em.outputs[0], add.inputs[1])
nt.links.new(add.outputs[0], out.inputs["Surface"])
saturn.data.materials.append(m)

# ---------------- Rings (annulus, radial UV from object coords) ----------------
me = bpy.data.meshes.new("Rings")
bm = bmesh.new()
SEG = 720
inner = [bm.verts.new((RING_IN * math.cos(2 * math.pi * i / SEG), RING_IN * math.sin(2 * math.pi * i / SEG), 0)) for i in range(SEG)]
outer = [bm.verts.new((RING_OUT * math.cos(2 * math.pi * i / SEG), RING_OUT * math.sin(2 * math.pi * i / SEG), 0)) for i in range(SEG)]
for i in range(SEG):
    j = (i + 1) % SEG
    bm.faces.new((inner[i], inner[j], outer[j], outer[i]))
bm.to_mesh(me)
bm.free()
rings = bpy.data.objects.new("Rings", me)
scn.collection.objects.link(rings)
rm = bpy.data.materials.new("Rings")
rm.use_nodes = True
for attr, val in (("surface_render_method", 'DITHERED'), ("use_transparent_shadow", True), ("blend_method", 'HASHED')):
    if hasattr(rm, attr):
        try:
            setattr(rm, attr, val)
        except Exception:
            pass
rm.use_backface_culling = False
nt = rm.node_tree
nt.nodes.clear()
out = node(nt, "ShaderNodeOutputMaterial", (1000, 0))
tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
sep = node(nt, "ShaderNodeSeparateXYZ", (-700, 0))
nt.links.new(tc.outputs["Object"], sep.inputs[0])
cmb = node(nt, "ShaderNodeCombineXYZ", (-550, 0))
nt.links.new(sep.outputs["X"], cmb.inputs["X"])
nt.links.new(sep.outputs["Y"], cmb.inputs["Y"])
ln = node(nt, "ShaderNodeVectorMath", (-400, 0), operation='LENGTH')
nt.links.new(cmb.outputs[0], ln.inputs[0])
mr = node(nt, "ShaderNodeMapRange", (-250, 0))
mr.inputs["From Min"].default_value = RING_IN
mr.inputs["From Max"].default_value = RING_OUT
nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
uv = node(nt, "ShaderNodeCombineXYZ", (-100, 0))
uv.inputs["Y"].default_value = 0.5
nt.links.new(mr.outputs["Result"], uv.inputs["X"])
rt = node(nt, "ShaderNodeTexImage", (50, 0))
rt.image = bpy.data.images.load(RING_TEX)
rt.image.alpha_mode = 'STRAIGHT'
rt.extension = 'EXTEND'
rt.interpolation = 'Cubic'
nt.links.new(uv.outputs[0], rt.inputs["Vector"])
# tint toward Saturn's real ring hues (warm beige B ring, greyer C ring)
tint = node(nt, "ShaderNodeMix", (300, 150), data_type='RGBA', blend_type='MULTIPLY')
tint.inputs["Factor"].default_value = 1.0
tint.inputs["B"].default_value = (1.35, 1.17, 0.95, 1)
nt.links.new(rt.outputs["Color"], tint.inputs["A"])
dif = node(nt, "ShaderNodeBsdfDiffuse", (500, 200))
nt.links.new(tint.outputs["Result"], dif.inputs["Color"])
# Ring particles scatter roughly independently of the incidence angle (Lommel-Seeliger-like),
# so a flat Lambert plane looks far too dark at low sun elevation. Shade with a sun-facing normal;
# the planet's shadow on the rings is still cast by the shadow maps.
rn = node(nt, "ShaderNodeCombineXYZ", (300, 350))
rn.inputs["X"].default_value, rn.inputs["Y"].default_value, rn.inputs["Z"].default_value = SUN_DIR.lerp(Vector((0, 0, 1)), 0.25).normalized()
nt.links.new(rn.outputs[0], dif.inputs["Normal"])
trl = node(nt, "ShaderNodeBsdfTranslucent", (500, 50))
nt.links.new(tint.outputs["Result"], trl.inputs["Color"])
mixl = node(nt, "ShaderNodeMixShader", (700, 100))
mixl.inputs[0].default_value = 0.1
nt.links.new(dif.outputs[0], mixl.inputs[1])
nt.links.new(trl.outputs[0], mixl.inputs[2])
trn = node(nt, "ShaderNodeBsdfTransparent", (700, -100))
alpha_gain = node(nt, "ShaderNodeMath", (500, -150), operation='MULTIPLY', use_clamp=True)
alpha_gain.inputs[1].default_value = 1.05
nt.links.new(rt.outputs["Alpha"], alpha_gain.inputs[0])
mixa = node(nt, "ShaderNodeMixShader", (850, 0))
nt.links.new(alpha_gain.outputs[0], mixa.inputs[0])
nt.links.new(trn.outputs[0], mixa.inputs[1])
nt.links.new(mixl.outputs[0], mixa.inputs[2])
nt.links.new(mixa.outputs[0], out.inputs["Surface"])
rings.data.materials.append(rm)
rings.visible_shadow = False  # ring shadow on Saturn is analytic (planet shader); planet still shadows the rings

# ---------------- Sun ----------------
sun_d = bpy.data.lights.new("Sun", 'SUN')
sun_d.energy = 4.0
sun_d.color = (1.0, 0.97, 0.92)
sun_d.angle = math.radians(0.1)
sun = bpy.data.objects.new("Sun", sun_d)
scn.collection.objects.link(sun)
sun.rotation_euler = SUN_DIR.to_track_quat('Z', 'Y').to_euler()  # light shines along -Z

# ---------------- World: real stars ----------------
world = bpy.data.worlds.new("Space")
scn.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
wo = node(wn, "ShaderNodeOutputWorld", (400, 0))
bg = node(wn, "ShaderNodeBackground", (200, 0))
et = node(wn, "ShaderNodeTexEnvironment", (-100, 0))
et.image = bpy.data.images.load(STARS)
et.interpolation = 'Cubic'
bg.inputs["Strength"].default_value = 0.35
wn.links.new(et.outputs["Color"], bg.inputs["Color"])
wn.links.new(bg.outputs[0], wo.inputs["Surface"])

# ---------------- Camera trajectory (straight line, constant velocity) ----------------
cam_d = bpy.data.cameras.new("Cam")
cam_d.sensor_fit = 'VERTICAL'
cam_d.sensor_height = 36
cam_d.angle_y = math.radians(52)
cam_d.clip_start = 0.05
cam_d.clip_end = 6000
cam = bpy.data.objects.new("Cam", cam_d)
scn.collection.objects.link(cam)
scn.camera = cam
cam.rotation_mode = 'QUATERNION'

P0 = sph(1150, -38, 24)   # inbound, sunlit hemisphere, rings well open
P1 = sph(390, -104, 9)    # close pass, high phase angle, dropping toward the ring plane


def ease_aim(t):  # smoothstep for aim-offset changes only (position stays linear)
    return t * t * (3 - 2 * t)


def cam_rot(pos, t):
    f = (Vector((0, 0, 0)) - pos).normalized()
    q = f.to_track_quat('-Z', 'Y')  # camera looks down -Z, camera Y aligned to world Z
    k = ease_aim(t)
    up_off = math.radians(9 + 5 * k)      # Saturn sits above frame centre
    side_off = math.radians(-1 + 9 * k)   # ...and drifts right as we pass
    roll = math.radians(-22 - 14 * k)     # slow banking roll
    local = Euler((-up_off, side_off, 0), 'XYZ').to_quaternion()
    rollq = Euler((0, 0, roll), 'XYZ').to_quaternion()
    return q @ local @ rollq


# ---------------- Voyager (chase subject) ----------------
bpy.ops.import_scene.gltf(filepath=VOYAGER)
vroot = bpy.data.objects.get("_root")
for o in list(bpy.data.objects):
    if o.name.split('.')[0] in ("Cube", "_root"):
        o.hide_render = True
        o.hide_viewport = True
# high-gain antenna axis from the dish mesh (rim side = opening side)
dish = bpy.data.objects.get("tex_02_AO")
dish_axis = Vector((0, 0, 1))
if dish:
    vs = [v.co for v in dish.data.vertices]
    rr = [math.hypot(v.x, v.y) for v in vs]
    rmax = max(rr)
    rim = [v.z for v, r in zip(vs, rr) if r > 0.9 * rmax]
    apex = [v.z for v, r in zip(vs, rr) if r < 0.2 * rmax]
    if rim and apex and (sum(rim) / len(rim) < sum(apex) / len(apex)):
        dish_axis = Vector((0, 0, -1))
print("DISH_AXIS", tuple(dish_axis))
craft = bpy.data.objects.new("Craft", None)
scn.collection.objects.link(craft)
vroot.parent = craft
vroot.matrix_parent_inverse = Matrix.Identity(4)
vroot.location = (0, 0, 0)
# Voyager is 3-axis stabilised: dish to Earth (~ sunward from Saturn), fixed attitude in inertial space
craft.rotation_mode = 'QUATERNION'
craft.rotation_quaternion = dish_axis.rotation_difference(SUN_DIR) @ Euler((0, 0, math.radians(35)), 'XYZ').to_quaternion()
CRAFT_SCALE = 0.22
craft.scale = (CRAFT_SCALE,) * 3

# Saturnshine fill on the craft only (warm, weak), via light linking
fill_d = bpy.data.lights.new("Saturnshine", 'SUN')
fill_d.energy = 0.25
fill_d.color = (1.0, 0.85, 0.6)
fill_d.use_shadow = False
fill = bpy.data.objects.new("Saturnshine", fill_d)
scn.collection.objects.link(fill)
fill.rotation_mode = 'QUATERNION'
craft_coll = bpy.data.collections.new("CraftLit")
scn.collection.children.link(craft_coll)
for o in [craft] + list(vroot.children_recursive) + [vroot]:
    if o.name not in craft_coll.objects:
        craft_coll.objects.link(o)
try:
    fill.light_linking.receiver_collection = craft_coll
except Exception as e:
    print("light linking unavailable:", e)
    fill_d.energy = 0.0

for fr in range(1, NFRAMES + 1):
    t = (fr - 1) / (NFRAMES - 1)
    pos = P0.lerp(P1, t)
    rot = cam_rot(pos, t)
    cam.location = pos
    cam.rotation_quaternion = rot
    cam.keyframe_insert("location", frame=fr)
    cam.keyframe_insert("rotation_quaternion", frame=fr)
    # craft rides ahead of the camera, lower-left, with a slight relative drift
    off = Vector((-0.6 + 0.35 * t, -1.75 + 0.2 * t, -9.0 + 1.2 * t))
    craft.location = pos + rot @ off
    craft.keyframe_insert("location", frame=fr)
    to_craft = (craft.location - Vector((0, 0, 0))).normalized()  # Saturn -> craft
    fill.rotation_quaternion = to_craft.to_track_quat('-Z', 'Y')
    fill.keyframe_insert("rotation_quaternion", frame=fr)
for ob in (cam, craft, fill):
    if ob.animation_data and ob.animation_data.action:
        try:
            fcs = ob.animation_data.action.fcurves
        except AttributeError:
            fcs = []
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'

# ---------------- Render settings ----------------
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        scn.render.engine = eng
        break
    except TypeError:
        pass
ee = scn.eevee
ee.taa_render_samples = args.samples
for attr, val in (("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 8),
                  ("use_raytracing", False), ("use_gtao", True)):
    if hasattr(ee, attr):
        setattr(ee, attr, val)
scn.render.use_motion_blur = True
scn.render.motion_blur_shutter = 0.3
scn.render.resolution_x, scn.render.resolution_y = 1080, 1920
scn.render.resolution_percentage = int(args.res)
scn.render.film_transparent = False
scn.view_settings.view_transform = 'AgX'
try:
    scn.view_settings.look = 'AgX - Medium High Contrast'
except TypeError:
    pass
scn.view_settings.exposure = -0.2

# compositor: subtle bloom + very light vignette-free grade
scn.use_nodes = True
ct = scn.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
gl = ct.nodes.new("CompositorNodeGlare")
for gt in ("BLOOM", "FOG_GLOW"):
    try:
        gl.glare_type = gt
        break
    except TypeError:
        pass
gl.quality = 'HIGH'
try:
    gl.threshold = 1.0
    gl.mix = -0.75
    gl.size = 8
except AttributeError:
    pass
for nm, val in (("Threshold", 1.0), ("Strength", 0.25), ("Size", 0.6)):
    if nm in gl.inputs:
        gl.inputs[nm].default_value = val
co = ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], gl.inputs["Image"])
ct.links.new(gl.outputs["Image"], co.inputs["Image"])

scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_depth = '8'
if args.anim:
    scn.render.filepath = args.out
    bpy.ops.render.render(animation=True)
else:
    scn.frame_set(args.frame)
    scn.render.filepath = args.out
    bpy.ops.render.render(write_still=True)
    print("WROTE", args.out)
