"""Built world, GPU edition, part 2: no plain boxes left. Every stone, ramp, quay and monument is built.

    import detail_hq as D
    D.install(R, W, seg)       # after world_hq.install(R); R = build_reel_v2, W = world_hq
    ...build the segment...
    D.after_segment(seg)

What changes (all procedural geometry + Poly Haven CC0 scans/models; nothing AI-generated).
The generic Old Kingdom pieces (materials, cut blocks and course sets, props and camps, sledges, houses) live in
the engine kit worldkit.kits.egypt_ok; this file keeps their old names as aliases and holds what is Giza-only
(layout, ramp, quay, causeway, monuments, shot extras):
  - pyramids: every course is a ring of individual cut blocks (instanced: ~60k per pyramid at almost no memory),
    each with chipped corners and edges, its own tone and texture window, joints between blocks and courses,
    red-ochre levelling lines and crew marks on some (masons' marks are attested at Giza and Meidum);
    the top course of a pyramid under construction is half laid; today's ruin (shot I) uses eroded blocks,
    missing stones, and Khafre keeps its casing cap
  - the ramp: tafla-surfaced fill between battered mud-brick retaining walls, timber sleepers across the
    sledge lane, stairs and post rows along both sides (as found at the Hatnub quarry ramp)
  - stone stockpiles: rows and stacks of blocks on log rollers with levers, wedges, rope coils, baskets, jars
  - sledges: rounded runners with an upswept prow, lashed crossbars, the block roped down
  - camps around the work: reed sun shelters, water-jar stations, spoil heaps of stone chips, gypsum heaps,
    dolerite pounders, mallets, rollers, levers, baskets (Poly Haven models when they download)
  - harbour quay: ashlar face, paving, stairs into the water, mooring posts, cargo
  - workers' town: yard walls, stairs to the roofs, roof clutter, a set of long galleries, the Wall of the Crow
  - the finished monument (shot H): polished casing with fine course joints, pavement, enclosure wall,
    mortuary temple (basalt court, granite pillars), the causeway as a roofed corridor, the three queens'
    pyramids and a field of mastaba tombs (positions approximate, layout compressed like the rest of the reel)
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

import build_still as S
import geometry as G
import kit
from worldkit import fauna
from worldkit.kits.egypt_ok import _base as EKB
from worldkit.kits.egypt_ok import hauling as EKH
from worldkit.kits.egypt_ok import materials as EKM
from worldkit.kits.egypt_ok import proplib as EKP
from worldkit.kits.egypt_ok import settlement as EKT
from worldkit.kits.egypt_ok import stone as EKS

_ORIG = {}
MODE = {"seg": "", "ruin": False}
VSETS = EKB.VSETS                        # the kit's instance libraries (same dict: story_gpu reads D.VSETS)
FOOTPRINTS = EKB.FOOTPRINTS              # (x0, x1, y0, y1) of monuments: palms and piles keep out
A_HERO = (Vector((260.0, 30.0)), Vector((1.0, 0.45)))    # shot A's hero crew (xy) and haul direction: camps keep clear
SKETCHFAB_PROPS = EKP.SKETCHFAB_PROPS    # CC0 museum scans first, then CC BY (needs a credit)
GEN3D_PROPS = EKP.GEN3D_PROPS            # AI-reconstructed from CC0 museum photos (scripts/gen3d.sh on the GPU machine)
EKB.configure(pbr=lambda *a, **k: S.pbr(*a, **k), sketchfab_props=SKETCHFAB_PROPS, gen3d_props=GEN3D_PROPS)


def log(*a):
    print("STAGE detail", *a, flush=True)


_link = EKB.link
_rng = EKB.rng

# ================================================================== materials (worldkit.kits.egypt_ok.materials)
_mat = EKM._mat
desaturate = EKM.desaturate
_per_instance = EKM._per_instance
M_core, M_tura, M_ruin = EKM.M_core, EKM.M_tura, EKM.M_ruin
M_bark, M_wood, M_reed = EKM.M_bark, EKM.M_wood, EKM.M_reed
M_tafla, M_gypsum, M_mudbrick = EKM.M_tafla, EKM.M_gypsum, EKM.M_mudbrick
M_basic, M_jar = EKM.M_basic, EKM.M_jar
_math = EKM._math
marked = EKM.marked
casing_material = EKM.casing_material

# ================================================================== instancing, props, camps (egypt_ok.proplib)
_variant_collection = EKP._variant_collection
_gn_group = EKP._gn_group
instancer = EKP.instancer
scatter_place = EKP.scatter_place
_lathe_bm, _tube_bm, _cyl_bm, _heap_bm, _obj = EKP._lathe_bm, EKP._tube_bm, EKP._cyl_bm, EKP._heap_bm, EKP._obj
_polyhaven_props = EKP._polyhaven_props
props = EKP.props
CAMP = EKP.CAMP
camp_points = EKP.camp_points
features = EKP.features

# ================================================================== cut stone (egypt_ok.stone), sledge (egypt_ok.hauling)
_block_bm, _block_object, _override_mat = EKS._block_bm, EKS._block_object, EKS._override_mat
HC, LC, DEPTH = EKS.HC, EKS.LC, EKS.DEPTH
core_set, _core_idx, _ring, _fill = EKS.core_set, EKS._core_idx, EKS._ring, EKS._fill
SMALL = EKS.SMALL
small_set = EKS.small_set
_is_white = EKS._is_white
block_obj = EKS.block_obj
block_piles = EKS.block_piles
sledge = EKH.sledge
birds = fauna.flock                      # birds circling overhead (kites over the site, egrets over the river)


# ---------------------------------------------------------------- course blocks (pyramids)
def courses_object(name, courses, mat, cx=0.0, cy=0.0, half=G.HALF, full_h=G.HEIGHT, inset=1.2, notch=None,
                   fill_top=True, partial=False, ruin=False, seed=0):
    """Backing core (hidden, set back) + a ring of real blocks on every course + the top course laid in blocks."""
    return EKS.courses_object(name, courses, mat, half, full_h, cx=cx, cy=cy, inset=inset, notch=notch, fill_top=fill_top,
                              partial=partial, ruin=ruin, seed=seed)


def _courses(height):
    hs = S.course_heights(height)
    out, z = [], 0.0
    for h in hs:
        out.append((z, h))
        z += h
    return out


def stepped_pyramid(mat, height=G.HEIGHT_TODAY, cx=0.0, cy=0.0, half=G.HALF, full_h=G.HEIGHT, inset=1.2, notch=None):
    ruin = MODE["ruin"]
    return courses_object("Pyramid", _courses(height), mat, cx, cy, half, full_h, inset, notch=notch,
                          partial=not ruin, ruin=ruin, seed=int(cx * 7 + cy * 3 + height))


# ---------------------------------------------------------------- the ramp
def build_ramp(height):
    """Rubble fill surfaced with tafla between battered mud-brick walls; timber sleepers across the sledge
    lane; stairs and post rows along both sides (Hatnub). Children of 'ramp' (shot F scales it in z)."""
    w_top = G.HALF * (1 - height / G.HEIGHT)
    y0, y1 = w_top + 2.2 * height + 40, w_top
    rz = lambda y: height * (y0 - y) / (y0 - y1)                  # noqa: E731
    from worldkit.kits.egypt_ok import detail as DT
    o = _ORIG["box"]("ramp", -9, 9, y1, y0, 0, 1, DT.ramp_surface(half_width=7.5, lane=7.2, tracks=(-3.2, 0.0, 3.2)))
    for v in o.data.vertices:
        if v.co.z > 0.5:
            v.co.z = height * (y0 - v.co.y) / (y0 - y1)
    o["detailed"] = 1
    # retaining walls
    bm = bmesh.new()
    for s in (-1, 1):
        rings = []
        for y in (y1, y0):
            zt = rz(y) + 0.9
            b = 0.12 * zt
            rings.append([bm.verts.new(p) for p in ((s * 9.0, y, 0.0), (s * (10.6 + b), y, 0.0), (s * 10.6, y, zt), (s * 9.0, y, zt))])
        for k in range(4):
            a, b_ = rings[0], rings[1]
            f = (a[k], a[(k + 1) % 4], b_[(k + 1) % 4], b_[k])
            bm.faces.new(f if s > 0 else f[::-1])
        bm.faces.new(rings[0][::-1] if s > 0 else rings[0])
        bm.faces.new(rings[1] if s > 0 else rings[1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    walls = S.mesh_obj("ramp_walls", bm, M_mudbrick())
    walls.parent = o
    # stairs on both sides
    bm = bmesh.new()
    rise = 0.32
    n = max(1, int(height / rise))
    yz = lambda z: y0 - z * (y0 - y1) / height                     # noqa: E731
    for s in (-1, 1):
        for k in range(n):
            zt = (k + 1) * rise
            S.add_box(bm, *sorted((s * 7.5, s * 9.0)), yz(zt), yz(zt - rise) + 0.05, max(0.0, zt - rise - 0.5), zt)
    st = S.mesh_obj("ramp_stairs", bm, _mat("stair_stone", "sandstone_cracks", 2.0, (0.95, 0.88, 0.74), 0.65, 1.15, sat=0.5))
    st.parent = o
    # sleepers and posts (instanced)
    col, K = props()
    pts = []
    y = y1 + 3.0
    rnd = random.Random(int(height))
    while y < y0 - 2.0:
        pts.append((rnd.uniform(-0.2, 0.2), y, rz(y) - 0.09, 0.0, 0.0, rnd.gauss(0, 0.02), 1.0, rnd.uniform(0.9, 1.1), rnd.uniform(0.9, 1.1),
                    rnd.choice(K["sleeper"])))
        y += rnd.uniform(1.5, 1.9)
    y = y1 + 2.0
    while y < y0 - 1.0:
        for s in (-1, 1):
            pts.append((s * 7.35, y, rz(y) - 0.35, rnd.gauss(0, 0.03), rnd.gauss(0, 0.03), rnd.uniform(0, 6.28), 1.0, 1.0,
                        rnd.uniform(0.85, 1.15), rnd.choice(K["post"])))
        y += 2.6
    instancer("ramp_timber", col, pts, parent=o)
    DT.debris("ramp_rubble", (-7.5, 7.5, y1, y0), n=int(10 * (y0 - y1)), seed=int(height), z_at=lambda x, y: rz(y),
              where=lambda x, y: abs(x) > 6.0, clumps=0.3, parent=o)
    log(f"ramp {height:.0f} m: walls, {2 * n} steps, {len(pts)} sleepers/posts")
    return o


def pyramid_core(height, chunks=1, ramp=True):
    slab = S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.80, 0.55), tint_mix=0.6, bright=1.3) \
        if not bpy.data.materials.get("core_stone") else bpy.data.materials["core_stone"]
    cs = _courses(height)
    objs = []
    if chunks == 1:
        objs.append(courses_object("Pyramid", cs, slab, partial=True, seed=int(height)))
    else:
        per = math.ceil(len(cs) / chunks)
        for k in range(chunks):
            grp = cs[k * per:(k + 1) * per]
            if not grp:
                continue
            o = courses_object(f"core{k}", grp, slab, seed=k + 1)
            o["z_top"] = grp[-1][0] + grp[-1][1]
            objs.append(o)
    if ramp:
        objs.append(build_ramp(height))
    return objs


SKETCHFAB_VEG = [
    ("acacia", "bb14c2bb679b4d0bb1c578a27e2ddabf", dict(height=7.5, max_polys=30000, name="sf_acacia")),
    ("palm_young", "9a6e53a3c4a94c3c8144492709fca607", dict(height=2.6, max_polys=30000, name="sf_palm_young_a")),
    ("palm_young", "7b16be71b86d45f29bddf8be5913161f", dict(height=3.2, max_polys=40000, name="sf_palm_young_b")),
]


# ================================================================== harbour quay, causeway
def quay(x0, x1, y0, y1, z0, z1, material):
    """Stone quay: core, ashlar face toward the water (+X), paving, stairs down, mooring posts, cargo."""
    core = _ORIG["box"]("quay", x0, x1 - 0.9, y0, y1, z0, z1 - 0.2, material)
    core["detailed"] = 1
    rnd = random.Random(31)
    col = small_set(False)
    nv = len(col.objects)
    pts = []
    for c, zc in enumerate((z0, z0 + 0.72)):                      # two courses of facing blocks
        y = y0 + (0.7 if c else 0.0)
        while y < y1 - 0.5:
            vi = rnd.randrange(nv)
            Lb = col.objects[vi]["dims"][0]
            pts.append((x1 - 0.5, y + Lb / 2, zc, 0, 0, math.pi / 2 + rnd.gauss(0, 0.01), 1, 1, 0.72 / 0.85, vi))
            y += Lb + rnd.uniform(0.015, 0.03)
    x = x0 + 0.1                                                 # paving slabs on top
    while x < x1 - 0.2:
        y = y0
        while y < y1 - 0.3:
            vi = rnd.randrange(nv)
            dl, dd, _h = col.objects[vi]["dims"]
            pts.append((x + 0.5, y + 0.55, z1 - 0.2, 0, 0, rnd.choice((0, math.pi)) + rnd.gauss(0, 0.01), 0.98 / dl, 1.08 / dd, 0.2 / _h, vi))
            y += 1.1 + rnd.uniform(0.01, 0.03)
        x += 1.0 + rnd.uniform(0.01, 0.03)
    face = instancer("quay_stone", col, pts, parent=core)
    bm = bmesh.new()                                            # stairs down into the harbour
    for yc in (y0 + 18, (y0 + y1) / 2 - 6, y1 - 22):
        for k in range(6):
            zt = z1 - k * (z1 + 0.6) / 6
            S.add_box(bm, x1, x1 + 0.45 * (k + 1), yc - 1.6, yc + 1.6, -0.8, zt)
    st = S.mesh_obj("quay_steps", bm, _mat("stair_stone", "sandstone_cracks", 2.0, (0.95, 0.88, 0.74), 0.65, 1.15, sat=0.5))
    st.parent = core
    _, K = props()
    gear = []
    y = y0 + 3
    while y < y1 - 2:                                            # mooring posts
        gear.append((x1 - 0.45, y, z1 - 0.5, 0, 0, rnd.uniform(0, 6.28), 1.1, 1.1, 0.8, rnd.choice(K["post"])))
        y += rnd.uniform(6.5, 9.0)
    gear += camp_points((x0 + 0.5, x1 - 1.3, y0 + 2, y1 - 2), 70, rnd, z=z1)
    instancer("quay_gear", VSETS["props"], gear, parent=core)
    log(f"quay: {len(pts)} stones, {len(gear)} posts and props")
    _ = face
    return core


def causeway(x0, x1, y0, y1, z0, z1, material):
    """The covered causeway: embankment, a corridor of fine limestone walls with a roof slit."""
    x0 = max(x0, 166.0)                                          # starts at the mortuary temple
    bm = bmesh.new()
    S.add_box(bm, x0, x1, y0 - 1.0, y1 + 1.0, z0, z1)            # embankment
    for s in (-1, 1):
        S.add_box(bm, x0, x1, *sorted((s * 3.0, s * 4.2)), z1, z1 + 4.6)
    S.add_box(bm, x0, x1, -4.4, -0.25, z1 + 4.6, z1 + 5.2)       # roof, with the light slit in the middle
    S.add_box(bm, x0, x1, 0.25, 4.4, z1 + 4.6, z1 + 5.2)
    o = S.mesh_obj("causeway", bm, material)
    return o


def box(name, x0, x1, y0, y1, z0, z1, material):
    if "_cargo" in name or name == "last_block" or name.startswith("pile"):
        return block_obj(name, x0, x1, y0, y1, z0, z1, material)
    if name == "quay":
        return quay(x0, x1, y0, y1, z0, z1, material)
    if name == "causeway":
        return causeway(x0, x1, y0, y1, z0, z1, material)
    return _ORIG["box"](name, x0, x1, y0, y1, z0, z1, material)


# ================================================================== the site: camps around the work
def track(name, pts, width=7.0, z=0.03):
    """A compacted haul road (tafla, darkened by water and traffic) along a polyline on level ground."""
    m = bpy.data.materials.get("haul_track") or desaturate(_mat("haul_track", "mud_cracked_dry_03", 2.0, (0.62, 0.52, 0.40), 0.7, 0.85,
                                                                rough_add=-0.1), 0.6)
    bm = bmesh.new()
    P = [Vector((x, y, 0.0)) for x, y in pts]
    dense = []
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int((b - a).length / 4.0))
        dense += [a.lerp(b, i / n) for i in range(n)]
    dense.append(P[-1])
    rows = []
    for i, p in enumerate(dense):
        t = (dense[min(i + 1, len(dense) - 1)] - dense[max(i - 1, 0)]).normalized()
        sd = Vector((-t.y, t.x, 0.0))
        w = width * (0.9 + 0.2 * noise.noise(Vector((p.x / 30.0, p.y / 30.0, 1.0))))
        rows.append((bm.verts.new(p - sd * w / 2 + Vector((0, 0, z))), bm.verts.new(p + sd * w / 2 + Vector((0, 0, z)))))
    for (a0, a1), (b0, b1) in zip(rows[:-1], rows[1:]):
        bm.faces.new((a0, a1, b1, b0))
    o = S.mesh_obj(name, bm, m)
    o["detailed"] = 1
    return o


def site(height, n_teams=6, ramp_teams=8, town_on=True, harbour_on=True, nile_on=True, chunks=1, porters=60, seed=0):
    cores = _ORIG["site"](height, n_teams=int(n_teams * 1.6), ramp_teams=ramp_teams, town_on=town_on, harbour_on=harbour_on,
                          nile_on=nile_on, chunks=chunks, porters=int(porters * 2.5), seed=seed)
    rnd = random.Random(seed + 4242)
    w_top = G.HALF * (1 - height / G.HEIGHT)
    yb = w_top + 2.2 * height + 40
    lane = lambda x, y: abs(x) < 34 and yb - 20 < y < yb + 60       # noqa: E731  queues + crews at the ramp foot
    R = _R["mod"]
    routes = {"quarry": [(-205.0, 15.0), (-165.0, 150.0), (-70.0, yb + 35.0), (-12.0, yb + 22.0)],
              "harbour": [(248.0, 230.0), (150.0, 290.0), (60.0, yb + 30.0), (14.0, yb + 22.0)]}
    for k, pts_ in routes.items():                             # haul roads with crews dragging stone along them
        track(f"track_{k}", pts_)
        P = [Vector(p) for p in pts_]
        for j in range(3):
            seg_i = min(len(P) - 2, j)
            a, b = P[seg_i], P[seg_i + 1]
            p = a.lerp(b, rnd.uniform(0.25, 0.75))
            d = (b - a).normalized()
            R.crew(f"trk_{k}{j}", (p.x, p.y, 0.0), (d.x, d.y), n=rnd.randint(5, 8), seed=rnd.randrange(999), step=False)
        R.scatter_people((min(p[0] for p in pts_), max(p[0] for p in pts_), min(p[1] for p in pts_), max(p[1] for p in pts_)),
                         25, ("walk", "carry_head", "walk", "stand"), seed=rnd.randrange(999))
    _, K = props()
    if "donkey" in K:                                           # pack donkeys: tethered at the camps, waiting by the roads
        dk = []
        for _ in range(16):
            x, y = rnd.uniform(-75, 85), rnd.uniform(yb - 25, yb + 85)
            if not lane(x, y):
                dk.append((x, y, 0.0, 0, 0, rnd.uniform(0, 6.28), 1, 1, 1, K["donkey"][0]))
        for pts_ in routes.values():
            for (ax, ay), (bx, by) in zip(pts_[:-1], pts_[1:]):
                for _ in range(3):
                    u, off = rnd.uniform(0.1, 0.9), rnd.choice((-1, 1)) * rnd.uniform(5.0, 9.0)
                    dx, dy = bx - ax, by - ay
                    L_ = math.hypot(dx, dy) or 1.0
                    dk.append((ax + dx * u - dy / L_ * off, ay + dy * u + dx / L_ * off, 0.0, 0, 0, math.atan2(dy, dx) + rnd.gauss(0, 0.4),
                               1, 1, 1, K["donkey"][0]))
        scatter_place(f"donkeys{seed}", VSETS["props"], dk)
    for j in range(6):                                          # cooking fires in the camps
        R.smoke(f"campfire{seed}_{j}", (rnd.uniform(-70, 80), rnd.uniform(yb + 40, yb + 85), 0.0), height=rnd.uniform(10, 18))
    pts = []
    pts += features((-75, 85, yb - 25, yb + 85), rnd, shelters=10, heaps=6, gypsum=3, jars_station=3, avoid=lane)
    pts += camp_points((-75, 85, yb - 25, yb + 85), 70, rnd, avoid=lane)
    base = G.HALF + 6                                              # along the foot of the pyramid
    pts += features((-base - 30, base + 30, -base - 30, -base - 4), rnd, shelters=5, heaps=8, gypsum=2, jars_station=2)
    pts += features((base + 4, base + 30, -base, base), rnd, shelters=4, heaps=6, jars_station=1)
    pts += camp_points((-base - 30, base + 30, -base - 30, -base - 4), 40, rnd)
    pts += camp_points((base + 4, base + 30, -base, base), 30, rnd)
    scatter_place(f"camp{seed}", VSETS["props"], pts)
    w = w_top - 1.2
    if chunks == 1 and w > 4:                                     # tools, jars and rope on the working platform
        ctop = (-w + 1.5, w - 1.5, -w + 1.5, min(w - 1.5, 0.2 * w))
        tp = camp_points(ctop, int(min(120, 6 + w * 1.5)), rnd, z=height, avoid=lambda x, y: abs(x) < 1.8 and abs(y) < 1.6)
        instancer("top_gear", VSETS["props"], tp)
    log(f"site camps: {len(pts)} props")
    return cores


# ================================================================== workers' town (egypt_ok.settlement)
TOWN_PROPS = EKT.TOWN_PROPS


def house(name, x, y, w, d, h, rnd, door_side=-1):
    """world_hq's house + a walled yard, a stair to the roof, roof clutter and things by the door."""
    return EKT.house(name, x, y, w, d, h, rnd, door_side, shell=_ORIG["house"])


