"""Surreal Loop Room: the corridor and its 8 zones (content for blender-worldkit; the techniques live in the engine:
worldkit.loops for the loop, worldkit.fracture, worldkit.polyhaven materials, worldkit.prims).

Geometry: a ring of radius R (centre at the origin), corridor W wide and H high; zone k is centred on angle k*45 deg,
where the ring camera is at frame k*210 (N = 1680 frames, start 0). Positions are given in corridor coordinates:
s = metres along the corridor from the zone centre (camera direction +), y = metres across (+ = outer wall), z = height.
Every motion is periodic in N: drivers of the loop phase p (worldkit.loops.driver) and Geometry Nodes timed by
frame*k/N with integer k.
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from worldkit import interiors, lookdev, loops, neon, paper, prims, volumes, water
from worldkit import polyhaven as ph

N, START = 1680, 0
R, W, H = 15.3, 4.4, 5.5
ZONE = math.radians(45.0)
NAMES = ["floating_library", "upward_rain", "moon_pool", "shatter_hall", "pillar_tide", "escher_stairs",
         "neon_halo", "dust_cathedral"]
MOOD = [(1.0, 0.78, 0.55), (0.55, 0.7, 1.0), (0.75, 0.82, 1.0), (1.0, 0.92, 0.85), (0.9, 0.85, 1.0),
        (1.0, 0.85, 0.65), (1.0, 0.35, 0.75), (1.0, 0.8, 0.55)]
VISTA_ENERGY = {6: 22.0}                      # review stand-ins: dimmer beside a dark room (default 90 W)
WIDTH_DEG = 30.0                              # activation: the camera within +-30 deg of a zone centre


def centre(k):
    return k * ZONE


def at(k, s, y, z):
    """World position and yaw (corridor direction) of corridor coordinates in zone k."""
    th = centre(k) + s / R
    r = R + y
    return Vector((r * math.cos(th), r * math.sin(th), z)), th + math.pi / 2


def place(ob, k, s, y, z, roll=0.0, pitch=0.0, yaw_add=0.0):
    p, yaw = at(k, s, y, z)
    ob.location = p
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = Euler((pitch, roll, yaw + yaw_add), "XYZ")
    return ob


def activation(k, power=2):
    """Driver expression: 0 far from zone k, 1 when the camera is at its centre (smooth, periodic)."""
    cw = math.cos(math.radians(WIDTH_DEG))
    return f"max(0, (cos(p - {centre(k):.6f}) - {cw:.6f}) / {1 - cw:.6f})**{power}"


def seg(k):
    """Zone k as an engine room frame (worldkit.interiors.Segment): s along the corridor, y across (+ outer), z up."""
    return interiors.Segment(R * ZONE, W, H, radius=R, centre=centre(k), name=f"zone{k}")


def window(k, delay=0.0, power=2):
    """Zone k's transformation window (worldkit.loops.window), optionally delayed (radians of loop phase)."""
    return loops.window(centre(k), math.radians(WIDTH_DEG), power, delay)


def drive(idb, path, index, expr):
    return loops.driver(idb, path, index, N, expr, start=START)


