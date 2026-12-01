"""Built world, GPU edition, part 2: no plain boxes left. Every stone, ramp, quay and monument is built.

    import detail_hq as D
    D.install(R, W, seg)       # after world_hq.install(R); R = build_reel_v2, W = world_hq
    ...build the segment...
    D.after_segment(seg)

What changes (all procedural geometry + Poly Haven CC0 scans/models; nothing AI-generated):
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
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import build_still as S
import geometry as G
import kit

_ORIG = {}
MODE = {"seg": "", "ruin": False}
VSETS = {}
FOOTPRINTS = []                          # (x0, x1, y0, y1) of monuments: palms and piles keep out
A_HERO = (Vector((260.0, 30.0)), Vector((1.0, 0.45)))    # shot A's hero crew (xy) and haul direction: camps keep clear


def log(*a):
    print("STAGE detail", *a, flush=True)


def _link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def _rng(key):
    return random.Random(zlib.crc32(key.encode()))


# ================================================================== materials
def _mat(name, tex, tile, tint, mix, bright, rough_add=0.0, per_instance=False, sat=None):
    m = bpy.data.materials.get(name)
    if m is None:
        m = S.pbr(name, tex, tile, tint=tint, tint_mix=mix, bright=bright, rough_add=rough_add)
        if per_instance:
            _per_instance(m)
        if sat is not None:
            desaturate(m, sat)
    return m


def desaturate(m, sat):
    """Giza limestone is buff/cream, not salmon: the scans + tint + the warm AgX look read pink (preview 1)."""
    for n in m.node_tree.nodes:
        if n.type == "HUE_SAT":
            n.inputs["Saturation"].default_value = sat
            return m
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    src = bsdf.inputs["Base Color"].links[0].from_socket
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = sat
    nt.links.new(src, hs.inputs["Color"])
    nt.links.new(hs.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def _per_instance(m, lo=0.74, hi=1.14):
    """Instances share one mesh, so the 'shade' attribute (texture window + tone) comes from Object Info >
    Random instead: every block gets its own piece of the scan and its own tone."""
    nt = m.node_tree
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = lo
    mr.inputs["To Max"].default_value = hi
    nt.links.new(oi.outputs["Random"], mr.inputs["Value"])
    for n in [n for n in nt.nodes if n.type == "ATTRIBUTE" and n.attribute_name == "shade"]:
        for lk in list(n.outputs["Fac"].links):
            nt.links.new(mr.outputs["Result"], lk.to_socket)
        nt.nodes.remove(n)


def M_core():                     # Giza plateau limestone: tan, no joints in the scan (one block = one stone)
    return _mat("core_inst", "sandstone_cracks", 2.2, (0.95, 0.88, 0.74), 0.65, 1.22, per_instance=True, sat=0.5)


def M_tura():                     # fine white Tura limestone
    return _mat("tura_inst", "rock_boulder_dry", 2.5, (1.0, 0.97, 0.90), 0.45, 1.5, rough_add=-0.1, per_instance=True, sat=0.6)


def M_ruin():                     # weathered core blocks of today
    return _mat("ruin_inst", "worn_rock_natural_01", 2.4, (0.96, 0.87, 0.72), 0.6, 1.3, per_instance=True, sat=0.6)


def M_bark():
    return _mat("log_bark", "bark_willow_02", 1.0, (0.75, 0.6, 0.45), 0.35, 0.9, per_instance=True)


def M_wood():
    return _mat("worked_wood", "rough_wood", 1.0, (0.62, 0.44, 0.28), 0.35, 1.0, per_instance=True)


def M_reed():
    return _mat("reed_pbr", "reed_roof_04", 1.2, (0.95, 0.82, 0.55), 0.3, 1.1, per_instance=True)


def M_tafla():                    # ramp surfacing: tafla clay, dried and cracked
    return _mat("tafla", "mud_cracked_dry_03", 2.5, (0.86, 0.72, 0.55), 0.5, 1.0)


def M_gypsum():
    return _mat("gypsum", "white_rough_plaster", 1.5, (1.0, 0.97, 0.92), 0.4, 1.2, per_instance=True)


def M_mudbrick():
    import world_hq as W
    return W.mudbrick()


def M_basic(name, rgb, rough=0.6):
    return kit.mat_basic(name, rgb, rough)


def M_jar():
    m = bpy.data.materials.get("jar_clay")
    if m is None:
        import people as P
        m = P._mat("jar_clay", (0.42, 0.20, 0.10), 0.7, bump=0.2)
    return m


def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def marked(m):
    """Copy of a block material with red-ochre masons' marks on the block's front face (-Y): a levelling line
    and a crew-mark cartouche with strokes, brushed and faded."""
    name = m.name + "_marked"
    mm = bpy.data.materials.get(name)
    if mm:
        return mm
    mm = m.copy()
    mm.name = name
    nt = mm.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    src = bsdf.inputs["Base Color"].links[0].from_socket
    tc = N.new("ShaderNodeTexCoord")
    p = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], p.inputs[0])
    nn = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Normal"], nn.inputs[0])
    x, z = p.outputs["X"], p.outputs["Z"]
    front = _math(nt, "LESS_THAN", nn.outputs["Y"], -0.7)

    def inside(x0, x1, z0, z1):
        a = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", x, x0), _math(nt, "LESS_THAN", x, x1))
        b = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", z, z0), _math(nt, "LESS_THAN", z, z1))
        return _math(nt, "MULTIPLY", a, b)
    line = _math(nt, "COMPARE", z, 0.46)
    nt.links[-1].to_node.inputs[2].default_value = 0.011              # half-width of the levelling line
    s = 0.024
    cart = _math(nt, "SUBTRACT", inside(-0.36, 0.02, 0.10, 0.34), inside(-0.36 + s, 0.02 - s, 0.10 + s, 0.34 - s))
    st1 = inside(-0.27, -0.245, 0.15, 0.29)
    st2 = inside(-0.16, -0.135, 0.15, 0.29)
    st3 = inside(-0.08, -0.03, 0.20, 0.225)
    tick = inside(0.18, 0.205, 0.30, 0.62)
    mask = _math(nt, "ADD", _math(nt, "ADD", line, cart), _math(nt, "ADD", _math(nt, "ADD", st1, st2), _math(nt, "ADD", st3, tick)))
    mask = _math(nt, "MULTIPLY", _math(nt, "MINIMUM", mask, 1.0), front)
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 38.0
    nz.inputs["Detail"].default_value = 6.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    brush = N.new("ShaderNodeMapRange")
    brush.inputs["From Min"].default_value = 0.38
    brush.inputs["From Max"].default_value = 0.55
    L.new(nz.outputs["Fac"], brush.inputs["Value"])
    mask = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", mask, brush.outputs["Result"]), 0.85)
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(mask, mix.inputs["Factor"])
    L.new(src, mix.inputs[6])
    mix.inputs[7].default_value = (0.40, 0.08, 0.035, 1.0)
    L.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mm


def casing_material():
    """Polished Tura limestone casing with fine course and block joints (brick pattern on the face plane)."""
    m = bpy.data.materials.get("casing_hq")
    if m:
        return m
    m = S.pbr("casing_hq", "rock_boulder_dry", 5.0, tint=(1.0, 0.96, 0.88), tint_mix=0.35, bright=1.55, rough_add=-0.3)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    p = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], p.inputs[0])
    nn = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Normal"], nn.inputs[0])
    ew = _math(nt, "GREATER_THAN", _math(nt, "ABSOLUTE", nn.outputs["X"]), _math(nt, "ABSOLUTE", nn.outputs["Y"]))
    u = _math(nt, "ADD", _math(nt, "MULTIPLY", p.outputs["Y"], ew), _math(nt, "MULTIPLY", p.outputs["X"], _math(nt, "SUBTRACT", 1.0, ew)))
    cv = N.new("ShaderNodeCombineXYZ")
    L.new(u, cv.inputs["X"])
    L.new(p.outputs["Z"], cv.inputs["Y"])
    br = N.new("ShaderNodeTexBrick")
    br.offset = 0.5
    L.new(cv.outputs[0], br.inputs["Vector"])
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.010
    br.inputs["Mortar Smooth"].default_value = 0.3
    br.inputs["Brick Width"].default_value = 1.9
    br.inputs["Row Height"].default_value = 1.05
    br.inputs["Color1"].default_value = (0.90, 0.89, 0.87, 1)
    br.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1)
    br.inputs["Mortar"].default_value = (0.72, 0.70, 0.66, 1)
    src = bsdf.inputs["Base Color"].links[0].from_socket
    mul = N.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    L.new(src, mul.inputs[6])
    L.new(br.outputs["Color"], mul.inputs[7])
    L.new(mul.outputs[2], bsdf.inputs["Base Color"])
    bp = N.new("ShaderNodeBump")
    bp.invert = True
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.02
    L.new(br.outputs["Fac"], bp.inputs["Height"])
    old = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].links else None
    if old is not None:
        L.new(old, bp.inputs["Normal"])
    L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# ================================================================== instancing (geometry nodes)
def _variant_collection(name, objs):
    col = bpy.data.collections.new(name)
    for i, o in enumerate(objs):
        o.name = f"{name}_{i:03d}"
        o["detailed"] = 1
        col.objects.link(o)
    return col


def _gn_group(col):
    """Join(base mesh without the instance points, Instance on Points(points, collection[idx], rot, scl))."""
    name = "inst_" + col.name
    ng = bpy.data.node_groups.get(name)
    if ng:
        return ng
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")

    def named(dt, nm):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = dt
        n.inputs["Name"].default_value = nm
        return n.outputs["Attribute"]
    isp = named("BOOLEAN", "is_pt")
    m2p = N.new("GeometryNodeMeshToPoints")
    L.new(gi.outputs[0], m2p.inputs["Mesh"])
    L.new(isp, m2p.inputs["Selection"])
    dele = N.new("GeometryNodeDeleteGeometry")
    dele.domain = "POINT"
    L.new(gi.outputs[0], dele.inputs["Geometry"])
    L.new(isp, dele.inputs["Selection"])
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    iop = N.new("GeometryNodeInstanceOnPoints")
    L.new(m2p.outputs["Points"], iop.inputs["Points"])
    L.new(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    L.new(named("INT", "idx"), iop.inputs["Instance Index"])
    e2r = N.new("FunctionNodeEulerToRotation")
    L.new(named("FLOAT_VECTOR", "rot"), e2r.inputs["Euler"])
    L.new(e2r.outputs["Rotation"], iop.inputs["Rotation"])
    L.new(named("FLOAT_VECTOR", "scl"), iop.inputs["Scale"])
    j = N.new("GeometryNodeJoinGeometry")
    L.new(iop.outputs["Instances"], j.inputs[0])
    L.new(dele.outputs[0], j.inputs[0])
    L.new(j.outputs[0], go.inputs[0])
    return ng


def instancer(name, col, pts, bm=None, mats=(), parent=None, location=(0.0, 0.0, 0.0)):
    """One object: the mesh in `bm` (if any) plus instances of col's objects at pts.
    pts: (x, y, z, rx, ry, rz, sx, sy, sz, idx) in the object's local space."""
    me = bpy.data.meshes.new(name)
    if bm is not None:
        bm.to_mesh(me)
        bm.free()
    nb = len(me.vertices)
    n = len(pts)
    if n:
        a = np.asarray(pts, dtype=np.float64)
        co = np.zeros((nb + n) * 3, dtype=np.float32)
        if nb:
            base = np.zeros(nb * 3, dtype=np.float32)
            me.vertices.foreach_get("co", base)
            co[:nb * 3] = base
        me.vertices.add(n)
        co[nb * 3:] = a[:, 0:3].astype(np.float32).ravel()
        me.vertices.foreach_set("co", co)
        tot = nb + n
        isp = np.zeros(tot, dtype=bool)
        isp[nb:] = True
        rot = np.zeros((tot, 3), dtype=np.float32)
        rot[nb:] = a[:, 3:6]
        scl = np.ones((tot, 3), dtype=np.float32)
        scl[nb:] = a[:, 6:9]
        idx = np.zeros(tot, dtype=np.int32)
        idx[nb:] = a[:, 9].astype(np.int32)
        me.attributes.new("is_pt", "BOOLEAN", "POINT").data.foreach_set("value", isp)
        me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", rot.ravel())
        me.attributes.new("scl", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", scl.ravel())
        me.attributes.new("idx", "INT", "POINT").data.foreach_set("value", idx)
    me.update()
    for m in mats:
        me.materials.append(m)
    ob = _link(bpy.data.objects.new(name, me))
    ob["detailed"] = 1
    ob.location = location
    if parent is not None:
        ob.parent = parent
    if n:
        mod = ob.modifiers.new("instances", "NODES")
        mod.node_group = _gn_group(col)
    return ob


def scatter_place(name, col, pts, cell=60.0):
    """Ground-level instances split into cells (one object each), so lower_valley can drop each cell to the
    floodplain by its own centre."""
    groups = {}
    for p in pts:
        if any(f[0] < p[0] < f[1] and f[2] < p[1] < f[3] for f in FOOTPRINTS):
            continue
        groups.setdefault((math.floor(p[0] / cell), math.floor(p[1] / cell)), []).append(p)
    out = []
    for (i, j), g in groups.items():
        cx = sum(p[0] for p in g) / len(g)
        cy = sum(p[1] for p in g) / len(g)
        loc = [(p[0] - cx, p[1] - cy, *p[2:]) for p in g]
        out.append(instancer(f"{name}_{i}_{j}", col, loc, location=(cx, cy, 0.0)))
    return out


# ================================================================== block geometry
def _block_bm(L, D, H, rnd, bevel=0.03, chips=(1, 3), chip=(0.05, 0.16), erode=False):
    """A dressed stone block, origin at the bottom centre, front face -Y: uneven corners, rounded edges, chips."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= L
        v.co.y *= D
        v.co.z = (v.co.z + 0.5) * H
        v.co.x += rnd.uniform(-0.012, 0.012)
        v.co.y += rnd.uniform(-0.012, 0.012)
        if v.co.z > 0.1:
            v.co.z += rnd.uniform(-0.012, 0.012)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel * (2.2 if erode else 1.0), offset_type="OFFSET",
                    segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    nchips = rnd.randint(*chips) + (rnd.randint(4, 8) if erode else 0)
    for _ in range(nchips):
        sx, sy = rnd.choice((-1, 1)), rnd.choice((-1, 1))
        top = rnd.random() < 0.75
        sz = 1 if top else -1
        depth = rnd.uniform(*chip) * (2.2 if erode else 1.0)
        if rnd.random() < 0.5:                                   # a corner knocked off
            P = Vector((sx * L / 2, sy * D / 2, H if top else 0.0))
            nrm = Vector((sx * rnd.uniform(0.5, 1.2), sy * rnd.uniform(0.5, 1.2), sz * rnd.uniform(0.5, 1.2))).normalized()
        else:                                                    # a spall along an edge
            along = rnd.uniform(-0.35, 0.35)
            if rnd.random() < 0.5:
                P = Vector((along * L, sy * D / 2, H if top else 0.0))
                nrm = Vector((rnd.uniform(-0.15, 0.15), sy * rnd.uniform(0.6, 1.2), sz * rnd.uniform(0.6, 1.2))).normalized()
            else:
                P = Vector((sx * L / 2, along * D, H if top else 0.0))
                nrm = Vector((sx * rnd.uniform(0.6, 1.2), rnd.uniform(-0.15, 0.15), sz * rnd.uniform(0.6, 1.2))).normalized()
        co = P - nrm * depth
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=co, plane_no=nrm, clear_outer=True)
        edges = [e for e in bm.edges if e.is_boundary]
        if edges:
            bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = False
    return bm


def _block_object(name, L, D, H, rnd, mat, erode=False):
    me = bpy.data.meshes.new(name)
    _block_bm(L, D, H, rnd, erode=erode).to_mesh(me)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o["dims"] = (L, D, H)
    o["detailed"] = 1
    return o


def _override_mat(o, m):
    o.material_slots[0].link = "OBJECT"
    o.material_slots[0].material = m


# ---------------------------------------------------------------- course blocks (pyramids)
HC = (0.65, 0.95, 1.3)                  # block height classes (courses are 0.55-1.42 m)
LC = (1.05, 1.4, 1.8, 2.2)              # lengths
DEPTH = 1.35


def core_set(key="core"):
    """24 shapes (3 heights x 4 lengths x 2) + 6 with masons' marks; key 'ruin' = eroded, unmarked."""
    if key in VSETS:
        return VSETS[key]
    ruin = key == "ruin"
    mat = M_ruin() if ruin else M_core()
    rnd = _rng(key)
    objs = []
    for H in HC:
        for L in LC:
            for alt in range(2):
                objs.append(_block_object(key, L, DEPTH, H, rnd, mat, erode=ruin))
    mk = marked(mat)
    for hc in range(3):
        for lc in (1, 2):
            src = objs[(hc * 4 + lc) * 2]
            o = bpy.data.objects.new(key + "_m", src.data)
            o["dims"] = src["dims"]
            if not ruin:
                _override_mat(o, mk)
            objs.append(o)
    VSETS[key] = _variant_collection(key, objs)
    return VSETS[key]


def _core_idx(hc, lc, rnd, mark_p):
    if mark_p and lc in (1, 2) and rnd.random() < mark_p:
        return 24 + hc * 2 + (0 if lc == 1 else 1)
    return (hc * 4 + lc) * 2 + rnd.randrange(2)


def _ring(z, h, w, cx, cy, rnd, ruin=False, notch=None, mark_p=0.035):
    pts = []
    hc = min(range(3), key=lambda i: abs(HC[i] - h))
    sz = h / HC[hc] * 0.985
    sides = (((0, -1), 0.0), ((1, 0), math.pi / 2), ((0, 1), math.pi), ((-1, 0), -math.pi / 2))
    for s, ((nx, ny), rz) in enumerate(sides):
        tx, ty = -ny, nx
        t0, t1 = (-w, w) if s in (0, 2) else (-w + DEPTH, w - DEPTH)
        t = t0
        while t < t1 - 0.25:
            lc = rnd.choices(range(4), weights=(0.25, 0.35, 0.25, 0.15))[0]
            Lb, sx = LC[lc], 1.0
            rem = t1 - t
            if rem < Lb + 0.6:                                    # last block of the side: fit it
                lc = min(range(4), key=lambda i: abs(LC[i] - rem))
                Lb = LC[lc]
                sx = max(0.3, (rem - 0.015) / Lb)
            c = t + Lb * sx / 2
            t += Lb * sx + rnd.uniform(0.012, 0.03)
            if ruin:
                setback = abs(rnd.gauss(0.0, 0.12))
                if rnd.random() < 0.06 or (abs(c) > w - 2.5 and rnd.random() < 0.25):
                    continue                                      # missing stones, worn corners
            else:
                setback = rnd.gauss(0.0, 0.02)
            if notch and s == 2 and z + h > notch[3] and z < notch[4] and notch[0] - 0.6 < cx + tx * c < notch[1] + 0.6:
                continue
            d = w - DEPTH / 2 - setback
            jr = 0.03 if ruin else 0.006
            pts.append((cx + nx * d + tx * c, cy + ny * d + ty * c, z + rnd.uniform(-0.006, 0.006),
                        rnd.gauss(0, jr * 0.4), rnd.gauss(0, jr * 0.4), rz + rnd.gauss(0, jr), sx, 1.0, sz,
                        _core_idx(hc, lc, rnd, 0.0 if ruin else mark_p)))
    return pts


def _fill(z, h, w, cx, cy, rnd, ruin=False, partial=False):
    """The top course: rows of blocks over the whole platform; under construction, the north half (ramp side)
    is still being laid."""
    pts = []
    hc = min(range(3), key=lambda i: abs(HC[i] - h))
    sz = h / HC[hc] * 0.985
    y = -w + 0.05
    while y < w - 0.4:
        dy = min(DEPTH, w - y)
        x = -w + rnd.uniform(0.0, 0.8)
        while x < w - 0.3:
            lc = rnd.choices(range(4), weights=(0.25, 0.35, 0.25, 0.15))[0]
            Lb = min(LC[lc], w - x)
            sx = Lb / LC[lc]
            keep = 1.0
            if partial:
                keep = 0.45 if y > 0.25 * w else 0.93
            if ruin:
                keep = 0.9
            if rnd.random() < keep:
                pts.append((cx + x + Lb / 2, cy + y + dy / 2, z, 0.0, 0.0, rnd.choice((0.0, math.pi)) + rnd.gauss(0, 0.008),
                            sx, dy / DEPTH, sz, _core_idx(hc, lc, rnd, 0.0)))
            x += Lb + rnd.uniform(0.012, 0.03)
        y += dy + rnd.uniform(0.012, 0.03)
    return pts


def courses_object(name, courses, mat, cx=0.0, cy=0.0, half=G.HALF, full_h=G.HEIGHT, inset=1.2, notch=None,
                   fill_top=True, partial=False, ruin=False, seed=0):
    """Backing core (hidden, set back) + a ring of real blocks on every course + the top course laid in blocks."""
    rnd = random.Random(seed)
    col = core_set("ruin" if ruin else "core")
    bm = bmesh.new()
    shade = bm.faces.layers.float.new("shade")
    pts = []
    last = len(courses) - 1
    for i, (z, h) in enumerate(courses):
        w = half * (1 - (z + h) / full_h) - inset
        if w <= 0.4:
            continue
        top = fill_top and i == last
        if not top:
            wi = w - 0.25
            n0 = len(bm.faces)
            if notch and z + h > notch[3] and z < notch[4]:
                x0, x1, depth = notch[0], notch[1], notch[2]
                yb = cy + w - depth
                S.add_box(bm, cx - wi, cx + wi, cy - wi, yb, z, z + h - 0.015)
                S.add_box(bm, cx - wi, x0, yb, cy + wi, z, z + h - 0.015)
                S.add_box(bm, x1, cx + wi, yb, cy + wi, z, z + h - 0.015)
            else:
                S.add_box(bm, cx - wi, cx + wi, cy - wi, cy + wi, z, z + h - 0.015)
            v = rnd.uniform(0.72, 1.12)
            for f in list(bm.faces)[n0:]:
                f[shade] = v
        if w > 2 * DEPTH + 0.5:
            pts += _ring(z, h, w, cx, cy, rnd, ruin=ruin, notch=notch)
            if top:
                pts += _fill(z, h, w - DEPTH, cx, cy, rnd, ruin=ruin, partial=partial and w > 30)
        else:
            pts += _fill(z, h, w, cx, cy, rnd, ruin=ruin)
    ob = instancer(name, col, pts, bm=bm, mats=(mat,))
    log(f"{name}: {len(courses)} courses, {len(pts)} blocks")
    return ob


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
    o = _ORIG["box"]("ramp", -9, 9, y1, y0, 0, 1, M_tafla())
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


# ================================================================== props library
def _lathe_bm(prof, segs=16):
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), z)) for k in range(segs)]
            for r, z in prof]
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    return bm


