"""Realistic people from MakeHuman (MPFB 2 add-on; CC0 base mesh): bodies, direction-based posing, kilts, hair, crowds.
No AI: MakeHuman bodies are parametric meshes sculpted by artists.

  P.enable(scene)
  bodies = P.body_variants(5)                     # rigged worker bodies (hidden templates)
  p = P.person(bodies[0], "haul", loc, facing, seed=1)   # a posed copy (cheap: shares mesh + pose template)
  P.joint(p, "wristR")                            # world position of a joint (to attach ropes, jars...)

Posing: each limb bone is rotated (parent first) so it points along the direction of a simple pose skeleton
(kit.pose_joints, facing +Y; MakeHuman faces -Y, so y is flipped). Twist bones follow their limb.
"""
import math
import random
import sys
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402  (pose skeletons)

SC = None
_HS = None
SKIN = [(0.30, 0.17, 0.10), (0.36, 0.21, 0.12), (0.25, 0.14, 0.08), (0.42, 0.26, 0.15), (0.21, 0.12, 0.07), (0.33, 0.19, 0.11),
        (0.28, 0.155, 0.085), (0.39, 0.23, 0.13), (0.35, 0.20, 0.10), (0.31, 0.18, 0.12)]   # Egyptian range, light olive to deep red-brown
LINEN = [(0.86, 0.82, 0.72), (0.80, 0.75, 0.64), (0.90, 0.87, 0.80), (0.74, 0.68, 0.56), (0.83, 0.78, 0.66)]
CHAIN = [  # (bones, from-joint, to-joint) in parent-first order
    (("spine05", "spine04", "spine03", "spine02", "spine01"), "pelvis", "chest"),
    (("neck01", "neck02", "neck03"), "chest", "neck"),
    (("head",), "neck", "head"),
    (("upperleg01.L", "upperleg02.L"), "hipL", "kneeL"), (("lowerleg01.L", "lowerleg02.L"), "kneeL", "ankleL"), (("foot.L",), "ankleL", "toeL"),
    (("upperleg01.R", "upperleg02.R"), "hipR", "kneeR"), (("lowerleg01.R", "lowerleg02.R"), "kneeR", "ankleR"), (("foot.R",), "ankleR", "toeR"),
    (("upperarm01.L", "upperarm02.L"), "shoulderL", "elbowL"), (("lowerarm01.L", "lowerarm02.L"), "elbowL", "wristL"),
    (("upperarm01.R", "upperarm02.R"), "shoulderR", "elbowR"), (("lowerarm01.R", "lowerarm02.R"), "elbowR", "wristR"),
]
JOINT_BONE = {"pelvis": ("spine05", "head"), "chest": ("spine01", "tail"), "neck": ("neck03", "tail"), "head": ("head", "tail"),
              "shoulderL": ("upperarm01.L", "head"), "elbowL": ("lowerarm01.L", "head"), "wristL": ("wrist.L", "head"),
              "shoulderR": ("upperarm01.R", "head"), "elbowR": ("lowerarm01.R", "head"), "wristR": ("wrist.R", "head"),
              "hipL": ("upperleg01.L", "head"), "kneeL": ("lowerleg01.L", "head"), "ankleL": ("foot.L", "head"),
              "hipR": ("upperleg01.R", "head"), "kneeR": ("lowerleg01.R", "head"), "ankleR": ("foot.R", "head")}


def enable(scene):
    global SC, _HS
    SC = scene
    try:
        bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
    except Exception as e:
        print("mpfb enable:", e)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    _HS = HumanService


def _mat(name, rgb, rough=0.6, sss=0.0, sheen=0.0, bump=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.9, 0.45, 0.3)
        b.inputs["Subsurface Scale"].default_value = 0.01
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    if bump:
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 180.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _hide(o, hidden=True):
    o.hide_render = o.hide_viewport = hidden


