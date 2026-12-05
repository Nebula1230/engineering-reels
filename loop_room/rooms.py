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

from worldkit import lookdev, loops, prims
from worldkit import polyhaven as ph

N, START = 1680, 0
R, W, H = 15.3, 4.4, 5.5
ZONE = math.radians(45.0)
NAMES = ["floating_library", "upward_rain", "moon_pool", "shatter_hall", "pillar_tide", "escher_stairs",
         "neon_halo", "dust_cathedral"]
MOOD = [(1.0, 0.78, 0.55), (0.55, 0.7, 1.0), (0.75, 0.82, 1.0), (1.0, 0.92, 0.85), (0.9, 0.85, 1.0),
        (1.0, 0.85, 0.65), (1.0, 0.35, 0.75), (1.0, 0.8, 0.55)]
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
    except Exception:                                        # noqa: BLE001 (offline: a plain stand-in, logged by QA)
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


def mat_moon(name="moon"):
    """A lunar surface: maria and craters from noise and Voronoi, softly self-lit (strength 1.2: no blown disc)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N_, L = nt.nodes, nt.links
    b = N_["Principled BSDF"]
    tc = N_.new("ShaderNodeTexCoord")
    maria = N_.new("ShaderNodeTexNoise")
    maria.inputs["Scale"].default_value, maria.inputs["Detail"].default_value = 1.6, 4.0
    vor = N_.new("ShaderNodeTexVoronoi")
    vor.feature, vor.inputs["Scale"].default_value = "F1", 7.0
    L.new(tc.outputs["Object"], maria.inputs["Vector"])
    L.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = N_.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.42, (0.28, 0.28, 0.3, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.6, (0.85, 0.84, 0.8, 1)
    L.new(maria.outputs["Fac"], ramp.inputs["Fac"])
    crat = N_.new("ShaderNodeMath")
    crat.operation, crat.use_clamp = "MULTIPLY", True
    L.new(vor.outputs["Distance"], crat.inputs[0])
    crat.inputs[1].default_value = 2.2
    mul = N_.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs["Factor"].default_value = 0.35
    L.new(ramp.outputs["Color"], mul.inputs[6])
    L.new(crat.outputs[0], mul.inputs[7])
    L.new(mul.outputs[2], b.inputs["Base Color"])
    L.new(mul.outputs[2], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.2
    b.inputs["Roughness"].default_value = 0.95
    bp = N_.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.3
    L.new(vor.outputs["Distance"], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], b.inputs["Normal"])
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


def portal(k, col, mat):
    """The stone arch on the boundary after zone k (hides the seam between two zones)."""
    th = centre(k) + ZONE / 2
    bm = bmesh.new()
    t, op_w, op_h = 0.5, 3.2, 4.3
    jamb = (W - op_w) / 2                       # local x = across the corridor (radial), local y = along it
    box_bm(bm, jamb, t, H, (-(op_w + jamb) / 2, 0, H / 2), bevel=0.03)
    box_bm(bm, jamb, t, H, ((op_w + jamb) / 2, 0, H / 2), bevel=0.03)
    box_bm(bm, op_w, t, H - op_h, (0, 0, op_h + (H - op_h) / 2), bevel=0.03)
    ob = _obj(f"portal{k}", bm, [mat], col)
    ob.location = (R * math.cos(th), R * math.sin(th), 0.0)
    ob.rotation_euler = (0.0, 0.0, th)                                 # local x = radial: the arch spans the corridor
    return ob


def review_cams(k, col):
    """Cameras on the ring path inside zone k (entry, centre, exit) for the asset review sheet."""
    for i, s in enumerate((-5.0, 0.0, 5.0)):
        cam = bpy.data.objects.new(f"zone{k}_review{i}", bpy.data.cameras.new(f"zone{k}_review{i}"))
        col.objects.link(cam)
        cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height = 24.0, "VERTICAL", 24.0
        p, yaw = at(k, s, 0.0, 1.6)
        q, _ = at(k, s + 3.0, 0.0, 1.6)
        cam.location = p
        cam.rotation_euler = (q - p).to_track_quat("-Z", "Y").to_euler()
        cam["wk_review_cam"] = True


# ------------------------------------------------------------------ hero units (asset stage units, built at origin)
BOOK_COLOURS = [(0.42, 0.08, 0.06), (0.08, 0.18, 0.32), (0.12, 0.26, 0.14), (0.55, 0.42, 0.18), (0.2, 0.1, 0.25),
                (0.6, 0.52, 0.4)]


def book_mesh(i):
    """Book variant i (12 of them): one mesh, cloth cover + cream page block (2 materials), spine toward -y,
    origin at the bottom centre. Shared by every book of that variant."""
    name = f"book_v{i}"
    me = bpy.data.meshes.get(name)
    if me is not None:
        return me
    rnd = random.Random(i)
    h, d, t = rnd.uniform(0.2, 0.3), rnd.uniform(0.14, 0.2), rnd.uniform(0.025, 0.06)
    bm = bmesh.new()
    box_bm(bm, t, d, h, (0, 0, h / 2), bevel=0.004)
    n0 = len(bm.faces)
    box_bm(bm, t * 0.86, d * 0.95, h * 0.94, (0, 0.006, h / 2))
    for f in list(bm.faces)[n0:]:
        f.material_index = 1
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(lookdev.varied(f"book_cloth{i % 6}", BOOK_COLOURS[i % 6], 0.7, var=0.35, scale=18.0))
    me.materials.append(lookdev.varied("pages", (0.86, 0.82, 0.7), 0.85, var=0.12, scale=40.0))
    return me


def book(i, col=None):
    """A book object of variant i % 12 (shared mesh)."""
    ob = bpy.data.objects.new(f"book{i}", book_mesh(i % 12))
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def bookshelf(col=None, length=10.0, levels=4, mat=None):
    """Open shelving along a wall: uprights every 1.25 m, `levels` boards."""
    mat = mat or mat_ph("shelf_wood", "rough_wood", 1.0)
    bm = bmesh.new()
    for i in range(levels):
        box_bm(bm, length, 0.36, 0.04, (0, 0, 0.4 + i * 0.78), bevel=0.006)
    for j in range(int(length / 1.25) + 1):
        box_bm(bm, 0.05, 0.36, 0.4 + levels * 0.78, (-length / 2 + j * 1.25, 0, (0.4 + levels * 0.78) / 2))
    return _obj("bookshelf", bm, [mat], col)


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


def neon_ring(i, col=None, radius=1.9, colour=(1, 0.3, 0.7)):
    """A neon torus across the corridor (its axis along the corridor), emission material of its own."""
    bm = bmesh.new()
    segs, rsegs, rr = 64, 10, 0.05
    rings = []
    for a in range(segs):
        th = 2 * math.pi * a / segs
        c = Vector((0, radius * math.cos(th), radius * math.sin(th)))
        nrm = c.normalized()
        rings.append([bm.verts.new(c + (nrm * math.cos(2 * math.pi * b / rsegs) + Vector((1, 0, 0)) *
                                        math.sin(2 * math.pi * b / rsegs)) * rr) for b in range(rsegs)])
    for a in range(segs):
        for b in range(rsegs):
            bm.faces.new((rings[a][b], rings[(a + 1) % segs][b], rings[(a + 1) % segs][(b + 1) % rsegs],
                          rings[a][(b + 1) % rsegs]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = mat_plain(f"neon{i}", (0.02, 0.02, 0.02), 0.3, emit=colour, strength=25.0)
    return _obj(f"neon_ring{i}", bm, [m], col)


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


def gn_rain(holder, drop):
    """Rain falling UP: z = fract(seed + 6 t) * H (6 laps per loop: periodic)."""
    ng = _gn("rain_up")
    N_, L = ng.nodes, ng.links
    gi, go = N_.new("NodeGroupInput"), N_.new("NodeGroupOutput")
    pos = N_.new("GeometryNodeInputPosition")
    sep = N_.new("ShaderNodeSeparateXYZ")
    L.new(pos.outputs[0], sep.inputs[0])
    z = _math(ng, "MULTIPLY", _math(ng, "FRACT", _math(ng, "ADD", _attr(ng, "seed"), _loop_t(ng, 6))), H)
    comb = N_.new("ShaderNodeCombineXYZ")
    L.new(sep.outputs["X"], comb.inputs["X"])
    L.new(sep.outputs["Y"], comb.inputs["Y"])
    L.new(z, comb.inputs["Z"])
    sp = N_.new("GeometryNodeSetPosition")
    L.new(gi.outputs[0], sp.inputs["Geometry"])
    L.new(comb.outputs[0], sp.inputs["Position"])
    oi = N_.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = drop
    oi.inputs["As Instance"].default_value = True
    iop = N_.new("GeometryNodeInstanceOnPoints")
    L.new(sp.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(iop.outputs[0], go.inputs[0])
    holder.modifiers.new("rain", "NODES").node_group = ng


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


def gn_dust(holder, mote):
    """Dust drifting on closed paths: offset = 0.35 (sin(2pi t + 6.28 seed), cos(2pi 2t + 3 seed), sin(2pi t + seed))."""
    ng = _gn("dust_drift")
    N_, L = ng.nodes, ng.links
    gi, go = N_.new("NodeGroupInput"), N_.new("NodeGroupOutput")
    t = _math(ng, "MULTIPLY", _loop_t(ng, 1), 2 * math.pi)
    seed = _attr(ng, "seed")
    comps = []
    for laps, ph_, fn in ((1, 6.28, "SINE"), (2, 3.0, "COSINE"), (1, 1.0, "SINE")):
        comps.append(_math(ng, "MULTIPLY", _math(ng, fn, _math(ng, "ADD", _math(ng, "MULTIPLY", t, laps),
                                                                _math(ng, "MULTIPLY", seed, ph_))), 0.35))
    off = N_.new("ShaderNodeCombineXYZ")
    for c, s in zip(comps, ("X", "Y", "Z")):
        L.new(c, off.inputs[s])
    sp = N_.new("GeometryNodeSetPosition")
    L.new(gi.outputs[0], sp.inputs["Geometry"])
    L.new(off.outputs[0], sp.inputs["Offset"])
    oi = N_.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = mote
    oi.inputs["As Instance"].default_value = True
    iop = N_.new("GeometryNodeInstanceOnPoints")
    L.new(sp.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(iop.outputs[0], go.inputs[0])
    holder.modifiers.new("dust", "NODES").node_group = ng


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


def zone_floating_library(k, col, rnd):
    walls = mat_ph("library_plaster", "white_rough_plaster", 2.0, tint=(1.0, 0.9, 0.75), tint_mix=0.3)
    shell(k, col, (mat_ph("library_floor", "brown_planks_03", 1.6), walls, walls))
    lights(k, col, power=160.0)
    act = activation(k)
    shelf_len = 10.0
    for y in (-(W / 2 - 0.2), W / 2 - 0.2):
        sh = place(bookshelf(col, shelf_len), k, 0.0, y, 0.0)
        turn = math.pi if y < 0 else 0.0                     # spines toward the corridor on both walls
        for lvl in range(4):
            s = -shelf_len / 2 + 0.1
            while s < shelf_len / 2 - 0.1:
                if rnd.random() < 0.3:                       # gaps: 70 % of the shelf holds books
                    s += rnd.uniform(0.15, 0.45)
                    continue
                b = book(rnd.randrange(10 ** 6), col)
                thick = b.dimensions.x
                place(b, k, s + thick / 2, y, 0.42 + lvl * 0.78, yaw_add=turn)
                lift = rnd.uniform(0.3, 2.2) * (1 if rnd.random() < 0.85 else 0.4)
                drive(b, "location", 2, f"{b.location.z:.4f} + {lift:.3f}*{act}")
                drive(b, "rotation_euler", 0, f"{b.rotation_euler.x:.4f} + {rnd.uniform(-1.2, 1.2):.3f}*{act}")
                drive(b, "rotation_euler", 1, f"{b.rotation_euler.y:.4f} + {rnd.uniform(-0.8, 0.8):.3f}*{act}")
                s += thick + rnd.uniform(0.0, 0.02)
        sh["wk_side"] = y


def zone_upward_rain(k, col, rnd):
    walls = mat_ph("rain_walls", "white_rough_plaster", 2.0, tint=(0.5, 0.6, 0.75), tint_mix=0.55, bright=0.6)
    floor = lookdev.varied("wet_floor", (0.04, 0.05, 0.06), rough=0.08, var=0.5, scale=1.5, rough_var=0.07)
    shell(k, col, (floor, walls, walls))
    lights(k, col, power=140.0)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.018)
    for v in bm.verts:
        v.co.z *= 7.0
    drop = _hide(_obj("rain_drop", bm, [mat_plain("drop_glass", (0.85, 0.92, 1.0), 0.05, transmission=0.85,
                                                  ior=1.33, emit=(0.6, 0.75, 1.0), strength=0.35)], protos()))
    pts, seeds = [], []
    for _ in range(2600):
        s, y = rnd.uniform(-6, 6), rnd.uniform(-W / 2 + 0.1, W / 2 - 0.1)
        if abs(y) < 0.45:                                    # the drops part around the camera's path
            continue
        p, _ = at(k, s, y, 0.0)
        pts.append(tuple(p))
        seeds.append(rnd.random())
    holder = points_mesh(f"zone{k}_rain", pts, {"seed": seeds}, col)
    gn_rain(holder, drop)


def zone_moon_pool(k, col, rnd):
    walls = mat_ph("pool_walls", "white_rough_plaster", 2.0, tint=(0.35, 0.42, 0.6), tint_mix=0.6, bright=0.45)
    shell(k, col, (lookdev.varied("pool_bed", (0.02, 0.03, 0.04), 0.4, var=0.5, scale=2.0), walls, walls))
    lights(k, col, power=40.0)
    bm = bmesh.new()
    a0, a1 = centre(k) - ZONE / 2, centre(k) + ZONE / 2
    steps = 24
    ring_in = [bm.verts.new(((R - W / 2) * math.cos(a0 + (a1 - a0) * i / steps),
                             (R - W / 2) * math.sin(a0 + (a1 - a0) * i / steps), 0.12)) for i in range(steps + 1)]
    ring_out = [bm.verts.new(((R + W / 2) * math.cos(a0 + (a1 - a0) * i / steps),
                              (R + W / 2) * math.sin(a0 + (a1 - a0) * i / steps), 0.12)) for i in range(steps + 1)]
    for i in range(steps):
        bm.faces.new((ring_in[i], ring_out[i], ring_out[i + 1], ring_in[i + 1]))
    _obj(f"zone{k}_water", bm, [mat_loop_water()], col)
    moon = prims.uv_sphere(f"zone{k}_moon", 1.15, segments=64, rings=32, mat=mat_moon())
    link(moon, col)
    place(moon, k, 3.8, 0.9, 3.7)
    drive(moon, "location", 2, f"{moon.location.z:.4f} + 0.25*sin(p*2)")      # the moon breathes, 2 laps a loop
    df = door_frame(col)
    place(df, k, -1.6, -1.1, 0.0, yaw_add=0.3)


def zone_shatter_hall(k, col, rnd):
    walls = mat_ph("hall_stone", "large_sandstone_blocks", 2.5, tint=(1.0, 0.97, 0.93), tint_mix=0.2)
    shell(k, col, (mat_ph("hall_floor", "granite_wall", 2.0, bright=0.8), walls, walls))
    lights(k, col, power=170.0)
    from worldkit import fracture
    b = bust(col)
    if not b.material_slots or b.material_slots[0].material is None:
        b.data.materials.clear()
        b.data.materials.append(mat_marble())
    sc_ = 2.4 / max(1e-3, max(b.dimensions))               # a 2.4 m head: the hall's giant
    b.data.transform(Matrix.Diagonal((sc_, sc_, sc_, 1.0)))
    b.location, b.rotation_euler, b.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    place(b, k, 1.2, 0.0, 0.9)
    bpy.context.view_layer.update()
    bm = bmesh.new()
    box_bm(bm, 1.3, 1.3, 0.9, (0, 0, 0.45), bevel=0.02)
    plinth = _obj(f"zone{k}_plinth", bm, [mat_marble()], col)
    place(plinth, k, 1.2, 0.0, 0.0)
    act = activation(k, power=1)
    core = lookdev.varied("marble_core", (0.8, 0.78, 0.74), 0.6, var=0.18, scale=12.0)
    pieces = fracture.voronoi(b, n=60, seed=k * 7 + 1, inside=core)
    cen = b.matrix_world @ (sum((Vector(v.co) for v in b.data.vertices), Vector()) / max(1, len(b.data.vertices)))
    for pc in pieces:
        d = (pc.location - cen)
        d = (d.normalized() if d.length > 1e-4 else Vector((0, 0, 1))) + Vector((0, 0, 0.35))
        dist = rnd.uniform(0.9, 2.2)
        for ax in range(3):
            drive(pc, "location", ax, f"{pc.location[ax]:.4f} + {d[ax] * dist:.4f}*{act}")
        for ax in range(2):
            drive(pc, "rotation_euler", ax, f"{pc.rotation_euler[ax]:.4f} + {rnd.uniform(-2.5, 2.5):.3f}*{act}")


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


def zone_neon_halo(k, col, rnd):
    mirror = mat_plain("mirror_walls", (0.6, 0.62, 0.66), rough=0.05, metal=1.0)
    shell(k, col, (lookdev.varied("neon_floor", (0.02, 0.02, 0.025), 0.15, var=0.5, scale=3.0, rough_var=0.08),
                   mirror, mirror))
    lights(k, col, power=25.0)
    n = 9
    for i in range(n):
        u = i / (n - 1)
        colour = (1.0 * (1 - u) + 0.17 * u, 0.24 * (1 - u) + 0.53 * u, 0.67 * (1 - u) + 0.77 * u)
        rg = neon_ring(i, col, colour=colour)
        s = -5.0 + 10.0 * u
        place(rg, k, s, 0.0, 2.3)
        m = rg.data.materials[0]
        drive(m.node_tree, 'nodes["Principled BSDF"].inputs["Emission Strength"].default_value', None,
              f"4 + 30*max(0, cos(p*8 - {i * 0.7:.3f}))**3")


def zone_dust_cathedral(k, col, rnd):
    walls = mat_ph("cathedral_stone", "large_sandstone_blocks", 2.5, tint=(1.0, 0.92, 0.8), tint_mix=0.25)
    shell(k, col, (mat_ph("cathedral_floor", "white_sandstone_blocks_02", 2.0, bright=0.8), walls, walls))
    lights(k, col, power=60.0)
    glow = mat_plain("window_glow", (1, 0.9, 0.7), 0.5, emit=(1.0, 0.85, 0.62), strength=9.0)
    beam = bpy.data.materials.get("light_beam") or bpy.data.materials.new("light_beam")
    beam.use_nodes = True
    nt = beam.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.86, 0.65, 1)
    em.inputs["Strength"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")                           # fades along the shaft (generated z: 0..1)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    fade = nt.nodes.new("ShaderNodeMath")
    fade.operation, fade.inputs[1].default_value = "MULTIPLY", 0.08
    nt.links.new(sep.outputs["Z"], fade.inputs[0])
    nt.links.new(fade.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for i, s in enumerate((-4.0, -1.5, 1.0, 3.5)):
        bm = bmesh.new()
        box_bm(bm, 0.28, 0.06, 3.6, (0, 0, 0))
        win = _obj(f"zone{k}_window{i}", bm, [glow], col)
        place(win, k, s, W / 2 - 0.02, 3.1)
        top, _ = at(k, s, W / 2 - 0.1, 3.4)                            # the shaft: window -> floor across the room
        foot, _ = at(k, s + 0.6, -0.9, 0.0)
        d = foot - top
        bm = bmesh.new()
        box_bm(bm, 0.45, 0.12, d.length, (0, 0, d.length / 2))
        b = _obj(f"zone{k}_shaft{i}", bm, [beam], col)
        b.location = top
        b.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        b.visible_shadow = False
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.006)
    mote = _hide(_obj("dust_mote", bm, [mat_plain("mote", (1, 0.95, 0.85), 0.5, emit=(1, 0.9, 0.7), strength=3.0)],
                      protos()))
    pts, seeds = [], []
    for _ in range(700):
        p, _ = at(k, rnd.uniform(-6, 6), rnd.uniform(-W / 2 + 0.3, W / 2 - 0.3), rnd.uniform(0.3, H - 0.3))
        pts.append(tuple(p))
        seeds.append(rnd.random())
    holder = points_mesh(f"zone{k}_dust", pts, {"seed": seeds}, col)
    gn_dust(holder, mote)


BUILDERS = [zone_floating_library, zone_upward_rain, zone_moon_pool, zone_shatter_hall, zone_pillar_tide,
            zone_escher_stairs, zone_neon_halo, zone_dust_cathedral]


def zone(k, seed=0, review=True):
    """Build zone k (shell, lights, content, the portal after it) into collection loop_zone<k>. Returns it."""
    col = collection(f"loop_zone{k}_{NAMES[k]}")
    BUILDERS[k](k, col, random.Random(1000 * k + seed))
    portal(k, col, mat_ph("portal_stone", "large_sandstone_blocks", 1.5, bright=0.85))
    if review:
        review_cams(k, col)
    return col


def world(strength=0.4):
    w = bpy.data.worlds.get("loop_world") or bpy.data.worlds.new("loop_world")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.012, 0.02, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = strength
    bpy.context.scene.world = w
    return w