def _tube_bm(bm, pts, r, sides=6):
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = t.cross(Vector((0, 0, 1)))
        if a.length < 1e-4:
            a = t.cross(Vector((1, 0, 0)))
        a.normalize()
        b = t.cross(a)
        rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides)) * r)
                      for k in range(sides)])
    for ra, rb in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            bm.faces.new((ra[k], ra[(k + 1) % sides], rb[(k + 1) % sides], rb[k]))


def _cyl_bm(L, r, segs=10, axis="X"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r * 0.92, depth=L)
    if axis == "X":
        bmesh.ops.rotate(bm, verts=list(bm.verts), cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
        bmesh.ops.translate(bm, verts=list(bm.verts), vec=(0, 0, r))
    else:
        bmesh.ops.translate(bm, verts=list(bm.verts), vec=(0, 0, L / 2))
    for v in bm.verts:                                          # a little crooked, like a real pole
        v.co.y += 0.02 * math.sin(v.co.x * 1.3) if axis == "X" else 0.0
    return bm


def _heap_bm(rnd, flat=0.35):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))
    for v in bm.verts:
        n = noise.noise(v.co * 1.7 + off)
        v.co *= 1.0 + 0.25 * n
        v.co.z = max(0.0, v.co.z) * flat
    for f in bm.faces:
        f.smooth = True
    return bm


