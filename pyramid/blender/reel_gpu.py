"""GPU edition of the pyramid reel: the "follow one block" story (story_gpu.py, 10 shots, 72 s), rendered with
Cycles on a GPU at maximum detail. A blender-worldkit scene module:

    python3 <blender-worldkit>/scripts/job.py            (from pyramid/gpu/, which holds job.json)

render.py imports this file and calls build(quality, ["--seg", "A"]). On top of the Eevee shots it adds:
  - 4k Poly Haven scans (downloaded once on the GPU machine) and true displacement (sand, stone, mud brick)
  - a dense ground grid diced to ~1 px by Cycles adaptive subdivision, with distant dunes on the horizon
  - bevelled edges on every block, course, house and quay (edges catch the light)
  - scattered rubble, stones and boulders (Poly Haven models, OpenScatter, camera-culled)
  - path-traced aerial haze, river mist and dust plumes behind the sledges (worldkit.volumes)
  - everyone animated: motion-captured agents (agents.py) replace every frozen pose: walkers, jar carriers,
    talkers, sweepers, diggers, rowers, cheering crews, rope haulers; skinned pleated kilts, better skin
  - subdivided hero bodies, a light handheld camera on the ground shots
  - no plain boxes (detail_hq.py): pyramids of individual cut blocks with masons' marks, ramp walls, sleepers and
    stairs, stockpiles, sledges, work camps, quay, galleries, Wall of the Crow, temple, queens' pyramids, mastabas
  - Cycles GPU preset (gpu_preview / gpu_final / gpu_max): OptiX, OIDN, motion blur, depth of field
Every optional piece (downloads, scatter, handheld) degrades to "skipped" with a log line, never a crash.
"""
import math
import os
import sys
import time

os.environ["PYRAMID_IMPORT"] = "1"                          # import build_reel_v2 without rendering
os.environ.setdefault("PYRAMID_TEX_RES", "4k")
os.environ.setdefault("PYRAMID_DISPLACE", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# human-made Sketchfab models (CC BY, credited in OUT/CREDITS.md) ship in the bundle: no token needed to render
os.environ.setdefault("WORLDKIT_SKETCHFAB", os.path.join(os.path.dirname(HERE), "assets", "sketchfab"))
# no credit line on this video for now: public-domain (CC0) models only; set "cc0,by" to bring the CC BY ones back
os.environ.setdefault("WORLDKIT_ALLOW_LICENSES", "cc0")
# mix in AI-reconstructed objects (open-source TRELLIS on our GPU, from CC0 museum photos) when they were generated
os.environ.setdefault("WORLDKIT_ALLOW_AI", "1")
os.environ.setdefault("WORLDKIT_GEN3D", os.path.join(os.path.dirname(HERE), "assets", "gen3d"))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, noise  # noqa: E402

import build_reel_v2 as R  # noqa: E402   (also runs build_still's factory reset: import before building)
import agents as A  # noqa: E402
import world_hq as W  # noqa: E402
import detail_hq as D  # noqa: E402
import story_gpu as ST  # noqa: E402   the "follow one block" story: spans, shots, our block, screen tracks
import people as P  # noqa: E402
from worldkit import finish, volumes  # noqa: E402

T0 = time.time()


def log(*a):
    print("STAGE", f"{time.time() - T0:6.1f}s", *a, flush=True)


# ---------------------------------------------------------------- ground: dense grid + dunes + true displacement
SITE = Vector((800.0, 0.0))                                 # centre of everything built at z = 0


def _dunes(x, y):
    """0 where the site, fields and the Nile are; low dunes far out on the plateau and the desert."""
    if 1450.0 < x < 2450.0:                                  # the Nile valley strip stays flat
        return 0.0
    d = (Vector((x, y)) - SITE).length
    k = min(1.0, max(0.0, (d - 3200.0) / 3000.0))
    k = k * k * (3 - 2 * k)
    if k == 0.0:
        return 0.0
    n = noise.noise(Vector((x / 900.0, y / 900.0, 0.3))) * 0.7 + noise.noise(Vector((x / 260.0, y / 260.0, 1.7))) * 0.3
    return 9.0 * k * (n + 0.35)


def upgrade_ground(terrain=False):
    """Swap every ground plane for a 400 x 400 grid (same size, so the object-space textures keep their scale)
    with dunes far out, and turn on adaptive subdivision so its displacement map becomes real relief.
    terrain: also the escarpment and the floodplain (a detailed patch replaces the grid around the site)."""
    n = 0
    for ob in list(bpy.data.objects):
        if ob.type != "MESH" or not ob.name.startswith("Plane") or len(ob.data.vertices) != 4:
            continue
        xs = [v.co.x for v in ob.data.vertices]
        size = max(xs) - min(xs)
        if size < 1000:
            continue
        me = bpy.data.meshes.new(ob.name + "_grid")
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=400, y_segments=400, size=size / 2)
        for v in bm.verts:
            w = ob.matrix_world @ v.co
            v.co.z = terrain_z(w.x, w.y, terrain) / max(ob.scale.z, 1e-6)
        if terrain:                                          # the detailed patch covers the site: cut it out here
            x0, x1, y0, y1 = PATCH
            inside = []
            for f in bm.faces:
                c = ob.matrix_world @ f.calc_center_median()
                if x0 < c.x < x1 and y0 < c.y < y1:
                    inside.append(f)
            bmesh.ops.delete(bm, geom=inside, context="FACES")
        bm.to_mesh(me)
        bm.free()
        for m in ob.data.materials:
            me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = True
        ob.data = me                                         # far ground: displacement acts as bump only
        n += 1
    if terrain and n:
        build_terrain_patch()
    elif n and DETAIL_PATCH.get(R.SEG):
        build_detail_patch(*DETAIL_PATCH[R.SEG])
    log(f"ground: {n} plane(s) -> 400x400 grid, dunes, adaptive displacement" + (", plateau + escarpment + valley" if terrain else ""))


