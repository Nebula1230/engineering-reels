"""Real elevation around Giza (NASA SRTM GL1, public domain) for the reel's far field.

The built near field stays procedural (reel_gpu.valley_z + LAND(): keep-flat zones, quarries, the escarpment at
x ~ 300 m); beyond it the ground is the real landscape: the plateau rising west and south-west behind the
pyramids, the Abu Rawash massif to the north-west, the desert edge running south toward Abusir and Saqqara, the
floodplain (flat ancient fields, no modern Cairo), and the Muqattam hills across the valley 12-20 km east.

    import dem_hq
    dem_hq.install(valley_z, VALLEY, _dunes)       # after valley_z / VALLEY exist
    z = dem_hq.far_relief(x, y)                    # drop-in for _relief(x, y) on terrain shots

Scene frame: Khufu's centre (29.979167 N, 31.134167 E) at (0, 0), +x true east, +y true north, 1 scene m = 1 m,
scene z 0 = 60 m above sea level (Khufu's base). Heights between the floodplain and the plateau are remapped so
the real floodplain (18 m asl) sits at the reel's VALLEY; the plateau and everything higher keep true heights.

The compressed layout: the reel's escarpment is a straight north-south line at x ~ 300 m with the plateau west
of it at every y; the real one runs ~150-400 m east of Khufu from y = +250 m down to -2500 m (the Sphinx and
the valley temples sit at its foot), and turns west ~400 m north of Khufu (the plateau ends there; the
floodplain reaches toward Abu Rawash). The reel's x ~ 300 m edge is therefore true east of the pyramids; what the layout compresses is the floodplain
(harbour, canal, the Nile at 1.6-2.3 km instead of ~8 km). The DEM is read through a smooth warp that moves its
plateau end ~180 m north (the reel builds the ramp and work zones to y ~ 650 m); valley_north() gives the
procedural near field the same north edge. The warp fades to nothing by ~4 km, so distant landmarks keep their
true bearings and distances. The DEM takes over from the procedural terrain between NEAR_IN
and NEAR_OUT metres from the built boxes (NEAR_BOXES).

Data: pyramid/assets/dem/giza_srtm_gl1.npz (processed grid, ~8 MB, ship it in the bundle); made on first use from
the engine's tiles (<worldkit data>/dem/srtm_gl1, fetched with `python3 -m worldkit.terrain fetch --lat 29.98
--lon 31.13 --radius-km 40`, no login). No credit line needed (US-government public domain).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.environ.get("WORLDKIT_ENGINE", os.path.expanduser("~/Documents/blender-worldkit-gpu"))
if os.path.isdir(ENGINE) and ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)
from worldkit import terrain  # noqa: E402

ANCHOR = (29.979167, 31.134167)                  # Khufu's centre (29 58' 45" N, 31 08' 03" E)
BASE_ASL = 60.0                                  # Khufu's base: scene z = 0
FLOOD_ASL = 18.0                                 # the floodplain in SRTM (2000 CE fields ~17-20 m asl)
RADIUS = 45000.0                                 # DEM square half-size (m): the cameras clip at 45 km
CELL = 30.0                                      # SRTM GL1 is 1 arc-second (~31 m N-S, ~27 m E-W here)
CACHE = os.path.join(os.path.dirname(HERE), "assets", "dem", "giza_srtm_gl1.npz")
VERSION = 4                                      # bump when the cleaning below changes

# the three big pyramids are in the surface model (+45 m bumps): erased before use (scene x, y, radius)
MONUMENTS = [(0.0, 0.0, 260.0), (-330.0, -342.0, 250.0), (-566.0, -739.0, 170.0)]

# where the procedural terrain rules: everything built (plateau site, harbour, fields, the Nile strip)
NEAR_BOXES = [(-700.0, 320.0, -900.0, 800.0),    # pyramid, quarries, ramp + work zones, town, Khafre/Menkaure
              (420.0, 2600.0, -2100.0, 2100.0),  # harbour, canal, fields (shot H: 340-2000 x +-2000); starts east
                                                 # of the escarpment so it does not hold the plateau flat
              (1450.0, 2450.0, -4100.0, 4100.0)]  # the Nile strip (water 1600-2300 x +-4000)
NEAR_IN, NEAR_OUT = 150.0, 1500.0               # procedural within NEAR_IN of a box, DEM beyond NEAR_OUT
NORTH_PUSH = 180.0                               # see warp()
CURVATURE_D0 = 4500.0                            # earth curvature (with refraction) beyond 4.5 km from Khufu

_S = {}


# ---------------------------------------------------------------- data
def _build_asl():
    """The cleaned DEM in metres above sea level (scene x, y): no pyramids, no modern buildings, flat fields."""
    paths = terrain.fetch_srtm(ANCHOR[0], ANCHOR[1], RADIUS / 1000.0 * 1.5)
    d = terrain.DEM.from_files(paths, ANCHOR[0], ANCHOR[1], radius=RADIUS, cell=CELL)
    for x, y, r in MONUMENTS:
        d.erase(x, y, r)
    d.opening(60.0)                              # buildings, tree rows, embankments narrower than ~150 m
    # the floodplain: wherever the ground stays low over ~1 km (a city is low somewhere in every km: streets,
    # canals, fields), and wherever a raised patch stands alone in the lowland (a dense quarter > 0.25 km2, an
    # embankment: not connected to the desert at some level), flatten everything to the fields' level; desert
    # slopes and hills keep their shape
    import numpy as np
    op = d.copy().opening(450.0).z
    low = (op < FLOOD_ASL + 9.0).astype(np.float32)
    isl = np.zeros_like(low)
    for t in (7.0, 13.0, 19.0, 27.0, 37.0):
        isl = np.maximum(isl, d.islands(FLOOD_ASL + t, core=1500.0, min_area=250000.0))
    isl *= op < FLOOD_ASL + 22.0                 # only in the lowland (a summit is not a town)
    isl = terrain.DEM(isl, d.x0, d.y0, d.cell).max_filter(150.0).z    # with its fringe
    m = terrain.DEM(np.maximum(low, isl), d.x0, d.y0, d.cell).lowpass(90.0).z
    flat = d.copy().flatten_below(FLOOD_ASL + 6.0, FLOOD_ASL, knee=6.0).z
    d.z = (m * FLOOD_ASL + (1.0 - m) * flat).astype(np.float32)
    d.lowpass(30.0)
    d.meta.update(version=VERSION, base_asl=BASE_ASL, flood_asl=FLOOD_ASL)
    return d


def dem_asl():
    """The cleaned grid (cached in CACHE; rebuilt from the tiles when missing or outdated)."""
    if "asl" in _S:
        return _S["asl"]
    d = None
    if os.path.exists(CACHE):
        d = terrain.DEM.load(CACHE)
        if d.meta.get("version") != VERSION:
            d = None
    if d is None:
        d = _build_asl()
        d.save(CACHE)
    _S["asl"] = d
    return d


def to_scene(h, valley):
    """Metres asl -> scene z: the floodplain at `valley`, Khufu's base at 0, higher ground true."""
    if h >= BASE_ASL:
        return h - BASE_ASL
    if h <= FLOOD_ASL:
        return valley
    return valley + (h - FLOOD_ASL) * (0.0 - valley) / (BASE_ASL - FLOOD_ASL)


