"""Asset kit for "How do you build THIS with copper tools?": procedural people, sledges, boats, palms, water, town.
Everything is built from code (no AI); real CC0 scans from Poly Haven are used for props where they exist.

People: an organic body grown along a posed skeleton (skin modifier + subdivision), linen kilt, hair cap.
Poses are joint positions computed by a tiny forward-kinematics on a 1.7 m body.
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SC = bpy.context.scene


def link(o):
    SC.collection.objects.link(o)
    return o


def mat_basic(name, rgb, rough=0.6, sss=0.0, sss_rgb=(0.9, 0.5, 0.35), sheen=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = sss_rgb
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


SKIN_TONES = [(0.36, 0.20, 0.12), (0.42, 0.25, 0.15), (0.30, 0.17, 0.10), (0.48, 0.30, 0.18), (0.26, 0.15, 0.09)]
LINEN = [(0.86, 0.82, 0.72), (0.80, 0.75, 0.64), (0.90, 0.87, 0.80), (0.74, 0.68, 0.56)]


# ------------------------------------------------------------------ skeleton + poses
def _rot(v, axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis) @ v


def pose_joints(pose="stand", lean=0.0, stride=0.0, arm_fwd=(10, 10), arm_up=(0, 0), elbow=(10, 10), head_tilt=0.0):
    """Joint positions (metres) for a 1.7 m person facing +Y, feet on z=0.
    lean: forward lean of the upper body (deg); stride: leg swing (deg, + = left leg forward);
    arm_fwd/arm_up: shoulder angles (deg) for (left, right); elbow: bend (deg)."""
    J = {}
    pelvis = Vector((0, 0, 0.95))
    # legs
    for side, s in (("L", 1), ("R", -1)):
        hip = pelvis + Vector((0.09 * s, 0, -0.02))
        swing = stride * s
        thigh = _rot(Vector((0, 0, -0.45)), "X", swing)           # + swing = leg forward (+Y)
        knee = hip + thigh
        shin_bend = max(0.0, -swing) * 0.9 + 8
        shin = _rot(Vector((0, 0, -0.45)), "X", swing - shin_bend)  # the knee bends backward
        ankle = knee + shin
        ankle.z = max(ankle.z, 0.07)
        J["hip" + side], J["knee" + side], J["ankle" + side] = hip, knee, ankle
        J["toe" + side] = Vector((ankle.x, ankle.y + 0.14, 0.03))
    # spine leans forward around the pelvis
    def up(v):
        return pelvis + _rot(v, "X", -lean)
    J["pelvis"] = pelvis
    J["spine"] = up(Vector((0, 0, 0.28)))
    J["chest"] = up(Vector((0, 0, 0.47)))
    J["neck"] = up(Vector((0, 0, 0.58)))
    J["head"] = up(_rot(Vector((0, 0, 0.71)) - Vector((0, 0, 0.58)), "X", -head_tilt) + Vector((0, 0, 0.58)))
    # arms
    for i, (side, s) in enumerate((("L", 1), ("R", -1))):
        sh = up(Vector((0.19 * s, 0, 0.46)))
        upper = _rot(_rot(Vector((0, 0, -0.29)), "X", arm_fwd[i]), "Y", arm_up[i] * s)   # + = arm forward
        upper = _rot(upper, "X", -lean)
        el = sh + upper
        fore = _rot(_rot(Vector((0, 0, -0.27)), "X", arm_fwd[i] + elbow[i]), "Y", arm_up[i] * s)
        fore = _rot(fore, "X", -lean)
        wr = el + fore
        J["shoulder" + side], J["elbow" + side], J["wrist" + side] = sh, el, wr
    return J


POSES = {
    "stand": dict(),
    "walk": dict(stride=22, arm_fwd=(-18, 22), elbow=(15, 15)),
    "haul": dict(lean=34, stride=26, arm_fwd=(70, 85), elbow=(35, 25), head_tilt=-20),     # rope over the shoulder, leaning in
    "haul2": dict(lean=28, stride=-20, arm_fwd=(80, 65), elbow=(25, 40), head_tilt=-15),
    "pour": dict(lean=22, stride=10, arm_fwd=(55, 60), arm_up=(10, 10), elbow=(40, 40), head_tilt=15),
    "carry_head": dict(stride=15, arm_fwd=(0, 0), arm_up=(150, 150), elbow=(55, 55)),        # basket on the head
    "point": dict(arm_fwd=(5, 80), elbow=(5, 5), head_tilt=5),                               # overseer
    "lever": dict(lean=40, stride=30, arm_fwd=(95, 95), elbow=(10, 10), head_tilt=-10),
}

BONES = [("pelvis", "spine"), ("spine", "chest"), ("chest", "neck"),
         ("pelvis", "hipL"), ("hipL", "kneeL"), ("kneeL", "ankleL"), ("ankleL", "toeL"),
         ("pelvis", "hipR"), ("hipR", "kneeR"), ("kneeR", "ankleR"), ("ankleR", "toeR"),
         ("chest", "shoulderL"), ("shoulderL", "elbowL"), ("elbowL", "wristL"),
         ("chest", "shoulderR"), ("shoulderR", "elbowR"), ("elbowR", "wristR")]
RADIUS = dict(pelvis=0.13, spine=0.12, chest=0.15, neck=0.055, hipL=0.09, hipR=0.09, kneeL=0.055, kneeR=0.055,
              ankleL=0.04, ankleR=0.04, toeL=0.035, toeR=0.035, shoulderL=0.06, shoulderR=0.06, elbowL=0.042,
              elbowR=0.042, wristL=0.032, wristR=0.032)


def person(name, pose="stand", loc=(0, 0, 0), facing=0.0, height=1.7, seed=None, kilt=True, bare_chest=True, **pose_kw):
    """An organic stylised figure. facing: rotation about Z (rad), 0 = facing +Y."""
    rnd = random.Random(seed)
    kw = dict(POSES.get(pose, {}))
    kw.update(pose_kw)
    J = pose_joints(**kw)
    k = height / 1.7
    me = bpy.data.meshes.new(name + "_body")
    bm = bmesh.new()
    idx = {}
    for jn, p in J.items():
        if jn == "head":
            continue
        idx[jn] = bm.verts.new(p * k)
    for a, b in BONES:
        bm.edges.new((idx[a], idx[b]))
    bm.verts.index_update()
    root_i = idx["pelvis"].index
    bm.to_mesh(me)
    bm.free()
    body = bpy.data.objects.new(name, me)
    link(body)
    sk = body.modifiers.new("skin", "SKIN")
    sk.branch_smoothing = 0.6
    body.modifiers.new("smooth", "SUBSURF").levels = 2
    for v, jn in zip(me.vertices, [j for j in J if j != "head"]):
        r = RADIUS[jn] * k * rnd.uniform(0.92, 1.1)
        me.skin_vertices[0].data[v.index].radius = (r, r * (1.15 if jn in ("chest", "pelvis", "spine") else 1.0))
    me.skin_vertices[0].data[root_i].use_root = True
    skin = mat_basic(f"skin{rnd.randrange(len(SKIN_TONES))}", SKIN_TONES[rnd.randrange(len(SKIN_TONES))], 0.55, sss=0.15)
    me.materials.append(skin)
    parts = [body]
    # head + hair cap
    hc = J["head"] * k
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.105 * k, location=hc, segments=20, ring_count=12)
    head = bpy.context.object
    head.scale = (0.9, 1.0, 1.12)
    bpy.ops.object.shade_smooth()
    head.data.materials.append(skin)
    parts.append(head)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.112 * k, location=hc + Vector((0, -0.012, 0.022)) * k, segments=20, ring_count=12)
    hair = bpy.context.object
    hair.scale = (0.92, 1.0, 1.0)
    bm = bmesh.new()
    bm.from_mesh(hair.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.02], context="VERTS")
    bm.to_mesh(hair.data)
    bm.free()
    bpy.ops.object.shade_smooth()
    hair.data.materials.append(mat_basic("hair", (0.03, 0.025, 0.02), 0.7))
    parts.append(hair)
    # linen kilt (shendyt): a flared skirt from the waist to above the knees
    if kilt:
        lin = mat_basic(f"linen{rnd.randrange(len(LINEN))}", LINEN[rnd.randrange(len(LINEN))], 0.85, sheen=0.3)
        top_z = (J["pelvis"].z + 0.06) * k
        knee_z = (J["kneeL"].z + J["kneeR"].z) / 2 * k + 0.12 * k
        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.21 * k, radius2=0.15 * k, depth=top_z - knee_z,
                                        location=(J["pelvis"].x * k, J["pelvis"].y * k, (top_z + knee_z) / 2))
        skirt = bpy.context.object
        skirt.scale = (1.0, 0.85, 1.0)
        skirt.rotation_euler = (math.radians(-kw.get("lean", 0) * 0.25), 0, 0)
        bpy.ops.object.shade_smooth()
        skirt.data.materials.append(lin)
        parts.append(skirt)
    root = bpy.data.objects.new(name + "_root", None)
    link(root)
    for p in parts:
        p.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, facing)
    root["joints"] = {jn: list(p * k) for jn, p in J.items()}
    return root


def world_joint(root, jn):
    return root.matrix_world @ Vector(root["joints"][jn])


# ------------------------------------------------------------------ sledge, block, ropes
def wood_mat():
    return mat_basic("wood_dark", (0.22, 0.13, 0.07), 0.7)


def sledge(name, loc, facing=0.0, block_size=(1.3, 1.0, 0.85), block_mat=None):
    """Wooden sledge (two curved runners + crossbars) carrying a block. Faces +Y (rotated by facing)."""
    root = bpy.data.objects.new(name, None)
    link(root)
    wm = wood_mat()
    L = block_size[1] + 1.2
    for s in (-1, 1):
        bm = bmesh.new()
        n = 10
        prof = []
        for i in range(n + 1):
            y = -L / 2 + L * i / n
            lift = max(0.0, (y - (L / 2 - 0.35)) / 0.35) ** 2 * 0.22       # curved-up front
            prof.append((y, lift))
        vs = []
        for y, z in prof:
            for dx, dz in ((-0.06, 0), (0.06, 0), (0.06, 0.16), (-0.06, 0.16)):
                vs.append(bm.verts.new((s * 0.42 + dx, y, z + dz)))
        for i in range(n):
            a = i * 4
            b = a + 4
            for q in range(4):
                bm.faces.new((vs[a + q], vs[a + (q + 1) % 4], vs[b + (q + 1) % 4], vs[b + q]))
        me = bpy.data.meshes.new(name + f"_runner{s}")
        bm.to_mesh(me)
        bm.free()
        o = link(bpy.data.objects.new(name + f"_runner{s}", me))
        o.data.materials.append(wm)
        o.parent = root
    for i in range(5):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -L / 2 + 0.3 + i * (L - 0.6) / 4, 0.2))
        o = bpy.context.object
        o.scale = (1.0, 0.1, 0.07)
        o.data.materials.append(wm)
        o.parent = root
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.24 + block_size[2] / 2))
    blk = bpy.context.object
    blk.scale = block_size
    bv = blk.modifiers.new("bevel", "BEVEL")
    bv.width = 0.04
    bv.segments = 2
    if block_mat:
        blk.data.materials.append(block_mat)
    blk.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, facing)
    root["front"] = [0, L / 2, 0.35]
    return root


def rope(name, points, radius=0.018):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    cu.use_fill_caps = True                                  # no hollow rope ends
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, q in zip(sp.points, points):
        p.co = (*q, 1)
    o = link(bpy.data.objects.new(name, cu))
    from worldkit.kits.egypt_ok.materials import rope_fibre   # twisted fibre, never a plain cream pipe
    o.data.materials.append(rope_fibre())
    return o


def hauling_team(name, front, direction, n_pairs=8, spacing=0.9, seed=0, pose_mix=("haul", "haul2")):
    """Two lines of haulers pulling ropes from `front` along `direction` (unit Vector in XY)."""
    rnd = random.Random(seed)
    d = Vector((direction.x, direction.y, 0)).normalized()
    side = Vector((-d.y, d.x, 0))
    facing = math.atan2(-d.x, d.y)
    people, ropes = [], []
    for s in (-1, 1):
        pts = [Vector(front) + side * 0.35 * s]
        for i in range(n_pairs):
            base = Vector(front) + d * (1.6 + i * spacing) + side * (0.55 * s + rnd.uniform(-0.08, 0.08))
            p = person(f"{name}_{s}_{i}", rnd.choice(pose_mix), loc=(base.x, base.y, 0), facing=facing + rnd.uniform(-0.12, 0.12),
                       height=rnd.uniform(1.62, 1.78), seed=rnd.randrange(10 ** 6))
            people.append(p)
            sh = world_joint(p, "shoulderR" if s > 0 else "shoulderL")
            pts.append(sh)
        pts.append(pts[-1] + d * 0.8 + Vector((0, 0, -0.3)))
        ropes.append(rope(f"{name}_rope{s}", [tuple(p) for p in pts]))
    return people, ropes
