"""Mixamo motion (real motion capture, Adobe, free licence) on MakeHuman bodies (MPFB "mixamo" rig: same bone names).

Retarget in world space (robust to bone roll and to the T-pose/A-pose difference):
  1. "T-fit": orient every target bone along the direction of the same source bone in the source rest (T) pose;
  2. per frame: target_world = source_pose_world @ source_rest_world^-1 @ target_Tfit_world (rotation only),
     hips translation scaled by the leg-length ratio;
  3. convert to local matrix_basis analytically (parents first) and keyframe.
Only the body rigs are animated (armature deform evaluated per frame): use it for the close-up crews, keep the
static baked people (people.py) for distant crowds.

  import mixamo as MX
  MX.enable(scene)                                    # after people.enable()
  bodies = MX.mixamo_bodies(3)                        # MakeHuman bodies with the mixamo rig
  p = MX.animated_person(bodies[0], "Pulling A Rope", loc, facing, t0=0.0, offset=17, seed=1)
"""
import math
import os
import random

import bpy
from mathutils import Matrix, Quaternion, Vector

import people as P

SC = None
# $PYRAMID_MIXAMO, else the bundle's pyramid/assets/mixamo, else the laptop's assets/external/mixamo
LIB = os.environ.get("PYRAMID_MIXAMO") or next(
    (p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "mixamo"),
                 os.path.expanduser("~/Documents/engineering-reels/assets/external/mixamo")) if os.path.isdir(p)),
    os.path.expanduser("~/Documents/engineering-reels/assets/external/mixamo"))
_SRC = {}


def enable(scene):
    global SC
    SC = scene


def mixamo_bodies(n, seed=0):
    import bmesh
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        macro = {"gender": 1.0, "age": rnd.uniform(0.35, 0.6), "muscle": rnd.uniform(0.6, 0.9), "weight": rnd.uniform(0.35, 0.55),
                 "proportions": rnd.uniform(0.5, 0.8), "height": rnd.uniform(0.35, 0.6), "cupsize": 0.5, "firmness": 0.5,
                 "race": {"asian": 0.1, "caucasian": 0.35, "african": 0.55}}
        h = P._HS.create_human(scale=0.1, macro_detail_dict=macro)
        rig = P._HS.add_builtin_rig(h, "mixamo")
        h.name, rig.name = f"mxbody{i}", f"mxbody{i}.rig"
        gi = h.vertex_groups["body"].index
        keep = {v.index for v in h.data.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)}
        bm = bmesh.new()
        bm.from_mesh(h.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context="VERTS")
        bm.to_mesh(h.data)
        bm.free()
        for m in list(h.modifiers):
            if m.type == "MASK":
                h.modifiers.remove(m)
        h.data.materials.clear()
        h.data.materials.append(P._mat(f"skin{i}", P.SKIN[i % len(P.SKIN)], 0.5, sss=0.2, bump=0.08))
        if h.data.shape_keys:
            h.shape_key_add(name="mix", from_mix=True)
            for kb in list(h.data.shape_keys.key_blocks):
                if kb.name != "mix":
                    h.shape_key_remove(kb)
            h.shape_key_remove(h.data.shape_keys.key_blocks["mix"])
        for o in (h, rig):
            P._hide(o)
        out.append(dict(mesh=h, rig=rig, seed=i, actions={}))
    return out


