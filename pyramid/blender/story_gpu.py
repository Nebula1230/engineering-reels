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
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import build_still as S
import detail_hq as D
import geometry as G
import people as P
from worldkit import hero
from worldkit.kits.egypt_ok import marks
from worldkit.kits.egypt_ok import detail as DT
from worldkit.kits.egypt_ok import stone as EKS
from worldkit.kits.egypt_ok import pyramid as PY
from worldkit.kits.egypt_ok import materials as EKM
from worldkit.kits.egypt_ok import hauling as EKH

R = None                                   # build_reel_v2, set by install()
FPS = 30
SPANS = dict(A=(0.0, 4.0), Q=(4.0, 12.0), B=(12.0, 20.0), C=(20.0, 26.0), D=(26.0, 37.0), E=(37.0, 41.0),
             F=(41.0, 51.0), G=(51.0, 55.3), H=(54.7, 64.5), I=(63.5, 69.0), J=(69.0, 72.0))
ORDER = "AQBCDEFGHIJ"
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
    return A.person(kind(k, *fallbacks), tuple(loc), facing, seed=seed, parent=parent,
                    ground=HERO.get("ground") if parent is None else None)


# ================================================================== our block (worldkit.hero + worldkit.decal)
def _stone(size, seed=2560, name="hero_block"):
    """Builder for our block: fine white Tura limestone, few chips (origin bottom centre)."""
    return EKS.hero_block(name, size, seed=seed)     # hero_material(): the same fine Tura in every shot, chiselled


def _mark(reveal=None):
    """The crew mark (worldkit.kits.egypt_ok.marks): red ochre, revealed stroke by stroke when reveal = (t0, t1)."""
    return dict(strokes=marks.crew_mark(), image_name="crew_mark", material_name="crew_mark_paint",
                colour=marks.OCHRE, reveal=reveal)


def _hero():
    if "hero" not in HERO:
        HERO["hero"] = hero.Hero("hero_block", size=BLOCK)     # one size in every shot (swap keeps it)
    return HERO["hero"]


def hero_block(name="hero_block", size=BLOCK, face="-Y", reveal=None, seed=2560):
    """Our block with the crew mark on `face`."""
    h = _hero()
    ob = h.make(lambda sz: _stone(sz, seed, name), size, face=face, mark=_mark(reveal), name=name)
    HERO.update(block=ob, mark=h.mark)
    return ob


def face_toward(parent_matrix, world_dir):
    return hero.face_toward(parent_matrix, world_dir)


def swap_cargo(old, face=None, toward=None, reveal=None):
    """Replace a cargo/sledge block (origin bottom centre) by our block: same place, parent and size."""
    h = _hero()
    ob = h.swap(old, lambda sz: _stone(sz), face=face, toward=toward, mark=_mark(reveal))
    if ob is not None:
        HERO.update(block=ob, mark=h.mark)
    if ob is not None and ob.parent is not None and ob.parent.get("wk_sledge"):
        EKH.lash(ob.parent, ob)                              # lashed to its sledge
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


def stream_teams(goal, sources, camera_path, prefix, spacing=16.0, avoid=None, seed=0, span=None, speed=0.35,
                 lod=(60.0, 220.0), lateral=3.0, stop=25.0):
    """Rope teams with sledges converging on `goal` along curved streams from `sources` (worldkit.crowdsim.streams:
    traffic, not a grid), each heading along its stream and walking (speed m/s over span s); near the camera path
    full agents with ropes hooked to the hands, further out a few shared agents per role (LOD). Returns the count."""
    from worldkit import crowdsim as CS
    from worldkit.kits.egypt_ok import _base as EKB, hauling as EKH
    units = CS.streams(goal, sources, spacing=spacing, lateral=lateral, stop=stop, seed=seed, avoid=avoid)
    for i, (x, y, h, k) in enumerate(units):
        d = min((math.hypot(x - cx, y - cy) for cx, cy in camera_path), default=1e9)
        tier = 0 if d <= lod[0] else (1 if d <= lod[1] else 2)
        kw = dict(speed=speed, t0=span[0], t1=span[1]) if span and speed else {}
        _a().rope_team((x, y, 0.0), CS.facing(h), n=6 if tier == 0 else 5, sledge=EKH.sledge, rope=EKB.rope,
                       pool=(None, 12, 6)[tier], hook=tier == 0, seed=seed * 1000 + i, name=f"{prefix}{i}", **kw)
    return len(units)


def ring(goal, radius, angles_deg):
    """Points on a circle around `goal` (stream sources)."""
    return [(goal[0] + radius * math.cos(math.radians(a)), goal[1] + radius * math.sin(math.radians(a)))
            for a in angles_deg]