def _obj(name, bm, mat, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return bpy.data.objects.new(name, me)


def _polyhaven_props():
    """Poly Haven models (CC0), each joined into one mesh at the origin, sitting on z = 0. Skipped offline."""
    wanted = {"basket": ["wicker_basket_01", "wicker_basket_02"],
              "jar": ["ceramic_vase_01", "ceramic_vase_03", "ceramic_vase_04", "antique_ceramic_vase_01"],
              "bowl": ["wooden_bowl_01", "wooden_bowl_02"],
              "tool": ["wooden_hammer_01"],
              "logpile": ["dead_tree_trunk"],
              "brush": ["dry_branches_medium_01"]}
    out = {}
    try:
        from worldkit import polyhaven as ph
    except Exception as e:
        log(f"poly haven props skipped ({e})")
        return out
    tmp = bpy.data.collections.new("ph_tmp")
    for kind, ids in wanted.items():
        for aid in ids:
            try:
                new = ph.model(aid, "1k", tmp)
            except Exception as e:
                log(f"  {aid} skipped ({type(e).__name__})")
                continue
            meshes = [o for o in new if o.type == "MESH"]
            if not meshes:
                continue
            bm = bmesh.new()
            mats = []
            for o in meshes:
                b2 = bmesh.new()
                b2.from_mesh(o.data)
                b2.transform(o.matrix_world)
                base = len(mats)
                for m in o.data.materials:
                    mats.append(m)
                for f in b2.faces:
                    f.material_index += base
                tme = bpy.data.meshes.new("t")
                b2.to_mesh(tme)
                b2.free()
                bm.from_mesh(tme)
                bpy.data.meshes.remove(tme)
            xs = [v.co.x for v in bm.verts]
            ys = [v.co.y for v in bm.verts]
            zs = [v.co.z for v in bm.verts]
            bmesh.ops.translate(bm, verts=list(bm.verts), vec=(-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs)))
            me = bpy.data.meshes.new(aid)
            bm.to_mesh(me)
            bm.free()
            for m in mats:
                me.materials.append(m)
            o = bpy.data.objects.new(aid, me)
            if len(me.polygons) > 4000:
                tmpc = bpy.context.scene.collection
                tmpc.objects.link(o)
                ph.decimate(o, 4000 if kind != "logpile" else 6000)
                tmpc.objects.unlink(o)
            out.setdefault(kind, []).append(o)
            for x in new:
                bpy.data.objects.remove(x, do_unlink=True)
    bpy.data.collections.remove(tmp)
    log(f"poly haven props: {sum(len(v) for v in out.values())} models")
    return out