def collection(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in [x.name for x in (parent or bpy.context.scene.collection).children]:
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(ob, col):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    return ob


# ------------------------------------------------------------------ materials
def mat_ph(name, asset, tile, **kw):
    try:
        return ph.box_material(name, asset, tile=tile, **kw)
    except Exception as e:                                   # noqa: BLE001 (offline: a plain stand-in, logged)
        print(f"[rooms] {name}: Poly Haven {asset} failed ({type(e).__name__}: {e}): a plain stand-in material")
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        return m


def mat_plain(name, rgb, rough=0.5, metal=0.0, emit=None, strength=0.0, transmission=0.0, ior=1.45):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def mat_marble(name="marble"):
    """White marble: wave veins over noise, a little subsurface."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N_, L = nt.nodes, nt.links
    b = N_["Principled BSDF"]
    tc = N_.new("ShaderNodeTexCoord")
    nz = N_.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 2.0, 8.0
    wv = N_.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value, wv.inputs["Distortion"].default_value = 1.4, 9.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    L.new(nz.outputs["Color"], wv.inputs["Vector"])
    ramp = N_.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.55, 0.55, 0.58, 1)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].color = (0.93, 0.92, 0.9, 1)
    ramp.color_ramp.elements[1].position = 0.12
    L.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.22
    b.inputs["Subsurface Weight"].default_value = 0.08
    return m


def mat_loop_water(name="loop_water"):
    """Still water: glassy, its ripples from worldkit.loops.loop_noise (they come back every N frames)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = mat_plain(name, (0.6, 0.7, 0.75), rough=0.02, transmission=1.0, ior=1.33)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = loops.loop_noise(N, start=START)
    g.inputs["Scale"].default_value, g.inputs["Detail"].default_value = 1.2, 3.0
    nt.links.new(tc.outputs["Object"], g.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.06
    nt.links.new(g.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


# ------------------------------------------------------------------ meshes
def _obj(name, bm, mats, col=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def box_bm(bm, sx, sy, sz, at_=(0, 0, 0), bevel=0.0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    for v in vs:
        v.co = Vector((v.co.x * sx + at_[0], v.co.y * sy + at_[1], v.co.z * sz + at_[2]))
    if bevel:
        es = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=2, affect="EDGES", profile=0.6, clamp_overlap=True)
    return vs


def shell(k, col, mats, steps=24):
    """Zone k's corridor shell: floor, ceiling, inner and outer walls, an arc of 45 deg (faces toward the inside).
    mats: (floor, wall, ceiling)."""
    bm = bmesh.new()
    a0, a1 = centre(k) - ZONE / 2, centre(k) + ZONE / 2
    rin, rout = R - W / 2, R + W / 2

    def ring(r, z):
        return [bm.verts.new((r * math.cos(a0 + (a1 - a0) * i / steps), r * math.sin(a0 + (a1 - a0) * i / steps), z))
                for i in range(steps + 1)]
    fi, fo, ci, co = ring(rin, 0.0), ring(rout, 0.0), ring(rin, H), ring(rout, H)
    for i in range(steps):
        f = bm.faces.new((fi[i], fo[i], fo[i + 1], fi[i + 1]))          # floor, up
        f.material_index = 0
        f = bm.faces.new((ci[i], ci[i + 1], co[i + 1], co[i]))          # ceiling, down
        f.material_index = 2
        f = bm.faces.new((fi[i], fi[i + 1], ci[i + 1], ci[i]))          # inner wall, facing out (into the corridor)
        f.material_index = 1
        f = bm.faces.new((fo[i], co[i], co[i + 1], fo[i + 1]))          # outer wall, facing in
        f.material_index = 1
    bm.normal_update()
    for f in bm.faces:                                                  # every face toward the corridor's axis
        c = f.calc_center_median()
        mid = Vector((R * math.cos(math.atan2(c.y, c.x)), R * math.sin(math.atan2(c.y, c.x)), H / 2))
        if f.normal.dot(mid - c) < 0:
            f.normal_flip()
    ob = _obj(f"zone{k}_shell", bm, mats, col)
    ob["wk_enclosure"] = True                                         # the camera travels inside it
    return ob


def lights(k, col, n=4, power=180.0, size=(2.2, 0.35), walls=False, drop=0.05):
    """Light strips along the corridor in the zone's mood colour, kept 3 m clear of the portals (a strip next to an
    arch made a hot pool on it): on the ceiling, or high on both walls (walls=True: a zone with things on its
    ceiling)."""
    for i in range(n):
        s = -3.5 + 7.0 * i / max(1, n - 1)
        for j, (y, z, roll) in enumerate([(-(W / 2 - 0.4), H - 1.0, math.radians(-90)),
                                          (W / 2 - 0.4, H - 1.0, math.radians(90))] if walls else [(0.0, H - drop, 0.0)]):
            ld = bpy.data.lights.new(f"zone{k}_strip{i}{'ab'[j] if walls else ''}", "AREA")
            ld.shape, ld.size, ld.size_y = "RECTANGLE", size[0], size[1]
            ld.energy, ld.color = power / (2 if walls else 1), MOOD[k]
            lo = bpy.data.objects.new(ld.name, ld)
            col.objects.link(lo)
            place(lo, k, s, y, z, roll=roll)


def portal(k, col, mat, trim=None):
    """The arched doorway on the boundary after zone k: a wall across the corridor pierced by a round arch with a
    moulded archivolt, keystone, imposts and plinths (worldkit.prims.arch_portal); it hides the seam between two
    zones and frames the next one."""
    ob = prims.arch_portal(f"portal{k}", 2.7, 4.3, W, H, 0.6, mat=mat, trim=trim or mat, collection=col)
    seg(k).place_across(ob, R * ZONE / 2)
    return ob


# ------------------------------------------------------------------ the thread: a paper crane
CRANE_AHEAD, CRANE_HEIGHT = 1.7, 1.42


def crane(col=None):
    """The paper crane that flies through the eight rooms, folded from a printed page (worldkit.paper)."""
    m = paper.material("crane_paper", tint=(0.93, 0.9, 0.83), text=True, translucency=0.3)
    return paper.crane("crane", size=0.26, mat=m, collection=col)


def fly_crane(rig, ob):
    """The crane rides the ring rig just ahead of the lens; at frame 0 (the library's peak) it is the page it was
    folded from, and it folds up / unfolds within ~2 s either side of the loop point."""
    loops.ring_follower(rig, ob, R, ahead=CRANE_AHEAD, height=CRANE_HEIGHT, N=N, start=START,
                        bob="0.07*sin(p*35) + 0.03*sin(p*61 + 1.2)", sway="0.18*sin(p*13 + 0.4)")
    drive(ob, "rotation_euler", 1, "0.2*sin(p*13 + 1.9)")                       # banks into its sway
    drive(ob, "rotation_euler", 0, "0.08*sin(p*35 + 1.6)")                      # pitches with the bob
    paper.drive_crane(ob, N, sheet="max(0, cos(p))**60", flap_laps=100, start=START)
    return ob


# ------------------------------------------------------------------ hero units (asset stage units, built at origin)
def stair_flight(col=None, steps=10, width=1.1, mat=None):
    """A free-standing flight: steps 0.3 deep, 0.18 high, a thin stringer under them."""
    mat = mat or mat_ph("stair_stone", "white_sandstone_blocks_02", 2.0)
    bm = bmesh.new()
    for i in range(steps):
        box_bm(bm, 0.3, width, 0.18, (i * 0.3, 0, 0.09 + i * 0.18), bevel=0.01)
    return _obj("stair_flight", bm, [mat], col)


def pillar(col=None, mat=None):
    """A granite pillar 0.45 m square, 1 m tall (scaled in Z by the tide), origin at its foot."""
    mat = mat or mat_ph("pillar_stone", "worn_rock_natural_01", 1.5)
    bm = bmesh.new()
    box_bm(bm, 0.45, 0.45, 1.0, (0, 0, 0.5), bevel=0.02)
    return _obj("pillar", bm, [mat], col)


def neon_ring(i, col=None, colour=None):
    """A halo of the neon room (worldkit.neon.ring): tube in an aluminium channel, mounts reaching the panelled
    walls."""
    nz = NEON
    reach = W / 2 - nz["panel_depth"] - (nz["ring_radius"] + nz["tube"] + 0.03)
    return neon.ring(f"neon_ring{i}", nz["ring_radius"], nz["tube"], colour or nz["palette"][0], mount=reach,
                     collection=col, spill=nz["spill"])


def door_frame(col=None, mat=None):
    """A lone door frame (no wall): jambs, head, an open door leaf."""
    mat = mat or mat_ph("door_wood", "brown_planks_03", 1.2)
    bm = bmesh.new()
    box_bm(bm, 0.12, 0.18, 2.3, (-0.5, 0, 1.15), bevel=0.01)
    box_bm(bm, 0.12, 0.18, 2.3, (0.5, 0, 1.15), bevel=0.01)
    box_bm(bm, 1.12, 0.18, 0.14, (0, 0, 2.37), bevel=0.01)
    frame = _obj("door_frame", bm, [mat], col)
    bm = bmesh.new()
    box_bm(bm, 0.88, 0.05, 2.2, (0.44, 0, 1.1), bevel=0.005)
    leaf = _obj("door_leaf", bm, [mat], col)
    leaf.parent = frame
    leaf.location = (-0.44, 0.0, 0.0)
    leaf.rotation_euler = (0, 0, math.radians(-55))
    return frame


def bust(col=None):
    """The sculpture of the shatter hall: Poly Haven's marble bust when it can be fetched, else a marble head-like
    form (an egg on a neck), decimated for fracturing."""
    try:
        objs = [o for o in ph.model("marble_bust_01", res="2k") if o.type == "MESH"]   # a 2.4 m close-up
        if objs:
            ob = objs[0]
            for o in objs[1:]:
                o.hide_render = o.hide_viewport = True
            ph.decimate(ob, 9000)
            if col is not None:
                link(ob, col)
            ob.name = "bust"
            return ob
    except Exception:                                        # noqa: BLE001
        pass
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.5)
    for v in bm.verts:
        v.co.z *= 1.25
        v.co.y *= 0.9
        v.co.z += 0.95
    box_bm(bm, 0.3, 0.3, 0.45, (0, 0, 0.22))
    return _obj("bust", bm, [mat_marble()], col)


# ------------------------------------------------------------------ geometry nodes (periodic in N)
def _gn(name):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    return ng


def _math(nt, op, a=None, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _attr(nt, name):
    a = nt.nodes.new("GeometryNodeInputNamedAttribute")
    a.data_type = "FLOAT"
    a.inputs["Name"].default_value = name
    return a.outputs["Attribute"]


def _loop_t(nt, laps):
    """laps * frame / N (laps an integer: periodic)."""
    st = nt.nodes.new("GeometryNodeInputSceneTime")
    return _math(nt, "MULTIPLY", st.outputs["Frame"], laps / N)


def points_mesh(name, pts, attrs, col):
    """A vertex-only mesh with float point attributes {name: [values]}."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pts))
    me.vertices.foreach_set("co", [c for p in pts for c in p])
    for an, vals in attrs.items():
        me.attributes.new(an, "FLOAT", "POINT").data.foreach_set("value", vals)
    me.update()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def gn_pillars(holder, unit):
    """Pillar tide: scale Z = 0.3 + 2.1 (0.5 + 0.5 sin(0.9 s - 4 * 2pi t)), ceiling pillars hang (flip)."""
    ng = _gn("pillar_tide")
    N_, L = ng.nodes, ng.links
    gi, go = N_.new("NodeGroupInput"), N_.new("NodeGroupOutput")
    wave = _math(ng, "SINE", _math(ng, "SUBTRACT", _math(ng, "MULTIPLY", _attr(ng, "s"), 0.9),
                                   _math(ng, "MULTIPLY", _loop_t(ng, 4), 2 * math.pi)))
    sz = _math(ng, "ADD", _math(ng, "MULTIPLY", _math(ng, "ADD", _math(ng, "MULTIPLY", wave, 0.5), 0.5), 2.1), 0.3)
    scl = N_.new("ShaderNodeCombineXYZ")
    scl.inputs["X"].default_value = scl.inputs["Y"].default_value = 1.0
    L.new(sz, scl.inputs["Z"])
    rot = N_.new("ShaderNodeCombineXYZ")
    L.new(_math(ng, "MULTIPLY", _attr(ng, "flip"), math.pi), rot.inputs["X"])
    L.new(_attr(ng, "yaw"), rot.inputs["Z"])
    e2r = N_.new("FunctionNodeEulerToRotation")
    L.new(rot.outputs[0], e2r.inputs[0])
    oi = N_.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = unit
    oi.inputs["As Instance"].default_value = True
    iop = N_.new("GeometryNodeInstanceOnPoints")
    L.new(gi.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(e2r.outputs[0], iop.inputs["Rotation"])
    L.new(scl.outputs[0], iop.inputs["Scale"])
    L.new(iop.outputs[0], go.inputs[0])
    holder.modifiers.new("tide", "NODES").node_group = ng


# ------------------------------------------------------------------ the zones
def protos():
    """Hidden prototype collection for instanced units."""
    c = collection("loop_protos")
    c.hide_render = c.hide_viewport = False
    return c


def _hide(ob):
    ob.hide_render = ob.hide_viewport = True
    for ch in ob.children_recursive:
        ch.hide_render = ch.hide_viewport = True
    return ob


# 01 The Floating Library: what goes where (Poly Haven CC0 scans, measured 2026-12-06; s, y, z in metres)
LIB = {
    "shelf": ("wooden_bookshelf_worn", (1.37, 0.58, 2.06)),
    "gallery_z": 2.25, "gallery_depth": 1.05,
    "chandeliers": [(-2.6, 0.0, 3.45), (3.0, 0.0, 3.55)],             # (s, y, bottom height)
    "table": (-2.2, -0.95, 0.62),                                     # (s, y, scale): a 0.9 m gothic table
    "chair": (-3.45, -1.15, 0.4),                                     # (s, y, yaw)
    "ladder": (1.7, 1.28),
    "frames": [(1, "fancy_picture_frame_02"), (4, "fancy_picture_frame_01")],   # inner upper-tier slots
    "encyclopedias": [("-y", 2, 3), ("+y", 3, 4), ("+y", 5, 3)],      # (wall, lower-tier slot, board index)
    "pages": (26, 34),                                                # loose pages: on the table, on the floor
    "lanterns": [-3.0, 0.0, 3.0],                                     # s under each gallery, midway between posts
    "floor_rough_add": 0.25,                                          # the parquet scan is lacquer (0.1): waxed
    "lift": {"share": 0.12, "height": (0.2, 1.1), "out": (0.15, 0.6)},   # 0.32 / 0.9 m: an avalanche at the lens
}


def zone_floating_library(k, col, rnd):
    room = seg(k)
    floor = mat_ph("library_parquet", "herringbone_parquet", 1.6, rough_add=LIB["floor_rough_add"])
    plaster = mat_ph("library_plaster", "painted_plaster_wall", 2.5, tint=(1.0, 0.84, 0.64), tint_mix=0.35, bright=0.85)
    ceiling = mat_ph("library_ceiling", "painted_plaster_wall", 2.5, tint=(0.42, 0.26, 0.16), tint_mix=0.65, bright=0.55)
    oak = mat_ph("library_oak", "dark_wood", 1.2)
    panel = mat_ph("library_panel", "dark_paneled_wood", 2.2)
    room.shell((floor, plaster, ceiling), collection=col)
    gz, gd = LIB["gallery_z"], LIB["gallery_depth"]
    for side in ("-y", "+y"):                                          # architecture: panelling, gallery, cornice
        interiors.wall_band(room, side, 0.0, gz, mat=panel, collection=col)
        interiors.gallery(room, side, gz, gd, mat=oak, trim=oak, posts=4, collection=col)
        interiors.cornice(room, side, k=1.2, mat=oak, collection=col)
    interiors.coffered_ceiling(room, every=1.5, along=(-1.15, 0.0, 1.15), mat=oak, collection=col)

    sid, dims = LIB["shelf"]
    pil = _pilaster_mesh(oak)

    def case(i):
        return ph.place(sid, collection=col, name=f"zone{k}_case", expect=dims)

    def pilaster(i):
        ob = bpy.data.objects.new(f"zone{k}_pilaster", pil)
        col.objects.link(ob)
        return ob
    lower, upper = [], []
    for side in ("-y", "+y"):                                          # two tiers of cases on both walls
        lower += [(side, c) for c in interiors.wall_run(room, side, case, dims[0], dims[1], margin=0.75,
                                                         between=pilaster)]
        skip = {i for i, _ in LIB["frames"]} if side == "-y" else set()
        upper += [(side, c) for c in interiors.wall_run(room, side, case, dims[0], dims[1], margin=0.75, z=gz + 0.01,
                                                         skip=skip)]
    variants = interiors.book_variants(32, seed=11)
    books = []
    reserved = {}
    for wall, slot, board in LIB["encyclopedias"]:                     # scanned sets at eye level, near the lens
        sh = next((c for sd, c in lower if sd == wall and c["wk_slot"] == slot), None)
        if sh is None:
            continue
        boards = interiors.shelf_boards(sh.data)
        z = boards[min(board, len(boards) - 1)][0]
        enc = ph.place("book_encyclopedia_set_01", collection=col, merge=False, max_polys=900,
                       name=f"zone{k}_encyclopedia{slot}")
        if enc is None:
            continue
        enc.parent = sh
        enc.location = (-0.3, -0.29 + 0.09, z)
        reserved[sh.name] = [(min(board, len(boards) - 1), -0.34, 0.3)]
        books += list(enc.children)
    for _side, sh in lower + upper:
        books += interiors.fill_shelf(sh, variants, rnd, reserve=reserved.get(sh.name, ()), collection=col)
    for i, name in LIB["frames"]:                                      # paintings in the upper tier's gaps
        slots, _j, _st = interiors.wall_slots(room, "-y", dims[0], dims[1], margin=0.75)
        if i < len(slots):
            fr = ph.place(name, collection=col, name=f"zone{k}_painting{i}")
            if fr is not None:
                room.place(fr, slots[i][0], -(W / 2) + 0.03, gz + 1.0, face="+y", front="-y")

    # the reading corner: table, lamp, candles, chair, ladder, clock
    ts, ty, tsc = LIB["table"]
    table = ph.place("gothic_coffee_table", collection=col, scale=tsc, name=f"zone{k}_table")
    if table:
        room.place(table, ts, ty, 0.0, yaw=0.4)
        top = 0.559 * tsc
        lamp = ph.place("vintage_oil_lamp", collection=col, name=f"zone{k}_oil_lamp")
        if lamp:
            room.place(lamp, ts - 0.2, ty - 0.12, top)
            interiors.practical(lamp, energy=28.0, temperature=2100.0, part=None, offset=(0, 0, 0.12))
        cand = ph.place("brass_candleholders", parts=["brass_candleholder_02"], collection=col,
                        name=f"zone{k}_candles")
        if cand:
            room.place(cand, ts + 0.22, ty + 0.15, top, yaw=0.9)
            interiors.practical(cand, energy=6.0, temperature=1900.0, offset=(0, 0, 0.17))
        pages = []
        n_table, n_floor = LIB["pages"]
        pm = paper.material("library_page", tint=(0.88, 0.83, 0.7), text=True)
        for i in range(n_table + n_floor):
            pg = paper.sheet(f"zone{k}_page{i}", 0.15, 0.21, curl=rnd.uniform(0.005, 0.02), mat=pm, collection=col)
            if i < n_table:                                            # a pile on the table, then strewn on the floor
                room.place(pg, ts + rnd.uniform(-0.12, 0.12), ty + rnd.uniform(-0.1, 0.1), top + 0.012 + i * 0.002,
                           yaw=rnd.uniform(-0.5, 0.5))
            else:
                room.place(pg, rnd.uniform(-5.0, 5.0), rnd.choice((-1, 1)) * rnd.uniform(0.6, 1.3), 0.01 + 0.002 * i,
                           yaw=rnd.uniform(0, 6.28))
            pages.append(pg)
        interiors.flutter(pages, N, lambda ob: window(k, delay=0.05), start=START, seed=k * 31 + 7)
    cs, cy, cyaw = LIB["chair"]
    chair = ph.place("Rockingchair_01", collection=col, name=f"zone{k}_rocking_chair")
    if chair:
        room.place(chair, cs, cy, 0.0, face="+s", yaw=cyaw)
        drive(chair, "rotation_euler", 0, f"{chair.rotation_euler.x:.4f} + 0.07*sin(p*28)")   # rocks by itself
    ls, ly = LIB["ladder"]
    ladder = ph.place("wooden_ladder", collection=col, name=f"zone{k}_ladder")
    if ladder:
        room.place(ladder, ls, ly, 0.0, face="-y")
        interiors.lift([ladder], N, window(k), start=START, seed=k * 3 + 1, height=(0.15, 0.3), tumble=0.25)
    slots, _j, _st = interiors.wall_slots(room, "+y", dims[0], dims[1], margin=0.75)
    clock = ph.place("vintage_grandfather_clock_01", collection=col, merge=False, name=f"zone{k}_clock")
    if clock:                                                          # by the exit, beside the last case
        room.place(clock, slots[-1][0] + dims[0] / 2 + 0.38, W / 2 - 0.25, 0.0, face="-y")
        for ch in clock.children:                                      # hands: 1 and 12 turns per loop
            if ch["wk_part"].endswith("HourHand") or ch["wk_part"].endswith("MinuteHand"):
                turns = 1 if ch["wk_part"].endswith("HourHand") else 12
                drive(ch, "rotation_euler", 1, f"{ch.rotation_euler.y:.4f} + p*{turns}")

    # light: two chandeliers (2700 K), the lamp and candles above, a cool spill from the rain room ahead
    for i, (cs_, cy_, bottom) in enumerate(LIB["chandeliers"]):
        ch = ph.place("lantern_chandelier_01", collection=col, ground=False, name=f"zone{k}_chandelier{i}")
        if ch is None:
            continue
        interiors.hang(room, ch, cs_, cy_, bottom, ceiling=H - 0.2, collection=col, name=f"zone{k}_chain{i}",
                       chain_mat=lookdev.varied("iron", (0.05, 0.045, 0.04), 0.45, var=0.35, scale=40.0, Metallic=1.0),
                       sway=(0.015, 9), phase=float(i), N=N, start=START)   # a slow sway on its chain
        interiors.practical(ch, energy=170.0, temperature=2700.0, radius=0.18, offset=(0, 0, -0.1))
    for side in ("-y", "+y"):                                          # lanterns hung under the galleries' edge
        wy = room.wall_y(side)
        edge = wy - (1 if wy > 0 else -1) * (gd - 0.25)
        for j, s_ in enumerate(LIB["lanterns"]):
            ln = ph.place("Lantern_01", collection=col, ground=False, name=f"zone{k}_lantern{side}{j}")
            if ln is None:
                continue
            room.place(ln, s_, edge, gz - 0.14 - 0.75)               # under the slab, on a short chain
            bpy.context.view_layer.update()
            top = max((ln.matrix_world @ Vector(c)).z for c in ln.bound_box)
            interiors.practical(ln, energy=32.0, temperature=2300.0, radius=0.05)
            p0, _ = room.frame(s_, edge, top)
            prims.cylinder(f"zone{k}_lantern_chain{side}{j}", p0, (p0.x, p0.y, gz - 0.14), 0.006,
                           lookdev.varied("iron", (0.05, 0.045, 0.04), 0.45, var=0.35, scale=40.0, Metallic=1.0),
                           collection=col)
    lights(k, col, n=2, power=45.0)                                    # soft warm fill
    rim = bpy.data.lights.new(f"zone{k}_portal_spill", "AREA")
    rim.shape, rim.size, rim.size_y = "RECTANGLE", 2.4, 3.6
    rim.energy, rim.color = 160.0, (0.62, 0.74, 1.0)
    ro = bpy.data.objects.new(rim.name, rim)
    col.objects.link(ro)
    room.place(ro, R * ZONE / 2 - 0.45, 0.0, 2.3, pitch=math.radians(90), yaw=math.radians(90))
    volumes.haze_mesh(room.air(collection=col), density=0.012, color=(1.0, 0.88, 0.72), anisotropy=0.5)

    # gravity off: books rise in a wave from the floor up, tumble and bob, then settle as the camera leaves
    def by_height(ob):
        z = (ob.parent.location.z if ob.parent else 0.0) + ob.location.z
        return window(k, delay=-0.10 + 0.04 * z)
    lf = LIB["lift"]                                                   # out of the shelf first, never into the ceiling
    interiors.lift(books, N, by_height, start=START, seed=k * 17 + 3, height=lf["height"], tumble=1.1,
                   share=lf["share"], out=lf["out"], ceiling=H)


def _pilaster_mesh(mat):
    """A flat oak pilaster 2.1 m high (covers the joint between two cases)."""
    me = bpy.data.meshes.get("library_pilaster")
    if me:
        return me
    bm = bmesh.new()
    box_bm(bm, 0.09, 0.035, 2.1, (0, 0, 1.05), bevel=0.008)
    box_bm(bm, 0.12, 0.05, 0.12, (0, 0, 0.06), bevel=0.01)
    box_bm(bm, 0.12, 0.05, 0.08, (0, 0, 2.06), bevel=0.01)
    me = bpy.data.meshes.new("library_pilaster")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


# 02 Upward Rain: a back alley at night where the rain falls up, out of the puddles, through the lamplight, into
# the clouds (Poly Haven CC0 "hidden alley" scans and textures, measured 2026-12-06; s, y, z in metres)
ALLEY = {
    "floor": ("cobblestone_floor_08", 1.6), "walls": ("worn_brick_wall", 2.2), "plinth": ("concrete_wall_008", 1.5),
    "wet": (0.55, 0.12, 0.5, 0.12),                  # soaked below 0.55 m (cobbles, wall feet): darker, glossy
    "puddles": [(-5.2, -0.9, 0.55, 0.3, 0.4), (-3.9, 0.6, 0.9, 0.45, -0.2), (-2.6, -1.3, 0.6, 0.35, 0.9),
                (-1.2, 0.2, 1.1, 0.5, 0.1), (0.3, -1.0, 0.7, 0.4, -0.6), (1.7, 0.9, 0.8, 0.35, 0.3),
                (2.9, -0.4, 1.0, 0.45, -0.1), (4.2, 1.0, 0.55, 0.3, 0.7), (5.2, -1.1, 0.6, 0.35, 0.2)],
    "ripples": [(7.0, 60, 0.35), (13.0, 83, 0.2)],   # (cells/m, laps, height): drops leaving the water
    # rain rising out of the puddles and, sparser, off the cobbles; a drizzle that turns into a downpour at the
    # room's centre; a dry lane along the camera's path (the crane flies in it)
    "rain": {"puddles": 3600, "floor": 1400, "laps": (20, 30), "length": 0.16, "radius": 0.0035, "rest": 0.25,
             "lane": 0.45},
    "sky": {"strength": 1.0, "scale": 0.3},
    "props": [
        {"asset": "modular_metal_gutter", "parts": ["modular_metal_gutter_outlet"], "s": -5.4, "wall": "-y", "off": 0.13},
        *[{"asset": "modular_metal_gutter", "parts": ["modular_metal_gutter_section"], "s": -5.4, "wall": "-y",
           "off": 0.09, "z": 0.4 + i} for i in range(5)],                       # a downpipe from the roof
        {"asset": "rollershutter_door", "parts": ["rollershutter_door_graffiti"], "s": -4.3, "wall": "-y", "off": 0.15},
        {"asset": "rubber_boots", "parts": ["rubber_boots_dirty_l"], "s": -3.3, "wall": "-y", "off": 0.45, "yaw": 0.3},
        {"asset": "rubber_boots", "parts": ["rubber_boots_dirt_r"], "s": -3.1, "wall": "-y", "off": 0.5, "yaw": -0.2},
        {"asset": "street_lamp_02", "s": -2.9, "wall": "-y", "off": 0.41, "z": 2.35, "name": "wall_lamp"},
        {"asset": "utility_box_01", "s": -2.0, "wall": "-y", "off": 0.22},
        {"asset": "rollershutter_window_02", "parts": ["rollershutter_window_02 "], "s": 0.4, "wall": "-y",
         "off": 0.09, "z": 0.95},
        {"asset": "wooden_bucket_01", "s": 1.9, "wall": "-y", "off": 0.4},
        {"asset": "exterior_aircon_unit", "parts": ["exterior_aircon_unit_rusted"], "s": 2.9, "wall": "-y",
         "off": 0.19, "z": 2.5},
        {"asset": "wooden_crate_01", "parts": ["wooden_crate_01", "wooden_crate_01_lid", "wooden_crate_01_latch"],
         "s": 4.4, "wall": "-y", "off": 0.22, "name": "crate_a"},
        {"asset": "wooden_crate_01", "parts": ["wooden_crate_01", "wooden_crate_01_lid", "wooden_crate_01_latch"],
         "s": 4.45, "wall": "-y", "off": 0.25, "on": "crate_a", "yaw": 0.08},
        {"asset": "old_tyre", "s": -4.6, "wall": "+y", "off": 0.12},
        {"asset": "trashbag", "s": -2.0, "wall": "+y", "off": 0.32, "yaw": -0.4},
        {"asset": "metal_trash_can", "parts": ["metal_trash_can_rust", "metal_trash_can_rust_lid",
                                                "metal_trash_can_rust_handle_left", "metal_trash_can_rust_handle_right"],
         "s": -1.3, "wall": "+y", "off": 0.3},
        {"asset": "trashbag", "s": -0.6, "wall": "+y", "off": 0.36, "yaw": 0.8},
        {"asset": "street_rat", "s": -0.95, "y": 1.5, "yaw": 2.4},              # dry under the bags, watching
        {"asset": "street_lamp_01", "s": 0.9, "y": 1.8, "name": "street_lamp"},
        {"asset": "water_manhole_cover", "s": 1.0, "y": 0.0},
        {"asset": "rollershutter_door", "parts": ["rollershutter_door"], "s": 3.4, "wall": "+y", "off": 0.15},
        {"asset": "security_light", "s": 3.4, "wall": "+y", "off": 0.21, "z": 2.65, "name": "security_light"},
        {"asset": "fire_hydrant", "parts": ["fire_hydrant_aged", "fire_hydrant_cap_01_aged", "fire_hydrant_cap_02_aged",
                                             "fire_hydrant_cap_03_aged", "fire_hydrant_chain_aged"], "s": 5.0, "y": 1.7},
    ],
    # lamps: (prop, energy W, kelvin, flicker depth); a sodium street lamp, a cold wall lamp, a buzzing security light
    "lamps": [("street_lamp", 260.0, 2100.0, 0.03), ("wall_lamp", 150.0, 4200.0, 0.05), ("security_light", 70.0, 5200.0, 0.3)],
    "fill": {"energy": 110.0, "size": (2.6, 9.0), "colour": (0.62, 0.72, 1.0)},   # the clouds' glow, from above
    "wall_cables": {"side": "+y", "z": 4.35, "n": 3},
    "spans": [(-4.6, -4.0, 5.05, 0.35), (-0.6, 0.3, 4.95, 0.45), (3.1, 2.4, 5.1, 0.3)],   # lines across the alley
    "haze": 0.012,
}


def zone_upward_rain(k, col, rnd):
    room, az = seg(k), ALLEY
    from worldkit import weather
    floor = mat_ph("alley_cobbles", *az["floor"], wet=az["wet"])
    floor["wk_glossy"] = True                                          # wet on purpose: it doubles every lamp
    brick = mat_ph("alley_brick", *az["walls"], tint=(0.9, 0.95, 1.05), tint_mix=0.15, bright=0.8, wet=az["wet"])
    sky = lookdev.night_clouds("alley_sky", N=N, start=START, **az["sky"])
    room.shell((floor, brick, sky), collection=col)
    plinth = mat_ph("alley_plinth", *az["plinth"], bright=0.7, wet=az["wet"])
    iron = lookdev.varied("alley_iron", (0.035, 0.034, 0.033), 0.5, var=0.4, scale=6.0)       # weathered cable
    for side in ("-y", "+y"):
        interiors.wall_band(room, side, 0.0, 0.45, depth=0.04, mat=plinth, collection=col)       # a concrete foot
        interiors.cornice(room, side, profile="plinth", k=1.0, mat=plinth, collection=col, z=room.height - 0.22)
    # puddles that ripple as drops leave them; the rain rises out of them (and, sparser, off the cobbles)
    pm = water.pool_material("alley_puddle", N, start=START, rough=0.03, ripple=0.01, rain=az["ripples"],
                             rain_gate=window(k), rain_rest=0.35, clear=True)      # a film: the cobbles show
    weather.puddles(room, az["puddles"], pm, z=0.004, seed=k, collection=col, name=f"zone{k}_puddles")
    rn = az["rain"]
    common = dict(up=True, z0=0.004, laps=rn["laps"], length=rn["length"], radius=rn["radius"], gate=window(k),
                  rest=rn["rest"], start=START, lane=(0.0, rn["lane"]), collection=col)
    weather.rain(room, N, count=rn["puddles"], sources=az["puddles"], seed=k, name=f"zone{k}_rain", **common)
    weather.rain(room, N, count=rn["floor"], seed=k + 50, name=f"zone{k}_drizzle", **common)
    props = interiors.dress(room, az["props"], collection=col, prefix=f"zone{k}")
    for nm, energy, kel, depth in az["lamps"]:
        ob = props.get(nm)
        if ob is None:
            continue
        interiors.glow(ob, 3.0, match=("bulb",), temperature=kel)
        interiors.practical(ob, energy=energy, temperature=kel, radius=0.05, material="bulb", N=N, start=START,
                            seed=k * 13 + len(nm), depth=depth)
    fl = az["fill"]
    interiors.spill(room, 0.0, 0.0, room.height - 0.2, (0.0, 0.0, 0.0), energy=fl["energy"], size=fl["size"],
                    colour=fl["colour"], collection=col, name=f"zone{k}_sky_fill")
    wc = az["wall_cables"]
    interiors.cable_run(room, wc["side"], wc["z"], n=wc["n"], mat=iron, collection=col, seed=k)
    interiors.span_cables(room, az["spans"], mat=iron, clear=2.6, collection=col)   # 1 m over the camera (1.6 m)
    volumes.haze_mesh(room.air(collection=col), density=az["haze"], color=(0.75, 0.8, 0.9), anisotropy=0.55)


# 03 The Moon Pool: a flooded crypt at night (Poly Haven CC0 scans and textures; s, y, z in metres)
POOL = {
    "water": 0.35,                                                   # the lake's surface over the crypt floor
    "vault": {"spring": 3.3, "rise": 2.05, "bay": 3.0},               # a barrel vault (transverse ribs) under stars
    "stars": {"density": 14.0, "size": 0.12, "strength": 5.0},
    "steps": {"n": 3, "rise": 0.2, "tread": 0.3, "top": 0.62, "s": (-5.6, 3.3)},   # quays down into the water
    "kerb": 0.25,                                                     # stone sills holding the water at both portals
    "moon": {"s": 4.4, "y": 1.2, "r": 0.7, "rest": 0.12, "risen": 2.55, "light": 420.0, "width_deg": 18.0,
             "look": {"glow": 2.2, "seed": 2.0}},
    # (y 0.5..1.9: clear of the camera's line and the crane; risen only near the peak, sunk when the camera passes)
    "door": {"s": -1.5, "sunk": 0.15, "open": 1.65, "width_deg": 20.0},
    # moonlight waiting behind the door: high over the far water, aimed down through the doorway, above the camera
    # and the crane; a glimmer through the grilles while shut, full as the leaves swing open
    "spill": {"s": 0.7, "z": 3.1, "toward": (-3.0, 0.0, 0.35), "energy": 90.0, "size": (1.4, 1.4), "rest": 0.08,
              "spread_deg": 70.0},
    "lamps": [(-5.0, 0.6), (-4.0, -0.2), (-3.2, 0.8), (-2.6, -0.8), (-2.1, 0.3), (-0.1, 0.75), (0.1, 0.05),
              (1.0, 0.6), (2.4, -0.1), (3.0, -0.6), (3.6, 0.1), (5.4, 0.15)],   # (s, y) floating oil lamps, their
    # drift clear of the trunk, rocks, moon and the door's open leaves
    "lamp_scale": 1.6, "lamp_energy": 3.0, "lamp_drift": 0.18,
    "rocks": [("rock_moss_set_02_rock10", 4.6, -1.35, 0.6), ("rock_moss_set_02_rock08", -5.0, -1.05, 1.4),
              ("rock_moss_set_02_rock12", 2.7, 1.05, 2.2)],          # (part, s, y, yaw): mossy islets
    "trunk": {"s": 0.8, "y": -1.05, "yaw": 0.35, "scale": 0.55, "z": 0.3},   # a dead trunk half sunk on the steps
    "ferns": [("fern_02_b", -4.6, 1.85), ("fern_02_c", -2.0, -1.8), ("fern_02_a", 0.6, 1.9), ("fern_02_d", 2.4, -1.9)],
    "lanterns": [(-3.6, -1.95), (-2.5, 1.95), (1.6, 1.95)],           # wooden lanterns on the top quay (one warms
    # the door's face: the moon is behind it)
    "lantern_energy": 14.0,
    "mist": {"top": 0.95, "density": 0.11}, "haze": 0.008,
}


def window_at(k, s, width_deg, power=1):
    """A transformation window in zone k centred where the camera is at corridor position s (worldkit.loops.window)."""
    return loops.window(centre(k) + s / R, math.radians(width_deg), power)


def zone_moon_pool(k, col, rnd):
    room, cz = seg(k), POOL
    wz = cz["water"]
    slate = mat_ph("pool_slate", "castle_wall_slates", 2.0, wet=(wz + 0.12, 0.08), bright=0.8)
    marble = mat_ph("pool_marble", "marble_01", 1.2, wet=(wz + 0.04, 0.03, 0.55, 0.08))
    bed = lookdev.varied("pool_bed", (0.02, 0.025, 0.03), 0.4, var=0.5, scale=2.0)
    vt = cz["vault"]
    sky = lookdev.starfield("pool_sky", **cz["stars"], seed=k)
    room.shell((bed, slate, sky), collection=col)
    v = interiors.vault(room, vt["spring"], rise=vt["rise"], bay=vt["bay"], mat=sky, rib_mat=marble, diagonal=False,
                        ridge=False, collection=col)
    interiors.wall_shafts(room, v["bays"][1:-1], vt["spring"], mat=marble, collection=col)
    for side in ("-y", "+y"):                                         # a string course under the vault
        interiors.cornice(room, side, profile="plinth", k=1.0, mat=marble, collection=col, z=vt["spring"] - 0.15)
    st = cz["steps"]
    for side in ("-y", "+y"):
        interiors.steps(room, side, n=st["n"], rise=st["rise"], tread=st["tread"], top=st["top"], s0=st["s"][0],
                        s1=st["s"][1], mat=marble, collection=col, name=f"zone{k}_quay{side}")
    L_ = room.length / 2
    for a, b in ((-L_, -L_ + cz["kerb"]), (L_ - cz["kerb"], L_)):       # sills: the water is held, not cut
        interiors.floor_strip(room, W, a, b, thickness=wz + 0.07, mat=marble, collection=col)
    # the lake: a dark mirror; rings spread from the door's foot and the moon's as the room peaks
    md, mo = cz["door"], cz["moon"]
    pd, _ = room.frame(md["s"], 0.0, wz)
    pm, _ = room.frame(mo["s"], mo["y"], wz)
    lake = water.pool_material("pool_water", N, start=START, rings=[(pd.x, pd.y), (pm.x, pm.y)],
                               ring_gate=window(k))
    water.pool(room, wz, lake, s0=-L_ + cz["kerb"], s1=L_ - cz["kerb"], collection=col, name=f"zone{k}_water")
    # the moon: low over the far water, rising out of it at the peak; it lights the room (casting no shadow itself)
    moon = prims.uv_sphere(f"zone{k}_moon", mo["r"], segments=64, rings=32,       # a 1.4 m moon
                           mat=lookdev.lunar("moon", **mo["look"]))
    link(moon, col)
    room.place(moon, mo["s"], mo["y"], mo["rest"])
    moon.visible_shadow = False
    drive(moon, "location", 2, f"{mo['rest']:.3f} + {mo['risen'] - mo['rest']:.3f}*{window_at(k, 0.0, mo['width_deg'], 2)}")
    ml = bpy.data.lights.new(f"zone{k}_moonlight", "POINT")
    ml.energy, ml.color, ml.shadow_soft_size = mo["light"], (0.74, 0.82, 1.0), mo["r"]
    mlo = bpy.data.objects.new(ml.name, ml)
    col.objects.link(mlo)
    mlo.parent = moon
    # the door: a castle door standing alone in the lake across the corridor; it swings open as the camera nears
    door = ph.place("large_castle_door", collection=col, merge=False, name=f"zone{k}_door",
                    expect=(2.01, 0.34, 2.96))
    if door is not None:
        room.place(door, md["s"], 0.0, wz - md["sunk"], face="-s")
        gate = window_at(k, md["s"], md["width_deg"])
        for leaf in door.children:
            if leaf.name.endswith("_left") or "left" in leaf.name:
                interiors.swing_open(leaf, md["open"], N, gate=gate, hinge="min", start=START, collection=col)
            elif "right" in leaf.name:
                interiors.swing_open(leaf, -md["open"], N, gate=gate, hinge="max", start=START, collection=col)
        sp = cz["spill"]
        interiors.spill(room, sp["s"], 0.0, sp["z"], sp["toward"], energy=sp["energy"], size=sp["size"],
                        colour=(0.72, 0.8, 1.0), gate=gate, rest=sp["rest"], spread_deg=sp["spread_deg"], N=N,
                        start=START, collection=col, name=f"zone{k}_door_spill")
    # oil lamps floating on the lake, drifting and bobbing, their flames flickering
    for j, (s_, y_) in enumerate(cz["lamps"]):
        lamp = ph.place("brass_diya_lantern", parts=["brass_diya_lantern"], collection=col, ground=True,
                        scale=cz["lamp_scale"], name=f"zone{k}_lamp{j}")
        if lamp is None:
            continue
        room.place(lamp, s_, y_, wz - 0.015, yaw=rnd.uniform(0, 6.28))
        interiors.glow(lamp, 2.0, match=("flame",), temperature=1900.0)
        interiors.practical(lamp, energy=cz["lamp_energy"], temperature=1900.0, radius=0.02, N=N, start=START,
                            seed=k * 23 + j)
        interiors.afloat(lamp, N, start=START, seed=k * 31 + j, drift=cz["lamp_drift"], bob=0.008, tilt=0.06)
    # mossy islets, a sunk trunk, ferns and lanterns on the quays
    for part, s_, y_, yaw in cz["rocks"]:
        rk = ph.place("rock_moss_set_02", parts=[part], collection=col, name=f"zone{k}_{part[-6:]}")
        if rk:
            room.place(rk, s_, y_, wz - 0.25, yaw=yaw)
    tr = cz["trunk"]
    trunk = ph.place("dead_tree_trunk_02", collection=col, scale=tr["scale"], ground=False, name=f"zone{k}_trunk")
    if trunk:
        room.place(trunk, tr["s"], tr["y"], tr["z"], yaw=tr["yaw"])
    for part, s_, y_ in cz["ferns"]:
        fn = ph.place("fern_02", parts=[part], collection=col, scale=0.8, name=f"zone{k}_{part}")
        if fn:
            room.place(fn, s_, y_, st["top"], yaw=rnd.uniform(0, 6.28))
    for j, (s_, y_) in enumerate(cz["lanterns"]):
        ln = ph.place("wooden_lantern_01", collection=col, name=f"zone{k}_lantern{j}")
        if ln:
            room.place(ln, s_, y_, st["top"], yaw=0.5 * j)
            interiors.practical(ln, energy=cz["lantern_energy"], temperature=2100.0, radius=0.04, N=N, start=START, seed=k * 19 + j,
                                depth=0.12)
    # no ceiling strips: the vault's crown (5.35 m) hides them; the moon, the spill, lamps and lanterns light it
    ms = cz["mist"]                                                   # mist lying on the water, a thin haze above
    volumes.haze_mesh(room.air(z0=wz + 0.01, z1=ms["top"], collection=col, name=f"zone{k}_mist"),
                      density=ms["density"], color=(0.8, 0.86, 1.0), anisotropy=0.3, noise_scale=1.5, noise_amount=0.6)
    volumes.haze_mesh(room.air(z0=ms["top"] + 0.01, collection=col), density=cz["haze"], color=(0.85, 0.9, 1.0),
                      anisotropy=0.6)


HALL = {
    "statue": {"s": 1.0, "plinth": (1.75, 1.75, 0.42), "face": "-s", "front": "-y", "pieces": 90, "voxel": 0.025},
    # (the scan's face, book and sword are on its local -y: they meet the camera coming from -s; "+y" turned them
    # toward the exit, the second hall review 2026-12-07)
    # the burst: whole as the camera enters, cracks glowing from ~5 m, apart (a tunnel of fragments) as the camera
    # flies through the statue, whole again behind it; widths in degrees of loop phase (1 deg = 0.27 m of travel)
    "burst": {"lead": 0.4, "width": 15.0, "crack_width": 24.0, "distance": (0.8, 1.8), "lift": 0.25, "spin": 2.0,
              "crack": 0.025, "glow": 8.0, "glow_colour": (1.0, 0.42, 0.12)},
    "clear": {"y": 0.08, "z": 1.52, "r": 0.45, "s": (-2.5, 2.5)},     # the lens and the crane: no piece in this tube
    # (0.34 m clear of the lens: pieces stream past inside the frame; 0.55 kept them all out of the 9:16 view)
    "keep": {"y": 1.15, "top": 3.6},                                  # the cloud stays off the walls and the spots
    "rope": {"half": (1.15, 1.25), "height": 0.95, "sag": 0.1},      # a rope barrier round the statue's plinth
    "pilasters": [-4.0, -2.0, 0.0, 2.0, 4.0], "pilaster_top": 4.55,
    "dado": 1.0, "frieze": (4.55, 5.0),
    "coffers": {"every": 2.0, "along": (-1.25, 1.25), "depth": 0.3, "width": 0.28},
    "laylight": {"width": 2.3, "strength": 0.75, "bars": 0.5},
    "fill": [(-3.0, 80.0), (3.0, 80.0)],                              # (s, W): daylight from the laylight, unseen
    # (dimmer than the first review: the spots lead, a museum's contrast)
    # (asset, s, wall, pedestal (w, d, h) or None, extra item keys): sculptures on pedestals along the walls
    "works": [("bronze_whale_statue", -4.95, "-y", (1.45, 0.95, 0.42), {"face": "+y", "yaw": 1.5708,
                                                                        "expect": (0.93, 1.37, 1.07)}),
              ("marble_bust_01", -3.0, "-y", (0.48, 0.48, 1.12), {"face": "+s", "yaw": -0.5,
                                                                   "expect": (0.272, 0.3, 0.515)}),
              ("horse_head", 3.0, "-y", (0.46, 0.46, 1.1), {"yaw": -0.3, "expect": (0.215, 0.334, 0.419)}),
              ("antique_ceramic_vase_01", 5.0, "-y", (0.42, 0.42, 1.0), {"expect": (0.255, 0.255, 0.44)}),
              ("bull_head", -3.0, "+y", (0.46, 0.46, 1.1), {"yaw": 0.3, "expect": (0.306, 0.281, 0.433)}),
              ("lion_head", -1.0, "+y", (0.46, 0.46, 1.1), {"yaw": 0.2, "expect": (0.321, 0.207, 0.436)}),
              ("brass_vase_01", 5.0, "+y", (0.42, 0.42, 0.95), {"expect": (0.227, 0.227, 0.692)})],
    "wall_items": [{"asset": "fancy_picture_frame_02", "s": -1.0, "wall": "-y", "off": 0.055, "z": 1.85},
                   {"asset": "ornate_mirror_01", "s": -5.0, "wall": "+y", "off": 0.023, "z": 1.45},
                   {"asset": "fancy_picture_frame_01", "s": 3.0, "wall": "+y", "off": 0.02, "z": 2.0},
                   {"asset": "Ottoman_01", "s": -1.0, "y": -1.62, "face": "+y", "expect": (0.885, 0.621, 0.624)},
                   # on the exit arch's face, high, looking back down the hall at the statue
                   {"asset": "security_camera_01", "s": 5.42, "y": 1.7, "z": 4.15, "face": "-s",
                    "expect": (0.17, 0.554, 0.286)}],
    "rails": {"y": 1.45, "drop": 0.75},
    "work_spot": (130.0, 16.0, 0.3),                                  # (W, cone deg, aim above the pedestal) each work,
    # from the rail across the room
    "spots": [  # (rail side, target (s, y, z), head s or None, W, cone deg)
        ("-y", (1.0, 0.0, 1.35), -0.6, 450.0, 26.0),                   # the statue's key, from the camera's side
        ("+y", (1.0, 0.0, 1.55), 2.5, 300.0, 24.0),                    # its rim, from behind
        ("-y", (3.0, 2.15, 2.0), None, 90.0, 18.0), ("+y", (-1.0, -2.1, 1.85), None, 90.0, 20.0),   # the paintings
        ("-y", (-5.0, 2.15, 1.8), None, 70.0, 20.0)],                 # the mirror
    "haze": 0.006,
}


def zone_shatter_hall(k, col, rnd):
    """A sculpture gallery: oxblood walls over a dark marble dado, pale pilasters, a coffered ceiling with a
    laylight, track spots on the works. A weathered gothic statue stands in the camera's path; its seams glow, it
    bursts into a tunnel of fragments the camera and the crane fly through, and it is whole again behind them."""
    from worldkit import fracture
    room, cz = seg(k), HALL
    floor = mat_ph("hall_floor", "marble_mosaic_tiles", 1.4)
    red = mat_ph("hall_red", "painted_plaster_wall", 2.0, tint=(0.55, 0.1, 0.08), tint_mix=0.9, bright=0.85)
    ceil = mat_ph("hall_ceiling", "painted_plaster_wall", 2.0, bright=0.9)
    dado = mat_ph("hall_dado", "marble_01", 1.0, tint=(0.22, 0.27, 0.25), tint_mix=0.85, bright=0.9)
    trim = mat_ph("hall_trim", "marble_01", 1.2, bright=0.95)
    brass = lookdev.varied("hall_brass", (0.62, 0.43, 0.18), 0.32, var=0.2, scale=20.0, Metallic=1.0)
    iron = lookdev.varied("hall_iron", (0.03, 0.03, 0.032), 0.45, var=0.25, scale=8.0, Metallic=0.8)
    room.shell((floor, red, ceil), collection=col)
    H_ = room.height
    for side in ("-y", "+y"):
        interiors.wall_band(room, side, 0.0, cz["dado"], depth=0.03, mat=dado, collection=col)
        interiors.cornice(room, side, profile="plinth", k=0.7, mat=trim, collection=col, z=cz["dado"] - 0.08)
        interiors.pilasters(room, side, cz["pilasters"], cz["pilaster_top"], mat=trim, collection=col)
        interiors.wall_band(room, side, cz["frieze"][0], cz["frieze"][1], depth=0.05, mat=trim, collection=col)
        interiors.cornice(room, side, mat=trim, collection=col)
    cf, ll = cz["coffers"], cz["laylight"]
    interiors.coffered_ceiling(room, every=cf["every"], along=cf["along"], depth=cf["depth"], width=cf["width"],
                               mat=ceil, collection=col)
    lay = lookdev.laylight("hall_laylight", strength=ll["strength"])
    interiors.floor_strip(room, ll["width"], y=0.0, z=H_ - 0.02, thickness=0.01, mat=lay, collection=col,
                          name=f"zone{k}_laylight")
    half = ll["width"] / 2
    interiors.coffered_ceiling(room, every=ll["bars"], along=(-half / 2, 0.0, half / 2), depth=0.04, width=0.03,
                               mat=iron, collection=col, span=(-half, half), z=H_ - 0.021, name=f"zone{k}_bars")
    for s_, e in cz["fill"]:                                          # the daylight the laylight lets in
        interiors.spill(room, s_, 0.0, H_ - 0.35, (s_, 0.0, 0.0), energy=e, size=(2.0, 3.6), colour=(0.86, 0.9, 1.0),
                        collection=col, name=f"zone{k}_daylight{s_:+.0f}")
    # the works: sculptures on pedestals with brass labels, frames and a mirror on the walls, a bench, a camera
    items, work_spots = [], []
    for j, (asset, s_, wall, ped, extra) in enumerate(cz["works"]):
        sg = 1 if wall == "+y" else -1
        pw, pd, ph_ = ped
        y_ = sg * (W / 2 - 0.08 - pd / 2)
        pe = prims.pedestal(f"zone{k}_pedestal{j}", pw, pd, ph_, mat=dado, trim=trim, plaque=brass, collection=col)
        room.place(pe, s_, y_, 0.0, face="-y" if sg > 0 else "+y")
        it = {"asset": asset, "s": s_, "y": y_, "z": ph_, "face": "-y" if sg > 0 else "+y", "name": f"zone{k}_work{j}"}
        it.update(extra)
        items.append(it)
        we, wc, wz = cz["work_spot"]
        work_spots.append(("-y" if sg > 0 else "+y", (s_, y_, ph_ + wz), None, we, wc))
    items += cz["wall_items"]
    interiors.dress(room, items, collection=col, prefix=f"zone{k}")
    # the statue on its plinth, inside a rope barrier
    st = cz["statue"]
    ss = st["s"]
    pw, pd, ph_ = st["plinth"]
    plinth = prims.pedestal(f"zone{k}_statue_plinth", pw, pd, ph_, mat=dado, trim=trim, plaque=brass, base=0.08,
                            cap=0.06, collection=col)
    room.place(plinth, ss, 0.0, 0.0, face="-s")
    rh = cz["rope"]
    a_, b_ = rh["half"]
    interiors.stanchions(room, [(ss - a_, -b_), (ss + a_, -b_), (ss + a_, b_), (ss - a_, b_)], height=rh["height"],
                         sag=rh["sag"], closed=True, mat=brass,
                         rope_mat=lookdev.varied("hall_rope", (0.32, 0.02, 0.03), 0.7, var=0.25, scale=30.0),
                         collection=col, name=f"zone{k}_rope")
    statue = ph.place("gothic_statue", collection=col, name=f"zone{k}_statue", expect=(1.477, 1.564, 1.74))
    if statue is not None:
        room.place(statue, ss, 0.0, ph_, face=st["face"], front=st["front"])
        bpy.context.view_layer.update()
        statue.data = statue.data.copy()                              # its own mesh: the cut adds a slot
        core = mat_ph("hall_statue_core", "rock_face_03", 0.6, tint=(0.78, 0.72, 0.62), tint_mix=0.5, bright=0.7)
        # (freshly broken stone with grain: a flat pale core read as white foam in the first review)
        pieces = fracture.voronoi(statue, n=st["pieces"], seed=k * 7 + 1, inside=core, collection=col,
                                  keep_original=True, voxel=st["voxel"])
        bu, cl, kp = cz["burst"], cz["clear"], cz["keep"]
        gate = window_at(k, ss - bu["lead"], bu["width"], 1)
        crack = window_at(k, ss - bu["lead"], bu["crack_width"], 1)
        n_tube = 4
        tube = [(room.frame(ss + cl["s"][0] + (cl["s"][1] - cl["s"][0]) * i / n_tube, cl["y"], cl["z"])[0],
                 room.frame(ss + cl["s"][0] + (cl["s"][1] - cl["s"][0]) * (i + 1) / n_tube, cl["y"], cl["z"])[0],
                 cl["r"]) for i in range(n_tube)]
        fx, fy = pw / 2 + 0.04, pd / 2 + 0.04

        def keep(q, r):                                               # off the walls, the spots and the plinth
            return room.clamp(q, y=(-kp["y"] + r, kp["y"] - r), z=(r + 0.02, kp["top"] - r),
                              floors=[(ss - fx - r, ss + fx + r, -fy - r, fy + r, ph_ + r + 0.02)])
        fracture.burst(pieces, N, gate, start=START, seed=k * 11, distance=bu["distance"], lift=bu["lift"],
                       spin=bu["spin"], crack=bu["crack"], crack_gate=crack, clear=tube, limit=keep, whole=statue)
        fracture.seam_glow(core, N, f"{crack}*(1 - {gate})", colour=bu["glow_colour"], strength=bu["glow"],
                           start=START)
    # track spots on two rails, one over each side
    rl = cz["rails"]
    for side in ("-y", "+y"):
        sg = 1 if side == "+y" else -1
        spots = []
        for rail, at, hs, e, size in cz["spots"] + work_spots:
            if rail != side:
                continue
            d = {"at": at, "energy": e, "size": size}
            if hs is not None:
                d["s"] = hs
            spots.append(d)
        interiors.track_spots(room, spots, y=sg * rl["y"], drop=rl["drop"], mat=iron, collection=col,
                              name=f"zone{k}_track{side}")
    volumes.haze_mesh(room.air(collection=col), density=cz["haze"], color=(1.0, 0.93, 0.85), anisotropy=0.6)


def zone_pillar_tide(k, col, rnd):
    walls = mat_ph("tide_walls", "white_rough_plaster", 2.0, tint=(0.8, 0.76, 0.95), tint_mix=0.35)
    shell(k, col, (mat_ph("tide_floor", "granite_wall", 2.0, bright=0.7), walls, walls))
    lights(k, col, power=150.0)
    unit = _hide(pillar(protos()))
    pts, ss, flip, yaw = [], [], [], []
    for side in (0, 1):
        for i in range(15):
            for j in (-1.5, -0.75, 0.75, 1.5):
                s = -6.0 + 12.0 * (i + 0.5) / 15
                p, yw = at(k, s, j, 0.0 if side == 0 else H)
                pts.append(tuple(p))
                ss.append(s)
                flip.append(float(side))
                yaw.append(yw)
    holder = points_mesh(f"zone{k}_pillars", pts, {"s": ss, "flip": flip, "yaw": yaw}, col)
    holder["wk_enclosure"] = True                                     # the camera passes between the pillars
    gn_pillars(holder, unit)


def zone_escher_stairs(k, col, rnd):
    walls = mat_ph("stairs_walls", "white_sandstone_blocks_02", 2.5)
    shell(k, col, (walls, walls, walls))
    lights(k, col, power=150.0, drop=1.5)                            # hung below the ceiling stairs, clear of the walls
    act = activation(k)
    # (s, y, z, roll, pitch): flights on the floor, up both walls, across the ceiling
    spots = [(-4.5, -1.2, 0.0, 0.0, 0.0), (-2.0, W / 2 - 0.05, 1.0, math.radians(90), 0.0),
             (0.5, -(W / 2 - 0.05), 2.4, math.radians(-90), 0.0), (2.5, 0.6, H - 0.02, math.radians(180), 0.0),
             (4.0, -1.0, 0.0, 0.0, math.radians(-25)), (-0.8, 0.9, H - 0.02, math.radians(180), math.radians(15))]
    for i, (s, y, z, roll, pitch) in enumerate(spots):
        fl = stair_flight(col)
        fl.name = f"zone{k}_flight{i}"
        place(fl, k, s, y, z, roll=roll, pitch=pitch)
        swing = rnd.choice((-1, 1)) * math.radians(70)
        drive(fl, "rotation_euler", 2, f"{fl.rotation_euler.z:.5f} + {swing:.4f}*(1 - {act})")


NEON = {
    "rings": 9, "span": (-5.0, 5.0), "ring_radius": 1.9, "ring_z": 2.3, "tube": 0.045,
    "palette": [(1.0, 0.0, 0.42), (0.42, 0.0, 1.0), (0.0, 0.55, 1.0)],        # magenta -> violet -> cyan, entry to exit
    "thin": (2.08, 0.014),                                                    # (radius, tube): a set between, off-beat
    # strengths as fractions of each colour's neon.fit_strength (1.0: the edge of washing out under AgX)
    "pulse": {"base": 0.45, "peak": 0.55, "laps": 8, "lag": 0.7},             # 8 chases per loop
    "flash": (5.0, 40, 0.9),                                                  # at the peak: (amount, laps, lag), white
    "thin_pulse": (0.3, 0.65),                                                # (base, peak) of the thin halos
    "spill": 10.0,                                                            # what the walls and the haze receive
    "panel": (1.25, 0.92), "panel_depth": 0.04, "panel_z": (0.3, 4.95),
    "seam": ((0.0, 0.6, 1.0), 0.2, 0.45),                                     # colour, base, peak (of fit): dim lines
    "fixtures": [-3.9, -1.25, 1.35, 4.0],                                     # s of the ceiling fluorescents
    "floor_rough_add": -0.42,                                                 # asphalt scan 0.6-0.7: rain-wet
    "fluo": (12.0, 1.2),                                                      # (light W, glass glow): the rings light it
    "haze": 0.007,                                                            # thin: 0.02 milked the whole room
    # a service tunnel someone uses: between the ring mounts (rings every 1.25 m from s = -5), low on the walls
    "props": [
        {"asset": "utility_box_02", "s": -3.15, "wall": "+y", "off": 0.3},
        {"asset": "power_box_01", "s": -1.9, "wall": "+y", "off": 0.26, "z": 1.05},
        {"asset": "utility_box_01", "s": 0.6, "wall": "-y", "off": 0.3},
        {"asset": "power_box_01", "s": -4.4, "wall": "-y", "off": 0.26, "z": 1.05},
        {"asset": "korean_fire_extinguisher_01", "s": 3.1, "wall": "-y", "off": 0.24},
        {"asset": "WetFloorSign_01", "s": -0.62, "y": -1.05, "face": "-s", "yaw": 0.5},
        {"asset": "plastic_crate_02", "s": 4.35, "wall": "+y", "off": 0.32, "name": "crate_a"},
        {"asset": "plastic_crate_01", "s": 4.4, "wall": "+y", "off": 0.3, "on": "crate_a", "yaw": 0.2,
         "name": "crate_b"},
        {"asset": "boombox", "s": 4.38, "wall": "+y", "off": 0.3, "on": "crate_b", "yaw": -0.25},
        {"asset": "security_camera_01", "s": 5.3, "wall": "+y", "off": 0.3, "z": 4.35, "face": "-s", "yaw": 0.6},
    ],
}


def zone_neon_halo(k, col, rnd):
    room, nz = seg(k), NEON
    floor = mat_ph("neon_asphalt", "asphalt_02", 2.2, bright=0.15, rough_add=nz["floor_rough_add"])
    floor["wk_glossy"] = True                                          # wet on purpose: it doubles every ring
    plate = mat_ph("neon_plate", "metal_plate_02", 1.0, tint=(0.45, 0.5, 0.7), tint_mix=0.5, bright=0.14)
    back = lookdev.varied("neon_wall_back", (0.02, 0.02, 0.025), 0.6, var=0.3, scale=4.0)
    ceiling = mat_ph("neon_ceiling", "box_profile_metal_sheet", 1.5, bright=0.1)
    room.shell((floor, back, ceiling), collection=col)
    sc_col, sc_base, sc_peak = nz["seam"]
    seam = neon.material("neon_seam", sc_col, spill=nz["spill"])
    neon.pulse(seam, N, 0, base=sc_base, peak=sc_peak, laps=nz["pulse"]["laps"], lag=0.0, start=START, of_fit=True)
    skirting = lookdev.varied("neon_skirting", (0.03, 0.03, 0.035), 0.4, var=0.3, scale=20.0, Metallic=0.8)
    cable = lookdev.varied("neon_cable", (0.015, 0.015, 0.017), 0.45, var=0.2, scale=30.0)
    for side in ("-y", "+y"):                                          # cladding, glowing seams, skirting, cables
        interiors.panel_wall(room, side, *nz["panel_z"], panel=nz["panel"], depth=nz["panel_depth"], mat=plate,
                             seam_mat=seam, collection=col)
        interiors.wall_band(room, side, 0.0, nz["panel_z"][0], depth=0.06, mat=skirting, collection=col)
        interiors.cable_run(room, side, 5.12, every=1.7, sag=0.16, n=3, mat=cable, collection=col,
                            seed=k * 7 + (side == "+y"))

    pal = nz["palette"]

    def colour_at(u):
        x = u * (len(pal) - 1)
        i = min(int(x), len(pal) - 2)
        t = x - i
        return tuple(a * (1 - t) + b * t for a, b in zip(pal[i], pal[i + 1]))
    n = nz["rings"]
    s0, s1 = nz["span"]
    pu = nz["pulse"]
    for i in range(n):                                                 # the halos: a chase, a flash at the peak
        u = i / (n - 1)
        rg = neon_ring(i, col, colour_at(u))
        room.place(rg, s0 + (s1 - s0) * u, 0.0, nz["ring_z"])
        neon.pulse(rg.data.materials[0], N, i, flash=(window(k), *nz["flash"]), start=START, of_fit=True, **pu)
    tr, tt = nz["thin"]
    for i in range(n - 1):                                             # thin halos between, half a beat behind
        u = (i + 0.5) / (n - 1)
        c = colour_at(1 - u)
        th = neon.ring(f"neon_thin{i}", tr, tt, c, channel=False, collection=col, spill=nz["spill"])
        room.place(th, s0 + (s1 - s0) * u, 0.0, nz["ring_z"])
        neon.pulse(th.data.materials[0], N, i + 4.5, *nz["thin_pulse"], laps=pu["laps"], lag=pu["lag"],
                   start=START, of_fit=True)
    for j, s_ in enumerate(nz["fixtures"]):                            # ceiling fluorescents, one failing
        failing = j == 2
        fl = loops.flicker(seed=k * 11 + j, depth=0.9 if failing else 0.5)
        fx = ph.place("mounted_fluorescent_lights", collection=col, ground=False, name=f"zone{k}_fluo{j}")
        if fx is not None:
            room.place(fx, s_, 0.0, H - 0.04, yaw=math.pi / 2)
            interiors.glow(fx, nz["fluo"][1], N, fl if failing else None, start=START, own=failing)   # its tubes
        ld = bpy.data.lights.new(f"zone{k}_fluo{j}_light", "AREA")
        ld.shape, ld.size, ld.size_y, ld.color = "RECTANGLE", 0.6, 0.9, (0.82, 0.93, 1.0)
        lo = bpy.data.objects.new(ld.name, ld)
        col.objects.link(lo)
        room.place(lo, s_, 0.0, H - 0.09)
        lo["wk_fixture"] = True                                        # the tubes' face: seen in the wet floor
        drive(ld, "energy", None, f"{nz['fluo'][0] * (0.5 if failing else 1.0):.1f}*{fl}")
    interiors.dress(room, nz["props"], collection=col, prefix=f"zone{k}")
    volumes.haze_mesh(room.air(collection=col), density=nz["haze"], color=(0.8, 0.78, 0.9), anisotropy=0.6)


# 08 The Dust Cathedral: what goes where (Poly Haven CC0 scans, measured 2026-12-06; s, y, z in metres)
CATH = {
    "spring": 3.0, "rise": 2.45, "bay": 2.4,                         # a pointed rib vault: 5 bays, crown at 5.45 m
    "plinth": 0.55,                                                  # a stone base course under the brick
    "window": {"sill": 0.95, "width": 0.8, "height": 1.85, "lights": 2, "frame": 0.14, "depth": 0.2},
    "glass": 1.0,                                                    # stained glass (lookdev palette: AgX-safe at 1)
    # the low sun through the +y windows: beams that drift as clouds pass (laps per loop) and swell at the peak
    "sun": {"side": "+y", "energy": 700.0, "pitch": 40.0, "skew": 22.0, "size": 24.0,
            "colour": (1.0, 0.85, 0.62), "laps": (3, 5), "drift": 0.25, "peak": 0.6},
    "pews": {"s": [-4.85, -3.8, -2.75, -1.7, -0.65, 0.4, 1.45], "y": 1.2, "expect": (1.165, 0.497, 0.889)},
    "runner": (1.05, -5.95, 5.95),                                   # (width, s0, s1): the aisle carpet
    "runner_tint": {"tint": (0.85, 0.1, 0.08), "tint_mix": 1.0, "bright": 1.15},   # a worn red (the scan is grey)
    "altar": {"s": 4.15, "scale": 0.72},                             # the painted table as a side altar on +y
    "chandelier": (0.0, 3.0),                                        # (s, bottom z) over the aisle, in the views
    "bell": {"s": -3.25, "z": 4.15, "swing": 0.32, "laps": 42},      # hung from the crown, swings at the peak
    "lanterns": [(-4.3, -1.95), (0.95, 1.95)],                        # (s, y) standing in the side aisles
    "haze": 0.016, "dust": 2500,                                     # motes: lit, they show in the beams only
}
# a bronze bell (radius, z) from inside the crown, down the inner wall, round the lip, up the outer wall (m)
BELL = [(0.0, -0.07), (0.1, -0.08), (0.13, -0.15), (0.14, -0.27), (0.165, -0.38), (0.205, -0.47), (0.255, -0.535),
        (0.29, -0.565), (0.315, -0.56), (0.3, -0.53), (0.245, -0.46), (0.19, -0.36), (0.165, -0.25), (0.155, -0.12),
        (0.13, -0.04), (0.07, 0.0), (0.0, 0.0)]


def zone_dust_cathedral(k, col, rnd):
    room, cz = seg(k), CATH
    brick = mat_ph("cathedral_brick", "church_bricks_02", 2.0)
    floor = mat_ph("cathedral_floor", "monastery_stone_floor", 2.5)
    web = mat_ph("cathedral_web", "white_plaster_rough_01", 2.5, tint=(1.0, 0.9, 0.74), tint_mix=0.3, bright=0.85)
    dressed = mat_ph("cathedral_dressed", "old_sandstone_02", 1.0)
    base = mat_ph("cathedral_plinth", "large_sandstone_blocks", 1.5, bright=0.8)
    room.shell((floor, brick, web), collection=col)
    sp = cz["spring"]
    v = interiors.vault(room, sp, rise=cz["rise"], bay=cz["bay"], mat=web, rib_mat=dressed, collection=col)
    interiors.wall_shafts(room, v["bays"][1:-1], sp, mat=dressed, collection=col)      # the ends meet the portals
    for side in ("-y", "+y"):
        interiors.wall_band(room, side, 0.0, cz["plinth"], depth=0.06, mat=base, collection=col)
        interiors.cornice(room, side, profile="plinth", k=1.2, mat=dressed, collection=col, z=sp - 0.2)  # string course
    wn = cz["window"]
    sun = cz["sun"]
    mids = [(a + b) / 2 for a, b in zip(v["bays"][:-1], v["bays"][1:])]
    for side in ("-y", "+y"):                                          # a lancet in every bay, both walls
        for i, s in enumerate(mids):
            glass = lookdev.stained_glass(f"cathedral_glass{i % 3}", strength=cz["glass"], seed=i % 3)
            win = interiors.lancet(room, side, s, wn["sill"], wn["width"], wn["height"], lights=wn["lights"],
                                   frame=wn["frame"], depth=wn["depth"], mat=dressed, glass_mat=glass, collection=col)
            if side != sun["side"]:
                continue
            lt = interiors.shaft_light(room, side, s, wn["sill"] + wn["height"] * 0.6, energy=sun["energy"],
                                       colour=sun["colour"], pitch=sun["pitch"], skew=sun["skew"], size=sun["size"],
                                       collection=col)
            interiors.cloud_drift(lt, N, laps=sun["laps"], depth=sun["drift"], sweep=0.04, seed=i, start=START,
                                  swell=f"(1 + {sun['peak']:.2f}*{window(k)})")   # clouds; brighter at the peak
    runner = mat_ph("cathedral_runner", "dirty_carpet", 1.0, **cz["runner_tint"])
    w_, r0, r1 = cz["runner"]
    interiors.floor_strip(room, w_, r0, r1, mat=runner, collection=col)

    pw = cz["pews"]                                                    # the nave: pews facing the altar end
    items = [{"asset": "painted_wooden_bench", "s": s, "y": sg * pw["y"], "face": "+s", "expect": pw["expect"],
              "name": f"zone{k}_pew{i}{'ab'[sg > 0]}"}
             for i, s in enumerate(pw["s"]) for sg in (-1, 1)]
    al = cz["altar"]
    items.append({"asset": "painted_wooden_table", "s": al["s"], "wall": "+y", "off": 1.137 * al["scale"] / 2 + 0.06,
                  "face": "-y", "scale": al["scale"], "name": "altar"})
    placed = interiors.dress(room, items, collection=col, prefix=f"zone{k}")
    altar = placed.get("altar")
    if altar is not None:                                              # candles, holders, a vase on the altar
        top = 0.959 * al["scale"]
        yl = W / 2 - (1.137 * al["scale"] / 2 + 0.06)
        for j, ds in enumerate((-0.55, -0.25, 0.25, 0.55)):
            st = ph.place("wooden_candlestick", collection=col, name=f"zone{k}_candlestick{j}")
            if st is None:
                continue
            room.place(st, al["s"] + ds, yl - 0.05, top)
            interiors.candle(st, energy=5.0, N=N, start=START, seed=k * 13 + j, collection=col, name=f"zone{k}_candle{j}")
        for j, ds in enumerate((-0.85, 0.85)):
            ch = ph.place("brass_candleholders", parts=["brass_candleholder_02"], collection=col,
                          name=f"zone{k}_holder{j}")
            if ch:
                room.place(ch, al["s"] + ds, yl, top, yaw=0.4 * (1 if j else -1))
                interiors.candle(ch, energy=6.0, temperature=1900.0, N=N, start=START, seed=k * 17 + j, flame_on=False,
                                 radius=0.06, collection=col, name=f"zone{k}_holder{j}")
        vase = ph.place("brass_vase_01", collection=col, scale=0.6, name=f"zone{k}_vase")
        if vase:
            room.place(vase, al["s"], yl + 0.12, top)
    for j, (s, y) in enumerate(cz["lanterns"]):                       # lanterns in the side aisles
        ln = ph.place("wooden_lantern_01", collection=col, name=f"zone{k}_lantern{j}")
        if ln:
            room.place(ln, s, y, 0.0, yaw=0.3 * j)
            interiors.practical(ln, energy=14.0, temperature=2100.0, radius=0.04, N=N, start=START, seed=k * 19 + j,
                                depth=0.12)
    iron = lookdev.varied("iron", (0.05, 0.045, 0.04), 0.45, var=0.35, scale=40.0, Metallic=1.0)
    cs_, cb = cz["chandelier"]                                         # the chandelier on its chain from the crown
    chd = ph.place("Chandelier_02", collection=col, ground=False, name=f"zone{k}_chandelier")
    if chd:
        interiors.hang(room, chd, cs_, 0.0, cb, ceiling=sp + cz["rise"] - 0.15, chain_mat=iron, collection=col,
                       name=f"zone{k}_chain", sway=(0.012, 9), N=N, start=START)
        interiors.practical(chd, energy=110.0, temperature=2500.0, radius=0.15)   # among its shades
        interiors.glow(chd, 1.5, match=("bulb",), temperature=2500.0)          # its bulbs lit
    bl = cz["bell"]                                                    # the bell: one swing at the peak
    bronze = lookdev.varied("bell_bronze", (0.42, 0.28, 0.12), 0.32, var=0.3, scale=18.0, Metallic=1.0)
    bell = prims.lathe(f"zone{k}_bell", BELL, mat=bronze, collection=col, segments=32)
    interiors.hang(room, bell, bl["s"], 0.0, bl["z"] + min(z for _, z in BELL), ceiling=sp + cz["rise"] - 0.15,
                   chain_mat=iron, radius=0.014, collection=col, name=f"zone{k}_bell_chain",
                   sway=(bl["swing"], bl["laps"]), pivot="top", gate=window(k), N=N, start=START)   # rung at the peak
    lights(k, col, n=2, power=30.0)                                    # a faint warm fill: the sun and flames lead
    interiors.dust_motes(room, N, count=cz["dust"], z0=0.3, z1=4.8, start=START, seed=k, collection=col,
                         clear=(0.0, 1.6, 1.0), name=f"zone{k}_dust")  # lit specks, none by the lens
    volumes.haze_mesh(room.air(collection=col), density=cz["haze"], color=(1.0, 0.9, 0.76), anisotropy=0.7)


BUILDERS = [zone_floating_library, zone_upward_rain, zone_moon_pool, zone_shatter_hall, zone_pillar_tide,
            zone_escher_stairs, zone_neon_halo, zone_dust_cathedral]


def zone(k, seed=0, review=True):
    """Build zone k (shell, lights, content, the portal after it) into collection loop_zone<k>. Returns it."""
    col = collection(f"loop_zone{k}_{NAMES[k]}")
    BUILDERS[k](k, col, random.Random(1000 * k + seed))
    portal(k, col, mat_ph("portal_stone", "large_sandstone_blocks", 1.5, bright=0.85), trim=mat_marble())
    if review:                                               # built alone for the asset review
        interiors.review_cameras(seg(k), collection=col)  # entry, centre, exit looking back
        ve = VISTA_ENERGY.get(k, 90.0)
        interiors.vista(seg(k), "+s", colour=MOOD[(k + 1) % 8], energy=ve, collection=col)   # the next room's glow
        entry = portal((k - 1) % 8, col, mat_ph("portal_stone", "large_sandstone_blocks", 1.5, bright=0.85),
                       trim=mat_marble())                    # the previous room's arch: this room's entry
        entry["wk_stand_in"] = True
        interiors.vista(seg(k), "-s", colour=MOOD[(k - 1) % 8], energy=ve, collection=col)
        c = crane(col)                                       # the crane where the centre review camera sees it
        place(c, k, CRANE_AHEAD, 0.15, CRANE_HEIGHT, yaw_add=-math.pi / 2 + 0.6)                 # a 3/4 profile
        c.rotation_euler.y = 0.15
    return col


def world(strength=0.4):
    w = bpy.data.worlds.get("loop_world") or bpy.data.worlds.new("loop_world")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.012, 0.02, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = strength
    bpy.context.scene.world = w
    return w