def source(name):
    """Import a Mixamo FBX once; returns (armature, action, frame range)."""
    if name in _SRC:
        return _SRC[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(LIB, name + ".fbx"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o is not arm:
            bpy.data.objects.remove(o)                              # the Mixamo character mesh is not used
    act = arm.animation_data.action
    P._hide(arm, False)
    _SRC[name] = (arm, act, (int(act.frame_range[0]), int(act.frame_range[1])))
    return _SRC[name]


def _depth(b):
    n = 0
    while b.parent:
        b, n = b.parent, n + 1
    return n


def _retarget(body, name, frames):
    """Bake the Mixamo action `name` onto the body's rig as a new action (cached per body)."""
    key = name
    if key in body["actions"]:
        return body["actions"][key]
    src, act, (fa, fb) = source(name)
    tgt = body["rig"]
    P._hide(tgt, False)
    bones = [b for b in sorted(tgt.data.bones, key=_depth) if b.name in src.data.bones]
    Ws = src.matrix_world
    Wt = tgt.matrix_world
    # source rest (world) and the target "T-fit" rest (world rotations aligned with the source rest directions)
    s_rest = {b.name: (Ws @ src.data.bones[b.name].matrix_local).to_quaternion() for b in bones}
    t_rest = {b.name: (Wt @ b.matrix_local).to_quaternion() for b in bones}
    t_fit = {}
    for b in bones:
        sd = (Ws.to_3x3() @ (src.data.bones[b.name].tail_local - src.data.bones[b.name].head_local)).normalized()
        td = (t_rest[b.name].to_matrix().col[1]).normalized()
        t_fit[b.name] = td.rotation_difference(sd) @ t_rest[b.name]
    # leg-length ratio for the hips translation
    def leg(arm, w):
        return ((w @ arm.data.bones["mixamorig:LeftUpLeg"].head_local) - (w @ arm.data.bones["mixamorig:LeftFoot"].head_local)).length
    k = leg(tgt, Wt) / leg(src, Ws)
    hips_rest_s = Ws @ src.data.bones["mixamorig:Hips"].head_local
    hips_rest_t = Wt @ tgt.data.bones["mixamorig:Hips"].head_local
    new_act = bpy.data.actions.new(f"{tgt.name}_{name}")
    tgt.animation_data_create()
    tgt.animation_data.action = new_act
    src.animation_data.action = act
    for i, f in enumerate(frames):
        SC.frame_set(f)
        final = {}
        for b in bones:
            pb_s = src.pose.bones[b.name]
            s_pose = (Ws @ pb_s.matrix).to_quaternion()
            q_world = s_pose @ s_rest[b.name].inverted() @ t_fit[b.name]
            # world -> armature space of the target
            q_arm = Wt.to_quaternion().inverted() @ q_world
            if b.name == "mixamorig:Hips":
                hs = Ws @ pb_s.head
                loc_w = hips_rest_t + (hs - hips_rest_s) * k
                loc_arm = Wt.inverted() @ loc_w
            else:
                Mp = final[b.parent.name]
                loc_arm = (Mp @ (b.parent.matrix_local.inverted() @ b.matrix_local)).translation
            M = Matrix.LocRotScale(loc_arm, q_arm, None)
            final[b.name] = M
            base = (final[b.parent.name] @ (b.parent.matrix_local.inverted() @ b.matrix_local)) if b.parent else b.matrix_local
            pb = tgt.pose.bones[b.name]
            pb.rotation_mode = "QUATERNION"
            pb.matrix_basis = base.inverted() @ M
            pb.keyframe_insert("rotation_quaternion", frame=i)
            if b.parent is None:
                pb.keyframe_insert("location", frame=i)
    tgt.animation_data.action = None
    P._hide(tgt)
    body["actions"][key] = new_act
    return new_act


def animated_person(body, name, loc, facing, t0=0.0, fps=30, offset=0, seed=0, cycle=None, speed=1.0, frames=None):
    """A person playing Mixamo motion `name` from global time t0 (looping `cycle` source frames if given)."""
    rnd = random.Random(seed)
    src, act, (fa, fb) = source(name)
    if frames is None:
        a, b = cycle if cycle else (fa, fb)
        frames = list(range(a, b + 1))
    action = _retarget(body, name, frames)
    rig = body["rig"].copy()
    SC.collection.objects.link(rig)
    me = body["mesh"].copy()
    SC.collection.objects.link(me)
    me.parent = rig
    for m in me.modifiers:
        if m.type == "ARMATURE":
            m.object = rig
    P._hide(rig, False)
    P._hide(me, False)
    rig.location = loc
    rig.rotation_euler = (0, 0, facing + math.pi)
    rig.animation_data_create()
    # play the baked action through an NLA strip: repeated, offset per person, starting at t0
    trk = rig.animation_data.nla_tracks.new()
    n = len(frames)
    strip = trk.strips.new(action.name, int(round(t0 * fps)) - (offset % n), action)
    strip.repeat = max(1.0, (70 * fps) / n)
    strip.scale = 1.0 / speed
    # linen kilt + hair cap follow the hips and the head bones
    lin = P._mat(f"linen{rnd.randrange(len(P.LINEN))}", P.LINEN[rnd.randrange(len(P.LINEN))], 0.85, sheen=0.4, bump=0.15)
    hair = P._mat("hair", (0.025, 0.02, 0.018), 0.75, bump=0.3)
    # place them on the REST pose (no animation evaluated), then bone-parent: they follow the bone afterwards
    import bmesh
    saved = rig.animation_data.nla_tracks[0].mute
    rig.animation_data.nla_tracks[0].mute = True
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    W = rig.matrix_world
    hips = W @ rig.data.bones["mixamorig:Hips"].head_local
    head_b = rig.data.bones["mixamorig:Head"]
    head = W @ (head_b.head_local + (head_b.tail_local - head_b.head_local) * 0.55)
    for bone, mk, mat_ in (("mixamorig:Hips", "kilt", lin), ("mixamorig:Head", "cap", hair)):
        if mk == "kilt":
            bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=0.25, radius2=0.165, depth=0.40)
            o = bpy.context.object
            want = Matrix.LocRotScale(hips + Vector((0, 0, -0.14)), W.to_quaternion(), Vector((1.0, 0.8, 1.0)))
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.098, segments=24, ring_count=14)
            o = bpy.context.object
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0 and v.co.y > -0.03], context="VERTS")   # open toward the face (-Y of the body)
            bm.to_mesh(o.data)
            bm.free()
            want = Matrix.LocRotScale(head + Vector((0, 0, 0.03)), W.to_quaternion() @ Quaternion((0, 0, 1), math.pi),
                                      Vector((0.9, 1.05, 0.95)))
        bpy.ops.object.shade_smooth()
        o.data.materials.append(mat_)
        o.parent = rig
        o.parent_type = "BONE"
        o.parent_bone = bone
        bpy.context.view_layer.update()
        o.matrix_world = want
    rig.animation_data.nla_tracks[0].mute = saved
    return rig