def crow_wall(x0=95.0, x1=295.0, y=-172.0):
    """The Wall of the Crow (Heit el-Ghurab): ~200 m of huge limestone blocks, 10 m thick, 10 m high, with a
    roofed gateway (the real one is ~400 m south of Khufu; compressed here like the rest of the layout)."""
    m = bpy.data.materials.get("crow_stone") or desaturate(S.pbr("crow_stone", "large_sandstone_blocks", 4.5, tint=(0.95, 0.87, 0.72),
                                                                  tint_mix=0.6, bright=1.25), 0.55)
    gx, gw, gh, H = (x0 + x1) / 2 + 20, 2.4, 7.0, 9.8
    bm = bmesh.new()

    def seg(a, b):
        prof = ((-5.0, 0.0), (5.0, 0.0), (3.2, H), (-3.2, H))     # battered: 10 m at the base, 6.4 m on top
        vs = [bm.verts.new((xx, y + dy, zz)) for xx in (a, b) for (dy, zz) in prof]
        for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            bm.faces.new([vs[i] for i in f])
    seg(x0, gx - gw / 2)
    seg(gx + gw / 2, x1)
    S.add_box(bm, gx - gw / 2 - 0.1, gx + gw / 2 + 0.1, y - 4.0, y + 4.0, gh, H)       # roof over the gateway
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    o = S.mesh_obj("crow_wall", bm, m)
    FOOTPRINTS.append((x0, x1, y - 6, y + 6))
    log("Wall of the Crow")
    return o