# ---------------------------------------------------------------- plateau, escarpment and the Nile valley
# The real site: the pyramids stand on the Giza plateau; the harbour, the canal (the "Khufu branch"), the
# fields and the Nile lie on the floodplain below a limestone escarpment. The reel's layout is compressed,
# so the escarpment is placed between the work site (x < ~300 m) and the harbour (x > 330 m).
VALLEY = -30.0
TERRAIN_SEGS = {"A", "C", "E", "F", "G", "H", "I"}
PATCH = (-600.0, 2600.0, -2600.0, 2600.0)                    # detailed terrain around the site (8 m grid)


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def edge_x(y):
    """x of the escarpment top at y: wavy, stepped back around the harbour so the quay sits on the floodplain."""
    base = 300.0 + 22.0 * noise.noise(Vector((y / 260.0, 4.1, 0.0)))
    harbour = _smooth((y - 60.0) / 60.0) * (1.0 - _smooth((y - 340.0) / 60.0))
    return base * (1 - harbour) + 255.0 * harbour


def valley_z(x, y):
    """0 on the plateau, VALLEY on the floodplain, a rough limestone face between; a gentle slope where the
    causeway runs down (|y| < 25 m)."""
    e = edge_x(y)
    notch = 1.0 - _smooth((abs(y) - 25.0) / 30.0)
    width = 26.0 + 8.0 * noise.noise(Vector((y / 90.0, 1.3, 0.0))) + 150.0 * notch
    t = _smooth((x - e) / width)
    crag = 2.2 * noise.noise(Vector((x / 14.0, y / 14.0, 2.0))) * 4.0 * t * (1.0 - t) * (1.0 - notch)
    return VALLEY * t + crag


import dem_hq  # noqa: E402   real elevation beyond the site (NASA SRTM, public domain)

valley_z = dem_hq.valley_north(valley_z, VALLEY)            # the plateau also ends ~740 m north, as the real one


def _relief(x, y):
    """Terrain shots: the real landscape beyond the site (dem_hq); other shots: the old dunes."""
    return dem_hq.far_relief(x, y) if TERRAIN["on"] else _dunes(x, y)


def terrain_z(x, y, terrain):
    return _relief(x, y) + (valley_z(x, y) + LAND().relief(x, y) if terrain else 0.0)


_LAND = {}


