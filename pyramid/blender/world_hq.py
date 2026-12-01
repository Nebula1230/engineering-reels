"""Built world, GPU edition: boats and the workers' town with real construction detail (replaces the boxes).

    import world_hq as W
    W.install(R)           # R = build_reel_v2: R.boat and R.town now build the detailed versions

Boats (Old Kingdom cargo boats, after the Khufu boat and the Wadi al-Jarf finds): planked hull and deck,
gunwale rails, two steering oars, side oars with rowers facing the stern, mast stays and sheets, a deck cabin
of wood and reed mats on the big boats. The original hull, mast, sail and cargo from build_reel_v2 are kept.

Town (after the excavated workers' town, Heit el-Ghurab): mud-brick or plastered houses with door openings
and wooden lintels, roofs of palm logs and mud with a parapet and protruding beams, window slits;
bakeries with domed ovens, stacks of bell-shaped bread moulds, storage jars and smoke.
Everything is procedural geometry with Poly Haven scans (CC0); nothing AI-generated.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

import build_still as S
import kit

_ORIG = {}


def _mat(name, tex, tile, tint, mix, bright, rough_add=0.0):
    m = bpy.data.materials.get(name)
    return m or S.pbr(name, tex, tile, tint=tint, tint_mix=mix, bright=bright, rough_add=rough_add)


def planks():
    return _mat("hull_planks", "brown_planks_03", 1.6, (0.55, 0.36, 0.22), 0.45, 0.95)


def rough_wood():
    return _mat("rough_beams", "rough_wood", 1.2, (0.62, 0.44, 0.28), 0.35, 1.0)


def mudbrick():
    return _mat("mudbrick_hq", "clay_block_wall", 2.4, (0.86, 0.66, 0.46), 0.5, 1.1)


def plaster():
    return _mat("mud_plaster", "clay_plaster", 2.0, (0.92, 0.78, 0.60), 0.45, 1.05)


def roof_mud():
    return _mat("roof_mud", "sandy_gravel", 1.2, (0.70, 0.55, 0.40), 0.6, 0.9)


def reed_mat():
    m = bpy.data.materials.get("reed_mat")
    if m is None:
        m = bpy.data.materials.new("reed_mat")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.62, 0.50, 0.30, 1)
        b.inputs["Roughness"].default_value = 0.85
        w = nt.nodes.new("ShaderNodeTexWave")
        w.inputs["Scale"].default_value = 60.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.4
        nt.links.new(w.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _cyl(name, p0, p1, r, mat, parent=None, verts=10):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(p0 + p1) / 2, vertices=verts)
    o = bpy.context.object
    o.name = name
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


# ---------------------------------------------------------------- boats
def boat(name, loc, heading, L=20.0, cargo=4, crew=5, sail=True, seed=0, white=True):
    rnd = random.Random(seed + 101)
    root = _ORIG["boat"](name, (0, 0, 0), 0.0, L=L, cargo=cargo, crew=max(1, crew // 2), sail=sail, seed=seed, white=white)
    W, Dp = L * 0.16, L * 0.08
    hull, deck = bpy.data.objects.get(f"{name}_hull"), bpy.data.objects.get(f"{name}_deck")
    if hull:
        hull.data.materials.clear()
        hull.data.materials.append(planks())
        for p in hull.data.polygons:
            p.use_smooth = True
        sol = hull.modifiers.new("planks", "SOLIDIFY")
        sol.thickness = 0.06
    if deck:
        deck.data.materials.clear()
        deck.data.materials.append(planks())

    def sheer(u):
        w = W * (math.sin(math.pi * u) ** 0.55) + 0.05
        z = Dp + 2.2 * (2 * u - 1) ** 6 * L * 0.05
        return w, z
    wood = rough_wood()
    for s in (-1, 1):                                        # gunwale rails
        pts = []
        for i in range(17):
            u = 0.04 + 0.92 * i / 16
            w, z = sheer(u)
            pts.append((-L / 2 + L * u, s * w, z + 0.05))
        r = kit.rope(f"{name}_rail{s}", pts, radius=0.05)
        r.data.materials.clear()
        r.data.materials.append(wood)
        r.parent = root
    for s in (-1, 1):                                        # steering oars at the stern
        w, z = sheer(0.08)
        _cyl(f"{name}_steer{s}", (-L * 0.40, s * w * 0.9, z + 1.2), (-L * 0.52, s * (w + 0.9), -0.6), 0.07, wood, root)
    n_oars = max(2, int(L / 4.5))
    for i in range(n_oars):                                  # side oars + rowers facing the stern
        u = 0.30 + 0.45 * i / max(1, n_oars - 1)
        x = -L / 2 + L * u
        w, z = sheer(u)
        for s in (-1, 1):
            _cyl(f"{name}_oar{i}{s}", (x, s * (w - 0.2), z + 0.5), (x - 0.8, s * (w + W * 1.5), -0.3), 0.04, wood, root, 8)
            if i % 2 == 0:
                import people as P
                p = P.person(None, "lever", (x + 0.3, s * (w - 0.8), Dp), math.pi / 2 + rnd.uniform(-0.15, 0.15),
                             seed=rnd.randrange(10 ** 6))
                p.parent = root
    if sail:                                                 # stays and sheets
        mast_top = (L * 0.08, 0.0, Dp + L * 0.55)
        for end in ((L * 0.46, 0.0, sheer(0.96)[1]), (-L * 0.42, 0.0, sheer(0.06)[1] + 0.3)):
            r = kit.rope(f"{name}_stay", [mast_top, end], radius=0.018)
            r.parent = root
        for s in (-1, 1):
            r = kit.rope(f"{name}_sheet{s}", [(L * 0.08, s * W * 1.45, Dp + L * 0.55 * 0.35), (-L * 0.25, s * W * 0.7, Dp + 0.3)],
                         radius=0.012)
            r.parent = root
    if L >= 18:                                              # deck cabin: wooden frame, reed-mat walls and roof
        x0, x1 = -L * 0.34, -L * 0.20
        bm = bmesh.new()
        S.add_box(bm, x0, x1, -W * 0.45, W * 0.45, Dp, Dp + 1.55)
        me = bpy.data.meshes.new(f"{name}_cabin")
        bm.to_mesh(me)
        bm.free()
        cab = bpy.data.objects.new(f"{name}_cabin", me)
        bpy.context.scene.collection.objects.link(cab)
        me.materials.append(reed_mat())
        cab.parent = root
        for cx in (x0, x1):
            for cy in (-W * 0.47, W * 0.47):
                _cyl(f"{name}_post", (cx, cy, Dp), (cx, cy, Dp + 1.7), 0.05, wood, root, 6)
    root.location = loc
    root.rotation_euler = (0, 0, heading)
    return root


# ---------------------------------------------------------------- town
def _house(name, x, y, w, d, h, rnd, door_side=-1):
    """One mud-brick house as a single mesh: four walls with a door gap, a roof slab, a parapet."""
    t = 0.45
    bm = bmesh.new()
    x0, x1, y0, y1 = x - w / 2, x + w / 2, y - d / 2, y + d / 2
    S.add_box(bm, x0, x1, y1 - t, y1, 0, h)                    # back wall
    S.add_box(bm, x0, x0 + t, y0, y1, 0, h)                    # side walls
    S.add_box(bm, x1 - t, x1, y0, y1, 0, h)
    dw = 1.0                                                  # front wall with a door opening
    dx = x + rnd.uniform(-w / 2 + 1.2, w / 2 - 1.2 - dw)
    S.add_box(bm, x0, dx, y0, y0 + t, 0, h)
    S.add_box(bm, dx + dw, x1, y0, y0 + t, 0, h)
    S.add_box(bm, dx, dx + dw, y0, y0 + t, 2.0, h)             # wall above the lintel
    n_wall = len(bm.faces)
    S.add_box(bm, x0, x1, y0, y1, h, h + 0.25)                 # roof: palm logs under packed mud
    S.add_box(bm, x0, x1, y0, y0 + 0.25, h + 0.25, h + 0.55)   # parapet
    S.add_box(bm, x0, x1, y1 - 0.25, y1, h + 0.25, h + 0.55)
    S.add_box(bm, x0, x0 + 0.25, y0, y1, h + 0.25, h + 0.55)
    S.add_box(bm, x1 - 0.25, x1, y0, y1, h + 0.25, h + 0.55)
    for i, f in enumerate(bm.faces):
        f.material_index = 0 if i < n_wall else 2
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(plaster() if rnd.random() < 0.45 else mudbrick())
    me.materials.append(mudbrick())
    me.materials.append(roof_mud())
    wood = rough_wood()
    _cyl(name + "_lintel", (dx - 0.25, y0 + t / 2, 2.08), (dx + dw + 0.25, y0 + t / 2, 2.08), 0.09, wood)
    for k in range(rnd.randint(3, 5)):                        # roof beams sticking out of the front wall
        bx = x0 + 0.6 + k * (w - 1.2) / 4
        _cyl(name + f"_beam{k}", (bx, y0 - 0.35, h + 0.12), (bx, y0 + 0.8, h + 0.12), 0.08, wood, verts=8)
    dark = bpy.data.materials.get("doorway") or S.emission("doorway", (0.0, 0.0, 0.0), 0.0)
    for k in range(rnd.randint(1, 2)):                        # window slits high on the side wall
        bm = bmesh.new()
        wy = y0 + 1.0 + k * 2.0
        S.add_box(bm, x1 - 0.02, x1 + 0.01, wy, wy + 0.5, h - 0.9, h - 0.65)
        me = bpy.data.meshes.new(name + "_win")
        bm.to_mesh(me)
        bm.free()
        wo = bpy.data.objects.new(name + "_win", me)
        bpy.context.scene.collection.objects.link(wo)
        me.materials.append(dark)
    return ob


def _jar(name, loc, s=1.0):
    prof = [(0.0, 0.0), (0.12, 0.0), (0.22, 0.18), (0.24, 0.36), (0.16, 0.55), (0.09, 0.62), (0.11, 0.66), (0.0, 0.66)]
    bm = bmesh.new()
    rows = [[bm.verts.new((r * s * math.cos(2 * math.pi * k / 16), r * s * math.sin(2 * math.pi * k / 16), z * s)) for k in range(16)]
            for r, z in prof]
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(16):
            bm.faces.new((a[k], a[(k + 1) % 16], b[(k + 1) % 16], b[k]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    m = bpy.data.materials.get("jar_clay")
    if m is None:
        import people as P
        m = P._mat("jar_clay", (0.42, 0.20, 0.10), 0.7, bump=0.2)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return o


def _bakery(name, x, y, rnd, smoke):
    """Courtyard bakery: domed ovens, stacks of bell-shaped bread moulds, jars, smoke."""
    clay = mudbrick()
    for k in range(rnd.randint(1, 2)):
        ox, oy = x + k * 1.8, y
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.8, location=(ox, oy, 0.0), segments=20, ring_count=10)
        o = bpy.context.object
        o.name = f"{name}_oven{k}"
        o.scale = (1.0, 1.0, 0.85)
        o.data.materials.append(clay)
        smoke(f"{name}_smoke{k}", (ox, oy, 0.7), height=14.0)
    mould = bpy.data.materials.get("jar_clay")
    for k in range(rnd.randint(3, 6)):                        # bread moulds (bedja), stacked upside down
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.16, radius2=0.08, depth=0.28,
                                        location=(x - 1.4 + rnd.uniform(-0.3, 0.3), y + 1.0 + rnd.uniform(-0.3, 0.3), 0.14 + 0.2 * (k % 3)))
        c = bpy.context.object
        c.name = f"{name}_mould{k}"
        if mould:
            c.data.materials.append(mould)
    for k in range(rnd.randint(2, 4)):
        _jar(f"{name}_jar{k}", (x + 2.6 + k * 0.55, y + rnd.uniform(-0.6, 0.6), 0.0), rnd.uniform(0.8, 1.2))


def town(cx, cy, rows=6, cols=7, seed=0):
    rnd = random.Random(seed + 77)
    for r in range(rows):
        for c in range(cols):
            w, d, h = rnd.uniform(5, 9), rnd.uniform(5, 9), rnd.uniform(2.6, 3.8)
            x, y = cx + c * 11 + rnd.uniform(-1, 1), cy + r * 11 + rnd.uniform(-1, 1)
            _house(f"house{r}{c}", x, y, w, d, h, rnd)
            if rnd.random() < 0.22:
                _bakery(f"bakery{r}{c}", x + w / 2 + 1.2, y - d / 2 - 1.5, rnd, _ORIG["smoke"])
            elif rnd.random() < 0.3:
                _jar(f"jar{r}{c}", (x - w / 2 - 0.6, y - d / 2 - 0.6, 0), rnd.uniform(0.9, 1.3))


def install(R):
    """Route build_reel_v2's boat() and town() to the detailed versions."""
    if not _ORIG:
        _ORIG.update(boat=R.boat, town=R.town, smoke=R.smoke)
    R.boat = boat
    R.town = town