def town(cx, cy, rows=6, cols=7, seed=0):
    del TOWN_PROPS[:]
    _ORIG["town"](cx, cy, rows=rows, cols=cols, seed=seed)
    if rows >= 6:                                                  # the main town: galleries + the great wall
        rnd = random.Random(seed + 17)
        EKT.galleries(cx - 52, cy + 22, rnd, shell=_ORIG["house"])  # long galleries (barracks) west of the houses
        crow_wall(cx - 60, cx + 140, cy + 88)
    if TOWN_PROPS:
        scatter_place(f"townprops{seed}", VSETS["props"], list(TOWN_PROPS))
    log(f"town props: {len(TOWN_PROPS)}")


# ================================================================== the finished monument (shot H)
def _pyramid_mesh(bm, cx, cy, half, h):
    vs = [bm.verts.new(p) for p in ((cx - half, cy - half, 0), (cx + half, cy - half, 0), (cx + half, cy + half, 0),
                                    (cx - half, cy + half, 0), (cx, cy, h))]
    for f in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)):
        bm.faces.new([vs[i] for i in f])


def _frustum(bm, x0, x1, y0, y1, z0, z1, inset):
    vs = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                    (x0 + inset, y0 + inset, z1), (x1 - inset, y0 + inset, z1), (x1 - inset, y1 - inset, z1),
                                    (x0 + inset, y1 - inset, z1))]
    for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        bm.faces.new([vs[i] for i in f])