def LAND():
    """The plateau's landforms (worldkit.terrain): quarries, bedrock outcrops, wadis down the escarpment,
    dunes to the west, spoil mounds, a gentle undulation; everything built stays on level ground."""
    if "T" in _LAND:
        return _LAND["T"]
    from worldkit import terrain
    T = terrain.Terrain(seed=7)
    for r in ((-200, 200, -200, 200), (-130, 270, 90, 620), (30, 310, -10, 310), (75, 305, -290, -150),
              (100, 345, -215, 70), (-400, -120, -560, -280), (240, 2600, -2600, 2600), (-215, -110, 0, 470)):
        T.keep_flat(*r, falloff=35.0)                          # pyramid, ramp + work zones, hero path, town,
    T.quarry(-345, -215, -95, 115, depth=12.0, terraces=4)     # monuments, Khafre (shot I), harbour/valley
    T.quarry(-110, 40, -430, -335, depth=8.0, terraces=3)
    T.outcrops((-1500, -230, -1800, 1800), n=70)
    T.outcrops((-400, 230, -1500, -620), n=25)
    T.wadi([(-1400, -820), (-600, -700), (0, -760), (300, -700)], width=22, depth=7)
    T.dunes((-2600, -900, -2600, 2600), amp=5.0, wavelength=140, direction=35)
    T.mounds((-300, -140, 140, 460), n=10)                     # spoil heaps beside the work
    T.mounds((-220, 220, -330, -230), n=8)
    T.roughness(0.4, 22.0, where=lambda x, y: valley_z(x, y) > -0.5)
    _LAND["T"] = T
    return T


def _terrain_materials():
    sand = bpy.data.materials.get("plateau") or S_pbr("plateau", "sandy_gravel", 1.6, tint=(1.0, 0.82, 0.58), tint_mix=0.55, bright=1.15)
    rock = S_pbr("cliff_rock", "rock_face_03", 7.0, tint=(1.0, 0.86, 0.66), tint_mix=0.55, bright=1.15)
    silt = S_pbr("silt_floor", "sandy_gravel", 1.4, tint=(0.62, 0.50, 0.36), tint_mix=0.7, bright=0.85)
    return [sand, rock, silt]


def S_pbr(*a, **k):
    import build_still as S
    return S.pbr(*a, **k)


FINE = (-700.0, 700.0, -800.0, 800.0)                          # 2.5 m relief where the cameras fly


def build_terrain_patch():
    """The site's terrain (worldkit.terrain): fine 2.5 m geometry around the site, 8 m beyond."""
    T = LAND()
    T.base = lambda x, y: _relief(x, y) + valley_z(x, y)

    from worldkit import terrain
    res = os.environ.get("PYRAMID_TEX_RES", "2k")
    try:                                                         # one smoothly blended material: no per-face edges
        blend = terrain.blend_material("terrain_blend", [
            dict(asset="sandy_gravel", tile=1.6, tint=(1.0, 0.86, 0.66), tint_mix=0.5, bright=1.15, sat=0.8, macro=True, ripples=True),
            dict(asset="rock_face_03", tile=7.0, tint=(1.0, 0.88, 0.70), tint_mix=0.5, bright=1.1, sat=0.7, mask=("slope", 0.88, 0.72), jitter=0.08),
            dict(asset="sandy_gravel", tile=1.4, tint=(0.60, 0.48, 0.34), tint_mix=0.75, bright=0.82, mask=("below", VALLEY + 1.6, VALLEY + 0.4), jitter=0.06),
        ], res=res)
        mats, classify = [blend], (lambda x, y, z, n: 0)
    except Exception as e:                                       # offline: per-face materials as before
        log(f"blended terrain material skipped ({type(e).__name__}: {e})")
        mats = _terrain_materials()

        def classify(x, y, z, n):
            if n.z < 0.8:
                return 1
            if z < VALLEY + 0.5 and x > edge_x(y) + 25:
                return 2
            return 0
    objs = T.build("terrain_patch", PATCH, cell=8.0, fine=FINE, fine_cell=2.5, materials=mats, classify=classify)
    T.base = lambda x, y: 0.0
    return objs[0]


# close-up shots without the valley: a small 1 m grid where the camera sees sand at a few metres
DETAIL_PATCH = {"D": (-40.0, 25.0, -25.0, 25.0), "B": None}