def body_variants(n, seed=0):
    """n rigged male worker bodies (varied age, muscle, weight, height), hidden: templates."""
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        macro = {"gender": 1.0, "age": rnd.uniform(0.35, 0.6), "muscle": rnd.uniform(0.6, 0.9), "weight": rnd.uniform(0.35, 0.55),
                 "proportions": rnd.uniform(0.5, 0.8), "height": rnd.uniform(0.35, 0.6), "cupsize": 0.5, "firmness": 0.5,
                 "race": {"asian": 0.1, "caucasian": 0.35, "african": 0.55}}
        h = _HS.create_human(scale=0.1, macro_detail_dict=macro)
        rig = _HS.add_builtin_rig(h, "default")
        h.name, rig.name = f"body{i}", f"body{i}.rig"
        # delete MakeHuman's helper geometry (clothes/tights fitting shells): keep only the "body" vertex group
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
        h.data.materials.append(_mat(f"skin{i}", SKIN[i % len(SKIN)], 0.5, sss=0.2, bump=0.08))
        if h.data.shape_keys:                                    # bake the body shape: copies stay light
            h.shape_key_add(name="mix", from_mix=True)
            for kb in list(h.data.shape_keys.key_blocks):
                if kb.name != "mix":
                    h.shape_key_remove(kb)
            h.shape_key_remove(h.data.shape_keys.key_blocks["mix"])
        for o in (h, rig):
            _hide(o)
        out.append(dict(mesh=h, rig=rig, poses={}, seed=i))
    return out


def _armature_point(rig, joint):
    bpy.context.view_layer.update()
    bone, end = JOINT_BONE[joint]
    pb = rig.pose.bones[bone]
    return pb.head.copy() if end == "head" else pb.tail.copy()


def _pose_template(body, pose):
    """A posed (hidden) copy of the body for one pose: rig + mesh + kilt + hair, built once and reused."""
    if pose in body["poses"]:
        return body["poses"][pose]
    rig = body["rig"].copy()
    rig.data = body["rig"].data.copy()
    SC.collection.objects.link(rig)
    me = body["mesh"].copy()
    SC.collection.objects.link(me)
    _hide(rig, False)                                            # hidden objects are not evaluated: keep visible until baked
    _hide(me, False)
    me.parent = rig
    for m in me.modifiers:
        if m.type == "ARMATURE":
            m.object = rig
    kw = dict(kit.POSES.get(pose, {}))
    J = kit.pose_joints(**kw)
    flip = lambda v: Vector((v.x, -v.y, v.z))                   # kit faces +Y, MakeHuman faces -Y: mirror front/back (keeps L on +x)
    want = {}
    for bones, a, b in CHAIN:
        d = flip(J[b] - J[a]).normalized()
        for bn in bones:
            want[bn] = d
    # analytic forward kinematics (parents first): final = parent_final @ parent_rest^-1 @ rest @ basis
    final = {}
    def depth(bone):
        n = 0
        while bone.parent:
            bone, n = bone.parent, n + 1
        return n
    for bone in sorted(rig.data.bones, key=depth):
        rest = bone.matrix_local
        if bone.parent:
            Mp, Rp = final[bone.parent.name], bone.parent.matrix_local
            chain_rest = Rp.inverted() @ rest
            M0 = Mp @ chain_rest
        else:
            chain_rest = rest
            M0 = rest.copy()
        if bone.name in want:
            r0 = M0.to_3x3()
            q = r0.col[1].normalized().rotation_difference(want[bone.name])
            M = Matrix.LocRotScale(M0.translation, q.to_matrix() @ r0, None)
        else:
            M = M0
        final[bone.name] = M
        pb = rig.pose.bones[bone.name]
        pb.rotation_mode = "QUATERNION"
        base = (Mp if bone.parent else Matrix.Identity(4)) @ chain_rest
        pb.matrix_basis = base.inverted() @ M
    bpy.context.view_layer.update()
    # kilt: flared linen skirt around the posed pelvis, leaning with the hips
    pel = _armature_point(rig, "pelvis")
    hipm = (_armature_point(rig, "hipL") + _armature_point(rig, "hipR")) / 2
    knee = (_armature_point(rig, "kneeL") + _armature_point(rig, "kneeR")) / 2
    top = pel + Vector((0, 0, 0.05))
    bot = hipm + (knee - hipm) * 0.62
    bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=0.25, radius2=0.165, depth=(top - bot).length)
    sk = bpy.context.object
    sk.location = (top + bot) / 2
    sk.rotation_mode = "QUATERNION"
    sk.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(top - bot)
    sk.scale = (1.0, 0.8, 1.0)
    bpy.ops.object.shade_smooth()
    sk.parent = rig
    # short hair cap on the posed head
    hb = rig.pose.bones["head"]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.098, segments=24, ring_count=14)
    cap = bpy.context.object
    bm = bmesh.new()
    bm.from_mesh(cap.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0 and v.co.y < 0.03], context="VERTS")   # open toward the face
    bm.to_mesh(cap.data)
    bm.free()
    bpy.ops.object.shade_smooth()
    hm = hb.matrix
    cap.matrix_world = rig.matrix_world @ Matrix.LocRotScale(hb.head + (hb.tail - hb.head) * 0.55 + hm.to_3x3() @ Vector((0, 0, 0.012)),
                                                             hm.to_3x3() @ Matrix.Rotation(math.radians(-90), 3, "X"), Vector((0.9, 1.06, 0.95)))
    cap.parent = rig
    cap.matrix_parent_inverse = rig.matrix_world.inverted()
    joints = {j: list(_armature_point(rig, j)) for j in JOINT_BONE}
    # bake the posed body into a static mesh (crowds of hundreds stay cheap: no armature deform per frame)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    baked = bpy.data.meshes.new_from_object(me.evaluated_get(dg), preserve_all_data_layers=False, depsgraph=dg)
    baked.materials.clear()
    baked.materials.append(me.data.materials[0])
    static = bpy.data.objects.new(me.name + "_baked", baked)
    SC.collection.objects.link(static)
    static.parent = rig
    _hide(static)
    me_live = me
    me = static
    lift = 0.075 - min(joints["ankleL"][2], joints["ankleR"][2])       # lowest ankle ~7.5 cm above the ground
    tpl = dict(rig=rig, mesh=me, kilt=sk, hair=cap, joints=joints, lift=lift)
    for o in (rig, me, sk, cap, me_live):
        _hide(o)
    body["poses"][pose] = tpl
    return tpl