def white_pyramid():
    casing = casing_material()
    W, Hh = G.HALF, G.HEIGHT
    bm = bmesh.new()
    _pyramid_mesh(bm, 0.0, 0.0, W, Hh)
    wp = S.mesh_obj("white_pyramid", bm, casing)
    wp["detailed"] = 1
    pave = bpy.data.materials.get("pave") or S.pbr("pave", "white_sandstone_blocks_02", 3.5, tint=(1.0, 0.95, 0.86), tint_mix=0.3, bright=1.25)
    bm = bmesh.new()                                             # pavement ring and enclosure wall
    P0, P1 = W, W + 10.5
    for (a0, a1, b0, b1) in ((-P1, P1, -P1, -P0), (-P1, P1, P0, P1), (-P1, -P0, -P0, P0), (P0, P1, -P0, P0)):
        S.add_box(bm, a0, a1, b0, b1, 0.0, 0.14)
    S.mesh_obj("pavement", bm, pave)
    bm = bmesh.new()
    E0, E1, Hw = P1, P1 + 1.0, 3.2
    S.add_box(bm, -E1, E1, -E1, -E0, 0, Hw)
    S.add_box(bm, -E1, E1, E0, E1, 0, Hw)
    S.add_box(bm, -E1, -E0, -E0, E0, 0, Hw)
    S.add_box(bm, E0, E1, -E0, -26.0, 0, Hw)                      # east side: open where the temple stands
    S.add_box(bm, E0, E1, 26.0, E0, 0, Hw)
    S.mesh_obj("enclosure", bm, pave)
    temple(E1, 166.0)
    queens()
    mastabas()
    FOOTPRINTS.append((-E1 - 2, E1 + 2, -E1 - 2, E1 + 2))
    log("white pyramid: casing joints, pavement, enclosure, temple, queens' pyramids, mastabas")
    return wp