def build_detail_patch(x0, x1, y0, y1, cell=1.0):
    """Fine ground just above the far ground (+2 mm), diced by adaptive subdivision: real sand relief."""
    sand = bpy.data.materials.get("plateau")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=int((x1 - x0) / cell), y_segments=int((y1 - y0) / cell), size=0.5)
    for v in bm.verts:
        v.co = (x0 + (v.co.x + 0.5) * (x1 - x0), y0 + (v.co.y + 0.5) * (y1 - y0), 0.002)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("detail_patch")
    bm.to_mesh(me)
    bm.free()
    if sand:
        me.materials.append(sand)
    ob = bpy.data.objects.new("detail_patch", me)
    bpy.context.scene.collection.objects.link(ob)
    finish.adaptive_subdivision(ob, dicing_rate=1.0)
    log(f"detail patch {x1 - x0:.0f} x {y1 - y0:.0f} m at {cell} m, adaptive displacement")
    return ob


def _center(ob):
    if ob.type == "MESH" and ob.data.vertices:
        cs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        return sum(cs, Vector()) / 8.0
    return ob.matrix_world.translation.copy()


def lower_valley():
    """Move everything built on the floodplain (water, fields, quay, boats, palms, people) down to it."""
    skip = {"terrain_patch", "detail_patch", "Target", "Focus"}
    n = 0
    for ob in list(bpy.context.scene.objects):
        if ob.parent is not None or ob.name in skip or ob.type in {"CAMERA", "LIGHT"} or ob.name.startswith(("Plane", "scatter_")):
            continue
        c = _center(ob)
        if ob.name.startswith("causeway"):                       # drape it down the slope
            drape(ob)
            continue
        dz = valley_z(c.x, c.y)
        if abs(dz) < 0.05:
            continue
        ob.location.z += dz
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                if fc.data_path == "location" and fc.array_index == 2:
                    for kp in fc.keyframe_points:
                        kp.co[1] += dz
                        kp.handle_left[1] += dz
                        kp.handle_right[1] += dz
        n += 1
    log(f"valley: {n} objects lowered to the floodplain")


def drape(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    xs = [v.co.x for v in bm.verts]
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 1.0],
                              cuts=int((max(xs) - min(xs)) / 4), use_grid_fill=True)
    for v in bm.verts:
        w = ob.matrix_world @ v.co
        v.co.z += valley_z(w.x, w.y)
    bm.to_mesh(ob.data)
    bm.free()


# ---------------------------------------------------------------- bevels
_BEVEL_MATS = ("block", "white_block", "core_stone", "mudbrick", "chevron", "fallen", "causeway_stone",
               "deck_wood", "lintel", "mudbrick_hq", "mud_plaster", "roof_mud")


def add_bevels():
    """Rounded, light-catching edges on stone and brick boxes (one modifier; shared mesh data stays shared)."""
    n = 0
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.materials or any(m.type in ("BEVEL", "NODES") for m in ob.modifiers):
            continue
        if ob.get("detailed"):                              # detail_hq meshes carry their own bevels and chips
            continue
        names = [m.name.split(".")[0] for m in ob.data.materials if m]
        if not any(nm in _BEVEL_MATS for nm in names):
            continue
        dims = sorted(ob.dimensions)
        if dims[0] < 0.25 and dims[1] < 0.25:
            continue
        big = dims[2] > 60                                  # pyramid courses, ramps: wider, weathered edges
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width = 0.07 if big else min(0.035, dims[0] * 0.08)
        b.segments = 2
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(35)
        b.harden_normals = False
        n += 1
    log(f"bevels on {n} objects")


# ---------------------------------------------------------------- scatter (rubble, stones, boulders)
TERRAIN = {"on": False}


def _emitter(name, x0, x1, y0, y1):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    n = max(40, int(max(x1 - x0, y1 - y0) / 4))              # ~4 m cells: stones follow the escarpment
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=0.5)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0)
        v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0)
        v.co.z = terrain_z(v.co.x, v.co.y, TERRAIN["on"])
    # no stones on the water (preview C: boulders stuck out of the canal and the harbour basin): the emitter has
    # holes where the water surfaces already built lie (worldkit.biome.water_rects; sceneqa on_water checks it)
    from worldkit import biome
    wet = biome.water_rects(bpy.context.scene, pad=1.5)
    if wet:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if any(a < v.co.x < b and c < v.co.y < d for a, b, c, d in wet)],
                         context="VERTS")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = True                                   # only a surface to sample; never rendered itself
    ob.visible_camera = ob.visible_shadow = False
    return ob