SKETCHFAB_PROPS = [                                              # CC0 museum scans first, then CC BY (needs a credit)
    ("jar", "cef5cab281b8423f9abdf11b420aeb83", dict(height=0.72, max_polys=20000, name="sf_storage_jar")),
    ("jar", "f64c57d647324140add058dcbcafccf9", dict(height=0.32, max_polys=15000, name="sf_travertine_jar")),
    ("quern", "5dd8cde3ed094770a92f1552a0b5853d", dict(length=0.62, max_polys=15000, name="sf_saddle_quern")),
    ("jar", "f53afbe2077a4c12bc7e13dffeac11f1", dict(height=0.62, max_polys=20000, name="sf_pottery")),
    ("jar", "4bb5d53be21d4cbd9bf39fc4a8043cac", dict(height=0.55, max_polys=8000, name="sf_vase")),
    ("basket", "81b9a15bbb284add917056520897d6a4", dict(height=0.8, max_polys=15000, name="sf_baskets")),
    ("basket", "7c30d436083045be803ea11b3ce22271", dict(height=0.32, max_polys=10000, name="sf_basket")),
    ("donkey", "2b4086035df94d9e88fd0f18d34b3872", dict(height=1.5, max_polys=25000, name="sf_donkey")),
]
# AI-reconstructed from CC0 museum photos of real Old Kingdom objects (scripts/gen3d.sh on the GPU machine)
GEN3D_PROPS = [
    ("jar", "chicago_129964_jar", dict(height=0.55, max_polys=20000)),                        # Old Kingdom jar
    ("jar", "cleveland_101374_squat_jar_with_lug_handles", dict(height=0.38, max_polys=20000)),
    ("bowl", "chicago_130073_bowl", dict(length=0.32, max_polys=12000)),                      # Old Kingdom bowl
    ("bowl", "cleveland_152161_spouted_bowl", dict(length=0.3, max_polys=12000)),             # Dynasty 4
    ("tool", "chicago_136378_mortar_and_pestle", dict(length=0.36, max_polys=12000)),
    ("headrest", "cleveland_94073_headrest_of_irut", dict(height=0.21, max_polys=12000)),     # Dynasties 5-6
]
SKETCHFAB_VEG = [
    ("acacia", "bb14c2bb679b4d0bb1c578a27e2ddabf", dict(height=7.5, max_polys=30000, name="sf_acacia")),
    ("palm_young", "9a6e53a3c4a94c3c8144492709fca607", dict(height=2.6, max_polys=30000, name="sf_palm_young_a")),
    ("palm_young", "7b16be71b86d45f29bddf8be5913161f", dict(height=3.2, max_polys=40000, name="sf_palm_young_b")),
]