def temple(x0, x1, y0=-26.0, y1=26.0):
    """Khufu's mortuary temple (after the surviving basalt pavement): limestone walls, an open court paved in
    black basalt, surrounded by a roofed colonnade of red granite pillars."""
    lime = casing_material()
    basalt = _mat("basalt", "rock_boulder_dry", 2.0, (0.13, 0.13, 0.14), 0.92, 0.45, rough_add=-0.15)
    granite = _mat("red_granite", "granite_wall", 1.5, (0.95, 0.55, 0.48), 0.55, 1.0)
    t, Hw = 1.6, 5.4
    bm = bmesh.new()
    S.add_box(bm, x0, x1, y0, y0 + t, 0, Hw)
    S.add_box(bm, x0, x1, y1 - t, y1, 0, Hw)
    S.add_box(bm, x0, x0 + t, y0, y1, 0, Hw)
    S.add_box(bm, x1 - t, x1, y0, -2.0, 0, Hw)
    S.add_box(bm, x1 - t, x1, 2.0, y1, 0, Hw)
    S.add_box(bm, x1 - t - 0.4, x1 + 0.4, -2.4, 2.4, 4.0, Hw)     # lintel over the entrance
    ax0, ax1, ay0, ay1 = x0 + t + 4.2, x1 - t - 4.2, y0 + t + 4.2, y1 - t - 4.2
    for (a0, a1, b0, b1) in ((x0 + t, x1 - t, y0 + t, ay0), (x0 + t, x1 - t, ay1, y1 - t), (x0 + t, ax0, ay0, ay1), (ax1, x1 - t, ay0, ay1)):
        S.add_box(bm, a0, a1, b0, b1, 4.6, 5.1)                    # colonnade roof
    S.mesh_obj("temple_walls", bm, lime)
    bm = bmesh.new()
    S.add_box(bm, x0 + t, x1 - t, y0 + t, y1 - t, 0.0, 0.18)
    S.mesh_obj("temple_court", bm, basalt)
    bm = bmesh.new()
    k = 0
    for (p0, p1, fixed, along_x) in ((ax0, ax1, ay0, True), (ax0, ax1, ay1, True), (ay0, ay1, ax0, False), (ay0, ay1, ax1, False)):
        n = max(2, int((p1 - p0) / 3.2))
        for i in range(n + 1):
            p = p0 + (p1 - p0) * i / n
            cx, cy = (p, fixed) if along_x else (fixed, p)
            S.add_box(bm, cx - 0.5, cx + 0.5, cy - 0.5, cy + 0.5, 0.18, 4.6)
            k += 1
    S.mesh_obj("temple_pillars", bm, granite)
    FOOTPRINTS.append((x0 - 1, x1 + 1, y0 - 1, y1 + 1))


QUEENS = ((185.0, -55.0), (185.0, -105.0), (185.0, -152.0))       # G1-a, b, c (approximate, compressed)


def queens():
    casing = casing_material()
    lime = bpy.data.materials.get("pave")
    for i, (x, y) in enumerate(QUEENS):
        bm = bmesh.new()
        _pyramid_mesh(bm, x, y, 23.0, 29.5)
        o = S.mesh_obj(f"queen{i}", bm, casing)
        o["detailed"] = 1
        bm = bmesh.new()
        S.add_box(bm, x + 24.5, x + 31.5, y - 4.5, y + 4.5, 0, 3.6)      # its chapel on the east side
        S.mesh_obj(f"queen{i}_chapel", bm, lime)
        FOOTPRINTS.append((x - 25, x + 33, y - 25, y + 25))


def mastabas():
    """The Eastern Cemetery: rows of mastaba tombs (battered walls, flat tops, a chapel niche facing east)."""
    lime = bpy.data.materials.get("pave")
    rnd = random.Random(77)
    bm = bmesh.new()
    for cxm in (222.0, 241.0, 260.0):
        for cym in (-45.0, -80.0, -115.0, -150.0, -185.0):
            w, d, h = rnd.uniform(11, 14), rnd.uniform(22, 27), rnd.uniform(4.5, 6.5)
            _frustum(bm, cxm - w / 2, cxm + w / 2, cym - d / 2, cym + d / 2, 0, h, 0.9)
            S.add_box(bm, cxm + w / 2 - 0.1, cxm + w / 2 + 2.6, cym + d * 0.2, cym + d * 0.2 + 3.2, 0, 2.8)
            FOOTPRINTS.append((cxm - w / 2 - 1, cxm + w / 2 + 3, cym - d / 2 - 1, cym + d / 2 + 1))
    o = S.mesh_obj("mastabas", bm, lime)
    return o


