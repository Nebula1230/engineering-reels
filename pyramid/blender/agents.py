"""Animated people for the GPU edition: every worker moves (real motion capture), nobody is a statue.

A library of *agents* (distinct bodies x motions x time offsets) is built once, cached in a .blend, and shown
through collection instances: Cycles shares one deformed mesh per agent, so a crowd of hundreds costs about as
much as the library. Bodies are MakeHuman (MPFB) men with Egyptian skin tones, a pleated linen kilt *skinned to
the hips and thighs* (it moves with the legs) and a cap or a shaved head.

  CMU motion capture (worldkit.mocap, cmu_mb rig): walking, carrying a jar on the head, talking, pointing,
  sweeping, picking up, lifting, scooping, digging, mallet work, cheering, rowing, pushing/pulling heavy loads.
  Mixamo "Pulling A Rope" (mixamo.py, mixamo rig): rope haulers.

    import agents as A
    A.load_or_build()                                  # once per shot build
    A.person("walk", (x, y, 0), facing)                # walkers travel along `facing` for the whole shot
    A.hauler((x, y, 0), facing, parent=grp)            # one rope hauler
    A.install()                                        # P.person(...) poses -> animated agents
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree

import mixamo as MX
import people as P

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "v4"
CACHE = os.environ.get("PYRAMID_AGENT_CACHE") or os.path.join(os.path.dirname(HERE), "gpu", "cache")
CMU_DIR = os.environ.get("PYRAMID_CMU") or next(
    (p for p in (os.path.join(os.path.dirname(HERE), "assets", "cmu"),
                 os.path.expanduser("~/Documents/engineering-reels/assets/mocap/cmu")) if os.path.isdir(p)),
    os.path.join(os.path.dirname(HERE), "assets", "cmu"))

# kind: (CMU clip, walker?)  walkers are baked in place and their instance moves at the clip's own speed
KINDS = {
    "walk": ("07_01", True), "walk2": ("08_01", True), "heavy": ("17_08", True), "carry": ("02_01", True),
    "talkA": ("18_08", False), "talkB": ("19_08", False), "point": ("13_27", False), "sweep": ("13_23", False),
    "pickup": ("80_08", False), "lift": ("26_10", False), "scoop": ("02_06", False), "dig": ("79_04", False),
    "mallet": ("79_01", False), "mallet2": ("80_71", False), "cheer": ("79_69", False), "cheer2": ("80_43", False),
    "row": ("79_95", False), "push": ("81_06", False), "push2": ("81_05", False), "pullheavy": ("81_07", False),
}
N_BODIES, N_PHASES, N_HAULER_BODIES, N_HAULER_PHASES = 5, 2, 4, 4
FRAMES = 2000                                            # every agent loops over the whole 62 s reel and more

LIB = {}                                                 # kind -> [collection], "haul" -> [collection]
_RND = random.Random(2560)


def log(*a):
    print("AGENTS", *a, flush=True)


# ---------------------------------------------------------------- materials
def skin_material(i):
    """Skin with subsurface scattering, mottled tone and pores (better than the flat colour of people.py)."""
    name = f"skin_hq{i}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    rgb = P.SKIN[i % len(P.SKIN)]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mott = nt.nodes.new("ShaderNodeTexNoise")
    mott.inputs["Scale"].default_value = 9.0
    mott.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], mott.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (rgb[0] * 0.82, rgb[1] * 0.80, rgb[2] * 0.80, 1)
    ramp.color_ramp.elements[1].color = (min(1, rgb[0] * 1.12), min(1, rgb[1] * 1.08), min(1, rgb[2] * 1.06), 1)
    nt.links.new(mott.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Subsurface Weight"].default_value = 0.35
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.42, 0.25)
    b.inputs["Subsurface Scale"].default_value = 0.012
    b.inputs["Roughness"].default_value = 0.48
    b.inputs["Specular IOR Level"].default_value = 0.45
    pores = nt.nodes.new("ShaderNodeTexNoise")
    pores.inputs["Scale"].default_value = 420.0
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.12
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(pores.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def linen_material(i):
    name = f"linen_hq{i}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    rgb = P.LINEN[i % len(P.LINEN)]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.88
    b.inputs["Sheen Weight"].default_value = 0.5
    b.inputs["Subsurface Weight"].default_value = 0.15          # thin linen lets some light through
    b.inputs["Subsurface Radius"].default_value = (1.0, 1.0, 0.9)
    b.inputs["Subsurface Scale"].default_value = 0.004
    tc = nt.nodes.new("ShaderNodeTexCoord")
    weave = nt.nodes.new("ShaderNodeTexWave")
    weave.inputs["Scale"].default_value = 900.0
    weave.inputs["Distortion"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], weave.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.08
    nt.links.new(weave.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def clay_material():
    m = bpy.data.materials.get("jar_clay")
    if m is None:
        m = P._mat("jar_clay", (0.42, 0.20, 0.10), 0.7, bump=0.2)
    return m


# ---------------------------------------------------------------- bodies and clothing
def _body(i, rig_type, seed):
    """One MakeHuman man with `rig_type` ("cmu_mb" or "mixamo"), helper geometry removed, shape keys baked."""
    rnd = random.Random(seed)
    macro = {"gender": 1.0, "age": rnd.uniform(0.3, 0.6), "muscle": rnd.uniform(0.6, 0.95), "weight": rnd.uniform(0.3, 0.55),
             "proportions": rnd.uniform(0.5, 0.85), "height": rnd.uniform(0.3, 0.65), "cupsize": 0.5, "firmness": 0.5,
             "race": {"asian": 0.1, "caucasian": 0.3, "african": 0.6}}
    h = P._HS.create_human(scale=0.1, macro_detail_dict=macro)
    rig = P._HS.add_builtin_rig(h, rig_type)
    h.name, rig.name = f"agbody_{rig_type}{i}", f"agbody_{rig_type}{i}.rig"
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
    if h.data.shape_keys:
        h.shape_key_add(name="mix", from_mix=True)
        for kb in list(h.data.shape_keys.key_blocks):
            if kb.name != "mix":
                h.shape_key_remove(kb)
        h.shape_key_remove(h.data.shape_keys.key_blocks["mix"])
    h.data.materials.clear()
    h.data.materials.append(skin_material(i))
    for p in h.data.polygons:
        p.use_smooth = True
    return h, rig                                            # no subdivision: 85 agents x 4 = 4.6 M verts ran out of RAM


def _bone(rig, *names):
    for n in names:
        if n in rig.data.bones:
            return rig.data.bones[n]
    raise KeyError(names)


def _kilt_bone(name):
    n = name.lower()
    return any(k in n for k in ("hips", "spine", "upleg", "leg", "pelvis", "lowerback")) and \
        not any(k in n for k in ("arm", "hand", "shoulder", "finger", "thumb", "clavicle", "foot", "toe"))


def dress(rig, body, i, cap=True):
    """Pleated linen kilt skinned to the body (weights copied from the nearest skin vertices) + an optional cap."""
    hips = _bone(rig, "Hips", "mixamorig:Hips").head_local
    verts = [v.co.copy() for v in body.data.vertices]
    kd = kdtree.KDTree(len(verts))
    for k, co in enumerate(verts):
        kd.insert(co, k)
    kd.balance()
    gname = {g.index: g.name for g in body.vertex_groups}
    # measure the kilt on the hips and legs only: in the A-pose rest the hands hang at hip height and made
    # the kilt flare out to them (a "tutu" on every cmu body, seen in the first GPU preview)
    def _lower_body(v):
        gs = [(g.weight, gname.get(g.group, "")) for g in v.groups]
        return bool(gs) and _kilt_bone(max(gs)[1])
    lower = [v.co.copy() for v in body.data.vertices if _lower_body(v)] or verts
    top, bottom = hips.z + 0.07, hips.z - 0.44
    rings, segs = 9, 36
    bm = bmesh.new()
    grid = []
    for r in range(rings):
        t = r / (rings - 1)
        z = top + (bottom - top) * t
        band = [co for co in lower if abs(co.z - z) < 0.035 and abs(co.x - hips.x) < 0.32]
        cx = sum(c.x for c in band) / len(band) if band else hips.x
        cy = sum(c.y for c in band) / len(band) if band else hips.y
        rx = max((abs(c.x - cx) for c in band), default=0.17) + 0.025 + 0.05 * t
        ry = max((abs(c.y - cy) for c in band), default=0.12) + 0.03 + 0.045 * t
        row = []
        for s in range(segs):
            a = 2 * math.pi * s / segs
            pleat = 1.0 + (0.035 * t) * math.sin(14 * a) * (1.0 if math.sin(a) < 0 else 0.3)   # pleated front panel
            row.append(bm.verts.new((cx + rx * pleat * math.cos(a), cy + ry * pleat * math.sin(a), z)))
        grid.append(row)
    for r in range(rings - 1):
        for s in range(segs):
            bm.faces.new((grid[r][s], grid[r][(s + 1) % segs], grid[r + 1][(s + 1) % segs], grid[r + 1][s]))
    me = bpy.data.meshes.new(f"kilt_{rig.name}")
    bm.to_mesh(me)
    bm.free()
    kilt = bpy.data.objects.new(f"kilt_{rig.name}", me)
    for c in body.users_collection:
        c.objects.link(kilt)
    me.materials.append(linen_material(i))
    for p in me.polygons:
        p.use_smooth = True
    groups = {}
    for v in me.vertices:
        w = {}
        for co, k, d in kd.find_n(v.co, 6):
            for g in body.data.vertices[k].groups:
                if not _kilt_bone(gname.get(g.group, "")):
                    continue                                  # hands rest beside the hips: never follow the arms
                w[g.group] = w.get(g.group, 0.0) + g.weight / (d + 1e-3)
        tot = sum(w.values()) or 1.0
        for gi, val in w.items():
            name = gname[gi]
            if name not in rig.data.bones:
                continue
            if name not in groups:
                groups[name] = kilt.vertex_groups.new(name=name)
            groups[name].add([v.index], val / tot, "REPLACE")
    kilt.parent = rig
    mod = kilt.modifiers.new("arm", "ARMATURE")
    mod.object = rig
    sol = kilt.modifiers.new("cloth", "SOLIDIFY")
    sol.thickness = 0.006
    sol.offset = 1.0
    if cap:
        head = _bone(rig, "Head", "mixamorig:Head")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.098)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0 and v.co.y < 0.03], context="VERTS")
        me = bpy.data.meshes.new(f"cap_{rig.name}")
        bm.to_mesh(me)
        bm.free()
        cp = bpy.data.objects.new(f"cap_{rig.name}", me)
        for c in body.users_collection:
            c.objects.link(cp)
        me.materials.append(P._mat("hair", (0.025, 0.02, 0.018), 0.75, bump=0.3))
        for p in me.polygons:
            p.use_smooth = True
        cp.parent = rig
        cp.parent_type = "BONE"
        cp.parent_bone = head.name
        bpy.context.view_layer.update()
        hc = rig.matrix_world @ (head.head_local + (head.tail_local - head.head_local) * 0.55)
        cp.matrix_world = Matrix.LocRotScale(hc + Vector((0, 0, 0.03)), rig.matrix_world.to_quaternion(), Vector((0.9, 1.05, 0.95)))
    return kilt


def add_jar(rig):
    """A clay water jar balanced on the head (head-carrying)."""
    head = _bone(rig, "Head", "mixamorig:Head")
    prof = [(0.0, 0.0), (0.07, 0.0), (0.12, 0.08), (0.13, 0.16), (0.09, 0.26), (0.05, 0.3), (0.06, 0.33), (0.0, 0.33)]
    bm = bmesh.new()
    segs = 20
    rows = []
    for (r, z) in prof:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * s / segs), r * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for s in range(segs):
            bm.faces.new((a[s], a[(s + 1) % segs], b[(s + 1) % segs], b[s]))
    me = bpy.data.meshes.new(f"jar_{rig.name}")
    bm.to_mesh(me)
    bm.free()
    jar = bpy.data.objects.new(f"jar_{rig.name}", me)
    for c in rig.users_collection:
        c.objects.link(jar)
    me.materials.append(clay_material())
    for p in me.polygons:
        p.use_smooth = True
    jar.parent = rig
    jar.parent_type = "BONE"
    jar.parent_bone = head.name
    bpy.context.view_layer.update()
    top = rig.matrix_world @ (head.head_local + (head.tail_local - head.head_local) * 1.05)
    jar.matrix_world = Matrix.LocRotScale(top + Vector((0, 0, 0.06)), rig.matrix_world.to_quaternion(), None)
    return jar


# ---------------------------------------------------------------- library
def _nla(rig, action, cycle_len, phase):
    """Loop frames [1, 1+cycle_len) of `action` over the whole reel, shifted by `phase` frames."""
    rig.animation_data_create()
    rig.animation_data.action = None
    trk = rig.animation_data.nla_tracks.new()
    start = -cycle_len - phase
    st = trk.strips.new(action.name, start, action)
    st.action_frame_start, st.action_frame_end = 1, 1 + cycle_len
    st.repeat = (FRAMES + 2 * cycle_len) / cycle_len
    if hasattr(st, "action_slot") and action.slots and st.action_slot is None:
        st.action_slot = action.slots[0]


def _build():
    from worldkit import mocap
    from worldkit.crowd import _copy_character
    sc = bpy.context.scene
    sc.render.fps = 30
    work = bpy.data.collections.new("agent_templates")
    sc.collection.children.link(work)
    lib = {}
    # --- CMU bodies and motions
    bodies = []
    for i in range(N_BODIES):
        h, rig = _body(i, "cmu_mb", 900 + i)
        for o in (h, rig):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            work.objects.link(o)
        h.parent = rig
        dress(rig, h, i, cap=(i % 3 != 2))                    # one body in three: shaved head
        bodies.append(rig)
    cache = os.path.join(os.environ.get("WORLDKIT_MOCAP_CACHE", os.path.join(CACHE, "mocap")))
    for kind, (cid, walker) in KINDS.items():
        clip = mocap.load_clip(os.path.join(CMU_DIR, f"{cid}.bvh"), cache_dir=cache)
        c0, c1 = mocap.find_cycle(clip)
        lib[kind] = []
        for b, body in enumerate(bodies):
            for ph in range(N_PHASES):
                col = bpy.data.collections.new(f"AG_{kind}_{b}_{ph}")
                rig = _copy_character(body, col, f"AG_{kind}_{b}_{ph}")
                speed = _RND.uniform(0.92, 1.08)
                act = mocap.apply_clip(rig, clip, frame_start=1, speed=speed, loop_to=1 + int((c1 - c0) / speed),
                                       root_motion=False)
                L = max(2, int((c1 - c0) / speed))
                _nla(rig, act, L, int((ph + _RND.random() * 0.8) * L / N_PHASES))
                if walker:
                    C = mocap._calibrate(rig, clip)
                    h0 = (C["F"] @ clip["frames"][c0]["Hips"]).translation
                    h1 = (C["F"] @ clip["frames"][c1]["Hips"]).translation
                    col["walk_speed"] = Vector((h1.x - h0.x, h1.y - h0.y)).length * C["scale"] / L   # m per frame
                if kind == "carry":
                    add_jar(rig)
                col["kind"] = kind
                lib[kind].append(col)
        log(f"{kind}: {len(lib[kind])} agents ({cid}, cycle {c1 - c0} frames)")
    # --- Mixamo rope haulers (the clip the hero crews use)
    mx = MX.mixamo_bodies(N_HAULER_BODIES, seed=33)
    lib["haul"] = []
    for b, body in enumerate(mx):
        for ph in range(N_HAULER_PHASES):
            rig = MX.animated_person(body, "Pulling A Rope", (0, 0, 0), 0.0, t0=0.0, offset=17 + ph * 21, seed=b * 7 + ph,
                                     frames=MX_PULL)
            for o in list(rig.children):                     # replace the rigid cone kilt with a skinned one
                if o.name.startswith("Cone"):
                    bpy.data.objects.remove(o)
            me = next(o for o in rig.children if o.type == "MESH" and not o.name.startswith(("cap", "Sphere")))
            dress(rig, me, b + 1, cap=False)
            col = bpy.data.collections.new(f"AG_haul_{b}_{ph}")
            for o in [rig] + list(rig.children_recursive):
                for c in list(o.users_collection):
                    c.objects.unlink(o)
                col.objects.link(o)
            col["kind"] = "haul"
            lib["haul"].append(col)
    log(f"haul: {len(lib['haul'])} agents (Mixamo Pulling A Rope)")
    sc.collection.children.unlink(work)
    return lib


MX_PULL = list(range(145, 230))


def load_or_build():
    """Append the cached agent library, or build it (first shot) and cache it for the next shots."""
    global LIB
    if LIB:
        return LIB
    path = os.path.join(CACHE, f"agents_{VERSION}.blend")
    if os.path.exists(path):
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.collections = [c for c in src.collections if c.startswith("AG_")]
        LIB = {}
        for col in dst.collections:
            LIB.setdefault(col.get("kind", col.name.split("_")[1]), []).append(col)
        log(f"loaded {sum(len(v) for v in LIB.values())} agents from {path}")
        return LIB
    LIB = _build()
    os.makedirs(CACHE, exist_ok=True)
    cols = {c for v in LIB.values() for c in v}
    bpy.data.libraries.write(path, cols, fake_user=True)
    log(f"built {len(cols)} agents, cached in {path}")
    return LIB


# ---------------------------------------------------------------- placing people
_n = [0]


def _instance(col, loc, rot, scale=1.0, parent=None):
    _n[0] += 1
    e = bpy.data.objects.new(f"ag_{_n[0]}", None)
    e.instance_type = "COLLECTION"
    e.instance_collection = col
    e.location = loc
    e.rotation_euler = (0, 0, rot)
    e.scale = (scale,) * 3
    e.empty_display_size = 0.3
    bpy.context.scene.collection.objects.link(e)
    if parent is not None:
        e.parent = parent
    return e


def person(kind, loc, facing, seed=0, scale=1.0, parent=None, frames=(0, FRAMES)):
    """An animated person of `kind` (see KINDS), facing like people.person (0 = +Y). Walkers move forward."""
    rnd = random.Random(seed)
    col = rnd.choice(LIB[kind])
    e = _instance(col, loc, facing + math.pi, scale, parent)
    v = col.get("walk_speed")
    if v:
        fwd = Vector((-math.sin(facing), math.cos(facing), 0.0)) * v * scale
        f0, f1 = frames
        e.location = Vector(loc) + fwd * 0
        e.keyframe_insert("location", frame=f0)
        e.location = Vector(loc) + fwd * (f1 - f0)
        e.keyframe_insert("location", frame=f1)
        for fc in (e.animation_data.action.fcurves if e.animation_data and e.animation_data.action else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    return e


def hauler(loc, facing, seed=0, scale=1.0, parent=None):
    """A rope hauler (Mixamo pull cycle) facing the pulling direction."""
    col = random.Random(seed).choice(LIB["haul"])
    return _instance(col, loc, facing, scale, parent)


# people.person poses -> agent kinds ("pour" keeps the static template: its hand feeds the water stream)
POSE_KINDS = {"walk": ("walk", "walk2", "heavy"), "carry_head": ("carry",), "point": ("point",),
              "stand": ("talkA", "talkB", "point", "sweep", "pickup", "dig"),
              "lever": ("row", "row", "push"),        # only boat crews use "lever": they row
              "cheer": ("cheer", "cheer2"), "haul": ("haul",), "haul2": ("haul",)}
_STATIC = {}
HAND = {"wristL": (0.12, 0.38, 0.95), "wristR": (-0.12, 0.38, 0.95)}    # a hauler's hands, agent space (+Y forward)


def install(frames=(0, FRAMES)):
    """Route people.person() through the agents for every pose they cover, and give agents approximate
    joints (people.joint) so rope crews can hang their ropes from the haulers' hands."""
    if not _STATIC:
        _STATIC.update(person=P.person, joint=P.joint)

    def animated(body, pose, loc, facing, seed=0, scale=1.0, parent=None):
        kinds = POSE_KINDS.get(pose)
        if kinds is None:
            return _STATIC["person"](body, pose, loc, facing, seed=seed, scale=scale, parent=parent)
        if kinds == ("haul",):
            return hauler(loc, facing, seed=seed, scale=scale, parent=parent)
        return person(random.Random(seed).choice(kinds), loc, facing, seed=seed, scale=scale, parent=parent, frames=frames)

    def joint(p, name):
        if p.name.startswith("ag_"):
            m = Matrix.LocRotScale(p.location, p.rotation_euler.to_quaternion(), p.scale)
            return m @ Vector(HAND.get(name, (0.0, 0.0, 1.0)))
        return _STATIC["joint"](p, name)

    P.person = animated
    P.joint = joint