def props():
    """The prop library (procedural + Poly Haven) and kind -> instance indices."""
    if "props" in VSETS:
        return VSETS["props"], VSETS["props_kinds"]
    rnd = _rng("props")
    wood, bark, reed, jar = M_wood(), M_bark(), M_reed(), M_jar()
    items = []                                                  # (kind, object)
    for _ in range(2):                                          # rope coils
        bm = bmesh.new()
        pts, turns = [], rnd.uniform(3.0, 4.5)
        for i in range(int(turns * 24)):
            a = i / 24 * 2 * math.pi
            r = 0.1 + 0.22 * i / (turns * 24)
            pts.append((r * math.cos(a), r * math.sin(a), 0.022 + 0.03 * (i % 24 == 0)))
        _tube_bm(bm, pts, 0.02)
        items.append(("coil", _obj("coil", bm, bpy.data.materials.get("rope") or kit.mat_basic("rope", (0.45, 0.36, 0.22), 0.9), True)))
    for L in (3.2, 3.9):                                        # levers (lying)
        items.append(("lever", _obj("lever", _cyl_bm(L, 0.065), wood, True)))
    for L in (2.0, 2.6):                                        # log rollers
        items.append(("log", _obj("roller", _cyl_bm(L, 0.13, 12), bark, True)))
    for L in (14.4, 14.4):                                      # ramp sleepers (across the 14.4 m lane)
        items.append(("sleeper", _obj("sleeper", _cyl_bm(L, 0.15, 12), bark, True)))
    for H in (1.6, 1.9):                                        # posts
        items.append(("post", _obj("post", _cyl_bm(H, 0.11, 10, axis="Z"), bark, True)))
    bm = bmesh.new()                                            # wedge
    vs = [bm.verts.new(p) for p in ((-0.15, -0.06, 0), (0.15, -0.06, 0), (0.15, 0.06, 0), (-0.15, 0.06, 0), (-0.15, -0.06, 0.1), (-0.15, 0.06, 0.1))]
    for f in ((0, 3, 2, 1), (0, 1, 4), (3, 5, 2), (0, 4, 5, 3), (1, 2, 5, 4)):
        bm.faces.new([vs[i] for i in f])
    items.append(("wedge", _obj("wedge", bm, wood)))
    items.append(("jar", _obj("zir", _lathe_bm([(0.0, 0.0), (0.10, 0.0), (0.26, 0.22), (0.30, 0.45), (0.24, 0.70), (0.13, 0.80),
                                                  (0.15, 0.86), (0.13, 0.86), (0.11, 0.80)]), jar, True)))
    items.append(("jar", _obj("jug", _lathe_bm([(0.0, 0.0), (0.06, 0.0), (0.14, 0.12), (0.15, 0.26), (0.08, 0.36), (0.05, 0.42),
                                                  (0.065, 0.45), (0.05, 0.45)]), jar, True)))
    items.append(("basket", _obj("basket", _lathe_bm([(0.0, 0.0), (0.20, 0.0), (0.30, 0.10), (0.33, 0.24), (0.31, 0.24), (0.28, 0.11), (0.18, 0.02), (0.0, 0.02)], 20), reed, True)))
    items.append(("mould", _obj("mould", _lathe_bm([(0.0, 0.0), (0.16, 0.0), (0.13, 0.12), (0.09, 0.28), (0.0, 0.30)]), jar, True)))
    items.append(("tool", _obj("mallet", _lathe_bm([(0.0, 0.0), (0.05, 0.0), (0.065, 0.12), (0.06, 0.2), (0.022, 0.21), (0.02, 0.42), (0.0, 0.42)]), wood, True)))
    o = items[-1][1]
    o.data.transform(Matrix.Translation((0, 0, 0.065)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    dol = kit.mat_basic("dolerite", (0.045, 0.045, 0.05), 0.55)
    for _ in range(2):                                          # dolerite pounders
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.13)
        for v in bm.verts:
            v.co *= rnd.uniform(0.85, 1.1)
            v.co.z += 0.11
        items.append(("pounder", _obj("pounder", bm, dol, True)))
    for _ in range(2):
        items.append(("heap", _obj("chips_heap", _heap_bm(rnd), M_core(), True)))
    items.append(("gypsum", _obj("gypsum_heap", _heap_bm(rnd, 0.45), M_gypsum(), True)))
    items.append(("mat", _obj("mat_roll", _cyl_bm(1.8, 0.16, 12), reed, True)))
    for k in range(2):                                          # reed sun shelters
        bm = bmesh.new()
        W_, D_, H_ = (3.2, 2.6, 2.25) if k == 0 else (4.4, 3.0, 2.4)
        for x in (-W_ / 2, W_ / 2):
            for y in (-D_ / 2, D_ / 2):
                h = H_ + (0.25 if y < 0 else -0.05)
                c = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.06, radius2=0.05, depth=h)
                bmesh.ops.translate(bm, verts=c["verts"], vec=(x, y, h / 2))
        post_faces = len(bm.faces)
        c = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, verts=c["verts"], vec=(W_ + 0.6, D_ + 0.6, 0.06))
        bmesh.ops.rotate(bm, verts=c["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(6), 3, "X"))
        bmesh.ops.translate(bm, verts=c["verts"], vec=(0, 0, H_ + 0.12))
        for i, f in enumerate(bm.faces):
            f.material_index = 0 if i < post_faces else 1
        o = _obj("shelter", bm, bark)
        o.data.materials.append(reed)
        items.append(("shelter", o))
    rg = kit.mat_basic("reed_green", (0.20, 0.27, 0.08), 0.55, sss=0.15, sss_rgb=(0.5, 0.7, 0.2))
    rd = kit.mat_basic("reed_dry", (0.46, 0.38, 0.20), 0.7)
    for k in range(3):                                           # reed / papyrus clumps for the shores
        bm = bmesh.new()
        dry_faces = []
        for b in range(rnd.randint(26, 40)):
            a, r = rnd.uniform(0, 6.28), rnd.uniform(0, 0.4)
            base = Vector((r * math.cos(a), r * math.sin(a), 0.0))
            h = rnd.uniform(0.9, 2.3)
            lean = Vector((math.cos(a), math.sin(a), 0.0)) * rnd.uniform(0.05, 0.45)
            w = rnd.uniform(0.012, 0.028)
            side = Vector((-math.sin(a), math.cos(a), 0.0)) * w
            pts = [base + lean * (u * u) + Vector((0, 0, h * u)) for u in (0.0, 0.35, 0.7, 1.0)]
            row = []
            for i, p in enumerate(pts):
                f = 1.0 - i / 3.0
                row.append((bm.verts.new(p - side * f), bm.verts.new(p + side * f)))
            for i in range(3):
                fc = bm.faces.new((row[i][0], row[i][1], row[i + 1][1], row[i + 1][0]))
                if b % 4 == 0:
                    dry_faces.append(fc)
        for fc in dry_faces:
            fc.material_index = 1
        o = _obj("reeds", bm, rg, True)
        o.data.materials.append(rd)
        items.append(("reed", o))
    for kind, uid, kw in SKETCHFAB_PROPS:                         # real models (Sketchfab, CC BY, credited)
        try:
            from worldkit import assets
            items.append((kind, assets.model(uid, **kw)))
        except Exception as e:
            log(f"sketchfab {kind} {uid[:8]} skipped ({type(e).__name__}: {e})")
    try:                                                          # AI-reconstructed museum objects, if generated
        from worldkit import gen3d
        if gen3d.allowed():
            have = set(gen3d.available())
            for kind, name, kw in GEN3D_PROPS:
                if name in have:
                    items.append((kind, gen3d.model(name, **kw)))
            log(f"gen3d: {len([n for _, n, _ in GEN3D_PROPS if n in have])}/{len(GEN3D_PROPS)} museum objects available")
    except Exception as e:
        log(f"gen3d props skipped ({type(e).__name__}: {e})")
    for kind, objs in _polyhaven_props().items():
        for o in objs:
            items.append((kind, o))
    kinds = {}
    for i, (k, _) in enumerate(items):
        kinds.setdefault(k, []).append(i)
    col = _variant_collection("props", [o for _, o in items])
    VSETS["props"], VSETS["props_kinds"] = col, kinds
    return col, kinds


# what a work area holds (kind, relative weight, scale range)
CAMP = [("jar", 6, (0.9, 1.5)), ("basket", 5, (0.9, 1.4)), ("coil", 4, (0.9, 1.3)), ("lever", 4, (1.0, 1.0)),
        ("log", 3, (1.0, 1.0)), ("wedge", 2, (0.9, 1.4)), ("tool", 3, (0.9, 1.2)), ("pounder", 2, (0.8, 1.3)),
        ("bowl", 2, (0.9, 1.3)), ("mat", 1, (1.0, 1.0)), ("logpile", 1, (0.8, 1.2)), ("brush", 1, (0.8, 1.2)),
        ("quern", 2, (0.9, 1.1))]


def camp_points(area, n, rnd, z=0.0, mix=CAMP, avoid=None, keep=None):
    """n props scattered in clusters over area (x0, x1, y0, y1)."""
    col, K = props()
    mix = [m for m in mix if m[0] in K]
    pts = []
    if not mix:
        return pts
    centres = [(rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])) for _ in range(max(1, n // 10))]
    tries = 0
    while len(pts) < n and tries < n * 6:
        tries += 1
        cx, cy = rnd.choice(centres)
        x, y = cx + rnd.gauss(0, 1.6), cy + rnd.gauss(0, 1.6)
        if not (area[0] < x < area[1] and area[2] < y < area[3]):
            continue
        if avoid and avoid(x, y):
            continue
        if keep and not keep(x, y):
            continue
        kind, _, (s0, s1) = rnd.choices(mix, weights=[m[1] for m in mix])[0]
        s = rnd.uniform(s0, s1)
        tilt = (rnd.gauss(0, 0.04), rnd.gauss(0, 0.04)) if kind not in ("lever", "log") else (0.0, 0.0)
        pts.append((x, y, z, tilt[0], tilt[1], rnd.uniform(0, 6.28), s, s, s, rnd.choice(K[kind])))
    return pts


def features(area, rnd, z=0.0, shelters=0, heaps=0, gypsum=0, jars_station=0, avoid=None):
    col, K = props()
    pts = []

    def ok(x, y):
        return not (avoid and avoid(x, y))
    for _ in range(shelters):
        x, y = rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])
        if ok(x, y):
            pts.append((x, y, z, 0, 0, rnd.uniform(0, 6.28), 1, 1, 1, rnd.choice(K["shelter"])))
            for j in range(rnd.randint(2, 5)):                    # jars and baskets in its shade
                kk = rnd.choice(("jar", "basket", "mould" if "mould" in K else "jar"))
                s = rnd.uniform(0.9, 1.3)
                pts.append((x + rnd.uniform(-1.2, 1.2), y + rnd.uniform(-1.0, 1.0), z, 0, 0, rnd.uniform(0, 6.28), s, s, s, rnd.choice(K[kk])))
    for kind, n, (s0, s1), flat in (("heap", heaps, (1.6, 4.5), 1.0), ("gypsum", gypsum, (0.7, 1.6), 1.0)):
        for _ in range(n):
            x, y = rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])
            if ok(x, y):
                s = rnd.uniform(s0, s1)
                pts.append((x, y, z - 0.05 * s, 0, 0, rnd.uniform(0, 6.28), s * rnd.uniform(0.8, 1.3), s, s * flat, rnd.choice(K[kind])))
    for _ in range(jars_station):                                # a row of big water jars (for wetting the sand)
        x, y = rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])
        a = rnd.uniform(0, math.pi)
        for j in range(rnd.randint(4, 7)):
            if ok(x, y):
                s = rnd.uniform(1.2, 1.6)
                pts.append((x + math.cos(a) * j * 0.75, y + math.sin(a) * j * 0.75, z, 0, 0, rnd.uniform(0, 6.28), s, s, s, K["jar"][0]))
    return pts