def add_scatter(area, density=1.0, avoid=None, cull=350.0):
    """Stones and rubble across `area` (x0, x1, y0, y1), boulders sparser, all culled to the camera view."""
    try:
        from worldkit import polyhaven as ph, scatter
        em = _emitter("scatter_area", *area)
        stones = ph.model_collection(["namaqualand_stones_01", "stone_01"], "src_stones", res="2k", max_polys=2500)
        rocks = ph.model_collection(["boulder_01", "namaqualand_boulder_02"], "src_boulders", res="2k", max_polys=6000)
        kw = dict(avoid=avoid, avoid_distance=1.5) if avoid is not None else {}
        scatter.layer("stones", em, stones, density=0.035 * density, min_distance=0.4, seed=3, scale=(0.5, 1.6),
                      cull_distance=cull * 0.4, **kw)
        scatter.layer("rubble", em, stones, density=0.006 * density, min_distance=1.5, seed=5, scale=(1.6, 3.2),
                      cull_distance=cull, **kw)
        # boulders in loose groups of sizes, not a Poisson sprinkle of look-alikes (preview H: evenly spaced dark
        # dots on the sand): a short spacing and a wider size range
        scatter.layer("boulders", em, rocks, density=0.0004 * density, min_distance=3.5, seed=7, scale=(0.25, 1.4),
                      cull_distance=cull * 2, **kw)
        log(f"scatter: stones, rubble, boulders over {area}")
    except Exception as e:                                  # OpenScatter or the download missing: carry on
        log(f"scatter skipped ({type(e).__name__}: {e})")


# ---------------------------------------------------------------- atmosphere and people
def dust_behind(sledge_name, radius=2.4, height=1.3, density=0.2):
    sl = bpy.data.objects.get(sledge_name)
    if sl is None:
        return
    p = volumes.dust_plume(f"dust_{sledge_name}", (0.0, 0.0, 0.0), radius=radius, height=height, density=density)
    p.parent = sl
    p.location = (0.0, -1.6, 0.0)                           # behind the runners (sledge faces +Y locally)
    log(f"dust plume behind {sledge_name}")


def hero_bodies():
    n = 0
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith("mxbody") and not any(m.type == "SUBSURF" for m in ob.modifiers):
            s = ob.modifiers.new("smooth", "SUBSURF")
            s.levels, s.render_levels = 0, 1
            n += 1
    if n:
        log(f"subdivision on {n} hero bodies")


def handheld(influence):
    try:
        finish.handheld(bpy.context.scene.camera, "INVESTIGATION", influence=influence, scale=0.6, speed=0.8)
        log(f"handheld camera {influence}")
    except Exception as e:
        log(f"handheld skipped ({type(e).__name__}: {e})")


# ---------------------------------------------------------------- the project for worldkit.shot
# One build order for every shot (worldkit.shot.run): setup -> shot -> after_shot -> sky -> camera -> after_camera
# -> ground -> water -> detail -> scatter -> dust -> handheld -> GPU preset -> atmosphere. This file only says
# what each shot has (CONFIG) and plugs the pyramid's own pieces into the hooks.
FPS = 30
# nothing this file builds depends on the quality (dicing, volume steps, texture caps, resolution and samples are set
# at render time): the preview the audit approved is the very scene the final renders (scripts/buildkey.py)
BUILD_QUALITY_INDEPENDENT = "all"
SPANS = ST.SPANS
SHOTS = ST.SEGS
_SKY = {"A": "golden_hour", "Q": "morning", "B": "morning", "C": "noon", "D": "noon", "E": "noon", "G": "golden_hour",
        "H": "noon", "I": "dawn", "J": "morning"}       # F (timelapse) keeps its animated physical sky
