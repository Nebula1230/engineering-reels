"""The "follow one block" story (pyramid/SCENARIO_gpu.md), 10 shots, 72 s, for the GPU edition.

One white Tura limestone block, with a red-ochre crew mark painted on it, is followed from the quarry across the
Nile to its place near the top of the white casing, then to the empty place it left. reel_gpu.py builds a shot with

    import story_gpu as ST
    ST.install(R)                    # R = build_reel_v2: the new spans and shot functions replace the v3 ones
    keys, expo = ST.SEGS[seg]()      # builds the shot, returns the camera keys
    ...R.setup_camera(); R.animate(keys, ST.SPANS[seg], expo)...
    ST.after_camera(seg)             # focus on the mark, screen tracks of the block (OUT/tracks.json for the overlay)

Shots (seconds):  A 0-4 hook | Q 4-12 Tura quarry | B 12-20 the Nile | C 20-26 harbour | D 26-37 thud + wet sand |
                  E 37-41 pull back | F 41-51 timelapse | G 51-55.3 capstone | H 54.7-64.5 white pyramid | I 63.5-72 today
Overlaps (G/H flash, H/I wipe) share the camera, so the transitions are in-camera.
The mark (gang graffiti in the style of "Friends of Khufu", Khufu's cartouche, a levelling line) is illustrative.
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import build_still as S
import detail_hq as D
import geometry as G
import people as P

R = None                                   # build_reel_v2, set by install()
FPS = 30
SPANS = dict(A=(0.0, 4.0), Q=(4.0, 12.0), B=(12.0, 20.0), C=(20.0, 26.0), D=(26.0, 37.0), E=(37.0, 41.0),
             F=(41.0, 51.0), G=(51.0, 55.3), H=(54.7, 64.5), I=(63.5, 72.0))
ORDER = "AQBCDEFGHI"
HERO = {}                                  # this shot: "block", "mark", "point", "fstop", "cut"
BLOCK = (1.3, 1.0, 0.85)                   # the sledge load size (detail_hq.sledge): ropes fit it


def log(*a):
    print("STORY", *a, flush=True)


def F(t):
    return round(t * FPS)


def _a():                                  # agents module (imported late: it needs the library built)
    import agents
    return agents


def kind(k, *fallbacks):
    """An agent kind, or the first fallback the library has (the new roles may not be baked yet)."""
    K = getattr(_a(), "KINDS", {})
    for c in (k,) + fallbacks:
        if c in K:
            return c
    return fallbacks[-1] if fallbacks else k


def agent(k, loc, facing, seed=0, parent=None, fallbacks=("talkA",)):
    A = _a()
    return A.person(kind(k, *fallbacks), tuple(loc), facing, seed=seed, parent=parent)


# ================================================================== the crew mark (procedural, packed)
def _strokes():
    """Brush strokes in paint order: gang name signs, Khufu's cartouche (sieve, chick, viper, chick), a levelling
    line with ticks. Image pixels, 1024 x 512, y down."""
    S_ = []

    def line(pts, w=11.0):
        S_.append(([(float(x), float(y)) for x, y in pts], w))

    def arc(cx, cy, rx, ry, a0=0.0, a1=2 * math.pi, n=36, w=11.0):
        line([(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)], w)

    # the gang name, stylised hieratic (left)
    line([(112, 112), (116, 250), (110, 402)], 13)
    arc(186, 168, 34, 36, 0.15 * math.pi, 1.85 * math.pi, w=11)
    for y in (252, 292, 332):
        line([(166, y), (248, y - 4)], 10)
    arc(300, 352, 50, 40, 0.0, math.pi, w=12)
    line([(332, 118), (362, 196), (334, 276)], 11)
    # the cartouche
    x0, x1, y0, y1, r = 420.0, 990.0, 95.0, 415.0, 120.0
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -0.5 * math.pi), (x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 0.5 * math.pi), (x0 + r, y0 + r, math.pi)):
        pts += [(cx + r * math.cos(a0 + 0.5 * math.pi * i / 10), cy + r * math.sin(a0 + 0.5 * math.pi * i / 10)) for i in range(11)]
    pts.append(pts[0])
    line(pts, 13)
    line([(1008, 108), (1006, 402)], 15)                     # the tie at the end of the cartouche
    # Kh: the sieve
    arc(505, 255, 56, 56, w=11)
    for y in (228, 255, 282):
        line([(462, y), (548, y)], 8)

    def chick(cx, cy):
        arc(cx, cy, 44, 34, 0.9 * math.pi, 2.35 * math.pi, w=10)
        arc(cx + 38, cy - 50, 15, 15, w=9)
        line([(cx + 52, cy - 52), (cx + 70, cy - 46)], 7)
        line([(cx - 8, cy + 32), (cx - 14, cy + 86)], 8)
        line([(cx + 18, cy + 32), (cx + 24, cy + 86)], 8)
        line([(cx - 44, cy - 6), (cx - 66, cy + 22)], 8)
    chick(636, 282)
    line([(718 + i * 5.5, 300 - 10 * math.sin(i * 0.55)) for i in range(26)], 11)    # f: the horned viper
    line([(732, 290), (725, 262)], 7)
    line([(746, 288), (751, 262)], 7)
    chick(906, 282)
    # the masons' levelling line with ticks (bottom)
    line([(30, 476), (1000, 468)], 9)
    for x in range(80, 1000, 130):
        line([(x, 452), (x + 2, 492)], 7)
    return S_


def mark_image(name="crew_mark", W=1024, H=512, seed=4):
    """R = paint coverage (dry brush, streaks), G = when each pixel is painted (0..1, stroke order), packed."""
    img = bpy.data.images.get(name)
    if img is not None:
        return img
    rng = np.random.default_rng(seed)
    cov = np.zeros((H, W), np.float32)
    order = np.ones((H, W), np.float32)
    low = rng.random((H // 16 + 2, W // 16 + 2)).astype(np.float32)
    blot = np.kron(low, np.ones((16, 16), np.float32))[:H, :W]
    streak = np.repeat(rng.random((H, W // 6 + 1)).astype(np.float32), 6, axis=1)[:, :W]
    k = np.ones(9, np.float32) / 9
    streak = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, streak)
    strokes = _strokes()
    n = len(strokes)
    for si, (pts, w) in enumerate(strokes):
        lens = [math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])]
        total = sum(lens) or 1.0
        acc = 0.0
        for (a, b), L in zip(zip(pts[:-1], pts[1:]), lens):
            pad = w * 1.6 + 3
            xa, xb = int(max(0, min(a[0], b[0]) - pad)), int(min(W, max(a[0], b[0]) + pad + 1))
            ya, yb = int(max(0, min(a[1], b[1]) - pad)), int(min(H, max(a[1], b[1]) + pad + 1))
            if xb <= xa or yb <= ya:
                acc += L
                continue
            yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
            dx, dy = b[0] - a[0], b[1] - a[1]
            l2 = dx * dx + dy * dy or 1e-6
            t = np.clip(((xx - a[0]) * dx + (yy - a[1]) * dy) / l2, 0.0, 1.0)
            d = np.hypot(xx - (a[0] + t * dx), yy - (a[1] + t * dy))
            wj = w * (0.85 + 0.3 * blot[ya:yb, xa:xb])
            alpha = np.clip((wj - d) / 2.0, 0.0, 1.0)
            alpha *= 0.55 + 0.45 * np.clip(streak[ya:yb, xa:xb] * 1.3, 0, 1)          # dry brush
            when = (si + (acc + t * L) / total) / n
            sub = cov[ya:yb, xa:xb]
            painted = alpha > 0.02
            o = order[ya:yb, xa:xb]
            o[painted] = np.minimum(o[painted], when[painted])
            np.maximum(sub, alpha, out=sub)
            acc += L
    rgba = np.zeros((H, W, 4), np.float32)
    rgba[..., 0] = cov
    rgba[..., 1] = order
    rgba[..., 3] = 1.0
    img = bpy.data.images.new(name, W, H, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.flipud(rgba).ravel())
    img.pack()
    log(f"crew mark: {n} strokes, {float((cov > 0.3).mean()) * 100:.1f}% painted")
    return img


def mark_material(reveal=None):
    """Red ochre paint, dry-brushed on the stone (alpha), revealed stroke by stroke when `reveal` = (t0, t1)."""
    name = "crew_mark_paint" + ("_anim" if reveal else "")
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = mark_image()
    tex.interpolation = "Linear"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex.outputs["Color"], sep.inputs["Color"])
    rv = nt.nodes.new("ShaderNodeValue")
    rv.name = rv.label = "reveal"
    rv.outputs[0].default_value = 1.1
    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "LESS_THAN"
    nt.links.new(sep.outputs["Green"], lt.inputs[0])
    nt.links.new(rv.outputs[0], lt.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(sep.outputs["Red"], mul.inputs[0])
    nt.links.new(lt.outputs[0], mul.inputs[1])
    a = nt.nodes.new("ShaderNodeMath")
    a.operation = "MULTIPLY"
    a.inputs[1].default_value = 0.93
    nt.links.new(mul.outputs[0], a.inputs[0])
    nt.links.new(a.outputs[0], b.inputs["Alpha"])
    nz = nt.nodes.new("ShaderNodeTexNoise")                     # pigment unevenness
    nz.inputs["Scale"].default_value = 60.0
    nz.inputs["Detail"].default_value = 4.0
    nt.links.new(uv.outputs["UV"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.30, 0.065, 0.03, 1)
    ramp.color_ramp.elements[1].color = (0.52, 0.12, 0.05, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    if reveal:
        t0, t1 = reveal
        rv.outputs[0].default_value = 0.0
        rv.outputs[0].keyframe_insert("default_value", frame=F(t0))
        rv.outputs[0].default_value = 1.02
        rv.outputs[0].keyframe_insert("default_value", frame=F(t1))
        for fc in nt.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    return m


def _decal(name, size, face, reveal=None):
    """A paint layer 3 mm off one face of a block (origin bottom centre, faces +-X / +-Y), UVs reading left to
    right for a viewer in front of that face."""
    L, Dp, H = size
    span = Dp if face in ("+X", "-X") else L
    w = min(span * 0.86, H * 0.84 * 2.0)
    h = w / 2.0
    zc = H * 0.52
    off = 0.003
    corners = []
    for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
        s = (u - 0.5) * w
        z = zc + (v - 0.5) * h
        if face == "-Y":
            p = (s, -Dp / 2 - off, z)
        elif face == "+Y":
            p = (-s, Dp / 2 + off, z)
        elif face == "-X":
            p = (-L / 2 - off, -s, z)
        else:
            p = (L / 2 + off, s, z)
        corners.append((p, (u, v)))
    me = bpy.data.meshes.new(name)
    me.from_pydata([c[0] for c in corners], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name="UVMap")
    for li, loop in enumerate(me.loops):
        uvl.data[li].uv = corners[loop.vertex_index][1]
    me.materials.append(mark_material(reveal))
    ob = bpy.data.objects.new(name, me)
    ob.visible_shadow = False
    ob["detailed"] = 1
    return ob


def hero_block(name="hero_block", size=BLOCK, face="-Y", reveal=None, seed=2560):
    """Our block: fine white Tura limestone, few chips, the crew mark on `face`."""
    L, Dp, H = size
    bm = D._block_bm(L, Dp, H, random.Random(seed), chips=(0, 1), chip=(0.03, 0.07))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(D.M_tura())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["detailed"] = 1
    ob["dims"] = size
    dec = _decal(name + "_mark", size, face, reveal)
    bpy.context.scene.collection.objects.link(dec)
    dec.parent = ob
    HERO.update(block=ob, mark=dec)
    return ob


def face_toward(parent_matrix, world_dir):
    """The block face (in the parent's frame) that looks most along `world_dir`."""
    v = parent_matrix.to_3x3().inverted() @ Vector(world_dir)
    if abs(v.x) > abs(v.y):
        return "+X" if v.x > 0 else "-X"
    return "+Y" if v.y > 0 else "-Y"


def swap_cargo(old, face=None, toward=None, reveal=None):
    """Replace a cargo/sledge block object (detail_hq.block_obj: origin bottom centre) by our block, same place."""
    if isinstance(old, str):
        old = bpy.data.objects.get(old)
    if old is None:
        log("swap_cargo: nothing to replace")
        return None
    bpy.context.view_layer.update()
    size = tuple(old.dimensions) if old.type == "MESH" else BLOCK      # cut stone: dims ~ the block's bounds
    if face is None:
        face = face_toward(old.matrix_world, toward)
    ob = hero_block(size=size, face=face, reveal=reveal)
    ob.parent = old.parent
    ob.matrix_parent_inverse = old.matrix_parent_inverse.copy()
    ob.location = old.location.copy()
    ob.rotation_euler = old.rotation_euler.copy()
    bpy.data.objects.remove(old, do_unlink=True)
    return ob


def sledge_cargo(sledge_root):
    return next((c for c in sledge_root.children if c.name.startswith("Cube_")), None)


def _shift_new(before, dz):
    """Move every top-level object created since `before` (a set of names) by dz."""
    n = 0
    for o in bpy.context.scene.objects:
        if o.name not in before and o.parent is None:
            o.location.z += dz
            n += 1
    return n


def _names():
    return {o.name for o in bpy.context.scene.objects}


def _hauler_road(height):
    """detail_hq.site's harbour road (its second leg), the place our block travels in A and E."""
    w_top = G.HALF * (1 - height / G.HEIGHT)
    yb = w_top + 2.2 * height + 40
    a, b = Vector((150.0, 290.0, 0.0)), Vector((60.0, yb + 30.0, 0.0))
    return a, b


# ================================================================== A: the hook (0-4 s)
def seg_A():
    t0, t1 = SPANS["A"]
    R.look()
    R.site(62, n_teams=6, ramp_teams=7, porters=70)
    a, b = _hauler_road(62)
    d = (b - a).normalized()
    side = Vector((-d.y, d.x, 0.0))
    c0 = a.lerp(b, 0.42) + side * 5.0                    # beside the road crews, still on the road's line
    spd = 0.35
    g, front, d, side, facing = R.crew("hero", tuple(c0), (d.x, d.y), n=7, seed=3, step=False, t0=0.0, t1=t1 + 1.0,
                                       speed=spd, mocap=True)
    sl = bpy.data.objects["hero_sledge"]
    blk = swap_cargo(sledge_cargo(sl), face="-Y")       # the back face: the camera rides behind the sledge
    P.person(R.BODIES[2], "pour", tuple(front + d * 0.9 + side * 1.1), math.atan2(side.x, -side.y), seed=21, parent=g)
    P.person(R.BODIES[4], "point", tuple(c0 + front + side * 3.0 + d * 2.0), facing - 0.9, seed=31)
    D.A_HERO = (Vector((c0.x, c0.y)), Vector((d.x, d.y)))
    R.sky(115, 12)
    # aim 25 deg off the haul direction, toward the pyramid: the block's back face at 3/4, the crew ahead, the
    # half-built pyramid filling the background; then push in on the mark (the match cut into the quarry)
    p = (-c0).normalized()
    sgn = 1.0 if d.cross(p).z > 0 else -1.0
    aim = Matrix.Rotation(sgn * math.radians(25), 3, "Z") @ d
    aim2 = Matrix.Rotation(sgn * math.radians(12), 3, "Z") @ d

    def back(t):                                          # the centre of the marked face at time t
        return c0 + d * spd * t - d * (BLOCK[1] / 2) + Vector((0, 0, 0.26 + BLOCK[2] * 0.52))
    keys = [R.k8(t0, back(t0) - aim * 3.4 + Vector((0, 0, 0.45)), back(t0) + aim * 20 + Vector((0, 0, 2.2)), 26),
            R.k8(2.0, back(2.0) - aim * 2.6 + Vector((0, 0, 0.35)), back(2.0) + aim * 14 + Vector((0, 0, 1.4)), 30),
            R.k8(t1, back(t1) - aim2 * 1.45 + Vector((0, 0, 0.12)), back(t1) + Vector((0, 0, 0.02)), 40)]
    HERO.update(fstop=4.0, focus="mark")
    log(f"A: our block on the harbour road at {tuple(round(v, 1) for v in c0)}, heading {tuple(round(v, 2) for v in d)}")
    return keys, [(t0, 0.15)]


# ================================================================== Q: the Tura quarry (4-12 s)
Q_PIT = (-35.0, 35.0, -25.0, 25.0)        # the pit box (x0, x1, y0, y1); floor at Q_FLOOR, three benches
Q_FLOOR = -9.0
Q_RIVER = (-430.0, -255.0)                 # the Nile's banks (x), west of the quarry
Q_PLAIN = -25.0                            # the floodplain below the hills


def _q_base(x, y):
    """The Muqattam hills (0) dropping west to the floodplain (Q_PLAIN), the river bed lower still."""
    t = R_smooth((-x - 120.0) / 60.0)
    z = Q_PLAIN * t
    r = R_smooth((x - Q_RIVER[0]) / 8.0) * (1 - R_smooth((x - Q_RIVER[1]) / 8.0))
    return z - 2.2 * r


def R_smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _q_terrain():
    from worldkit import terrain
    import os
    T = terrain.Terrain(seed=31)
    T.base = _q_base
    T.keep_flat(-70, -38, -6, 6, falloff=6.0)                  # the ramp head and the stockpile on the rim
    T.quarry(*Q_PIT, depth=-Q_FLOOR, terraces=3, wall=5.0)
    T.quarry(60, 110, -70, -30, depth=6.0, terraces=2)         # older, abandoned cuttings
    T.quarry(-20, 40, 50, 95, depth=4.0, terraces=1)
    T.mounds((-90, -45, -60, 60), n=9)                         # spoil heaps of limestone chips
    T.mounds((45, 100, -20, 40), n=7)
    T.outcrops((80, 1200, -1500, 1500), n=60, height=(1.0, 6.0))
    T.roughness(0.35, 16.0, where=lambda x, y: x > -110)
    res = os.environ.get("PYRAMID_TEX_RES", "2k")
    try:
        mat = terrain.blend_material("quarry_blend", [
            dict(asset="sandy_gravel", tile=1.4, tint=(1.0, 0.93, 0.82), tint_mix=0.55, bright=1.25, sat=0.6, macro=True),
            dict(asset="rock_face_03", tile=5.0, tint=(1.0, 0.96, 0.90), tint_mix=0.55, bright=1.35, sat=0.45, mask=("slope", 0.85, 0.65), jitter=0.06),
            dict(asset="sandy_gravel", tile=1.4, tint=(0.58, 0.47, 0.33), tint_mix=0.75, bright=0.8, mask=("below", Q_PLAIN + 1.2, Q_PLAIN + 0.3), jitter=0.05),
        ], res=res)
        mats = [mat]
    except Exception as e:
        log(f"quarry blended material skipped ({type(e).__name__}: {e})")
        mats = [D.M_tura()]
    objs = T.build("quarry_ground", (-2600.0, 1500.0, -2000.0, 2000.0), cell=10.0, fine=(-75.0, 50.0, -40.0, 40.0),
                   fine_cell=0.5, materials=mats, classify=lambda x, y, z, n: 0)
    return T, objs


def _q_ramp():
    """The haul ramp out of the pit, west side: rubble between low walls, tafla surface (Q_FLOOR -> rim)."""
    x0, x1, w = -16.0, -46.0, 3.6
    bm = bmesh.new()
    prof = []
    for i in range(16):
        u = i / 15
        x = x0 + (x1 - x0) * u
        prof.append((x, Q_FLOOR + (0.0 - Q_FLOOR) * u))
    rows = []
    for x, z in prof:
        rows.append([bm.verts.new((x, -w - 1.6, Q_FLOOR - 0.5)), bm.verts.new((x, -w, z)), bm.verts.new((x, w, z)),
                     bm.verts.new((x, w + 1.6, Q_FLOOR - 0.5))])
    for ra, rb in zip(rows[:-1], rows[1:]):
        for k in range(3):
            bm.faces.new((ra[k], rb[k], rb[k + 1], ra[k + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    ob = S.mesh_obj("q_ramp", bm, D.M_tafla())
    ob["detailed"] = 1
    return ob


def seg_Q():
    t0, t1 = SPANS["Q"]
    R.look(exposure=0.2)
    T, _ = _q_terrain()
    HERO["terrain"] = T
    _q_ramp()
    rnd = random.Random(1404)
    top = Q_FLOOR + BLOCK[2]
    # the floor: a grid of blocks cut free on four sides, channels between them (masons work in the channels)
    gx = [-13.6 + i * 1.66 for i in range(16)]
    gy = [-6.1 + j * 1.36 for j in range(10)]
    n = 0
    for i, x in enumerate(gx):
        for j, y in enumerate(gy):
            if rnd.random() < 0.06:
                continue                                     # a few already gone
            D.block_obj(f"qgrid_{i}_{j}", x - 0.65, x + 0.65, y - 0.5, y + 0.5, Q_FLOOR, top + rnd.uniform(-0.04, 0.03), D.M_tura())
            n += 1
    # our block: freed, west of the grid, being levered up; the scribe has just painted the crew's name
    bx, by = -16.2, 0.4
    blk = hero_block(face="-Y", reveal=(t0 - 0.2, t0 + 1.7))
    blk.location = (bx, by, Q_FLOOR - 0.02)
    blk.rotation_euler = (math.radians(2.5), 0.0, math.radians(4.0))
    fy0 = by - BLOCK[1] / 2                                   # the marked (south) face
    agent("scribe", (bx - 0.75, fy0 - 0.9, Q_FLOOR), math.atan2(-0.75, 0.9), seed=5, fallbacks=("point", "talkA"))
    for k in range(3):                                       # the levering crew, on the far side: lever tips under its edge
        agent("pry", (bx - 0.5 + 0.5 * k, by + BLOCK[1] / 2 + 1.77, Q_FLOOR), math.pi, seed=40 + k,
              fallbacks=("lever", "pullheavy", "push"))
    # masons kneeling on the floor along the edges of the cut grid, chisels on the blocks' sides (~0.4 m up)
    ms = 0
    for i in range(0, len(gx), 2):
        for side, y_face in ((-1, gy[0] - 0.5), (1, gy[-1] + 0.5)):
            if rnd.random() < 0.6:
                # the chisel tip is ~0.63 m ahead and 0.30 m to his left: stand him off the face accordingly
                facing = 0.0 if side < 0 else math.pi                # facing the grid (+Y from the south side)
                fwd = Vector((-math.sin(facing), math.cos(facing), 0.0))
                left = Vector((-fwd.y, fwd.x, 0.0))
                tip = Vector((gx[i] + rnd.uniform(-0.3, 0.3), y_face, 0.0))
                p = tip - fwd * 0.63 - left * 0.30
                agent("mason", (p.x, p.y, Q_FLOOR), facing, seed=rnd.randrange(999), fallbacks=("mallet", "mallet2", "dig"))
                ms += 1
    # a sledge waits at the ramp foot; porters carry chips out in baskets; an overseer on the bench above
    g, front, d, side, facing = R.crew("q_haul", (-20.5, 0.4, Q_FLOOR), (-1.0, 0.0), n=6, seed=7, step=False)
    for k in range(10):
        u = rnd.uniform(0.05, 0.95)
        x = -16.0 + (-46.0 + 16.0) * u
        agent("carry_shoulder", (x, rnd.choice((-2.4, 2.4)), Q_FLOOR + (0 - Q_FLOOR) * u), math.pi / 2 if rnd.random() < 0.5 else -math.pi / 2,
              seed=rnd.randrange(999), fallbacks=("carry", "walk"))
    agent("overseer", (-6.0, -16.6, -6.0), 0.15, seed=9, fallbacks=("point",))
    agent("overseer", (12.0, 14.2, -3.0), math.pi + 0.3, seed=10, fallbacks=("point",))
    for k in range(8):                                       # water carriers and talkers on the benches
        x, y = rnd.uniform(-28, 28), rnd.choice((-17.5, 17.5))
        agent(rnd.choice(("walk", "carry", "talkA")), (x, y, -6.0), rnd.uniform(0, 6.28), seed=rnd.randrange(999))
    # tools and jars on the floor, a stockpile of freed blocks and sledges on the rim, camps up top
    floor_area = (-20.0, 14.5, -9.6, 9.6)
    avoid = lambda x, y: (-14.4 < x < 12.0 and -6.7 < y < 6.7) or (abs(x - bx) < 1.8 and abs(y - by) < 2.0) or abs(y) < 3.2 and x < -15  # noqa: E731
    pts = D.camp_points(floor_area, 70, rnd, z=Q_FLOOR, avoid=avoid)
    pts += D.features(floor_area, rnd, z=Q_FLOOR, heaps=4, jars_station=1, avoid=avoid)
    rim = (-75.0, -48.0, -22.0, 22.0)
    pts += D.camp_points(rim, 60, rnd, z=0.0, avoid=lambda x, y: abs(y) < 4.0)
    pts += D.features((-95.0, -50.0, -45.0, 45.0), rnd, z=0.0, shelters=4, heaps=3, jars_station=2, avoid=lambda x, y: abs(y) < 4.0)
    D.scatter_place("q_camp", D.VSETS["props"], pts, cell=1000)
    D.block_piles(14, (-70.0, -50.0, 6.0, 22.0), seed=33, white=True)
    for k in range(2):
        R.crew(f"q_out{k}", (-62.0 - 9 * k, -9.0 - 4 * k, 0.0), (-1.0, -0.1), n=6, seed=60 + k, step=False)
    # the river below: boats waiting for blocks (Merer's crews), palms and reeds on the bank, fields beyond
    before = _names()
    R.fields(-2600, Q_RIVER[0] - 15, -2600, 2600, seed=3)
    R.palms_along([(rnd.uniform(-250, -190), y) for y in range(-900, 900, 9)], seed=12, spacing_jitter=4)
    R.palms_along([(rnd.uniform(-520, -440), y) for y in range(-900, 900, 14)], seed=13, spacing_jitter=6)
    moved = _shift_new(before, Q_PLAIN)                      # on the floodplain
    before = _names()
    R.water("river", Q_RIVER[0], Q_RIVER[1], -2600, 2600)
    for i, (y, hd) in enumerate(((-30.0, 0.0), (25.0, math.pi), (90.0, 0.0), (-120.0, math.pi / 2), (160.0, 0.2))):
        R.boat(f"qboat{i}", (Q_RIVER[1] - 14 - 9 * (i % 2), y, 0.0), hd + math.pi / 2, L=rnd.uniform(16, 24), cargo=rnd.randint(3, 6),
               crew=4, seed=80 + i)
    moved += _shift_new(before, Q_PLAIN - 0.8)               # the water 0.4 m below the banks
    from worldkit import volumes
    for k, (x, y) in enumerate(((-6.0, -1.0), (4.0, 3.0), (-11.0, 4.0))):
        volumes.dust_plume(f"q_dust{k}", (x, y, top), radius=2.2, height=1.6, density=0.12)
    R.sky(110, 28, strength=0.16, key=6.5, colour=(1.0, 0.80, 0.58), mist=(80, 2600, 0.2, (0.95, 0.86, 0.74)))
    HERO.update(fstop=4.0, focus="mark", atmos_bounds=(Q_PIT[0], Q_PIT[1], Q_PIT[2], Q_PIT[3], Q_FLOOR, 6.0))
    # close on the mark as the last strokes go on (match cut from A), pull back over the cutters, crane up out
    # of the pit, ending on the river and the waiting boats
    zm = Q_FLOOR + BLOCK[2] * 0.52
    fy = by - BLOCK[1] / 2
    keys = [R.k8(t0, (bx + 0.22, fy - 1.42, zm + 0.10), (bx, fy, zm), 40),
            R.k8(5.5, (bx + 0.9, fy - 2.9, zm + 0.45), (bx, fy, zm + 0.05), 34),
            R.k8(7.5, (bx + 6.0, fy - 9.0, -5.0), (bx - 1.0, by + 2.0, Q_FLOOR + 0.8), 26),
            R.k8(9.6, (bx + 14.0, fy - 20.0, 5.0), (bx - 6.0, by + 2.0, -6.0), 24),
            R.k8(t1, (bx + 24.0, fy - 36.0, 26.0), (-300.0, 20.0, Q_PLAIN + 3.0), 26)]
    log(f"Q: {n} cut blocks, {ms} masons, valley objects lowered: {moved}")
    return keys, [(t0, 0.2)]


# ================================================================== B: the Nile (12-20 s)
def seg_B():
    t0, t1 = SPANS["B"]
    R.look(exposure=0.25)
    R.ground()
    R.water("river", -2000, 2000, -70, 90)
    R.fields(-2000, 2000, 90, 220)
    R.fields(-2000, 2000, -220, -70)
    R.palms_along([(x, 100 + (x * 7) % 25) for x in range(-400, 700, 9)] + [(x, -80 - (x * 5) % 20) for x in range(-400, 700, 12)],
                  seed=5, spacing_jitter=4)
    R.town(-120, 130, rows=2, cols=6, seed=9)
    v = 4.4                                                  # m/s under sail with the current
    # downstream (north) with the current: sail lowered, rowed; boats heading upstream sail on the north wind
    mb = R.boat("merer", (-20, 10, 0), 0.0, L=24, cargo=5, crew=7, seed=1, sail=False)
    R.obj_key(mb, "location", Vector((-20, 10, 0)), t0)
    R.obj_key(mb, "location", Vector((-20 + v * (t1 - t0), 10, 0)), t1)
    swap_cargo("merer_cargo1", toward=(0, -1, 0))           # our block, mark toward the camera (south)
    rnd = random.Random(1)
    for i, (x, y, hd, sp) in enumerate(((50, -35, 0.05, 3.0), (-60, 45, 0.0, 3.5), (110, 40, math.pi, 4.0), (-120, -25, 0.02, 2.5),
                                        (190, -40, math.pi, 3.0), (30, 60, math.pi, 3.2))):
        b = R.boat(f"nb{i}", (x, y, 0), hd, L=rnd.uniform(14, 20), cargo=rnd.randint(2, 5), crew=3, seed=10 + i,
                   sail=hd > 1.0)
        w = Vector((math.cos(hd), math.sin(hd), 0)) * sp
        R.obj_key(b, "location", Vector((x, y, 0)), t0)
        R.obj_key(b, "location", Vector((x, y, 0)) + w * (t1 - t0), t1)
    R.sky(165, 24, strength=0.16, key=6.0, colour=(1.0, 0.78, 0.55), mist=(60, 1800, 0.2, (0.9, 0.82, 0.72)))

    def bx(t):
        return -20 + v * (t - t0)
    keys = [R.k8(t0, (bx(t0) - 16, -26, 4.5), (bx(t0) + 6, 12, 6), 24),
            R.k8(16.0, (bx(16.0) - 10, -21, 4.0), (bx(16.0) + 3, 11, 5.2), 28),
            R.k8(t1, (bx(t1) + 6, -25, 7.0), (bx(t1) + 18, 13, 6), 24)]
    return keys, [(t0, 0.25)]


# ================================================================== C: the Khufu branch and the harbour (20-26 s)
def seg_C():
    t0, t1 = SPANS["C"]
    R.look(exposure=0.1)
    R.site(70, n_teams=4, ramp_teams=5, porters=40, town_on=True)
    hx, hy = R.HARBOUR
    rnd = random.Random(40)
    for i in range(8):                                       # boats queueing up the canal
        x = hx + 200 + i * 75
        b = R.boat(f"cboat{i}", (x, hy + rnd.uniform(-10, 10), 0), math.pi, L=16, crew=2, seed=40 + i)
        R.obj_key(b, "location", Vector((x, hy, 0)), t0)
        R.obj_key(b, "location", Vector((x - 25, hy, 0)), t1)               # ~4 m/s under oars
    R.scatter_people((hx - 40, hx + 5, hy - 70, hy + 70), 45, ("walk", "carry_head", "stand", "point"), seed=33)
    R.block_piles(25, (hx - 40, hx - 8, hy - 60, hy + 60), seed=34, white=True)
    # Merer's boat moored at the quay; our block is slid off the deck onto a sledge on the quay
    moor = R.boat("moored", (hx + 9.0, hy - 18.0, 0), math.pi / 2, L=22, cargo=4, crew=4, seed=2)
    bpy.context.view_layer.update()
    src = bpy.data.objects.get("moored_cargo1")
    p0 = src.matrix_world.translation.copy() if src else Vector((hx + 9.0, hy - 18.0, 1.4))
    if src:
        bpy.data.objects.remove(src, do_unlink=True)
    sq = D.sledge("quay_sledge", (hx - 3.0, hy - 18.0, 1.6), facing=math.pi / 2, block_mat=D.M_tura())
    cargo = sledge_cargo(sq)
    if cargo:
        bpy.data.objects.remove(cargo, do_unlink=True)
    p1 = Vector((hx - 3.0, hy - 18.0, 1.6 + 0.26))
    blk = hero_block(face="+X")                              # the face toward the canal and the drone
    blk.rotation_euler = (0, 0, math.pi / 2)
    tm = 23.6
    for t, p in ((t0, p0), (tm, p0), (tm + 0.6, p0.lerp(p1, 0.5) + Vector((0, 0, 0.7))), (tm + 1.3, p1), (t1, p1)):
        R.obj_key(blk, "location", Vector(p), t, "BEZIER")
    for k in range(3):                                       # lever tips under the sledge load's near edge
        agent("pry", (hx - 3.5 + 0.5 * k, hy - 18.0 - BLOCK[0] / 2 - 1.77, 1.6), 0.0, seed=70 + k,
              fallbacks=("lever", "pullheavy", "push"))
    R.sky(150, 48, strength=0.2, key=7.0, colour=(1.0, 0.92, 0.82), mist=(150, 3000, 0.15, (0.85, 0.82, 0.78)))
    # a low drone flight up the canal, over the queueing boats, ending on the quay with the pyramid beyond
    keys = [R.k8(t0, (hx + 470, hy + 30, 34), (hx + 80, hy + 5, 4), 26),
            R.k8(23.0, (hx + 270, hy + 32, 28), (hx + 10, hy - 6, 3), 26),
            R.k8(t1, (hx + 125, hy + 26, 22), (hx - 4, hy - 18, 2), 30)]
    HERO["moored"] = moor
    return keys, [(t0, 0.1)]


# ================================================================== D: the thud, then wet sand (26-37 s)
def seg_D():
    t0, t1 = SPANS["D"]
    R.look(exposure=0.05)
    R.ground()
    S.stepped_pyramid(S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.80, 0.55), tint_mix=0.6, bright=1.3),
                      height=75, cx=-240, cy=60)
    c0 = Vector((0, 0, 0))
    g, front, d, side, facing = R.crew("wet", tuple(c0), (-1, 0.12), n=6, seed=8, step=False, t0=t0 + 2.0, t1=t1, speed=0.45, mocap=True)
    blk = swap_cargo(sledge_cargo(bpy.data.objects["wet_sledge"]), toward=(0, -1, 0))
    if blk:                                                  # the block lands on the sledge with a dust burst
        z1 = blk.location.z
        R.obj_key(blk, "location", Vector((blk.location.x, blk.location.y, z1 + 1.4)), t0, "QUAD")
        R.obj_key(blk, "location", Vector((blk.location.x, blk.location.y, z1)), t0 + 0.45, "LINEAR")
        from worldkit import volumes
        burst = volumes.dust_plume("thud_dust", tuple(c0 + Vector((0, 0, 0.1))), radius=2.6, height=1.2, density=0.35)
        mt = burst.data.materials[0] if burst.data.materials else None
        node = next((n for n in mt.node_tree.nodes if n.get("worldkit_density_node")), None) if mt else None
        if node is not None:                                 # puffs out on impact, settles in ~2 s
            inp = node.inputs[1]
            full = inp.default_value
            for t, v in ((t0 + 0.40, 0.0), (t0 + 0.55, full), (t0 + 2.2, 0.0)):
                inp.default_value = v
                inp.keyframe_insert("default_value", frame=F(t))
    pr = P.person(R.BODIES[2], "pour", tuple(front + d * 0.9 + side * 1.1), math.atan2(side.x, -side.y), seed=21, parent=g)
    wet = S.pbr("wet_sand", "sandy_gravel", 1.6, tint=(0.62, 0.48, 0.32), tint_mix=0.8, bright=0.75, rough_add=-0.45)
    strip = R.box("wet_strip", -0.9, 0.9, 0, 1, 0.02, 0.03, wet)
    strip.rotation_euler = (0, 0, facing)
    strip.location = c0 + front + d * 0.6
    R.obj_key(strip, "scale", Vector((1, 0.2, 1)), t0 + 2.0)
    R.obj_key(strip, "scale", Vector((1, 0.45 * 9.0 + 2.5, 1)), t1)
    import kit
    stream = kit.rope("water", [(0, 0, 1.0), (0.1, 0, 0.6), (0.14, 0, 0.0)], radius=0.03)
    stream.data.materials.clear()
    stream.data.materials.append(R.mat("water_stream", (0.75, 0.85, 0.9), 0.05, trans=0.9, ior=1.33))
    hand = (P.joint(pr, "wristL") + P.joint(pr, "wristR")) / 2
    stream.parent = g
    stream.location = hand - side * 0.3 - Vector((0, 0, 0.1)) - c0
    stream.scale = (1, 1, (hand.z - 0.1))
    R.vis_key(stream, 0, False)
    R.vis_key(stream, t0 + 2.3, True)
    R.scatter_people((-60, 40, 15, 80), 20, ("walk", "carry_head", "stand"), seed=12)
    R.crew("bg1", (-40, 30, 0), (-1, 0.2), n=5, seed=13, step=False)
    R.sky(150, 58, strength=0.2, key=7.5, colour=(1.0, 0.93, 0.84), mist=(30, 900, 0.35, (0.95, 0.88, 0.78)))
    HERO.update(focus="mark")
    keys = [R.k8(t0, (-3.0, -6.0, 1.6), (0.2, 0.0, 0.8), 30),
            R.k8(t0 + 2.0, (-5.5, -7.5, 1.4), (-2.5, 0.0, 1.0), 26),
            R.k8(t0 + 8.0, (-9.0, -7.0, 1.6), (-5.5, 0.4, 1.0), 26),
            R.k8(t1 - 0.6, (-10.5, -6.6, 2.4), (-6.5, 0.6, 1.0), 26),
            R.k8(t1, (-10.2, -9.0, 5.0), (-6.8, 0.6, 0.9), 24)]       # the start of the pull back (continues in E)
    return keys, [(t0, 0.05)]


# ================================================================== E: x 2,300,000 (37-41 s)
def seg_E():
    t0, t1 = SPANS["E"]
    R.look(exposure=0.1)
    R.site(95, n_teams=24, ramp_teams=16, porters=110, seed=4)
    a, b = _hauler_road(95)
    d = (b - a).normalized()
    side = Vector((-d.y, d.x, 0.0))
    c0 = a.lerp(b, 0.42) + side * 5.0
    R.crew("ourE", tuple(c0), (d.x, d.y), n=7, seed=3, step=False, t0=t0, t1=t1, speed=0.35)
    swap_cargo(sledge_cargo(bpy.data.objects["ourE_sledge"]), toward=(side.x, side.y, 0))
    rnd = random.Random(95)
    for k in range(18):                                      # more teams on the plateau: hundreds of people hauling
        p = Vector((rnd.uniform(-160, 260), rnd.uniform(200, 460), 0.0))
        dd = (Vector((0.0, 300.0, 0.0)) - p).normalized()
        if (p - c0).length < 25:
            continue
        R.crew(f"etm{k}", tuple(p), (dd.x, dd.y), n=rnd.randint(5, 8), seed=rnd.randrange(999), step=False)
    R.sky(140, 40, strength=0.18, key=7.0, colour=(1.0, 0.85, 0.65))
    # one continuous pull back and up from our sledge: the camera accelerates away (speed ramp feel)
    tg = c0 + Vector((0, 0, 0.9))
    off = side * 1.0
    keys = [R.k8(t0, tuple(tg + off * 6.0 + d * 2.0 + Vector((0, 0, 1.6))), tuple(tg), 26),
            R.k8(t0 + 1.2, tuple(tg + off * 24.0 - d * 10.0 + Vector((0, 0, 12.0))), tuple(tg + d * 6.0), 24),
            R.k8(t0 + 2.4, tuple(tg + off * 70.0 - d * 60.0 + Vector((0, 0, 42.0))), tuple(tg.lerp(Vector((20, 260, 0)), 0.5)), 24),
            R.k8(t1, tuple(tg + off * 150.0 - d * 170.0 + Vector((0, 0, 100.0))), (0.0, 230.0, 10.0), 24)]
    return keys, [(t0, 0.1)]


# ================================================================== F: the timelapse (41-51 s)
F_SET = None                                               # where our block goes: the south face, near the top


def spot():
    """Our block's place in the casing (world point on the south face) and its height."""
    z = 123.5
    y = -G.HALF * (1 - z / G.HEIGHT)
    return Vector((3.0, y, z))


def seg_F():
    t0, t1 = SPANS["F"]
    tau = lambda t: t0 + (t - 36.0) * (t1 - t0) / 9.0       # noqa: E731   the v3 timings, stretched to 10 s
    R.look(exposure=0.1)
    H = 138.0
    cores = R.site(H, n_teams=10, ramp_teams=0, porters=60, chunks=24, seed=6)
    chunks = [o for o in cores if o.name.startswith("core")]
    ramp = bpy.data.objects.get("ramp")
    for k, o in enumerate(chunks):
        t_on = tau(36.3 + 7.5 * max(0, k - 7) / (len(chunks) - 8))
        R.vis_key(o, 0, k < 8)
        if k >= 8:
            R.vis_key(o, t_on, True)
    ra, rb = tau(36.0), tau(44.0)
    if ramp:
        R.obj_key(ramp, "scale", Vector((1, 1, 0.35)), ra)
        R.obj_key(ramp, "scale", Vector((1, 1, 1.0)), rb)
    s = lambda t: 0.35 + 0.65 * min(1.0, max(0.0, (t - ra) / (rb - ra)))    # noqa: E731   ramp height factor
    so = R.sun_key(90, 30, 7.0, (1.0, 0.82, 0.6))
    S.nishita_world(90, 30, strength=0.18)
    skyn = R.sc.world.node_tree.nodes["Sky Texture"]
    for i in range(0, 101):
        t = t0 + (t1 - t0) * i / 100
        ph = (t - t0) / 2.0 * 2 * math.pi - 1.25 * math.pi
        el = 31 + 27 * math.sin(ph)
        az = 90 + 180 * ((t - t0) / 2.0 % 1.0)
        so.rotation_quaternion = (-R.sun_dir(az, el)).to_track_quat("-Z", "Y")
        so.keyframe_insert("rotation_quaternion", frame=F(t))
        so.data.energy = 2.5 + 5.0 * math.sin(math.radians(el)) / 0.85
        so.data.color = (1.0, 0.62 + 0.3 * min(1, el / 40), 0.38 + 0.45 * min(1, el / 40))
        so.data.keyframe_insert("color", frame=F(t))
        so.data.keyframe_insert("energy", frame=F(t))
        skyn.sun_elevation = math.radians(el)
        skyn.sun_rotation = math.radians(az)
        skyn.keyframe_insert("sun_elevation", frame=F(t))
        skyn.keyframe_insert("sun_rotation", frame=F(t))
    S.mist_haze(start=40, depth=1500, amount=0.35, colour=(0.9, 0.8, 0.66))
    hx, hy = R.HARBOUR
    barge = R.boat("granite_barge", (hx + 900, hy, 0), math.pi, L=34, cargo=3, crew=6, seed=77, white=False)
    R.obj_key(barge, "location", Vector((hx + 900, hy, 0)), t0)
    R.obj_key(barge, "location", Vector((hx + 80, hy, 0)), t1)
    # our block: up the ramp's sledge lane, across the working platform, set into the south face near the top
    w_top = G.HALF * (1 - H / G.HEIGHT)
    y0, y1 = w_top + 2.2 * H + 40, w_top
    blk = hero_block(face="-Y")
    goal = spot() + Vector((0.0, 0.7, -BLOCK[2] / 2))
    t_up, t_across, t_set = t0 + 0.5, t0 + 5.8, t0 + 7.2
    pts = []
    for i in range(41):                                       # up the ramp until it meets the growing pyramid
        t = t_up + (t_across - t_up) * i / 40
        u = i / 40
        y = y0 - u * (y0 - y1)
        z = H * s(t) * (y0 - y) / (y0 - y1)
        top = H * s(t)
        y_face = G.HALF * (1 - min(z, top) / G.HEIGHT)
        if y < y_face:                                        # reached the platform edge
            y, z = y_face, top
        pts.append((t, Vector((0.0, y, z))))
    start = pts[-1][1]
    for i in range(1, 15):                                    # across the platform, then down into its course
        t = t_across + (t_set - t_across) * i / 14
        u = i / 14
        p = start.lerp(goal, u)
        p.z = max(goal.z, min(H * s(t), start.z + (goal.z - start.z) * u))
        pts.append((t, p))
    for t, p in pts:
        blk.location = p
        blk.keyframe_insert("location", frame=F(t))
    blk.location = goal
    blk.keyframe_insert("location", frame=F(t1))
    blk.location = pts[0][1]
    blk.keyframe_insert("location", frame=F(t0))
    # orbit from the east to the north-east: the ramp, its traffic and the south-east edge stay in view
    keys = []
    for i in range(7):
        t = t0 + (t1 - t0) * i / 6
        a = math.radians(-35 + 60 * i / 6)
        keys.append(R.k8(t, (330 * math.cos(a), 330 * math.sin(a), 128), (0, 20, 58), 26))
    HERO["track_radius"] = 1.2
    return keys, [(t0, 0.1)]


# ================================================================== G: the capstone (51-55.3 s)
def seg_G():
    t0, t1 = SPANS["G"]
    R.look(exposure=0.2)
    H = 136.0
    R.site(H, n_teams=10, ramp_teams=10, porters=70, seed=8)
    w = G.HALF * (1 - H / G.HEIGHT) - 1.2
    R.box("last_block", -1.0, 1.0, -0.8, 0.8, H, H + 1.1, R.M_block())
    rnd = random.Random(9)
    for i in range(14):
        a = i / 14 * 2 * math.pi + rnd.uniform(-0.1, 0.1)
        r = rnd.uniform(2.0, w - 0.6)
        P.person(rnd.choice(R.BODIES), rnd.choice(("cheer", "cheer", "point", "stand")), (r * math.cos(a), r * math.sin(a), H),
                 a + math.pi / 2 + rnd.uniform(-0.6, 0.6), seed=rnd.randrange(10 ** 6))
    R.sky(230, 18, strength=0.18, key=7.0, colour=(1.0, 0.72, 0.45), mist=(200, 9000, 0.22, (0.86, 0.80, 0.74)))
    keys = [R.k8(t0, (-11, -6, H + 2.5), (0, 0, H + 1.0), 20),
            R.k8(t0 + 2.2, (-10, -5, H + 5.5), (2, 0.5, H + 0.6), 20),
            R.k8(t1, (-9, -4.5, H + 10.5), (4, 1.0, H - 0.6), 20)]
    return keys, [(t0, 0.2)]


# ================================================================== H + I: then and now (54.7-72 s, one camera)
def hi_keys():
    """The white pyramid whole, then a push-in to our block's place (H), held through the wipe, then a pull back
    over today's ruin (I). Both shots render slices of this one path."""
    p = spot()
    return [R.k8(54.7, (470, -150, 26), (0, 0, 62), 28),
            R.k8(58.0, (300, -330, 40), (0, 0, 64), 28),
            R.k8(61.0, (42, -160, 108), (p.x, p.y, p.z - 2.5), 40),
            R.k8(64.0, (14, -68, 121), (p.x, p.y, p.z - 0.2), 60),
            R.k8(64.6, (13.8, -67.0, 121.1), (p.x, p.y, p.z - 0.2), 60),
            R.k8(68.0, (60, -170, 105), (0, -10, 110), 40),
            R.k8(72.0, (300, -420, 60), (0, 0, 60), 28)]


def seg_H():
    t0, t1 = SPANS["H"]
    R.look(exposure=-0.1)
    R.ground()
    R.white_pyramid()
    cw = S.pbr("causeway_stone", "white_sandstone_blocks_02", 3.0, tint=(1.0, 0.95, 0.86), tint_mix=0.3, bright=1.2)
    R.box("causeway", 118, 330, -4, 4, 0, 1.4, cw)
    R.fields(340, 2000, -2000, 2000)
    R.block_piles(40, (125, 240, -60, 60), seed=23, white=True)
    R.water("canal_h", 350, 900, -14, 14)
    R.palms_along([(x, y) for x in range(270, 440, 16) for y in range(-420, 440, 30) if abs(y) > 40], seed=21, spacing_jitter=9)
    rnd = random.Random(60)
    for i in range(5):
        b = R.boat(f"wboat{i}", (520 + i * 70, rnd.uniform(-6, 6), 0), math.pi, L=14, crew=2, seed=60 + i)
        R.obj_key(b, "location", Vector((520 + i * 70, 0, 0)), t0)
        R.obj_key(b, "location", Vector((520 + i * 70 - 30, 0, 0)), t1)
    R.scatter_people((380, 460, -60, 60), 20, ("walk", "stand", "carry_head"), seed=22)
    R.sky(200, 34, strength=0.2, key=8.0, colour=(1.0, 0.92, 0.82), mist=(200, 6000, 0.3, (0.88, 0.86, 0.82)))   # the south face lit
    HERO["point"] = spot()
    return hi_keys(), [(t0, -0.1)]


def seg_I():
    t0, t1 = SPANS["I"]
    k0 = hi_keys()[0]
    S.build_exterior(k0[1:4], k0[4:7], (115, 100, 20), lens=30, light="sunrise", people=False)
    from mathutils import Matrix as M_
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("Plane"):
            o.data.transform(M_.Scale(7, 4))
    fill = bpy.data.lights.new("sky_fill", "SUN")
    fill.energy, fill.color, fill.angle = 0.9, (0.72, 0.82, 1.0), math.radians(30)
    fill.use_shadow = False
    fo = bpy.data.objects.new("sky_fill", fill)
    fo.rotation_mode = "QUATERNION"
    fo.rotation_quaternion = (-R.sun_dir(340, 35)).to_track_quat("-Z", "Y")
    R.sc.collection.objects.link(fo)
    # today's visitors: specks at the foot of the pyramid
    rnd = random.Random(2026)
    for k in range(40):
        x, y = rnd.uniform(-160, 160), rnd.uniform(-175, -125)
        P.person(rnd.choice(R.BODIES), rnd.choice(("walk", "stand", "point")), (x, y, 0.0), rnd.uniform(0, 6.28), seed=rnd.randrange(10 ** 6))
    HERO["point"] = spot()
    return hi_keys(), [(t0, 0.15)]


SEGS = dict(A=seg_A, Q=seg_Q, B=seg_B, C=seg_C, D=seg_D, E=seg_E, F=seg_F, G=seg_G, H=seg_H, I=seg_I)


# ================================================================== wiring
def install(r):
    """Point build_reel_v2 at the new story: spans, shot functions, the reel length."""
    global R
    R = r
    R.SPANS = SPANS
    for k, fn in SEGS.items():
        setattr(R, f"seg_{k}", fn)
    HERO.clear()


def after_camera(seg):
    """Depth of field on the mark, and the screen tracks of our block (OUT/tracks.json, read by the overlay)."""
    sc = bpy.context.scene
    cam = sc.camera
    mk = HERO.get("mark")
    if HERO.get("focus") == "mark" and mk is not None and cam is not None:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_object = mk
        cam.data.dof.aperture_fstop = HERO.get("fstop", 5.6)
        log(f"{seg}: focus on the mark at f/{cam.data.dof.aperture_fstop}")
    try:
        from worldkit import track
        if HERO.get("block") is not None:
            track.add(sc, "block", HERO["block"], radius=HERO.get("track_radius"))
            ok, n = track.check_in_frame(sc, "block")
            log(f"{seg}: our block inside the safe frame on {ok}/{n} frames")
        if HERO.get("point") is not None:
            track.add(sc, "spot", tuple(HERO["point"]), radius=1.0)
            ok, n = track.check_in_frame(sc, "spot")
            log(f"{seg}: our block's place inside the safe frame on {ok}/{n} frames")
    except Exception as e:
        log(f"tracks skipped ({type(e).__name__}: {e})")