# ================================================================== single blocks, stockpiles
SMALL = ((1.1, 1.0, 0.85), (1.3, 1.0, 0.85), (1.6, 1.05, 0.9))


def small_set(white):
    key = "white_small" if white else "pile_small"
    if key in VSETS:
        return VSETS[key]
    mat = M_tura() if white else M_core()
    rnd = _rng(key)
    objs = [_block_object(key, L, D, H, rnd, mat) for (L, D, H) in SMALL for _ in range(2)]
    if not white:
        mk = marked(mat)
        for i in (2, 4):
            o = bpy.data.objects.new(key + "_m", objs[i].data)
            o["dims"] = objs[i]["dims"]
            _override_mat(o, mk)
            objs.append(o)
    VSETS[key] = _variant_collection(key, objs)
    return VSETS[key]


def _is_white(material):
    n = (material.name if material else "").lower()
    return n.startswith(("tura", "white", "casing", "causeway"))


def block_obj(name, x0, x1, y0, y1, z0, z1, material):
    """A single block (cargo, the last block, a sledge's load) as a real cut stone with the same bounds."""
    col = small_set(_is_white(material))
    L, D, H = x1 - x0, y1 - y0, z1 - z0
    src = min(col.objects[:6], key=lambda o: abs(o["dims"][0] - L) + abs(o["dims"][1] - D))
    o = _link(bpy.data.objects.new(name, src.data))
    o["detailed"] = 1
    o.location = ((x0 + x1) / 2, (y0 + y1) / 2, z0)
    o.scale = (L / src["dims"][0], D / src["dims"][1], H / src["dims"][2])
    return o