CONFIG = {
    "A": dict(scatter=(-300, 500, -150, 650), handheld=0.25),       # no plume: the camera rides behind the sledge
    "Q": dict(dust=["q_haul_sledge"], handheld=0.15, scatter=(-110, 60, -70, 70)),
    "B": dict(),
    "C": dict(scatter=(-200, 700, -200, 700)),
    "D": dict(scatter=(-90, 50, -60, 80), dust=["wet_sledge"], handheld=0.3, avoid=(-16.0, 4.0, -2.5, 3.0)),
    "E": dict(scatter=(-250, 500, -200, 700)),
    "F": dict(scatter=(-500, 500, -500, 700)),
    "G": dict(scatter=(-300, 700, -300, 800)),
    "H": dict(scatter=(-400, 400, -400, 400), light_subject="white_pyramid"),
    "I": dict(scatter=(-350, 350, -500, 350)),
    "J": dict(handheld=0.12),
}
# what each shot must show (worldkit.shot -> camera.finalize logs, worldkit.sceneqa checks after every build):
# subjects = objects that stay whole in frame ("@focus": the focused mark), min_people = readable people (>= 6 px tall at 1920) in frame
# (on min_people_share of the sampled frames: I only reaches today's visitors after the wipe, high on the face before)
_SHOW = {"A": dict(subjects=["@focus"], min_people=8),
         "Q": dict(min_people=8, min_people_share=0.6, frame_window=(4.0, 9.6)),   # the crane leaves the block at 9.6 s
         "B": dict(subjects=["hero_block"], min_people=3),
         "C": dict(subjects=["Pyramid*|core*"], min_people=30), "D": dict(subjects=["@focus"], min_people=4),
         "E": dict(min_people=40), "F": dict(min_people=30), "G": dict(min_people=10), "H": dict(min_people=15),
         "I": dict(min_people=10, min_people_share=0.4), "J": dict(subjects=["@focus"], min_people=2)}
for _k, _v in _SHOW.items():
    CONFIG[_k].update(_v)
# light cards (worldkit.lighting): what each shot lights beyond the sun and sky, (subject, kind, strength)
CARDS = {"A": [("mark", "kicker", 0.6), ("block", "rim", 0.8)], "Q": [("mark", "kicker", 0.5)],
         "D": [("block", "rim", 0.8), ("block", "fill", 0.4), ("mark", "kicker", 0.5)], "J": [("mark", "kicker", 0.4)]}
# light continuity (worldkit.shot cfg["light"]): the shots of one sequence share one light; only time jumps change it
LIGHTS = {
    "journey": dict(name="journey", mood="morning", el=32.0, irradiance=6.8, exposure=0.12),   # quarry -> river -> Giza
    "summit": dict(name="summit", mood="golden_hour", el=18.0, irradiance=7.0, exposure=0.2),
    # the finished casing fills H: the sun is aimed so one visible face is lit and the next one shaded
    # (worldkit.lightmodel), never both alike (2026-12-03 preview: one flat grey-white plane)
    "complete": dict(name="complete", mood="noon", el=40.0, irradiance=8.0, exposure=-0.1, az="model"),
    "today": dict(name="today", mood="dawn", el=14.0, irradiance=6.5, exposure=0.1),
    "cairo": dict(name="cairo", mood="morning", el=30.0, irradiance=6.5, exposure=0.1),
}
SEQUENCES = {"journey": "AQBCDE", "summit": "G", "complete": "H", "today": "I", "cairo": "J"}   # F: animated timelapse sky
_RING = {"C": (23.4, 26.0), "E": (38.2, 41.0), "F": (41.3, 51.0), "H": (60.2, 64.5), "I": (63.5, 69.0), "J": (69.3, 71.6)}
from worldkit.kits.egypt_ok import palette as _palette   # sand and stone: one albedo per class in every shot
for _c in CONFIG.values():
    _c["palette"] = (_palette.PALETTE, _palette.RULES)
for _seq, _shots in SEQUENCES.items():
    for _k in _shots:
        CONFIG[_k]["light"] = LIGHTS[_seq]
for _k, _c in CONFIG.items():
    _c.setdefault("sky", _SKY.get(_k))
    if _k in _RING:
        _c["frame_window"] = _RING[_k]                   # framing checks measure the overlay ring's window
    _c["terrain"] = _k in TERRAIN_SEGS
    _c["clip_start"] = 0.1 if _k in ("A", "D", "G", "Q", "J") else 0.5


def _avoid_box(x0, x1, y0, y1):
    return _emitter("scatter_avoid", x0, x1, y0, y1)


def setup(ctx):
    seg = ctx.seg
    ST.install(R)                                           # the story's spans and shots
    R.SEG = seg
    log(f"segment {seg} ({ctx.quality}), textures {os.environ['PYRAMID_TEX_RES']}, displacement on")
    R.BODIES = P.body_variants(6, seed=11)
    A.load_or_build()                                       # everyone moves: poses become motion-captured agents
    a, b = R.SPANS[seg]
    A.install(frames=(R.F(a) - 10, R.F(b) + 10))
    W.install(R)                                            # detailed boats and workers' town
    D.install(R, W, seg)                                    # no boxes left: blocks, ramp, piles, sledges, camps, monuments
    log("agents + detailed boats/town/blocks installed")