# ---------------------------------------------------------------- the compressed layout
def warp(x, y):
    """Scene point -> where to read the DEM. The real escarpment east of the pyramids is already where the reel
    has it (x ~ 150-400 m from y = +250 down to -2500 m); the plateau's north end is not: the real one is ~400 m
    north of Khufu, the reel builds the ramp and work zones up to y ~ 650 m. So the DEM is read ~180 m further
    south around there (its north edge appears ~180 m further north). Smooth (|gradient| < 0.1, never folds),
    gone by ~4 km, so distant landmarks keep their true bearings and distances."""
    return x, y - NORTH_PUSH * math.exp(-((x + 200.0) ** 2 + (y - 900.0) ** 2) / 1800.0 ** 2)


NORTH_EDGE = 740.0                               # the reel's plateau ends here (procedural, see valley_north)


def valley_north(valley_z, valley):
    """Optional wrapper for reel_gpu.valley_z: the plateau also ends to the north (a rough face down to the
    floodplain at y ~ NORTH_EDGE, wrapping round the north-east corner), as the real one does, so the near field
    meets the DEM's floodplain north of the site instead of ramping down across the blend."""
    from mathutils import Vector, noise

    def vz(x, y):
        z = valley_z(x, y)
        # follows the real edge (read through warp): ~740 m north of Khufu, receding south-west of x ~ -300 m
        e = NORTH_EDGE + 30.0 * noise.noise(Vector((x / 240.0, 7.7, 0.0))) - 240.0 * _smooth((-300.0 - x) / 500.0)
        width = 34.0 + 10.0 * noise.noise(Vector((x / 90.0, 3.1, 0.0)))
        t = _smooth((y - e) / width)
        if t <= 0.0:
            return z
        crag = 2.2 * noise.noise(Vector((x / 14.0, y / 14.0, 5.0))) * 4.0 * t * (1.0 - t)
        return min(z, valley * t + crag)
    return vz


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def install(valley_z, valley, near_relief):
    """valley_z(x, y): the reel's procedural escarpment (wrapped by valley_north or not); valley: its floodplain
    z (reel_gpu.VALLEY); near_relief: the procedural relief it had before (the far dunes), kept in the near field
    and faded out across the blend. Loads the cleaned DEM (~0.1 s from the cache)."""
    _S["valley_z"], _S["valley"], _S["near"] = valley_z, float(valley), near_relief
    _S["w"] = terrain.box_weight(NEAR_BOXES, NEAR_IN, NEAR_OUT)
    _S["ground"] = terrain.blend_heights(lambda x, y: valley_z(x, y) + near_relief(x, y), far_z, _S["w"])
    dem_asl()


def far_z(x, y):
    """The real ground at a scene point (scene z, warped, curvature included)."""
    d = _S["asl"]
    wx, wy = warp(x, y)
    z = to_scene(d.height(wx, wy), _S["valley"])
    return z - terrain.curvature_drop(math.hypot(x, y), d0=CURVATURE_D0)


def weight(x, y):
    return _S["w"](x, y)


def ground_z(x, y):
    """The whole ground: procedural near field, real far field (before LAND()'s landforms, which still add on top
    and fade in their keep-flat zones)."""
    return _S["ground"](x, y)


def far_relief(x, y):
    """Drop-in for reel_gpu._relief on terrain shots: ground_z minus the procedural escarpment (which
    terrain_z / build_terrain_patch add back), so terrain_z = ground_z + LAND().relief everywhere."""
    if _S["w"](x, y) <= 0.0:
        return _S["near"](x, y)
    return _S["ground"](x, y) - _S["valley_z"](x, y)