def block_piles(n, region, seed=0, white=False):
    """Stockpiles instead of loose boxes: rows of 1-4 blocks, some stacked, some on log rollers, with tools."""
    rnd = random.Random(seed + 900)
    col = small_set(white)
    nv = len(col.objects)
    _, K = props()
    blocks, gear = [], []
    for i in range(n):
        x, y = rnd.uniform(region[0], region[1]), rnd.uniform(region[2], region[3])
        th = rnd.uniform(0, math.pi)
        c, s = math.cos(th), math.sin(th)
        k = rnd.choice((1, 1, 2, 2, 3, 4))
        logs = rnd.random() < 0.3
        z0 = 0.26 if logs else 0.0
        for j in range(k):
            lx = (j - (k - 1) / 2) * 1.5
            vi = rnd.randrange(nv)
            blocks.append((x + c * lx, y + s * lx, z0, rnd.gauss(0, 0.01), rnd.gauss(0, 0.01), th + rnd.gauss(0, 0.04), 1, 1, 1, vi))
        if k >= 2 and rnd.random() < 0.4:
            for j in range(k - 1):
                lx = (j - (k - 2) / 2) * 1.5
                blocks.append((x + c * lx, y + s * lx, z0 + 0.87, rnd.gauss(0, 0.01), rnd.gauss(0, 0.01), th + rnd.gauss(0, 0.05), 1, 1, 1, rnd.randrange(nv)))
        if logs:
            for ly in (-0.35, 0.35):
                gear.append((x - s * ly, y + c * ly, 0.0, 0, 0, th + rnd.gauss(0, 0.05), (k * 1.5 + 0.6) / 2.0, 1, 1, K["log"][0]))
        for _ in range(rnd.choice((0, 1, 1, 2, 3))):
            kind = rnd.choice(("lever", "coil", "wedge", "basket", "jar", "tool", "pounder"))
            a, r = rnd.uniform(0, 6.28), rnd.uniform(1.2, 2.6)
            sc_ = rnd.uniform(0.9, 1.25)
            gear.append((x + math.cos(a) * r, y + math.sin(a) * r, 0.0, 0, 0, rnd.uniform(0, 6.28), sc_, sc_, sc_, rnd.choice(K[kind])))
    scatter_place(f"piles{seed}", col, blocks)
    scatter_place(f"pilegear{seed}", VSETS["props"], gear)


# ================================================================== sledge
def sledge(name, loc, facing=0.0, block_size=(1.3, 1.0, 0.85), block_mat=None):
    """Two rounded runners with upswept prows, lashed crossbars, the block roped down. Faces +Y."""
    root = bpy.data.objects.new(name, None)
    kit.link(root)
    bark, wood = M_bark(), M_wood()
    L = block_size[1] + 1.2
    rope_m = bpy.data.materials.get("rope") or kit.mat_basic("rope", (0.45, 0.36, 0.22), 0.9)
    for s in (-1, 1):
        bm = bmesh.new()
        pts = []
        for i in range(13):
            y = -L / 2 + L * i / 12
            lift = max(0.0, (y - (L / 2 - 0.45)) / 0.45) ** 2 * 0.32
            pts.append((s * 0.42, y, 0.09 + lift))
        _tube_bm(bm, pts, 0.09, 8)
        o = kit.link(_obj(name + f"_runner{s}", bm, wood, True))
        o.parent = root
    bm = bmesh.new()
    for i in range(5):
        y = -L / 2 + 0.3 + i * (L - 0.6) / 4
        _tube_bm(bm, [(-0.58, y, 0.21), (0.58, y, 0.21)], 0.055, 8)
    cb = kit.link(_obj(name + "_bars", bm, bark, True))
    cb.parent = root
    bm = bmesh.new()                                            # lashings where bars cross the runners
    for i in range(5):
        y = -L / 2 + 0.3 + i * (L - 0.6) / 4
        for s in (-1, 1):
            ring = [(s * 0.42 + 0.13 * math.cos(a), y + 0.02 * math.sin(3 * a), 0.16 + 0.11 * math.sin(a))
                    for a in [k * 2 * math.pi / 12 for k in range(13)]]
            _tube_bm(bm, ring, 0.013, 5)
    la = kit.link(_obj(name + "_lash", bm, rope_m, True))
    la.parent = root
    bx, by, bz = block_size
    blk = block_obj("Cube_" + name, -bx / 2, bx / 2, -by / 2, by / 2, 0.26, 0.26 + bz, block_mat)
    blk.parent = root
    bm = bmesh.new()                                            # two ropes over the block, tied to the runners
    for yy in (-by * 0.28, by * 0.28):
        _tube_bm(bm, [(-0.42, yy, 0.22), (-bx / 2 - 0.03, yy, 0.3), (-bx / 2 - 0.03, yy, 0.26 + bz),
                      (-bx / 2 + 0.05, yy, 0.29 + bz), (bx / 2 - 0.05, yy, 0.29 + bz), (bx / 2 + 0.03, yy, 0.26 + bz),
                      (bx / 2 + 0.03, yy, 0.3), (0.42, yy, 0.22)], 0.016, 6)
    rp = kit.link(_obj(name + "_ropes", bm, rope_m, True))
    rp.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, facing)
    root["front"] = [0, L / 2, 0.35]
    return root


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