def khafre_cap():
    """Khafre keeps its upper casing today: a smooth cap with a ragged lower edge over the stepped core."""
    m = _mat("khafre_casing", "rock_boulder_dry", 4.0, (1.0, 0.90, 0.76), 0.45, 1.2)
    cx, cy, half, full_h, top = -260.0, -420.0, 107.7, 143.5, 136.4
    z0 = top - 42.0
    bm = bmesh.new()
    n = 40
    rnd = random.Random(5)
    ring_lo, ring_hi = [], []
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for c in range(4):
        (ax, ay), (bx, by) = corners[c], corners[(c + 1) % 4]
        for i in range(n):
            u = i / n
            zl = z0 + rnd.uniform(0.0, 4.5) + 3.0 * math.sin(u * 7 + c)
            wl = half * (1 - zl / full_h) + 0.2
            wh = half * (1 - top / full_h) + 0.2
            px, py = ax + (bx - ax) * u, ay + (by - ay) * u
            ring_lo.append(bm.verts.new((cx + px * wl, cy + py * wl, zl)))
            ring_hi.append(bm.verts.new((cx + px * wh, cy + py * wh, top)))
    k = len(ring_lo)
    for i in range(k):
        bm.faces.new((ring_lo[i], ring_lo[(i + 1) % k], ring_hi[(i + 1) % k], ring_hi[i]))
    bm.faces.new(ring_hi)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    S.mesh_obj("khafre_cap", bm, m)
    log("Khafre casing cap")


# ================================================================== per-shot extras
def shores():
    """Every water surface gets a dark wet mud bank and reed clumps along its edges (the canals and the
    Nile read as flat blue rectangles in the first preview). Parented to the water, so they drop with it."""
    waters = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.data.materials and o.data.materials[0]
              and o.data.materials[0].name.startswith("nile")]
    if not waters:
        return
    rects = []
    for o in waters:
        xs = [v.co.x for v in o.data.vertices]
        ys = [v.co.y for v in o.data.vertices]
        rects.append((o, min(xs), max(xs), min(ys), max(ys)))
    inside = lambda x, y, pad=0.6: any(r[1] - pad < x < r[2] + pad and r[3] - pad < y < r[4] + pad for r in rects)  # noqa: E731
    bank = desaturate(_mat("wet_bank", "sandy_gravel", 1.4, (0.36, 0.29, 0.21), 0.85, 0.75, rough_add=-0.35), 0.7)
    col, K = props()
    rnd = random.Random(99)
    n_r = 0
    for (o, x0, x1, y0, y1) in rects:
        bm = bmesh.new()
        pts = []
        for (ax, ay, bx, by, nx, ny) in ((x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x1, y1, x0, y1, 0, 1), (x0, y1, x0, y0, -1, 0)):
            L = math.hypot(bx - ax, by - ay)
            n = max(1, int(L / 4.0))
            for i in range(n):
                u0, u1 = i / n, (i + 1) / n
                cx, cy = ax + (bx - ax) * (u0 + u1) / 2 + nx * 1.5, ay + (by - ay) * (u0 + u1) / 2 + ny * 1.5
                if inside(cx, cy, 0.0):
                    continue
                p0 = (ax + (bx - ax) * u0, ay + (by - ay) * u0)
                p1 = (ax + (bx - ax) * u1, ay + (by - ay) * u1)
                vs = [bm.verts.new((p0[0], p0[1], 0.17)), bm.verts.new((p1[0], p1[1], 0.17)),
                      bm.verts.new((p1[0] + nx * rnd.uniform(2.5, 4.0), p1[1] + ny * rnd.uniform(2.5, 4.0), 0.17)),
                      bm.verts.new((p0[0] + nx * rnd.uniform(2.5, 4.0), p0[1] + ny * rnd.uniform(2.5, 4.0), 0.17))]
                bm.faces.new(vs)
            t = 0.0
            while t < L:                                         # reeds in patches along the edge
                dens = 0.5 + 0.5 * noise.noise(Vector((t / 40.0, ax / 97.0, ay / 89.0)))
                t += rnd.uniform(0.5, 1.4) / max(0.15, dens)
                if dens < 0.32:
                    continue
                u = t / L
                off = rnd.uniform(-0.6, 2.6)
                x, y = ax + (bx - ax) * u + nx * off, ay + (by - ay) * u + ny * off
                if off > 0.6 and inside(x, y):
                    continue
                s_ = rnd.uniform(0.7, 1.25)
                pts.append((x, y, 0.1, 0, 0, rnd.uniform(0, 6.28), s_, s_, s_ * rnd.uniform(0.8, 1.2), rnd.choice(K["reed"])))
        if bm.faces:
            b = S.mesh_obj(o.name + "_bank", bm, bank)
            b.parent = o
            b["detailed"] = 1
        else:
            bm.free()
        if pts:
            instancer(o.name + "_reeds", col, pts, parent=o)
            n_r += len(pts)
    log(f"shores: {len(rects)} water surfaces, {n_r} reed clumps")


def _fix_pour_stream():
    """With agents installed the pourer's hand joint is not where the static pose put it: the stream became a
    tall glass rod. Pin it to a jar held at chest height."""
    st = bpy.data.objects.get("water")
    if st is None or st.type != "CURVE":
        return
    st.scale = (1.0, 1.0, 0.95)
    st.location.z = 0.0
    _, K = props()
    src = bpy.data.objects.get("props_%03d" % K["jar"][1]) if len(K["jar"]) > 1 else None
    if src is not None:
        jug = _link(bpy.data.objects.new("pour_jug", src.data))
        jug["detailed"] = 1
        jug.parent = st.parent
        th = 2.2
        mouth = Vector((0.45 * math.sin(th), 0.0, 0.45 * math.cos(th)))
        top = st.location + Vector((0.0, 0.0, 0.95))
        jug.location = top - mouth
        jug.rotation_euler = (0.0, th, 0.0)
    log("pour stream pinned to a jar")