def person(body, pose, loc, facing, seed=0, scale=1.0, parent=None):
    """A posed person: an empty (with the joints) holding linked copies of the baked body, kilt and hair.
    facing: radians about Z; 0 = facing +Y (like kit.py). parent: optional object to move the person with."""
    rnd = random.Random(seed)
    tpl = _pose_template(body, pose)
    root = bpy.data.objects.new(f"p_{pose}_{seed}", None)
    SC.collection.objects.link(root)
    root.location = (loc[0], loc[1], loc[2] + tpl["lift"] * scale)       # feet on the ground whatever the pose
    root.rotation_euler = (0, 0, facing + math.pi)                      # template faces -Y: turn to face +Y at facing=0
    root.scale = (scale,) * 3
    lin = _mat(f"linen{rnd.randrange(len(LINEN))}", LINEN[rnd.randrange(len(LINEN))], 0.85, sheen=0.4, bump=0.15)
    hair = _mat("hair", (0.025, 0.02, 0.018), 0.75, bump=0.3)
    for src, mat in ((tpl["mesh"], None), (tpl["kilt"], lin), (tpl["hair"], hair)):
        o = bpy.data.objects.new(f"{root.name}_{src.name}", src.data)       # linked data: no copy of the mesh
        SC.collection.objects.link(o)
        o.matrix_world = src.matrix_world.copy() if src.parent is None else src.parent.matrix_world @ src.matrix_parent_inverse @ src.matrix_basis
        o.parent = root
        if mat is not None:
            o.material_slots and None
            if not o.data.materials:
                o.data.materials.append(mat)
            o.material_slots[0].link = "OBJECT"
            o.material_slots[0].material = mat
    root["joints"] = tpl["joints"]
    if parent is not None:
        root.parent = parent
    return root


def joint(p, name):
    """World position of a joint of a person (from its pose template)."""
    M = Matrix.LocRotScale(p.location, p.rotation_euler.to_quaternion(), p.scale)   # valid before any depsgraph update
    return M @ Vector(p["joints"][name])