# ================================================================== workers' town
def house(name, x, y, w, d, h, rnd, door_side=-1):
    ob = _ORIG["house"](name, x, y, w, d, h, rnd, door_side)
    x0, x1, y0, y1 = x - w / 2, x + w / 2, y - d / 2, y + d / 2
    mat = ob.data.materials[0]
    bm = bmesh.new()
    yd = min(3.2, 11.0 - d - 0.8)
    if yd > 1.3 and rnd.random() < 0.6:                            # a walled yard in front of the door
        g = rnd.uniform(x0 + 0.6, x1 - 1.6)
        S.add_box(bm, x0, g, y0 - yd, y0 - yd + 0.35, 0, 1.7)
        S.add_box(bm, g + 1.0, x1, y0 - yd, y0 - yd + 0.35, 0, 1.7)
        S.add_box(bm, x0, x0 + 0.35, y0 - yd, y0, 0, 1.7)
        S.add_box(bm, x1 - 0.35, x1, y0 - yd, y0, 0, 1.7)
    if rnd.random() < 0.4:                                         # stair up to the roof along the east wall
        n = int(h / 0.28)
        for k in range(n):
            S.add_box(bm, x1, x1 + 0.85, y1 - 0.5 - (k + 1) * 0.3, y1 - 0.5 - k * 0.3, 0, (k + 1) * 0.28)
    if bm.faces:
        o = S.mesh_obj(name + "_yard", bm, mat)
        o["detailed"] = 0
    else:
        bm.free()
    _, K = props()
    pr = TOWN_PROPS
    for _ in range(rnd.randint(1, 4)):                             # roof clutter
        kind = rnd.choice(("jar", "basket", "mat", "brush", "mould", "bowl"))
        if kind in K:
            s = rnd.uniform(0.8, 1.2)
            pr.append((rnd.uniform(x0 + 0.6, x1 - 0.6), rnd.uniform(y0 + 0.6, y1 - 0.6), h + 0.25, 0, 0, rnd.uniform(0, 6.28), s, s, s, rnd.choice(K[kind])))
    if "headrest" in K and rnd.random() < 0.3:                     # a headrest left on the roof (people slept up there)
        pr.append((rnd.uniform(x0 + 0.8, x1 - 0.8), rnd.uniform(y0 + 0.8, y1 - 0.8), h + 0.25, 0, 0, rnd.uniform(0, 6.28), 1, 1, 1,
                   rnd.choice(K["headrest"])))
    for _ in range(rnd.randint(0, 3)):                             # by the door
        kind = rnd.choice(("jar", "basket", "bowl", "mould"))
        if kind in K:
            s = rnd.uniform(0.9, 1.3)
            pr.append((rnd.uniform(x0 + 0.3, x1 - 0.3), y0 - rnd.uniform(0.4, 1.2), 0.0, 0, 0, rnd.uniform(0, 6.28), s, s, s, rnd.choice(K[kind])))
    return ob


TOWN_PROPS = []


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
        for i in range(6):                                         # long galleries (barracks) west of the houses
            x = cx - 52 + i * 6.3
            _ORIG["house"](f"gallery{i}", x, cy + 22, 4.8, 34.0, 3.3, rnd)
            house_props = TOWN_PROPS
            _, K = props()
            for _ in range(5):
                s = rnd.uniform(0.9, 1.3)
                house_props.append((x + rnd.uniform(-1.8, 1.8), cy + 22 - 17 - rnd.uniform(0.5, 2.0), 0.0, 0, 0, rnd.uniform(0, 6.28), s, s, s,
                                    rnd.choice(K["jar"] + K["basket"])))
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


def birds(name, center, n, radius, h, seed, dark=True, span=1.3):
    """Birds circling overhead (black kites over the site, egrets over the river): a body and two flapping
    wings each, on looping keyframes. Motion blur turns the flaps into a blur, like a real camera."""
    rnd = random.Random(seed)
    m = kit.mat_basic("kite" if dark else "egret", (0.05, 0.04, 0.035) if dark else (0.85, 0.84, 0.8), 0.6)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.09)
    bmesh.ops.scale(bm, vec=(1.0, 2.6, 0.8), verts=list(bm.verts))
    body_me = bpy.data.meshes.new(name + "_body")
    bm.to_mesh(body_me)
    bm.free()
    body_me.materials.append(m)
    wing_me = {}
    for s in (-1, 1):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((0, 0.12, 0), (s * span / 2, 0.02, 0.02), (s * span / 2 * 0.8, -0.14, 0.0), (0, -0.12, 0))]
        bm.faces.new(vs if s > 0 else vs[::-1])
        me = bpy.data.meshes.new(f"{name}_wing{s}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        wing_me[s] = me
    fps = bpy.context.scene.render.fps
    for i in range(n):
        piv = _link(bpy.data.objects.new(f"{name}_pivot{i}", None))
        piv.location = (center[0] + rnd.uniform(-radius, radius) * 0.4, center[1] + rnd.uniform(-radius, radius) * 0.4, 0.0)
        period = rnd.uniform(14, 28) * fps * (radius / 60.0) ** 0.5
        a0, d = rnd.uniform(0, 6.28), rnd.choice((-1, 1))
        piv.rotation_euler = (0, 0, a0)
        piv.keyframe_insert("rotation_euler", index=2, frame=0)
        piv.rotation_euler = (0, 0, a0 + d * 2 * math.pi)
        piv.keyframe_insert("rotation_euler", index=2, frame=period)
        for fc in piv.animation_data.action.fcurves:
            fc.extrapolation = "LINEAR"
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        body = _link(bpy.data.objects.new(f"{name}_b{i}", body_me))
        body.parent = piv
        r = rnd.uniform(radius * 0.4, radius)
        body.location = (r, 0.0, h + rnd.uniform(-h * 0.35, h * 0.35))
        body.rotation_euler = (rnd.uniform(-0.15, 0.15), -d * 0.35, 0.0 if d > 0 else math.pi)
        flap = rnd.uniform(5.0, 8.0)
        for s in (-1, 1):
            w = _link(bpy.data.objects.new(f"{name}_w{i}{s}", wing_me[s]))
            w.parent = body
            gl = rnd.random() < 0.6                              # kites glide most of the time, then flap
            for k, ang in enumerate((0.55, -0.45, 0.55) if not gl else (0.12, 0.05, 0.12)):
                w.rotation_euler = (0.0, -s * ang, 0.0)
                w.keyframe_insert("rotation_euler", index=1, frame=k * flap)
            fc = w.animation_data.action.fcurves[0]
            fc.modifiers.new("CYCLES")
    log(f"birds: {n} {'kites' if dark else 'egrets'} over {center}")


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