def _busy_background_D(rnd):
    """Shot D looks north-north-east over empty desert: a pyramid under construction 450 m away, block piles,
    camps and crews in between."""
    R = _R["mod"]
    slab = bpy.data.materials.get("core_stone") or S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.80, 0.55),
                                                         tint_mix=0.6, bright=1.3)
    courses_object("Pyramid_bg", _courses(70.0), slab, cx=150.0, cy=470.0, partial=True, seed=470)
    block_piles(30, (-40, 90, 45, 170), seed=61)
    pts = camp_points((-50, 90, 30, 170), 50, rnd)
    pts += features((-50, 90, 30, 170), rnd, shelters=5, heaps=4, gypsum=2, jars_station=2)
    scatter_place("d_far_camp", VSETS["props"], pts, cell=1000)
    for i, (x, y) in enumerate(((20.0, 70.0), (-28.0, 105.0), (55.0, 125.0))):
        R.crew(f"dbg{i}", (x, y, 0), (0.25, 1.0), n=rnd.randint(5, 7), seed=70 + i, step=False)
    R.scatter_people((-40, 80, 30, 150), 30, ("walk", "carry_head", "stand", "walk"), seed=72)
    log("shot D background: pyramid, piles, camps, crews")


def sand_upgrade():
    """Desert sand instead of a flat beige plane: wind ripples (~12 cm), mid-scale undulation, large tonal
    patches (pale windblown sand / darker ochre), and gravel flats where the ripples stop. Shader only, so it
    costs no geometry and works at every distance."""
    m = bpy.data.materials.get("plateau")
    if m is None or m.get("sand_hq"):
        return
    m["sand_hq"] = 1
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    src = bsdf.inputs["Base Color"].links[0].from_socket
    tc = N.new("ShaderNodeTexCoord")
    co = tc.outputs["Object"]

    def noise(scale, detail=3.0, rough=0.5):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        L.new(co, n.inputs["Vector"])
        return n.outputs["Fac"]
    tone = N.new("ShaderNodeValToRGB")                           # 30-80 m patches of paler and darker sand
    tone.color_ramp.elements[0].position = 0.35
    tone.color_ramp.elements[0].color = (0.80, 0.70, 0.56, 1)
    tone.color_ramp.elements[1].position = 0.65
    tone.color_ramp.elements[1].color = (1.05, 0.98, 0.86, 1)
    L.new(noise(0.018, 4.0), tone.inputs["Fac"])
    mul = N.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 0.85
    L.new(src, mul.inputs[6])
    L.new(tone.outputs["Color"], mul.inputs[7])
    gm = N.new("ShaderNodeMapRange")                            # gravel flats (serir): greyer, no ripples
    gm.inputs["From Min"].default_value = 0.56
    gm.inputs["From Max"].default_value = 0.64
    L.new(noise(0.05, 5.0, 0.6), gm.inputs["Value"])
    grav = N.new("ShaderNodeMix")
    grav.data_type = "RGBA"
    L.new(_math(nt, "MULTIPLY", gm.outputs["Result"], 0.55), grav.inputs["Factor"])
    L.new(mul.outputs[2], grav.inputs[6])
    grav.inputs[7].default_value = (0.50, 0.45, 0.38, 1)
    L.new(grav.outputs[2], bsdf.inputs["Base Color"])
    wv = N.new("ShaderNodeTexWave")                             # wind ripples
    wv.bands_direction = "X"
    wv.inputs["Scale"].default_value = 4.5
    wv.inputs["Distortion"].default_value = 9.0
    wv.inputs["Detail"].default_value = 3.0
    wv.inputs["Detail Scale"].default_value = 1.2
    L.new(co, wv.inputs["Vector"])
    rip = _math(nt, "MULTIPLY", wv.outputs["Fac"], _math(nt, "SUBTRACT", 1.0, gm.outputs["Result"]))
    rip = _math(nt, "MULTIPLY", rip, _math(nt, "ADD", 0.35, noise(0.08, 2.0)))   # stronger in some patches
    height = _math(nt, "ADD", _math(nt, "MULTIPLY", rip, 0.6), _math(nt, "MULTIPLY", noise(0.6, 4.0), 0.8))
    bp = N.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.45
    bp.inputs["Distance"].default_value = 0.03
    L.new(height, bp.inputs["Height"])
    old = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].links else None
    if old is not None:
        L.new(old, bp.inputs["Normal"])
    L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    log("sand: ripples, tonal patches, gravel flats")


def crew_dust(limit=14):
    """A low dust plume behind every hauled sledge (only the hero crew had one)."""
    from worldkit import volumes
    n = 0
    for o in sorted((o for o in bpy.context.scene.objects if o.type == "EMPTY" and o.name.endswith("_sledge")
                     and not o.name.startswith(("hero", "wet"))), key=lambda o: o.name):
        if n >= limit:
            break
        p = volumes.dust_plume(f"dust_{o.name}", (0.0, 0.0, 0.0), radius=1.8, height=1.0, density=0.12)
        p.parent = o
        p.location = (0.0, -1.8, 0.0)
        n += 1
    log(f"dust behind {n} more sledges")


# where each shot's camera sees the valley: crops on the field parcels, tree groves, papyrus
VALLEY_LIFE = {
    "A": dict(crops=(560, 900, 0, 500), groves=[((560, 1590, -800, 800), 270)]),
    "B": dict(crops=(-400, 500, 85, 230), groves=[((-400, 700, 95, 215), 234), ((-400, 700, -215, -75), 108)],
              papyrus=(-160, 160, 86, 96)),
    "C": dict(crops=(560, 1300, -100, 600), groves=[((560, 1590, 60, 400), 288), ((560, 1590, -600, 60), 144)]),
    "E": dict(crops=None, groves=[((560, 1590, -800, 800), 216)]),
    "F": dict(crops=(560, 1100, -500, 400), groves=[((560, 1590, -800, 800), 270)]),
    "G": dict(crops=(560, 1590, -600, 800), groves=[((560, 1590, -800, 800), 324)]),
    "H": dict(crops=(340, 700, -500, 600), groves=[((340, 700, -600, 600), 216), ((700, 1100, -600, 600), 144)]),
}