def boxes_avoid(boxes, pad=2.0):
    """avoid(x, y) for footprints() boxes (kind, x0, x1, y0, y1)."""
    return lambda x, y: any(b[1] - pad < x < b[2] + pad and b[3] - pad < y < b[4] + pad for b in boxes)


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
    R.site(D.STAGES["journey"], n_teams=6, ramp_teams=7, porters=70)
    a, b = _hauler_road(D.STAGES["journey"])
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
    _a().person("stroll", tuple(c0 - side * 1.8 + d * 0.4), facing, seed=77, cast="gang_leader", speed=spd)  # the gang leader walks beside our sledge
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
    # an operated push-in: it eases onto the moving block (the sledge's speed, not a halt), passes the mark by 3 %
    # and settles back in the last 0.5 s; the lens breathes as the focus racks in to the mark
    from worldkit import camera as CAM
    vel = (d.x * spd, d.y * spd, 0.0) * 2 + (0.0,)
    keys = CAM.path(keys, ease={t1: vel}, settle=[(t1, 0.03, 0.5)], breathing=0.015)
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
        mats = [mat, DT.quarry_overlay(mat, in_place=False)]    # pick marks, channel cuts, tone bands: cut faces only
    except Exception as e:
        log(f"quarry blended material skipped ({type(e).__name__}: {e})")
        mats = [D.M_tura()]
    # the quarry overlay only inside the cuttings (preview: its grid repeated over the whole plateau)
    cuts = [(Q_PIT[0] - 4, Q_PIT[1] + 4, Q_PIT[2] - 4, Q_PIT[3] + 4), (56, 114, -74, -26), (-24, 44, 46, 99)]
    classify = (lambda x, y, z, n: 1 if any(a < x < b and c < y < d for a, b, c, d in cuts) else 0) if len(mats) > 1 \
        else (lambda x, y, z, n: 0)
    # the fine grid also covers the spoil mounds on both rims (preview: on the 10 m coarse grid they were smooth
    # untextured domes on the skyline of the crane-up)
    objs = T.build("quarry_ground", (-2600.0, 1500.0, -2000.0, 2000.0), cell=10.0, fine=(-100.0, 105.0, -65.0, 65.0),
                   fine_cell=0.5, materials=mats, classify=classify)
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
    bm.faces.new(rows[0])                                    # closed ends (preview: the open foot read as a black hole)
    bm.faces.new(rows[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    ob = S.mesh_obj("q_ramp", bm, EKM.M_rubble())           # packed limestone chips (preview: a mud patch)
    ob["detailed"] = 1
    return ob


def _q_galleries():
    """Tura's fine limestone was mined in tunnels: gallery mouths cut into the pit's north face, pillars left
    between them (dark recesses; the inside is never seen)."""
    dark = bpy.data.materials.get("gallery_dark") or bpy.data.materials.new("gallery_dark")
    dark.use_nodes = True
    dark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.012, 0.010, 0.008, 1)
    dark.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    bm = bmesh.new()
    for x0 in (-15.0, -9.0, -3.0, 3.0, 9.0):                 # 4 m openings, 2 m pillars
        S.add_box(bm, x0, x0 + 4.0, 9.6, 22.0, Q_FLOOR - 0.05, Q_FLOOR + 2.7)
    ob = S.mesh_obj("tura_galleries", bm, dark)
    ob["detailed"] = 1
    return ob


def seg_Q():
    t0, t1 = SPANS["Q"]
    R.look(exposure=0.2)
    T, _ = _q_terrain()
    HERO["terrain"] = T
    _q_ramp()
    _q_galleries()
    from worldkit import locomotion                          # people stand and walk on the pit, its ramp and benches
    HERO["ground"] = locomotion.ground_z([o for o in (bpy.data.objects.get(n) for n in
                                          ("q_ramp", "quarry_ground", "quarry_ground_fine")) if o is not None])
    DT.cut_face("q_wall_s", (-20.0, -10.4), (20.0, -10.4), Q_FLOOR, Q_FLOOR + 3.0, spacing=0.03, steps=2, seed=4)
    DT.cut_face("q_wall_e", (20.4, -10.0), (20.4, 10.0), Q_FLOOR, Q_FLOOR + 3.0, spacing=0.03, steps=2, seed=5)
    # chips: small (2-8 cm) and textured like the packed rubble (preview: 15 cm flat-white facets read as paper)
    DT.debris("q_chips", (-20, 20, -10, 10), n=1800, seed=5, z=Q_FLOOR, sizes=(0.2, 0.8), key="chips_rubble",
              material=EKM.M_rubble())
    rnd = random.Random(1404)
    top = Q_FLOOR + BLOCK[2]
    # the floor: a grid of blocks cut free on four sides, channels between them (masons work in the channels).
    # Hand-cut, not arrayed (preview: identical blocks, equal gaps, one heading read as copy-paste; worldqa clone_grid):
    # each block its own size, offset and heading, a few not yet cut to full depth. Own seed: rnd's stream stays.
    jr = random.Random(1405)
    gx = [-13.6 + i * 1.66 for i in range(16)]
    gy = [-6.1 + j * 1.36 for j in range(10)]
    n = 0
    for i, x in enumerate(gx):
        for j, y in enumerate(gy):
            if rnd.random() < 0.06:
                continue                                     # a few already gone
            hl, hd = 0.65 + jr.uniform(-0.05, 0.03), 0.5 + jr.uniform(-0.04, 0.03)
            cx, cy = x + jr.uniform(-0.09, 0.09), y + jr.uniform(-0.07, 0.07)
            z1 = top + rnd.uniform(-0.04, 0.03) - (jr.uniform(0.12, 0.3) if jr.random() < 0.12 else 0.0)
            b = D.block_obj(f"qgrid_{i}_{j}", cx - hl, cx + hl, cy - hd, cy + hd, Q_FLOOR, z1, D.M_tura())
            b.rotation_euler.z = math.radians(jr.uniform(-1.6, 1.6)) + (math.pi if jr.random() < 0.5 else 0.0)
            n += 1
    # our block: freed, west of the grid, being levered up; the scribe has just painted the crew's name
    bx, by = -16.2, 0.4
    blk = hero_block(face="-Y", reveal=(t0 - 0.2, t0 + 1.7))
    blk.location = (bx, by, Q_FLOOR - 0.02)
    blk.rotation_euler = (math.radians(2.5), 0.0, math.radians(4.0))
    fy0 = by - BLOCK[1] / 2                                   # the marked (south) face
    _a().person("scribe", (bx - 0.75, fy0 - 0.9, Q_FLOOR), math.atan2(-0.75, 0.9), seed=5, cast="gang_leader",
                ground=HERO.get("ground"))  # the gang leader paints the mark
    A_ = _a()                                                # the levering crew, on the far side: lever tips under its edge
    w = A_.AG.crew_spacing("pry", axis="side")              # side by side without touching (body width + elbow room)
    reach = -A_.AG.LIB["pry"][0].get("pry_tip", (0, -1.66, 0))[1] - 0.15
    for k in range(3):
        agent("pry", (bx - w + w * k, by + BLOCK[1] / 2 + reach, Q_FLOOR), math.pi, seed=40 + k,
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
    g, front, d, side, facing = R.crew("q_haul", (-20.5, 0.4, Q_FLOOR), (-1.0, 0.0), n=6, seed=7, step=False,
                                       ground=HERO.get("ground"))
    for k in range(10):
        u = rnd.uniform(0.05, 0.95)
        x = -16.0 + (-46.0 + 16.0) * u
        rnd.random()                                         # (kept: later seeds stay the same) porters walk OUT of the pit
        agent("carry_shoulder", (x, rnd.choice((-2.4, 2.4)), Q_FLOOR + (0 - Q_FLOOR) * u), math.pi / 2,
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
        R.crew(f"q_out{k}", (-62.0 - 9 * k, -9.0 - 4 * k, 0.0), (-1.0, -0.1), n=6, seed=60 + k, step=False,
               ground=HERO.get("ground"))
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
    # the pull back leans right, over the cutters (preview: the gang leader, 1 m left of the mark, slid into the left
    # edge at 4 m for 1.2 s, a half body and a white headcloth: crowd.frame_edge_people's rule). He now stays out of
    # frame until he is small (< 20 % of the frame) and enters whole; the mark rides the left third.
    keys = [R.k8(t0, (bx + 0.22, fy - 1.42, zm + 0.10), (bx, fy, zm), 40),
            R.k8(5.5, (bx + 0.9, fy - 2.9, zm + 0.45), (bx + 0.4, fy, zm + 0.05), 34),
            R.k8(7.5, (bx + 6.0, fy - 9.0, -5.0), (bx + 2.0, by + 2.0, Q_FLOOR + 0.8), 26),
            R.k8(9.6, (bx + 14.0, fy - 20.0, 5.0), (bx - 6.0, by + 2.0, -6.0), 24),
            R.k8(t1, (bx + 24.0, fy - 36.0, 26.0), (-300.0, 20.0, Q_PLAIN + 3.0), 26)]
    # operated: starts from rest on the mark (A ends settled on it) and eases out of the close-up; the crane keeps
    # moving into the cut to the river (a settle there would squeeze its last leg: 2x the speed); the lens
    # breathes as the focus leaves the mark
    from worldkit import camera as CAM
    keys = CAM.path(keys, ease=["start"], breathing=0.015)
    log(f"Q: {n} cut blocks, {ms} masons, valley objects lowered: {moved}")
    return keys, [(t0, 0.0)]                                # look pass: the pit read washed out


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
    # look pass: from 36 m the boat was a sliver over a sea of grey water. Ride alongside at ~12 m, low, on our
    # block (cargo1, ~3.6 m aft of the boat's centre, mark facing south), then drift ahead to the bow and the river
    # preview: at 2.6-4.2 m the camera sat below the deck and the hull side filled a third of the frame. Above the
    # gunwale (7-8 m), looking down onto the deck: the block, its mark and the crew read; the hull stays low
    # audit: the block was 15 % of the width among look-alikes: closer (about 10 m) and longer, it fills a quarter
    keys = [R.k8(t0, (bx(t0) - 6.5, 1.0, 6.4), (bx(t0) - 3.6, 10, 2.4), 32),
            R.k8(16.0, (bx(16.0) - 4.0, 1.5, 6.0), (bx(16.0) - 3.6, 10, 2.3), 34),
            R.k8(t1, (bx(t1) + 2, -1.0, 7.0), (bx(t1) + 8, 12, 2.6), 28)]
    return keys, [(t0, 0.25)]


# ================================================================== C: the Khufu branch and the harbour (20-26 s)
def seg_C():
    t0, t1 = SPANS["C"]
    R.look(exposure=0.1)
    R.site(D.STAGES["journey"], n_teams=4, ramp_teams=5, porters=40, town_on=True)
    hx, hy = R.HARBOUR
    rnd = random.Random(40)
    for i in range(8):                                       # boats queueing up the canal
        x = hx + 200 + i * 75
        b = R.boat(f"cboat{i}", (x, hy + rnd.uniform(-10, 10), 0), math.pi, L=16, crew=2, seed=40 + i)
        R.obj_key(b, "location", Vector((x, hy, 0)), t0)
        R.obj_key(b, "location", Vector((x - 25, hy, 0)), t1)               # ~4 m/s under oars
    R.scatter_people((hx - 40, hx + 5, hy - 70, hy + 70), 45, ("walk", "carry_head", "stand", "point"), seed=33)
    R.block_piles(25, (hx - 40, hx - 8, hy - 60, hy + 60), seed=34, white=True)
    for k, (kd, dx, dy, f) in enumerate((("carry_w", -12, -34, 1.571), ("carry_w", -18, -6, 1.571), ("carry_w", -9, 30, 1.571),
                                         ("carry_w", -25, 12, -1.571), ("child_walk", -15, -28, 1.571),
                                         ("child_carry", -22, 4, 0.0), ("elder_sit", -7, -40, -1.571))):
        _a().person(kd, (hx + dx, hy + dy, 0.0), f, seed=400 + k)          # families on the land behind the quay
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
    w = _a().AG.crew_spacing("pry", axis="side")
    for k in range(3):                                       # lever tips under the sledge load's near edge
        agent("pry", (hx - 3.5 + w * k, hy - 18.0 - BLOCK[0] / 2 - 1.77, 1.6), 0.0, seed=70 + k,
              fallbacks=("lever", "pullheavy", "push"))
    # the harbour at work (preview: an empty quay): sledge teams leave the quay for the road up to the plateau,
    # porters unload the moored boats (everything here sits on the floodplain: reel_gpu lowers it there)
    eyes = [(t0, (hx + 470, hy + 30, 34)), (23.0, (hx + 270, hy + 32, 28)), (t1, (hx + 125, hy + 26, 22))]
    cam_xy = [(e[0], e[1]) for _, e in eyes]
    nq = stream_teams((hx - 34.0, hy + 10.0), [(hx - 8.0, hy - 62.0), (hx - 8.0, hy + 62.0), (hx - 8.0, hy - 22.0)],
                      cam_xy, "cteam", spacing=10.0, lateral=1.5, stop=6.0, seed=41, span=(t0, t1))
    fs = _a().crowd_field((hx - 36.0, hx - 6.0, hy - 68.0, hy + 68.0), 0.02,
                          {kind("carry_shoulder", "carry", "walk"): 2.0, kind("walk"): 1.0, kind("talkA", "walk"): 0.5},
                          camera=cam_xy, lod=((140.0, None), (300.0, 6), (1e9, 2)), seed=42, frames=(F(t0), F(t1)),
                          avoid=_a().footprints(("cteam", "quay_sledge", "pile")))
    import geometry as G_
    yC = G_.HALF * (1 - 70 / G_.HEIGHT) + 2.2 * 70 + 40
    busyC = [("monument",) + tuple(b) for b in D.FOOTPRINTS] + _a().footprints(("ramp", "team", "queue", "house"))
    avC = boxes_avoid(busyC, pad=3.0)
    nC = stream_teams((0.0, yC), ring((0.0, yC), 240.0, (-20, 5, 30, 60, 90, 120, 150, 175)), cam_xy, "csite",
                      spacing=14.0, seed=43, span=(t0, t1),
                      avoid=lambda x, y: avC(x, y) or (abs(x) < G_.HALF + 10 and abs(y) < G_.HALF + 10) or x > 240)
    log(f"C: {nq} sledge teams leaving the quay, porters {fs}, {nC} teams converging on the pyramid's ramp")
    R.sky(150, 48, strength=0.2, key=7.0, colour=(1.0, 0.92, 0.82), mist=(150, 3000, 0.15, (0.85, 0.82, 0.78)))
    # a low drone flight up the canal, over the queueing boats, ending on the quay with the pyramid beyond. Each key
    # is aimed (worldkit.camera.fit) so the quay and the whole pyramid (base corners and top) stay in frame
    # (preview: the pyramid was cut by the left edge in every frame)
    from worldkit import camera as CAM
    import geometry as G
    top = 70.0
    w_top = G.HALF * (1 - top / G.HEIGHT)
    pyr = [(sx * G.HALF, sy * G.HALF, 0.0) for sx in (-1, 1) for sy in (-1, 1)] + \
          [(sx * w_top, sy * w_top, top) for sx in (-1, 1) for sy in (-1, 1)]
    quay = [(hx - 4.0, hy - 18.0, -28.0), (hx - 4.0, hy + 40.0, -28.0)]
    keys = []
    for (t, e), lens_max in zip(eyes, (30.0, 30.0, 32.0)):
        # the horizon on the upper third (sceneqa: it split the frame in half): the canal and its boats fill the
        # lower two thirds, the plateau and the pyramid rise above the line
        tgt, lens, ok = CAM.fit(e, pyr + quay, margin=0.06, lens_range=(18.0, lens_max), horizon=2 / 3)
        keys.append(R.k8(t, e, tgt, lens))
        log(f"C: key {t:.1f} s lens {lens:.1f} mm, pyramid + quay {'fit' if ok else 'do NOT fit'}")
    HERO["moored"] = moor
    return keys, [(t0, 0.1)]


# ================================================================== D: the thud, then wet sand (26-37 s)
def seg_D():
    t0, t1 = SPANS["D"]
    R.look(exposure=0.05)
    R.ground()
    D.khufu(D.STAGES["journey"], at=(-240.0, 60.0, 0.0))              # the one pyramid, journey stage, with its ramp
    c0 = Vector((0, 0, 0))
    g, front, d, side, facing = R.crew("wet", tuple(c0), (-1, 0.12), n=6, seed=8, step=False, t0=t0 + 2.0, t1=t1, speed=0.45, mocap=True)
    blk = swap_cargo(sledge_cargo(bpy.data.objects["wet_sledge"]), toward=(0, -1, 0))
    if blk:                                                  # the sledge jolts into motion: a dust burst at the runners
        # (preview: a block dropped 1.4 m onto the sledge read as a block floating in the sky, and no crew drops a
        # 2.5 t block: it is already lashed on when the shot opens)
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
    # the gang leader directs the pourer from the far side of the crew (preview: on the camera side he hid the mark)
    _a().person("overseer", tuple(c0 + front + d * 3.2 - side * 2.6), math.atan2(-side.x, side.y), seed=78, cast="gang_leader",
                look_at=tuple(c0 + front + d * 0.5 - side * 0.75 + Vector((0, 0, 1.4))))
    # the water pourer (preview audit DEFG-03: the old still-era "pour" template rendered as a lump on the nose, and
    # nobody was seen pouring): a library agent walking with the sledge just ahead of its nose, on the far side (the
    # camera looks down past him at the block's marked face), his inner (left) hand tipping a clay jar forward; the
    # water lands in front of the far runner from the moment the "wetsand" line starts (worldkit.actions.pour), and
    # the wet strip grows from there as the sledge follows. sceneqa actor_unseen checks he is seen while he pours
    from worldkit import actions
    from worldkit.kits.egypt_ok import costume as EKC
    t_pour = actions.cue(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reel.json"), "wetsand")
    sl = bpy.data.objects["wet_sledge"]
    gauge = dict(sl.get("wk_sledge", {})).get("gauge", 0.42)
    nose = Vector((front.x, front.y, 0.0))
    pr = _a().person("stroll", tuple(nose + d * 0.5 - side * 0.75), facing, seed=21, parent=g, speed=0.45, travel=False)
    actions.pour(pr, tuple(nose + d * 0.85 - side * gauge), t_pour, t1, fps=FPS, hand="Left", vessel=EKC.prop_mesh("jar"),
                 scale=1.25, wet=EKM.wet_sand(bpy.data.materials.get("plateau")), wet_width=1.8,
                 wet_offset=tuple(side * gauge), wet_back=0.4, wet_name="wet_strip", name="pourer")
    R.scatter_people((-60, 40, 15, 80), 20, ("walk", "carry_head", "stand"), seed=12)
    R.crew("bg1", (-40, 30, 0), (-1, 0.2), n=5, seed=13, step=False)
    R.sky(150, 58, strength=0.2, key=7.5, colour=(1.0, 0.93, 0.84), mist=(30, 900, 0.35, (0.95, 0.88, 0.78)))
    HERO.update(focus="mark")
    keys = [R.k8(t0, (-3.0, -6.0, 1.6), (0.2, 0.0, 0.8), 30),
            R.k8(t0 + 2.0, (-5.5, -7.5, 1.4), (-2.5, 0.0, 1.0), 26),
            R.k8(t0 + 8.0, (-9.0, -7.0, 1.6), (-5.5, 0.4, 1.0), 26),
            R.k8(t1 - 0.6, (-10.5, -6.6, 2.4), (-6.5, 0.6, 1.0), 26),
            R.k8(t1, (-10.2, -9.0, 5.0), (-6.8, 0.6, 0.9), 24)]       # the start of the pull back (continues in E)
    # the operator keeps the moving block in frame (preview: it slid out of the right edge by the end)
    from worldkit import camera as CAM
    # the horizon on the upper third (sceneqa: at eye height it split the frame in half): the camera rises to
    # 2.2-2.9 m on the same aim, looking down on the crew, the wet strip and the runners; the pyramid on the line
    keys = CAM.on_horizon(keys, 2 / 3, move="eye", times=[k[0] for k in keys[:-1]])
    if HERO.get("block") is not None:
        keys = CAM.follow(HERO["block"], (t0, t1), fps=FPS, eye=keys, screen=(0.5, 0.5), deadzone=(0.22, 0.18),
                          stiffness=3.0)
    return keys, [(t0, 0.05)]


# ================================================================== E: x 2,300,000 (37-41 s)
def seg_E():
    t0, t1 = SPANS["E"]
    R.look(exposure=0.1)
    R.site(D.STAGES["journey"], n_teams=24, ramp_teams=16, porters=110, seed=4)
    a, b = _hauler_road(D.STAGES["journey"])
    d = (b - a).normalized()
    side = Vector((-d.y, d.x, 0.0))
    c0 = a.lerp(b, 0.42) + side * 5.0
    R.crew("ourE", tuple(c0), (d.x, d.y), n=7, seed=3, step=False, t0=t0, t1=t1, speed=0.35, mocap=True)
    swap_cargo(sledge_cargo(bpy.data.objects["ourE_sledge"]),          # the mark toward the pull-back camera
               toward=tuple(Matrix.Rotation(math.radians(25), 3, "Z") @ Vector((c0.x, c0.y, 0.0)).normalized()))
    rnd = random.Random(95)
    for k in range(18):                                      # more teams on the plateau: hundreds of people hauling
        p = Vector((rnd.uniform(-160, 260), rnd.uniform(200, 460), 0.0))
        dd = (Vector((0.0, 300.0, 0.0)) - p).normalized()
        if (p - c0).length < 25:
            continue
        R.crew(f"etm{k}", tuple(p), (dd.x, dd.y), n=rnd.randint(5, 8), seed=rnd.randrange(999), step=False)
    rf = random.Random(96)                                   # the workers' town: families at the lane crossings
    fam = ("bake", "carry_w", "child_walk", "elder_sit", "child_carry", "elder_walk")
    walls = _a().footprints(("house", "bakery", "gallery"))   # nobody stands or walks in a house or a yard
    for r in range(6):
        for c in (0, 2, 4, 6):
            kd = fam[(r + c // 2) % 6]
            x, y = 150 + 11 * c + 5.5 + rf.uniform(-1, 1), -260 + 11 * r + 5.5 + rf.uniform(-0.8, 0.8)
            walk = kd in ("carry_w", "child_walk", "child_carry", "elder_walk")
            f = rf.choice((math.pi / 2, -math.pi / 2)) if walk else rf.choice((0.0, math.pi))
            x, y = _a().free_spot((x, y), walls, path=(-math.sin(f) * 5.0, math.cos(f) * 5.0) if walk else None)
            _a().person(kd, (x, y, 0.0), f, seed=960 + 8 * r + c, frames=(F(t0), F(t1)))
    # hundreds of sledges converging on the ramp foot along streams from the quarries, the harbour road and the
    # plateau (worldkit.crowdsim.streams; preview: a crowd_field grid of identical formations all facing one way
    # read as a parade ground). Near the camera path full agents and hooked ropes, further out shared agents (LOD)
    goal = (0.0, 300.0)
    away = Matrix.Rotation(math.radians(25), 3, "Z") @ Vector((c0.x, c0.y, 0.0)).normalized()
    path = [(c0.x + away.x * r, c0.y + away.y * r) for r in (0.0, 22.0, 80.0, 210.0)]
    busy = walls + [("monument",) + tuple(b) for b in D.FOOTPRINTS] + _a().footprints(("etm", "ourE", "ramp", "team"))
    av = boxes_avoid(busy, pad=3.0)
    avoid = lambda x, y: av(x, y) or (abs(x) < G.HALF + 12 and abs(y) < G.HALF + 12) or (x - c0.x) ** 2 + (y - c0.y) ** 2 < 30 ** 2  # noqa: E731
    srcs = ring(goal, 330.0, (-10, 12, 30, 48, 66, 84, 102, 120, 138, 156, 174, 192)) + [(a.x, a.y)]
    ns = stream_teams(goal, srcs, path, "field", spacing=15.0, avoid=avoid, seed=97, span=(t0, t1))
    log(f"E: {ns} sledge teams on {len(srcs)} converging streams")
    R.sky(140, 40, strength=0.18, key=7.0, colour=(1.0, 0.85, 0.65))
    # one continuous pull back and up from our sledge, accelerating away (speed ramp feel), on the line pyramid ->
    # block, swung 25 deg north: our block stays on the lower-left third with the teams around it, the ramp and
    # the pyramid rise behind it on the diagonal (the overlay ring stays inside the safe frame)
    from worldkit import camera as CAM
    tg = c0 + Vector((0, 0, 0.9))
    away = Matrix.Rotation(math.radians(25), 3, "Z") @ Vector((c0.x, c0.y, 0.0)).normalized()
    mid = Vector((0.0, 0.0, 40.0))                           # the pyramid's body: the aim drifts toward it
    # the shot opens on our crew hauling (preview: the ropes ran out of frame to nobody): the first aim sits
    # between the block and the middle of the crew ahead of it
    crew_mid = c0 + d * 4.5 + Vector((0, 0, 0.9))
    keys = [R.k8(t, tuple(tg + away * r + Vector((0, 0, z - tg.z))), tuple((tg.lerp(crew_mid, 0.5) if w == 0.0 else tg).lerp(mid, w)), lens)
            for t, r, z, w, lens in ((t0, 5.0, 1.8, 0.0, 26), (t0 + 1.2, 22.0, 11.0, 0.06, 24),
                                     (t0 + 2.4, 80.0, 40.0, 0.22, 24), (t1, 210.0, 100.0, 0.4, 24))]
    # the operator keeps our block in the safe zone (the designed move already does: no correction then)
    keys = CAM.follow(HERO.get("block") or tuple(tg), (t0, t1), fps=FPS, eye=keys, screen=(0.5, 0.47),
                      deadzone=(0.3, 0.25), stiffness=3.0)
    return keys, [(t0, 0.1)]


# ================================================================== F: the timelapse (41-51 s)
F_SET = None                                               # where our block goes: the south face, near the top
# HOOK for the hero-block placement in the casing (H singles out our block): set HERO_SPOT = (x, y, z), the centre of
# our block's outer face in the casing, and every shot that tracks the place (F's goal, H's push-in and ring, I)
# uses it; None keeps the default place on the south face near the top
HERO_SPOT = None                                           # set from the pyramid builder's slot below


def spot():
    """Our block's place in the casing (world point on the south face) and its height (HERO_SPOT when set)."""
    if HERO_SPOT is not None:
        return Vector(HERO_SPOT)
    (x, _, z0), _ = PY.slot_place(D.KHUFU, D.HERO_SLOT)     # the centre of our block's outer face, on the casing plane
    zc = z0 + BLOCK[2] / 2
    return Vector((x, -G.HALF * (1 - zc / G.HEIGHT), zc))
    z = 123.5
    y = -G.HALF * (1 - z / G.HEIGHT)
    return Vector((3.0, y, z))


def F_ORBIT(u):
    """F's orbit angle (deg from +X) at u in 0..1: north-north-west round the west to the south-west."""
    return 120.0 + 100.0 * u


def yF_foot(H=138.0):
    """The ramp foot of the F site (build_reel_v2.site(H)): y of the work zone's start."""
    w_top = G.HALF * (1 - H / G.HEIGHT)
    return w_top + 2.2 * H + 40


def seg_F():
    t0, t1 = SPANS["F"]
    tau = lambda t: t0 + (t - 36.0) * (t1 - t0) / 9.0       # noqa: E731   the v3 timings, stretched to 10 s
    R.look(exposure=0.1)
    H = D.STAGES["summit"]
    cores = R.site(H, n_teams=10, ramp_teams=0, porters=60, chunks=24, seed=6)
    chunks = [o for o in cores if o.name.startswith("core")]
    ramp = bpy.data.objects.get("ramp")
    late = [o for o in chunks if o["z_top"] > D.STAGES["journey"] + 0.01]   # F starts where E left it
    for o in chunks:
        R.vis_key(o, 0, o not in late)
    for k, o in enumerate(late):
        R.vis_key(o, tau(36.3 + 7.5 * k / max(1, len(late) - 1)), True)
    s0 = D.STAGES["journey"] / H                            # the ramp's height factor at the start
    ra, rb = tau(36.0), tau(44.0)
    if ramp:
        R.obj_key(ramp, "scale", Vector((1, 1, s0)), ra)
        R.obj_key(ramp, "scale", Vector((1, 1, 1.0)), rb)
    s = lambda t: s0 + (1 - s0) * min(1.0, max(0.0, (t - ra) / (rb - ra)))    # noqa: E731   ramp height factor
    so = R.sun_key(170, 52, 7.0, (1.0, 0.82, 0.6))
    S.nishita_world(170, 52, strength=0.18)
    skyn = R.sc.world.node_tree.nodes["Sky Texture"]
    # one day, midday to dusk, monotonic and eased (preview: a 2 s day/night loop strobed noon/dusk); the sun goes
    # down behind the camera (it looks east from the west side): the faces and the work stay front-lit
    from worldkit import sky as SKY
    SKY.timelapse(R.sc, (t0, t1), start=(170.0, 52.0), end=(262.0, 6.0), fps=FPS, sun=so, sky_node=skyn, high=7.5)
    S.mist_haze(start=40, depth=1500, amount=0.35, colour=(0.9, 0.8, 0.66))
    hx, hy = R.HARBOUR
    barge = R.boat("granite_barge", (hx + 900, hy, 0), math.pi, L=34, cargo=3, crew=6, seed=77, white=False)
    R.obj_key(barge, "location", Vector((hx + 900, hy, 0)), t0)
    R.obj_key(barge, "location", Vector((hx + 80, hy, 0)), t1)
    # our block: up the ramp's sledge lane, across the working platform, set into the south face near the top
    w_top = G.HALF * (1 - H / G.HEIGHT)
    y0, y1 = w_top + 2.2 * H + 40, w_top

    def _rcrew(name, root, n, seed):
        r = random.Random(seed)
        return [agent("haul", (sd * 0.6, 2.6 + i * 1.0, 0.0), 0.0, seed=r.randrange(999), parent=root,
                      fallbacks=("pullheavy", "walk")) for sd in (-1, 1) for i in range(n // 2)]
    for k, x in enumerate((-3.2, 3.2)):                     # sledge traffic up the ramp, clear of our block's lane
        DT.ramp_traffic(f"ramp_traffic{k}", [(x, y0 - 6, 0), (x, y1 + 8, 0)], n=4, seed=60 + k, crew=_rcrew, crew_n=6,
                        z_at=lambda xx, yy, f: H * s(f / FPS) * (y0 - yy) / (y0 - y1), frames=(F(t0), F(t1)), travel=40.0)
    # the work the timelapse compresses (preview: an empty pyramid in an empty desert): sledge teams converging on
    # the ramp foot along streams, porters and crews in a belt along the north and east feet of the pyramid
    fpath = [(440 * math.cos(math.radians(F_ORBIT(u))), 170 * (1 - u) + 440 * math.sin(math.radians(F_ORBIT(u))))
             for u in (0.0, 0.5, 1.0)]
    busyF = [("monument",) + tuple(b) for b in D.FOOTPRINTS] + _a().footprints(("ramp", "team", "queue", "house"))
    avF = boxes_avoid(busyF, pad=3.0)
    nsF = stream_teams((0.0, yF_foot()), ring((0.0, yF_foot()), 260.0, (15, 40, 65, 90, 115, 140, 165)), fpath, "fteam",
                       spacing=14.0, avoid=lambda x, y: avF(x, y) or (abs(x) < G.HALF + 10 and abs(y) < G.HALF + 10),
                       seed=61, span=(t0, t1))
    belt = {kind("carry_shoulder", "carry", "walk"): 2.0, kind("walk"): 1.5, kind("haul", "pullheavy", "walk"): 1.0,
            kind("talkA", "walk"): 0.5}
    fsF = [_a().crowd_field(area, 0.012, belt, camera=fpath, lod=((60.0, None), (220.0, 6), (1e9, 2)), seed=62 + i,
                            frames=(F(t0), F(t1)), avoid=busyF + [("ramp", -16.0, 16.0, 0.0, yF_foot())])
           for i, area in enumerate(((-140.0, 140.0, G.HALF + 6, G.HALF + 40), (-G.HALF - 40, -G.HALF - 6, -140.0, 140.0)))]
    log(f"F: {nsF} sledge teams converging on the ramp, belt {fsF}")
    blk = hero_block(face="-Y")
    goal = Vector(PY.slot_place(D.KHUFU, D.HERO_SLOT)[0])     # its place in the casing (left empty by the builder)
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
    # a spiral over the ramp traffic: from the north-north-west (the ramp, its sledges and the pyramid in one line)
    # round the west to the south-west, where our block's place on the south face near the top is in view, the
    # valley, the harbour and the Nile behind (preview: the orbit from the east faced the empty western desert); the
    # orbit's centre slides from the ramp to the pyramid, the aim leans toward our block, and the operator keeps
    # it inside the safe frame (the overlay ring)
    from worldkit import camera as CAM
    mid = Vector((0.0, 0.0, 40.0))
    keys = []
    for i in range(9):
        u = i / 8
        t = t0 + (t1 - t0) * u
        a = math.radians(F_ORBIT(u))
        r = 440 - 90 * u
        eye = Vector((r * math.cos(a), 170.0 * (1 - u) + r * math.sin(a), 170 - 35 * u))
        keys.append(R.k8(t, tuple(eye), tuple(mid.lerp(Vector(CAM.subject_at(blk, t, FPS)), 0.5 - 0.05 * u)), 26))
    keys = CAM.follow(blk, (t0, t1), fps=FPS, eye=keys, screen=(0.5, 0.47), deadzone=(0.3, 0.25), stiffness=2.5)
    HERO["track_radius"] = 1.2
    return keys, [(t0, 0.1)]


# ================================================================== G: the capstone (51-55.3 s)
def seg_G():
    t0, t1 = SPANS["G"]
    R.look(exposure=0.2)
    H = D.STAGES["summit"]
    R.site(H, n_teams=10, ramp_teams=10, porters=70, seed=8)
    w = G.HALF * (1 - H / G.HEIGHT) - 1.2
    R.box("last_block", -1.0, 1.0, -0.8, 0.8, H, H + 1.1, R.M_block())
    blk = hero_block(face="-Y")                              # our block, set in the top course: its mark faces south
    loc, rz = PY.slot_place(D.KHUFU, D.HERO_SLOT)
    blk.location, blk.rotation_euler = loc, (0.0, 0.0, rz)
    blk["wk_set_in"] = "-Y"                                  # laid in its course (sceneqa: not a standing prop)
    rnd = random.Random(9)
    for i in range(14):
        a = i / 14 * 2 * math.pi + rnd.uniform(-0.1, 0.1)
        r = rnd.uniform(2.0, w - 0.6)
        P.person(rnd.choice(R.BODIES), rnd.choice(("cheer", "cheer", "point", "stand")), (r * math.cos(a), r * math.sin(a), H),
                 a + math.pi / 2 + rnd.uniform(-0.6, 0.6), seed=rnd.randrange(10 ** 6))
    _a().person("cheer", (2.4, -1.4, H), math.atan2(8.4, -14.1) + 0.7, seed=79, cast="gang_leader",
                look_at=(-6.0, -15.5, H + 3.0))  # the gang leader cheers, head turned to the camera
    R.sky(230, 18, strength=0.18, key=7.0, colour=(1.0, 0.72, 0.45), mist=(200, 9000, 0.22, (0.86, 0.80, 0.74)))
    # from the south-south-west, above the south face: our block (its mark) in the lower third, the cheering
    # crew on the summit behind it, the valley to the north-east
    keys = [R.k8(t0, (-6.0, -15.5, H + 2.6), (2.5, -5.0, H + 0.4), 22),
            R.k8(t0 + 2.2, (-5.0, -14.5, H + 5.0), (3.0, -3.5, H + 0.6), 22),
            R.k8(t1, (-4.0, -13.5, H + 9.5), (4.0, -1.5, H - 0.4), 22)]
    return keys, [(t0, 0.2)]


# ================================================================== H + I: then and now (54.7-72 s, one camera)
def hi_keys():
    """The white pyramid whole, then a push-in to our block's place (H), held through the wipe, then a pull back
    over today's ruin (I). Both shots render slices of this one path.
    Operated: the push-in lands with a 1.2 % overshoot and settles in 0.3 s, and the hold eases into the pull
    back (which keeps moving into the cut to J)."""
    from worldkit import camera as CAM
    p = spot()
    keys = [R.k8(54.7, (470, -150, 26), (0, 0, 62), 28),
            R.k8(58.0, (300, -330, 40), (0, 0, 64), 28),
            R.k8(61.0, (p.x + 39.0, p.y - 141.85, p.z - 15.5), (p.x, p.y, p.z - 2.5), 40),     # relative to our place
            R.k8(64.0, (p.x + 11.0, p.y - 49.85, p.z - 2.5), (p.x, p.y, p.z - 0.2), 60),
            R.k8(64.6, (p.x + 10.8, p.y - 48.85, p.z - 2.4), (p.x, p.y, p.z - 0.2), 60),
            R.k8(68.0, (60, -300, 40), (0, -40, 60), 32),          # after the wipe: back over the ruin to the visitors
            R.k8(72.0, (300, -420, 60), (0, 0, 60), 28)]
    # I: the pull back keeps the horizon on the upper third (sceneqa: it sat mid-frame): the camera stays high over
    # the plateau (~100 m) on the same aim, the truncated top in frame, today's visitors at the foot below
    keys = CAM.on_horizon(keys, 2 / 3, move="eye", times=(68.0, 72.0))
    return CAM.path(keys, ease=[64.6], settle=[(64.0, 0.012, 0.3)])


def seg_H():
    t0, t1 = SPANS["H"]
    R.look(exposure=-0.1)
    R.ground()
    R.white_pyramid()
    blk = hero_block(face="+Y")                              # the mark faces the core (hidden until J)
    EKS.dress_to_slope(blk, D.KHUFU.slope_deg, face="-Y")    # its outer face dressed with the casing, 3 mm proud
    loc, rz = PY.slot_place(D.KHUFU, D.HERO_SLOT)
    blk.location, blk.rotation_euler = loc, (0.0, 0.0, rz)
    blk["wk_set_in"] = "-Y"                                  # set into the casing (not standing on the ground)
    wp = bpy.data.objects.get("white_pyramid")                # joints and wear that hold up near our block's place
    if wp:
        p_ = spot()
        DT.refine_near(wp, (p_.x - 6, p_.x + 6, p_.y - 6, p_.y + 6, p_.z - 6, p_.z + 6), spacing=0.02)
    cw = S.pbr("causeway_stone", "white_sandstone_blocks_02", 3.0, tint=(1.0, 0.95, 0.86), tint_mix=0.3, bright=1.2)
    R.box("causeway", 118, 330, -4, 4, 0, 1.4, cw)
    R.fields(340, 2000, -2000, 2000)
    R.block_piles(40, (125, 240, -60, 60), seed=23, white=True)
    R.water("canal_h", 350, 900, -14, 14)
    # palms only on the floodplain, below the escarpment (its foot ~330-350 m): none on the dry plateau by the mastabas
    R.palms_along([(x, y) for x in range(350, 446, 16) for y in range(-420, 440, 30) if abs(y) > 40], seed=21, spacing_jitter=9)
    rnd = random.Random(60)
    for i in range(5):
        b = R.boat(f"wboat{i}", (520 + i * 70, rnd.uniform(-6, 6), 0), math.pi, L=14, crew=2, seed=60 + i)
        R.obj_key(b, "location", Vector((520 + i * 70, 0, 0)), t0)
        R.obj_key(b, "location", Vector((520 + i * 70 - 30, 0, 0)), t1)
    R.scatter_people((380, 460, -60, 60), 20, ("walk", "stand", "carry_head"), seed=22)
    # the finished complex in use (preview: no one): a procession walking up the causeway to the pyramid, workers
    # clearing the last blocks by the piles (both seen by the approach from the south-east)
    from worldkit import crowdsim as CS
    walkers = CS.streams((125.0, 0.0), [(330.0, 0.0)], spacing=3.2, lateral=1.6, bend=0.0, stop=4.0, seed=24)
    for i, (x, y, hd, _) in enumerate(walkers):
        _a().person(kind(("walk", "walk2", "elder_walk", "carry_w")[i % 4], "walk"), (x, y, 1.4), CS.facing(hd),
                    seed=600 + i, frames=(F(t0), F(t1)))
    hpath = [(470.0, -150.0), (300.0, -330.0), (42.0, -160.0)]
    fsH = _a().crowd_field((125.0, 240.0, -60.0, 60.0), 0.006,
                           {kind("carry_shoulder", "carry", "walk"): 1.0, kind("walk"): 1.0, kind("talkA", "walk"): 0.5},
                           camera=hpath, lod=((80.0, None), (260.0, 6), (1e9, 2)), seed=25, frames=(F(t0), F(t1)),
                           avoid=_a().footprints(("pile", "causeway")))
    log(f"H: {len(walkers)} walkers on the causeway, workers {fsH}")
    R.sky(200, 34, strength=0.2, key=8.0, colour=(1.0, 0.92, 0.82), mist=(200, 6000, 0.3, (0.88, 0.86, 0.82)))   # the south face lit
    HERO["point"] = spot()
    return hi_keys(), [(t0, -0.3)]                           # look pass: blown out; the new casing is darker (1.35)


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
    # today's visitors at the foot of the south face, where the pull back ends (preview: none in frame)
    rnd = random.Random(2026)
    t0, t1 = SPANS["I"]
    for k in range(60):
        x, y = rnd.uniform(-40, 90), rnd.uniform(-150, -118)     # at the foot of the south face (in the last frames)
        _a().person(kind(rnd.choice(("walk", "walk2", "stroll", "talkA", "point")), "walk"), (x, y, 0.0),
                    rnd.uniform(0, 6.28), seed=900 + k, frames=(F(t0), F(t1)))
    HERO["point"] = spot()
    return hi_keys(), [(t0, 0.15)]


# ================================================================== J: where it is now (69-72 s)
def seg_J():
    """A medieval Cairo wall built partly of reused casing blocks (worldkit.kits.medieval_cairo); our block is one
    of them, the crew mark worn to a faint trace. Illustrative: no single casing stone has been traced."""
    from worldkit import decal, fauna
    from worldkit.kits import medieval_cairo as MC
    t0, t1 = SPANS["J"]
    R.look(exposure=0.1)
    R.ground()
    MC.configure(pbr=lambda name, asset, tile, **kw: S.pbr(name, asset, tile, tint=kw.get("tint", (1, 1, 1)),
                                                           tint_mix=kw.get("tint_mix", 0.0), bright=kw.get("bright", 1.0)),
                 rough=("worn_rock_natural_01", 1.2, dict(tint=(0.93, 0.84, 0.68), tint_mix=0.5, bright=1.15)),
                 white=("sandstone_cracks", 1.4, dict(tint=(1.0, 0.97, 0.90), tint_mix=0.6, bright=1.35)),
                 mortar=("white_rough_plaster", 1.0, dict(tint=(0.86, 0.74, 0.56), tint_mix=0.7, bright=1.0)))
    root, blk = MC.wall("cairo_wall", length=14.0, height=7.0, origin=(-7.0, 0.0, 0.0), facing=0.0, seed=1356,
                        hero_at=(0.56, 0.36), arch=dict(at=0.2, width=2.4, height=3.8))
    MC.wall("cairo_wall_side", length=10.0, height=6.0, origin=(7.0, 0.0, 0.0), facing=math.radians(-70), seed=7)
    h = _hero()                                              # the wall's slab -> our block, face flush with the wall
    blk = h.swap(blk, lambda sz: _stone(sz), face="-Y", align="front", mark=dict(_mark(), opacity=0.9, wear=0.25))
    Hh = BLOCK[2]
    HERO.update(block=blk, mark=h.mark, focus="mark", fstop=5.6)
    fauna.flock("pigeons", (-3.0, 6.0), n=7, radius=7, h=10.5, seed=3, dark=False, span=0.7)   # behind the wall, above it
    # where and when (preview: a wall close-up with no cue): a Mamluk minaret over the roofs behind the wall and
    # people passing in the street, seen in the wide opening before the push-in
    try:
        from worldkit.kits.medieval_cairo import street as MCS
        MCS.minaret("cairo_minaret", (9.0, 62.0, 0.0), height=42.0, seed=5)
        MCS.minaret("cairo_minaret2", (-26.0, 120.0, 0.0), height=48.0, seed=9)
        # the street in front of the wall: packed earth (preview: the desert's rippled sand, with moire)
        MCS.ground("cairo_street", (-30.0, 30.0, -40.0, 1.0), seed=3)
    except Exception as e:                                     # the kit piece is optional
        log(f"J: minaret skipped ({type(e).__name__}: {e})")
    # walking along the wall, away from the mark's line of sight (never between the lens and the mark at the end)
    for i, (x, y, f, k) in enumerate(((-4.5, -2.4, math.pi / 2, "walk"), (3.4, -3.4, -math.pi / 2, "carry_w"),
                                      (-2.5, -4.2, math.pi / 2, "elder_walk"), (5.2, -4.6, math.pi / 2 + 0.4, "talkA"))):
        _a().person(kind(k, "walk"), (x, y, 0.0), f, seed=700 + i, frames=(F(t0), F(t1)))
    R.sky(120, 30, strength=0.18, key=6.5, colour=(1.0, 0.86, 0.70), mist=(40, 900, 0.25, (0.92, 0.86, 0.78)))
    bpy.context.view_layer.update()
    c = blk.matrix_world @ Vector((0.0, -BLOCK[1] / 2, Hh / 2))
    keys = [R.k8(t0, (c.x + 2.4, c.y - 11.5, c.z + 1.5), (c.x - 0.4, c.y + 6.0, c.z + 4.6), 22),
            R.k8(t0 + 1.4, (c.x + 1.2, c.y - 6.0, c.z + 0.4), (c.x, c.y, c.z + 0.6), 32),
            R.k8(t1, (c.x + 0.45, c.y - 2.6, c.z + 0.35), (c.x, c.y, c.z), 45)]
    from worldkit import camera as CAM
    keys = CAM.path(keys, ease=["end"])
    for nm, top in (("cairo_minaret", (9.0, 62.0, 42.0)), ("cairo_minaret2", (-26.0, 120.0, 48.0))):
        pr = CAM.project(keys[0][1:4], keys[0][4:7], keys[0][7], top)
        log(f"J: {nm} top on screen at the start: {None if pr is None else (round(pr[0], 2), round(pr[1], 2))}")
    return keys, [(t0, 0.1)]


SEGS = dict(A=seg_A, Q=seg_Q, B=seg_B, C=seg_C, D=seg_D, E=seg_E, F=seg_F, G=seg_G, H=seg_H, I=seg_I, J=seg_J)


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
    h = _hero()
    if HERO.get("point") is not None:
        h.point(tuple(HERO["point"]), radius=1.0)
    h.finish(bpy.context.scene, focus=HERO.get("focus") == "mark" and h.mark is not None,
             fstop=HERO.get("fstop", 5.6), radius=HERO.get("track_radius"))
