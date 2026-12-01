"""Render a creature still (poses from MuJoCo) in a toy-miniature test-track look.

blender -b -P blender/build_still.py -- out/scene_lineup.json out/stills/lineup.png [samples]
"""
import colorsys
import json
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SCENE_JSON, OUT_PNG = argv[0], argv[1]
SAMPLES = int(argv[2]) if len(argv) > 2 else 64
S = json.load(open(SCENE_JSON))
TRACK_W = S.get("track_width", 1.2)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.film_transparent = False
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.use_shadows = True
sc.eevee.use_raytracing = True
sc.eevee.ray_tracing_options.resolution_scale = "2"
sc.eevee.fast_gi_method = "GLOBAL_ILLUMINATION"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "High Contrast"
sc.view_settings.exposure = -0.25
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = OUT_PNG


# ---------- materials ----------
def principled(name, rgb, rough=0.4, coat=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.15
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = (0.02, 0.01, 0.008)
    return m


def hsv(h, s, v):
    return colorsys.hsv_to_rgb(h % 1.0, s, v)


# ---------- world: soft studio gradient ----------
world = bpy.data.worlds.new("W")
sc.world = world
world.use_nodes = True
nt = world.node_tree
bg = nt.nodes["Background"]
coord = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")          # world "Generated" = view direction
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (1.0, 0.72, 0.52, 1)            # warm peach at the horizon
ramp.color_ramp.elements[1].position = 0.45
ramp.color_ramp.elements[1].color = (0.40, 0.62, 0.95, 1)           # clear sky blue above
nt.links.new(coord.outputs["Generated"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.55

# ---------- lights ----------
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 4.0
sun.angle = math.radians(8)            # soft shadow edge
sun.color = (1.0, 0.95, 0.88)
so = bpy.data.objects.new("Sun", sun)
so.rotation_euler = (math.radians(50), 0, math.radians(-30))
sc.collection.objects.link(so)
fill = bpy.data.lights.new("Fill", "AREA")
fill.energy = 250
fill.size = 4
fill.color = (0.75, 0.85, 1.0)
fo = bpy.data.objects.new("Fill", fill)
fo.location = (-2, -4, 3)
fo.rotation_euler = (math.radians(60), 0, math.radians(-25))
sc.collection.objects.link(fo)

# ---------- floor + track ----------
floor_m = principled("floor", (0.12, 0.30, 0.28), rough=0.85)   # sage-teal tabletop
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
bpy.context.object.data.materials.append(floor_m)
track_m = principled("track", (0.80, 0.76, 0.66), rough=0.7)
bpy.ops.mesh.primitive_plane_add(size=1, location=(10, 0, 0.0005))
tr = bpy.context.object
tr.scale = (40, TRACK_W, 1)
tr.data.materials.append(track_m)
line_m = principled("line", (0.20, 0.22, 0.30), rough=0.6)
start_m = principled("start", (0.95, 0.35, 0.30), rough=0.6)
if S.get("markers"):
    for m in range(-2, 12):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(m, 0, 0.001))
        ln = bpy.context.object
        ln.scale = (0.012 if m else 0.03, TRACK_W, 1)
        ln.data.materials.append(start_m if m == 0 else line_m)
        if m >= 0:
            bpy.ops.object.text_add(location=(m + 0.03, -TRACK_W / 2 + 0.05, 0.0012))
            t = bpy.context.object
            t.data.body = "START" if m == 0 else f"{m} m"
            t.data.size = 0.09
            t.data.extrude = 0.0
            t.data.materials.append(start_m if m == 0 else line_m)

# ---------- creatures ----------
def capsule_mesh(name, r, half):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=r)
    for v in bm.verts:
        v.co.z += half if v.co.z > 0 else -half if v.co.z < 0 else 0
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def ellipsoid_mesh(name, rx, ry, rz):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def sphere(name, r, loc, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=16)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


eye_white = principled("eye_white", (0.97, 0.97, 0.97), rough=0.15, coat=1.0)
pupil = principled("pupil", (0.01, 0.01, 0.015), rough=0.1, coat=1.0)
label_m = principled("label", (0.98, 0.98, 0.96), rough=0.5)
LABELS = []

for ci, c in enumerate(S["creatures"]):
    body_m = principled(f"body{ci}", hsv(c["hue"], 0.88, 0.95), rough=0.3, coat=0.7, sss=0.08)
    limb_m = principled(f"limb{ci}", hsv(c["hue"] + 0.05, 0.80, 0.82), rough=0.34, coat=0.5, sss=0.08)
    torso_mat = None
    for gi, (geom, p) in enumerate(zip(c["geoms"], c["pose"])):
        pos = Vector(p[:3])
        R = Matrix([p[3:6], p[6:9], p[9:12]])
        if geom["type"] == "ellipsoid":
            me = ellipsoid_mesh(f"c{ci}_{gi}", *geom["size"])
            mat = body_m
        else:
            me = capsule_mesh(f"c{ci}_{gi}", geom["size"][0], geom["size"][1])
            mat = limb_m
        me.materials.append(mat)
        o = bpy.data.objects.new(f"c{ci}_{gi}", me)
        o.matrix_world = Matrix.Translation(pos) @ R.to_4x4()
        sc.collection.objects.link(o)
        if geom["name"] == "g_torso":
            torso_mat, size = o.matrix_world.copy(), geom["size"]
    # googly eyes on the torso's front (+x), slightly apart, looking forward
    rx, ry, rz = size
    er = max(0.022, min(ry, rz) * 0.55)
    for side in (-1, 1):
        d = Vector((0.80, side * 0.42, 0.42))
        d = Vector((d.x / 1, d.y / 1, d.z / 1)).normalized()
        # point on the ellipsoid surface along d
        k = 1 / math.sqrt((d.x / rx) ** 2 + (d.y / ry) ** 2 + (d.z / rz) ** 2)
        local = d * k
        n = Vector((local.x / rx ** 2, local.y / ry ** 2, local.z / rz ** 2)).normalized()
        centre = torso_mat @ (local + n * er * 0.45)
        sphere(f"eye{ci}{side}", er, centre, eye_white)
        nw = (torso_mat.to_3x3() @ n).normalized()
        # pupil sags down a little: googly
        pc = centre + nw * er * 0.62 + Vector((0, 0, -er * 0.22))
        sphere(f"pupil{ci}{side}", er * 0.55, pc, pupil)
    if c.get("label"):
        LABELS.append((c["label"], torso_mat.translation.copy()))

# ---------- camera ----------
cam_s = S["camera"]
tgt = Vector(cam_s["target"])
az, el = math.radians(cam_s["azimuth"]), math.radians(cam_s["elevation"])
off = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))) * cam_s["dist"]
cd = bpy.data.cameras.new("Cam")
cd.lens = cam_s["lens"]
cd.sensor_fit = "VERTICAL"
cd.sensor_height = 36
cd.dof.use_dof = True
cd.dof.aperture_fstop = cam_s.get("fstop", 2.8)
cam = bpy.data.objects.new("Cam", cd)
cam.location = tgt + off
sc.collection.objects.link(cam)
empty = bpy.data.objects.new("Target", None)
empty.location = tgt
sc.collection.objects.link(empty)
cd.dof.focus_object = empty
tc = cam.constraints.new("TRACK_TO")
tc.target = empty
tc.track_axis = "TRACK_NEGATIVE_Z"
tc.up_axis = "UP_Y"
sc.camera = cam
if "focus" in cam_s:
    fe = bpy.data.objects.new("Focus", None)
    fe.location = Vector(cam_s["focus"])
    sc.collection.objects.link(fe)
    cd.dof.focus_object = fe

# labels float above each creature, face the camera, sized for equal on-screen height
for text, at in LABELS:
    loc = Vector((at.x, at.y, at.z + 0.20))
    bpy.ops.object.text_add(location=loc)
    t = bpy.context.object
    t.data.body = text
    t.data.align_x = "CENTER"
    t.data.size = 0.03 * (cam.location - loc).length
    t.data.extrude = 0.0
    t.data.materials.append(label_m)
    k = t.constraints.new("TRACK_TO")
    k.target = cam
    k.track_axis = "TRACK_Z"
    k.up_axis = "UP_Y"

bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(OUT_PNG.rsplit(".", 1)[0] + ".blend"))
bpy.ops.render.render(write_still=True)
print("wrote", OUT_PNG)