def valley_life(seg):
    cfg = VALLEY_LIFE.get(seg)
    if not cfg:
        return
    from worldkit import biome, instancing as inst
    col, K = biome.library()
    waters = []
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and o.data.materials and o.data.materials[0] and o.data.materials[0].name.startswith("nile"):
            xs = [v.co.x for v in o.data.vertices]
            ys = [v.co.y for v in o.data.vertices]
            waters.append((min(xs) - 3, max(xs) + 3, min(ys) - 3, max(ys) + 3))
    keep = waters + FOOTPRINTS
    pts = []
    if cfg.get("crops"):
        rules = {0: "wheat_green", 1: "young", 2: "wheat_ripe", 4: "wheat_green"}
        for o in [o for o in bpy.context.scene.objects if o.name.startswith("fields")]:
            pts += biome.cover(o, rules, K, roi=cfg["crops"], seed=len(pts))
    n_crops = len(pts)
    for k, (area, n) in enumerate(cfg.get("groves", [])):
        pts += biome.grove(area, n, K, mix={"palm": 0.72, "acacia": 0.16, "sycamore": 0.12}, seed=k + ord(seg), keep_out=keep)
    try:                                                         # real acacias and young date palms (Sketchfab, CC BY)
        from worldkit import assets
        if "sf_veg" not in VSETS:
            objs = []
            for kind, uid, kw in SKETCHFAB_VEG:
                objs.append(assets.model(uid, **kw))
            VSETS["sf_veg"] = inst.variants("sf_veg", objs)
        rnd2 = random.Random(ord(seg) + 50)
        sv = []
        for (area, n) in cfg.get("groves", []):
            for p in biome.grove(area, int(n * 0.6), {"a": [0], "y": [1, 2]}, mix={"a": 0.35, "y": 0.65}, seed=rnd2.randrange(999), keep_out=keep):
                sv.append(p)
        inst.place_cells(f"valley_sf_{seg}", VSETS["sf_veg"], sv, cell=80.0)
        log(f"valley: {len(sv)} real acacias / young date palms")
    except Exception as e:
        log(f"sketchfab vegetation skipped ({type(e).__name__}: {e})")
    if cfg.get("papyrus"):
        x0, x1, y0, y1 = cfg["papyrus"]
        rnd = random.Random(5)
        for _ in range(120):
            s_ = rnd.uniform(0.8, 1.3)
            pts.append((rnd.uniform(x0, x1), rnd.uniform(y0, y1), 0.1, 0, 0, rnd.uniform(0, 6.28), s_, s_, s_, rnd.choice(K["papyrus"])))
    inst.place_cells(f"valley_{seg}", col, pts, cell=80.0)
    log(f"valley life: {n_crops} crop patches, {len(pts) - n_crops} trees/papyrus")


_R = {}


def after_segment(seg):
    rnd = random.Random(ord(seg) * 11)
    shores()
    sand_upgrade()
    valley_life(seg)
    if seg in ("A", "C", "E", "F", "G"):
        crew_dust()
    flocks = {"A": [((150, 220), 22, 90, 55), ((270, 60), 8, 40, 30)], "B": [((0, 10), 16, 70, 18, False)],
              "C": [((420, 230), 18, 120, 45), ((900, 230), 14, 80, 20, False)], "D": [((30, 90), 14, 60, 35)],
              "E": [((120, 300), 20, 110, 60)], "F": [((0, 150), 16, 160, 90)], "G": [((60, 40), 18, 70, 150)],
              "H": [((300, 0), 14, 120, 60)], "I": [((150, 60), 6, 90, 50)]}
    for k, f in enumerate(flocks.get(seg, [])):
        birds(f"birds{k}", f[0], f[1], f[2], f[3], seed=k + ord(seg), dark=(f[4] if len(f) > 4 else True))
    if seg == "A":                                               # the opening close-up: a busy foreground
        c0, d = A_HERO
        d = d.normalized()
        side = Vector((-d.y, d.x))

        def corridor(x, y):
            v = Vector((x, y)) - c0
            return abs(v.dot(side)) < 3.8 and -30 < v.dot(d) < 16
        pts = camp_points((c0.x - 40, c0.x + 30, c0.y - 30, c0.y + 35), 70, rnd, avoid=corridor)
        pts += features((c0.x - 40, c0.x + 30, c0.y - 30, c0.y + 35), rnd, shelters=3, heaps=3, jars_station=1, avoid=corridor)
        scatter_place("a_camp", VSETS["props"], pts)
    elif seg == "D":                                             # wet sand: water station, tools, shelter, spoil
        def path(x, y):
            return -20.0 < x < 6.0 and -3.0 < y < 3.6
        pts = camp_points((-30, 14, -12, 26), 110, rnd, avoid=path)
        pts += features((-30, 10, 4, 24), rnd, shelters=2, heaps=3, gypsum=1, jars_station=2, avoid=path)
        scatter_place("d_camp", VSETS["props"], pts, cell=1000)
        _fix_pour_stream()
        _busy_background_D(rnd)
    elif seg == "I":
        khafre_cap()
    if seg == "H":                                               # palms out of the monuments
        n = 0
        for o in list(bpy.data.objects):
            if o.name.startswith("palm") and o.name.endswith("_i"):
                x, y = o.location.x, o.location.y
                if any(f[0] < x < f[1] and f[2] < y < f[3] for f in FOOTPRINTS):
                    bpy.data.objects.remove(o, do_unlink=True)
                    n += 1
        log(f"palms removed from monuments: {n}")


def install(R, W, seg):
    """Route build_reel_v2 / build_still / kit / world_hq builders to the detailed versions."""
    MODE["seg"], MODE["ruin"] = seg, seg == "I"
    _R["mod"] = R
    if not _ORIG:
        _ORIG.update(box=R.box, block_piles=R.block_piles, pyramid_core=R.pyramid_core, white_pyramid=R.white_pyramid,
                     site=R.site, town=R.town, sledge=kit.sledge, stepped=S.stepped_pyramid, house=W._house)
    R.box = box
    R.block_piles = block_piles
    R.pyramid_core = pyramid_core
    R.white_pyramid = white_pyramid
    R.site = site
    R.town = town
    kit.sledge = sledge
    S.stepped_pyramid = stepped_pyramid
    W._house = house
    from worldkit import biome
    R.palm_variant = lambda seed: biome.palm(seed)                # detailed date palms everywhere
    props()                                                      # build the library once, up front
    log("installed: course blocks, ramp, piles, sledges, camps, quay, town, monuments")
