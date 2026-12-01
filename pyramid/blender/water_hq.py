"""Living water and boats for the GPU edition: the Nile, the canal (the "Khufu branch"), the harbour basin
and shot B's river become silty river water with moving waves, bank foam and Fresnel sky reflections
(worldkit.water); every boat gets a wake that follows it; travelling boats row, moored boats rest.

    import water_hq
    water_hq.install(seg)      # in reel_gpu.build(), once the shot is built and the valley lowered

Finds the water by its material (build_reel_v2.water() -> "nile"; the new materials keep a "nile_" prefix so
detail_hq's shore and valley code still recognise them) and the boats by the "wk_boat" property that
world_hq.boat() puts on each boat root.
"""
import time

import bpy
from mathutils import Vector

import world_hq as W
from worldkit import water

# The Nile flows north (+Y in the site layout) under the north wind; the canal and the harbour basin are
# almost still; shot B's river runs along X. wave_height: wind chop, crest to trough (m).
SURFACES = {
    "nile": dict(flow=(0.0, 0.6), wave_height=0.14),
    "river": dict(flow=(0.5, 0.0), wave_height=0.12),
    "canal": dict(flow=(-0.06, 0.0), wave_height=0.07),
    "canal_h": dict(flow=(-0.06, 0.0), wave_height=0.07),
    "harbour": dict(flow=(0.0, 0.0), wave_height=0.05),
}
WIND = (0.25, -1.0)                                   # the north wind: the chop runs south
MOVING = 0.3                                          # m/s: slower than this, a boat is moored


def log(*a):
    print("STAGE water_hq", *a, flush=True)


def _waters():
    out = []
    for o in bpy.context.scene.objects:
        m = o.active_material if o.type == "MESH" else None
        if m and m.name.startswith("nile") and o.get("wk_river") is None and not o.name.endswith("_bank"):
            out.append(o)
    return out


def _loc_at(ob, f):
    fcs = water._loc_curves(ob)
    return Vector([fcs[i].evaluate(f) if fcs and fcs[i] else ob.location[i] for i in range(3)])


def _cruise(root):
    """Keyed boats stand still before their first key (the shot's first frame): extrapolate their track so
    they are already under way at the cut and their wake is fully formed (same positions at the keys)."""
    fcs = water._loc_curves(root)
    for fc in (fcs or [])[:2]:
        if fc is None or len(fc.keyframe_points) < 2:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.extrapolation = "LINEAR"
        fc.update()


def _surface_under(p, surfs):
    best, bd = None, 1e18
    for s in surfs:
        x0, x1, y0, y1, _ = s["wk_river"]
        dx = max(x0 - p.x, 0.0, p.x - x1)
        dy = max(y0 - p.y, 0.0, p.y - y1)
        d = dx * dx + dy * dy
        if d < bd:
            best, bd = s, d
    return best


def install(seg=None, cruise=True):
    t0 = time.time()
    sc = bpy.context.scene
    waters = _waters()
    surfs = []
    for o in waters:
        cfg = SURFACES.get(o.name, dict(flow=(0.0, 0.0), wave_height=0.08))
        m = water.river_material(f"nile_{o.name}", "silty", cfg["flow"], WIND, cfg["wave_height"])
        surfs.append(water.river(o, others=waters, material=m))
    roots = [o for o in sc.objects if o.get("wk_boat") is not None and o.parent is None]
    f0, f1 = sc.frame_start, sc.frame_end
    n_row = n_moor = n_oars = 0
    for r in roots:
        if cruise:
            _cruise(r)
        vmax = max((v for _, v, _ in water.motion(r, (f0, f1))), default=0.0)
        moving = vmax > MOVING
        n_oars += W.bring_to_life(r, moving, f0, f1)
        n_row += moving
        n_moor += not moving
        if surfs:
            info = r["wk_boat"]
            water.wake(r, surface=_surface_under(_loc_at(r, f0), surfs), length=info["L"], beam=info["beam"],
                       frames=(f0, f1))
    log(f"{seg or ''}: {len(surfs)} water surface(s) {[s.name for s in surfs]}, {len(roots)} boats "
        f"({n_row} rowing, {n_moor} moored, {n_oars} oars keyed, {W.ROW_STATS['hands']} on the rowers' hands), wakes {len(roots) if surfs else 0}, "
        f"{time.time() - t0:.1f}s")
    return surfs, roots