def after_shot(ctx):
    D.after_segment(ctx.seg)


def after_camera(ctx):
    ST.after_camera(ctx.seg)                                # focus on the mark, screen tracks for the overlay
    if CARDS.get(ctx.seg):                                  # rim / fill / kicker cards, placed for mid-shot
        from worldkit import lighting
        mid = (ctx.scene.frame_start + ctx.scene.frame_end) // 2
        for subject, kind, strength in CARDS[ctx.seg]:
            ob = ST.HERO.get(subject)
            if ob is not None:
                lighting.card(ob, kind=kind, strength=strength, follow=True, frame=mid,
                              name=f"card_{ctx.seg}_{subject}_{kind}")


def ground(ctx):
    TERRAIN["on"] = ctx.cfg["terrain"]
    if TERRAIN["on"]:
        dem_hq.install(valley_z, VALLEY, _dunes)
    upgrade_ground(terrain=TERRAIN["on"])
    if TERRAIN["on"]:
        lower_valley()
        # the relief changed the ground under people placed earlier: put them (and crew roots) back on it
        from worldkit import passes
        sc = bpy.context.scene
        grounds = [o for o in sc.objects if o.type == "MESH" and passes.class_of(o) == "ground"]
        roots = [o for o in sc.objects if o.type == "EMPTY" and o.parent is None
                 and any(c.name.startswith("ag_") for c in o.children)]
        if grounds:
            n = A.AG.drop_to_ground(grounds, roots=roots)
            print(f"[ground] {n} people / crews put back on the relief", flush=True)
    if ctx.seg == "A" and getattr(D, "A_HERO", None) and bpy.data.materials.get("terrain_blend"):
        from worldkit import terrain                         # haul tracks along the hero road
        c0, d = D.A_HERO
        terrain.add_tracks(bpy.data.materials["terrain_blend"], [[tuple(c0 - d * 80), tuple(c0 + d * 40)]], width=7.0)
    D.ground_tracks()                                       # the site's haul roads, painted into the same ground (calls accumulate)


def water(ctx):
    import water_hq                                         # living water: river surfaces, wakes, rowing boats
    water_hq.install(ctx.seg)


def detail(ctx):
    add_bevels()
    hero_bodies()


def scatter(ctx):
    avoid = _avoid_box(*ctx.cfg["avoid"]) if ctx.cfg.get("avoid") else None
    add_scatter(ctx.cfg["scatter"], avoid=avoid)


def dust(ctx, name):
    dust_behind(name)


def preset(ctx):
    # bound the tessellation (an unbounded run hit 11 GB on the summit shot): ~6 cm on an 8 m terrain cell,
    # coarse outside the view, a bit coarser for previews
    sc = ctx.scene
    c = sc.cycles
    c.max_subdivisions = 7
    c.offscreen_dicing_scale = 30.0
    sc["wk_dicing_scale"] = 1.5                     # x finish.DICING_RATE at render time: 1.5 px final, 3 px preview
    from worldkit import finish
    finish.render_detail(sc, ctx.quality)
    sc.render.film_transparent = False


def atmosphere(ctx):
    import atmos_hq                                         # aerial perspective, sun shafts, mist, heat shimmer
    atmos_hq.install(ctx.seg, ctx.quality)


def build(quality, args):
    from worldkit import shot
    sc = shot.run(sys.modules[__name__], quality, args)
    # control passes (depth, normals, line art, people mask) for the AI realism pass, on previews and finals
    from worldkit import passes                      # every quality: the realism pass and the continuity read them
    passes.enable(sc, classes=True, class_rules=CLASS_RULES)       # + the class mask for colour continuity
    return sc


# colour continuity (worldkit.passes classes -> worldkit.continuity): this video's monuments and ground by name
CLASS_RULES = [("hero", ["hero_block*", "ourE*"]),
               ("monument", ["Pyramid*", "*pyramid*", "core_*", "casing*", "ramp", "ramp_*", "crow_wall*", "Sphinx*",
                             "causeway*", "qgrid_*"]),
               ("ground", ["valley*", "quarry_ground*", "q_ramp*", "wet_strip*"])]
