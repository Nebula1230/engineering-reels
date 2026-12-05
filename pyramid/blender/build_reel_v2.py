"""Animated segments for "How do you build THIS with copper tools?" (SCENARIO_build.md, shots_build.json).

  blender -b -P blender/build_reel.py -- <SEG> <out_dir> [--samples N] [--scale P] [--only f1,f2] [--resume]

Segments (global seconds, rendered with overlaps for the transitions):
  A 0-9.175      hook crew -> crane up to the whole building site (pyramid half-built, crews, town, harbour, Nile)
  B 8.825-16     the Nile: Merer's boat under sail with white limestone, other boats, palms (whip in)
  C 16-22        map-like aerial at noon: the lost Nile branch bringing boats to the harbour under the plateau
  D 22-33        ground level: a block lands on a sledge, then the crew hauls while water is poured on the sand
  E 33-36        fast pull back: dozens of sledges on the ramps
  F 36-45        timelapse: the pyramid rises course by course, days race by, a granite barge arrives
  G 45-48.3      the last stones at the top, workers cheering (flash out)
  H 47.7-55.5    the finished pyramid cased in polished white limestone, Nile and palms below (wipe out)
  I 54.5-62      the same view today: the stepped ruin at sunrise (loop)
Everything is built from code: MakeHuman people (people.py), procedural boats/palms/town/water, Poly Haven scans.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_still as S  # noqa: E402
import kit  # noqa: E402
import people as P  # noqa: E402
import mixamo as MX  # noqa: E402
SKILLS = os.path.join(os.path.dirname(os.path.dirname(HERE)), ".claude", "skills")
sys.path.insert(0, os.path.join(SKILLS, "space-transitions", "scripts"))
try:
    import camera_paths as CP  # noqa: E402,F401  (not used by the segments; optional in the GPU bundle)
except ImportError:
    CP = None

G = S.G
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["A", "."]
SEG, OUTDIR = argv[0], os.path.abspath(argv[1] if len(argv) > 1 else ".")
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
SAMPLES, SCALE = int(opt("--samples", 16)), int(opt("--scale", 50))
FPS = 30
sc = S.sc
kit.SC = sc
P.enable(sc)
MX.enable(sc)
MXB = []
PULL_CYCLE = list(range(145, 230))           # one full pull of "Pulling A Rope" (lean peaks every ~80 frames)
RND = random.Random(1)
SPANS = dict(A=(0.0, 9.175), B=(8.825, 16.0), C=(16.0, 22.0), D=(22.0, 33.0), E=(33.0, 36.0), F=(36.0, 45.0),
             G=(45.0, 48.3), H=(47.7, 55.5), I=(54.5, 62.0))
BODIES = []


# ================================================================== helpers
def F(t):
    return round(t * FPS)


def obj_key(o, path, value, t, interp="LINEAR"):
    setattr(o, path, value)
    o.keyframe_insert(path, frame=F(t))
    if o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp


def vis_key(o, t, visible):
    """Keyframe render visibility on an object and all its children (hiding an empty alone hides nothing)."""
    for x in [o] + list(o.children_recursive):
        x.hide_render = not visible
        x.keyframe_insert("hide_render", frame=F(t))


def sun_key(az, el, energy, colour, angle=1.8):
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = energy
    sun.angle = math.radians(angle)
    sun.color = colour
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = (-sun_dir(az, el)).to_track_quat("-Z", "Y")
    sc.collection.objects.link(so)
    return so


def sun_dir(az, el):
    return Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el)),
                   math.sin(math.radians(el))))


def mat(name, rgb, rough=0.6, metal=0.0, trans=0.0, ior=1.45):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    return m


def box(name, x0, x1, y0, y1, z0, z1, material):
    bm = bmesh.new()
    S.add_box(bm, x0, x1, y0, y1, z0, z1)
    return S.mesh_obj(name, bm, material)


def linked(src, loc, rot=0.0, scale=1.0):
    o = bpy.data.objects.new(src.name + "_i", src.data)
    sc.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = loc, (0, 0, rot), (scale,) * 3
    return o


# ================================================================== materials
def M_block():
    return S.pbr("block_stone", "large_sandstone_blocks", 3.0, tint=(1.0, 0.86, 0.64), tint_mix=0.6, bright=1.4)


def M_white_block():
    return S.pbr("tura_white", "large_sandstone_blocks", 4.0, tint=(1.0, 0.97, 0.9), tint_mix=0.85, bright=2.2, rough_add=-0.25)


def M_mud():
    return S.pbr("mudbrick", "clay_block_wall", 3.0, tint=(0.9, 0.7, 0.5), tint_mix=0.5, bright=1.15)


def M_water():
    m = bpy.data.materials.get("nile")
    if m:
        return m
    m = bpy.data.materials.new("nile")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.03, 0.12, 0.11, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Specular IOR Level"].default_value = 0.7
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = 0.6
    nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    w = nz.inputs["W"]
    w.default_value = 0.0
    w.keyframe_insert("default_value", frame=0)
    w.default_value = 12.0
    w.keyframe_insert("default_value", frame=62 * FPS)
    for fc in nt.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.12
    bp.inputs["Distance"].default_value = 0.2
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def water(name, x0, x1, y0, y1, z=0.4):
    """Water surface ABOVE the ground plane (z=0 caused z-fighting: the Nile flickered in and out). Fields built
    before it are trimmed out of it (worldkit.biome.clip_fields): no parcel ever lies in the water."""
    o = box(name, x0, x1, y0, y1, z - 0.2, z, M_water())
    o.visible_shadow = False
    from worldkit import biome
    hole = [(x0 - 3.0, x1 + 3.0, y0 - 3.0, y1 + 3.0)]
    for f in [f for f in sc.objects if f.get("wk_fields") is not None]:
        biome.clip_fields(f, hole)
    return o


# ================================================================== palms (3 variants, instanced)
_PALMS = []


def palm_variant(seed):
    rnd = random.Random(seed)
    h = rnd.uniform(9, 15)
    bm = bmesh.new()
    lean = Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 0))
    rings = []
    n = 14
    for i in range(n + 1):                                         # curved, tapering trunk
        u = i / n
        c = lean * (u ** 2) + Vector((0, 0, h * u))
        r = 0.24 - 0.08 * u
        rings.append([bm.verts.new(c + Vector((math.cos(a) * r, math.sin(a) * r, 0))) for a in [k * 2 * math.pi / 8 for k in range(8)]])
    for i in range(n):
        for k in range(8):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % 8], rings[i + 1][(k + 1) % 8], rings[i + 1][k]))
    top = lean + Vector((0, 0, h))
    trunk_faces = len(bm.faces)
    for f in range(18):                                            # fronds: arching spines with leaflets
        az = f * 2 * math.pi / 18 + rnd.uniform(-0.1, 0.1)
        rise = rnd.uniform(0.15, 0.7)
        L = rnd.uniform(3.0, 4.2)
        dirh = Vector((math.cos(az), math.sin(az), 0))
        spine = []
        for i in range(11):
            u = i / 10
            spine.append(top + dirh * (L * u) + Vector((0, 0, L * (rise * u - 0.75 * u * u))))
        for i in range(1, 11):
            p = spine[i]
            t_ = (spine[i] - spine[i - 1]).normalized()
            side = t_.cross(Vector((0, 0, 1))).normalized()
            ll = 0.7 * math.sin(math.pi * (i / 10) ** 0.8) + 0.1
            for s in (-1, 1):
                a = bm.verts.new(spine[i - 1])
                b = bm.verts.new(p)
                c = bm.verts.new(p + side * ll * s + Vector((0, 0, -0.35 * ll)))
                bm.faces.new((a, b, c))
    me = bpy.data.meshes.new(f"palm{seed}")
    bm.to_mesh(me)
    bm.free()
    trunk_m = mat("palm_trunk", (0.25, 0.17, 0.10), 0.85)
    frond_m = mat("palm_frond", (0.12, 0.26, 0.06), 0.55)
    me.materials.append(trunk_m)
    me.materials.append(frond_m)
    for pg in me.polygons:
        pg.material_index = 0 if pg.index < trunk_faces else 1
    o = bpy.data.objects.new(f"palm{seed}", me)
    sc.collection.objects.link(o)
    o.hide_render = o.hide_viewport = True
    return o


def palms_along(points, seed=0, spacing_jitter=4.0):
    global _PALMS
    if not _PALMS:
        _PALMS = [palm_variant(s) for s in (3, 7, 11)]
    rnd = random.Random(seed)
    for p in points:
        o = linked(_PALMS[rnd.randrange(3)], (p[0] + rnd.uniform(-spacing_jitter, spacing_jitter), p[1] + rnd.uniform(-spacing_jitter, spacing_jitter), 0),
                   rnd.uniform(0, 6.28), rnd.uniform(0.8, 1.15))
        o.hide_render = o.hide_viewport = False


# ================================================================== boats
def boat(name, loc, heading, L=20.0, cargo=4, crew=5, sail=True, seed=0, white=True):
    """An Old Kingdom cargo boat: lofted hull with upturned ends, deck cargo of limestone blocks, mast, sail, crew.
    heading: radians (0 = +X)."""
    rnd = random.Random(seed)
    root = bpy.data.objects.new(name, None)
    sc.collection.objects.link(root)
    W, Dp = L * 0.16, L * 0.08
    bm = bmesh.new()
    n = 24
    secs = []
    for i in range(n + 1):
        u = i / n
        x = -L / 2 + L * u
        w = W * (math.sin(math.pi * u) ** 0.55) + 0.05
        sheer = Dp + 2.2 * (2 * u - 1) ** 6 * L * 0.05             # ends sweep upward
        keel = -Dp * (math.sin(math.pi * u) ** 0.8)
        prof = [(-w, sheer), (-w * 0.9, keel * 0.5), (0, keel), (w * 0.9, keel * 0.5), (w, sheer)]
        secs.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(n):
        for k in range(4):
            bm.faces.new((secs[i][k], secs[i][k + 1], secs[i + 1][k + 1], secs[i + 1][k]))
    me = bpy.data.meshes.new(name + "_hull")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat("hull_wood", (0.28, 0.17, 0.09), 0.7))
    hull = bpy.data.objects.new(name + "_hull", me)
    sc.collection.objects.link(hull)
    hull.parent = root
    deck = box(name + "_deck", -L * 0.38, L * 0.38, -W * 0.85, W * 0.85, Dp - 0.12, Dp, mat("deck_wood", (0.36, 0.24, 0.13), 0.75))
    deck.parent = root
    bm_ = M_white_block() if white else M_block()
    for i in range(cargo):                                         # limestone blocks on deck
        x = -L * 0.3 + i * (L * 0.6 / max(1, cargo - 1))
        b = box(f"{name}_cargo{i}", x - 0.7, x + 0.7, -0.55, 0.55, Dp, Dp + 0.9, bm_)
        b.parent = root
    if sail:
        mast_h = L * 0.55
        bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=mast_h, location=(L * 0.08, 0, Dp + mast_h / 2), vertices=8)
        mast = bpy.context.object
        mast.data.materials.append(mat("mast", (0.3, 0.2, 0.1), 0.7))
        mast.parent = root
        for zz in (Dp + mast_h - 0.3, Dp + mast_h * 0.35):          # yards
            bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=W * 3.0, location=(L * 0.08, 0, zz), vertices=6, rotation=(math.radians(90), 0, 0))
            y = bpy.context.object
            y.data.materials.append(mat("mast", (0.3, 0.2, 0.1), 0.7))
            y.parent = root
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=1, location=(L * 0.08 + 0.4, 0, Dp + mast_h * 0.675),
                                        rotation=(math.radians(90), 0, math.radians(90)))
        s = bpy.context.object
        s.scale = (W * 2.9, mast_h * 0.63, 1)
        for v in s.data.vertices:                                  # billowing sail
            v.co.z = 0.35 * (1 - (2 * v.co.x) ** 2) * (1 - (2 * v.co.y) ** 2)
        sm = bpy.data.materials.get("sail_linen")
        if sm is None:
            sm = mat("sail_linen", (0.93, 0.87, 0.72), 0.85)
            bs = sm.node_tree.nodes["Principled BSDF"]
            bs.inputs["Subsurface Weight"].default_value = 0.6
            bs.inputs["Transmission Weight"].default_value = 0.35     # thin linen: the sun glows through (no grey board)
            bs.inputs["Sheen Weight"].default_value = 0.5
        s.data.materials.append(sm)
        sol = s.modifiers.new("thick", "SOLIDIFY")
        sol.thickness = 0.03
        s.parent = root
    if BODIES and crew:
        for i in range(crew):                                      # crew on deck (poles, steering oars, overseer)
            x = rnd.uniform(-L * 0.42, L * 0.42)
            pp = P.person(rnd.choice(BODIES), rnd.choice(("stand", "lever", "point")), (x, rnd.uniform(-W * 0.5, W * 0.5), Dp),
                          rnd.uniform(0, 6.28), seed=rnd.randrange(10 ** 6))
            pp.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, heading)
    return root


# ================================================================== town, smoke
def town(cx, cy, rows=6, cols=7, seed=0):
    rnd = random.Random(seed)
    mud = M_mud()
    dark = mat("doorway", (0.02, 0.015, 0.01), 1.0)
    for r in range(rows):
        for c in range(cols):
            w, d, h = rnd.uniform(5, 9), rnd.uniform(5, 9), rnd.uniform(2.6, 4.0)
            x, y = cx + c * 11 + rnd.uniform(-1, 1), cy + r * 11 + rnd.uniform(-1, 1)
            box(f"house{r}{c}", x - w / 2, x + w / 2, y - d / 2, y + d / 2, 0, h, mud)
            box(f"door{r}{c}", x - 0.5, x + 0.5, y - d / 2 - 0.05, y - d / 2 + 0.02, 0, 1.9, dark)
            if rnd.random() < 0.18:
                smoke(f"smoke{r}{c}", (x, y, h))


def smoke(name, base, height=26.0):
    """A thin column of cooking-fire smoke: narrow and denser at the fire, widening and thinning as it rises,
    its edge eaten by drifting noise (never the hard ellipsoid of a scaled sphere: that read as a grey capsule)."""
    m = bpy.data.materials.get("smoke")
    if not m:
        m = bpy.data.materials.new("smoke")
        m.use_nodes = True
        nt = m.node_tree
        N, L = nt.nodes, nt.links
        N.remove(N["Principled BSDF"])
        pv = N.new("ShaderNodeVolumePrincipled")
        pv.inputs["Color"].default_value = (0.62, 0.60, 0.58, 1)
        tc = N.new("ShaderNodeTexCoord")
        mp = N.new("ShaderNodeMapping")
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        loc = mp.inputs["Location"]
        loc.default_value = (0, 0, 0)
        loc.keyframe_insert("default_value", frame=0)
        loc.default_value = (0, 0, -6.0)                            # the texture drifts upward = rising smoke
        loc.keyframe_insert("default_value", frame=62 * FPS)
        for fc in nt.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

        def mth(op, a, b=None):
            n = N.new("ShaderNodeMath")
            n.operation = op
            n.use_clamp = op in ("SUBTRACT", "MULTIPLY_ADD")
            for k, v in enumerate((a, b)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[k].default_value = v
                else:
                    L.new(v, n.inputs[k])
            return n.outputs[0]
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 2.2
        nz.inputs["Detail"].default_value = 6
        nz.inputs["Distortion"].default_value = 0.6
        L.new(mp.outputs["Vector"], nz.inputs["Vector"])
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(tc.outputs["Object"], sep.inputs[0])
        u = mth("MULTIPLY", mth("ADD", sep.outputs["Z"], 1.0), 0.5)               # 0 at the fire, 1 at the top
        r = mth("SQRT", mth("ADD", mth("MULTIPLY", sep.outputs["X"], sep.outputs["X"]),
                              mth("MULTIPLY", sep.outputs["Y"], sep.outputs["Y"])))
        w = mth("ADD", mth("MULTIPLY", u, 0.75), 0.2)                              # the column widens as it rises
        core = mth("SUBTRACT", 1.0, mth("DIVIDE", r, w))
        wisp = mth("MULTIPLY", mth("SUBTRACT", nz.outputs["Fac"], 0.42), 3.0)      # eaten edges, holes, wisps
        fade = mth("POWER", mth("SUBTRACT", 1.0, u), 1.6)
        dens = mth("MULTIPLY", mth("MULTIPLY", mth("MULTIPLY", core, wisp), fade), 0.35)
        L.new(dens, pv.inputs["Density"])
        L.new(pv.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(base[0], base[1] + 2, base[2] + height / 2), segments=12, ring_count=8)
    o = bpy.context.object
    o.name = name
    o.scale = (3.5, 3.5, height / 2)
    o.data.materials.append(m)
    return o


# ================================================================== the site
def ground(tint=(1.0, 0.82, 0.58), size=40000):
    sand = S.pbr("plateau", "sandy_gravel", 1.6, tint=tint, tint_mix=0.55, bright=1.15)
    sand.node_tree.nodes["Normal Map"].inputs["Strength"].default_value = 2.0
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    bpy.context.object.data.materials.append(sand)


def fields(x0, x1, y0, y1, seed=0):
    """Nile-valley farmland (worldkit.biome.fields): irregular parcels of crops in rows and fallow silt, bare farm
    earth along the paths and ditches, trimmed out of every water surface already built (and out of water built
    later: see water()). Sits 0.15 m above the ground plane (no z-fighting), under the water (0.4 m)."""
    from worldkit import biome
    keep = biome.water_rects(sc, pad=3.0, match=lambda n: n.startswith("nile"))
    return biome.fields("fields", (x0, x1, y0, y1), seed=seed, keep_out=keep)


def pyramid_core(height, chunks=1, ramp=True):
    """The stepped core under construction at `height` m; chunks>1 = separate objects per height band (timelapse)."""
    stone = S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.80, 0.55), tint_mix=0.6, bright=1.3)
    objs = []
    if chunks == 1:
        objs.append(S.stepped_pyramid(stone, height=height))
    else:
        rnd_state = random.getstate()
        z = 0.0
        hs = S.course_heights(height)
        per = math.ceil(len(hs) / chunks)
        for k in range(chunks):
            bm = bmesh.new()
            shade = bm.faces.layers.float.new("shade")
            for h in hs[k * per:(k + 1) * per]:
                w = G.HALF * (1 - (z + h) / G.HEIGHT) - 1.2
                n0 = len(bm.faces)
                S.add_box(bm, -w, w, -w, w, z, z + h)
                v = random.uniform(0.72, 1.12)
                for f in list(bm.faces)[n0:]:
                    f[shade] = v
                z += h
            o = S.mesh_obj(f"core{k}", bm, stone)
            o["z_top"] = z
            objs.append(o)
        random.setstate(rnd_state)
    if ramp:
        rm = S.pbr("ramp", "sandy_gravel", 1.2, tint=(0.74, 0.62, 0.48), tint_mix=0.65, bright=0.9)   # rubble + mud fill
        rm.node_tree.nodes["Normal Map"].inputs["Strength"].default_value = 2.5
        w_top = G.HALF * (1 - height / G.HEIGHT)
        y0, y1 = w_top + 2.2 * height + 40, w_top
        o = box("ramp", -9, 9, y1, y0, 0, 1, rm)
        for v in o.data.vertices:
            if v.co.z > 0.5:
                v.co.z = height * (y0 - v.co.y) / (y0 - y1)
        objs.append(o)
    return objs


def crew(name, sledge_loc, direction, n=7, seed=0, spacing=1.0, step=True, t0=0.0, t1=0.0, speed=0.0, mocap=False,
         ground=None):
    """Hauling team + sledge + ropes, grouped under an empty that moves along `direction` (speed m/s from t0 to t1).
    step=True: each hauler alternates between two baked poses (a stepping rhythm). ground: callable(x, y) -> z or
    ground objects: the haulers stand on it (a team on a ramp or slope) instead of the sledge's height."""
    rnd = random.Random(seed)
    d = Vector((direction[0], direction[1], 0)).normalized()
    side = Vector((-d.y, d.x, 0))
    facing = math.atan2(-d.x, d.y)
    grp = bpy.data.objects.new(name, None)
    sc.collection.objects.link(grp)
    sl = kit.sledge(name + "_sledge", (0, 0, 0), facing=facing, block_mat=M_block())
    sl.parent = grp
    front = sl.matrix_world @ Vector(sl["front"]) if False else Matrix.Rotation(facing, 4, "Z") @ Vector(sl["front"])
    if mocap:
        _A = sys.modules.get("agents")                     # GPU edition: hooked two-hand grips, planted feet
        if _A is not None and getattr(_A, "LIB", None) and hasattr(_A, "mocap_crew"):
            return _A.mocap_crew(name, grp, sl, front, d, side, facing, n, rnd, spacing, sledge_loc, t0, t1, speed,
                                 ground=ground)
        return _mocap_crew(name, grp, sl, front, d, side, facing, n, rnd, spacing, sledge_loc, t0, t1, speed)
    _A = sys.modules.get("agents")
    if _A is not None and getattr(_A, "LIB", None) and hasattr(_A, "AG"):     # GPU edition: bodies never interpenetrate
        spacing = max(spacing, _A.AG.crew_spacing("haul_walk" if speed else "haul"))
    for s in (-1, 1):
        pts = [front + side * 0.3 * s]
        for i in range(n):
            base = front + d * (1.5 + i * spacing) + side * (0.6 * s + rnd.uniform(-0.07, 0.07))
            fac = facing + rnd.uniform(-0.1, 0.1)
            sd = rnd.randrange(10 ** 6)
            sca = rnd.uniform(0.95, 1.04)
            body = rnd.choice(BODIES)
            _A = sys.modules.get("agents")
            if _A is not None and getattr(_A, "LIB", None) and hasattr(_A, "rope_points"):   # GPU edition
                bz = _A.AG.crew_z(ground, sledge_loc, base) if hasattr(_A, "AG") else 0.0     # on the ramp / slope
                if speed:                                    # walking backwards with the sledge, feet planted;
                    # braced on the rope (same body, "pullheavy") while the sledge stands still, not walking in place
                    pa = _A.person("haul_walk", (base.x, base.y, bz), fac, seed=sd, scale=sca, parent=grp, speed=speed,
                                   travel=False, frames=(int(round(t0 * FPS)), int(round(t1 * FPS))), idle="pullheavy")
                else:
                    pa = P.person(body, "haul", (base.x, base.y, bz), fac, seed=sd, scale=sca, parent=grp)
                hands = _A.rope_points(pa, along=d)          # both measured hand grips + a point beside the hip
            else:
                pa = P.person(body, "haul", (base.x, base.y, 0), fac, seed=sd, scale=sca, parent=grp)
                hands = [(P.joint(pa, "wristL") + P.joint(pa, "wristR")) / 2]
            if step:
                pb = P.person(body, "haul2", (base.x, base.y, 0), fac, seed=sd, scale=sca, parent=grp)
                ph = rnd.uniform(0, 0.8)
                tt = 0.0
                while tt < 63:
                    a_on = int((tt + ph) / 0.42) % 2 == 0
                    vis_key(pa, tt, a_on)
                    vis_key(pb, tt, not a_on)
                    tt += 0.42
            pts += hands
        tail = pts[-1] + d * 1.2
        pts += [tail + Vector((0, 0, -0.6)), Vector((tail.x, tail.y, 0.03)) + d * 0.8, Vector((tail.x, tail.y, 0.03)) + d * 1.8 + side * 0.4 * s]
        sag = [pts[0]]
        for a_, b_ in zip(pts[:-1], pts[1:]):
            mid = (a_ + b_) / 2 - Vector((0, 0, 0.06 * min(1.0, (b_ - a_).length)))
            sag += [mid, b_]
        r = kit.rope(f"{name}_rope{s}", [tuple(p) for p in sag], radius=getattr(_A, "ROPE_R", 0.016) if _A else 0.016)
        r.parent = grp
        _A = sys.modules.get("agents")
        if _A is not None and getattr(_A, "LIB", None) and hasattr(_A, "hook_rope"):
            _A.hook_rope(r)                                  # rope points follow the hands (constraints, no sim)
    grp.location = sledge_loc
    if speed:
        obj_key(grp, "location", Vector(sledge_loc), t0)
        obj_key(grp, "location", Vector(sledge_loc) + d * speed * (t1 - t0), t1)
    return grp, front, d, side, facing


def _mocap_crew(name, grp, sl, front, d, side, facing, n, rnd, spacing, sledge_loc, t0, t1, speed):
    """Haulers playing real Mixamo rope-pulling (near-synchronised like a real team); ropes hooked to their hands."""
    global MXB
    if not MXB:
        MXB = MX.mixamo_bodies(4, seed=21)
    for s in (-1, 1):
        rigs = []
        for i in range(n):
            base = front + d * (1.5 + i * spacing) + side * (0.6 * s + rnd.uniform(-0.07, 0.07))
            r = MX.animated_person(rnd.choice(MXB), "Pulling A Rope", (base.x, base.y, 0), facing + rnd.uniform(-0.08, 0.08),
                                   t0=0.0, offset=rnd.randint(0, 6), seed=rnd.randrange(10 ** 6), frames=PULL_CYCLE)
            r.parent = grp
            rigs.append(r)
        bpy.context.view_layer.update()
        pts = [front + side * 0.3 * s]
        for r in rigs:
            hl = r.matrix_world @ r.pose.bones["mixamorig:LeftHand"].head
            hr = r.matrix_world @ r.pose.bones["mixamorig:RightHand"].head
            pts.append(grp.matrix_world.inverted() @ ((hl + hr) / 2))
        tail = pts[-1] + d * 1.2
        pts += [tail + Vector((0, 0, -0.6)), Vector((tail.x, tail.y, 0.03)) + d * 0.8]
        rope = kit.rope(f"{name}_rope{s}", [tuple(p) for p in pts], radius=0.016)
        rope.parent = grp
        for k, r in enumerate(rigs):                              # each hand point follows its hauler's right hand
            hk = rope.modifiers.new(f"hook{k}", "HOOK")
            hk.object = r
            hk.subtarget = "mixamorig:RightHand"
            hk.vertex_indices_set([k + 1])
            bpy.context.view_layer.update()
            hk.matrix_inverse = (r.matrix_world @ r.pose.bones["mixamorig:RightHand"].matrix).inverted() @ rope.matrix_world
    grp.location = sledge_loc
    if speed:
        obj_key(grp, "location", Vector(sledge_loc), t0)
        obj_key(grp, "location", Vector(sledge_loc) + d * speed * (t1 - t0), t1)
    return grp, front, d, side, facing


def scatter_people(region, n, poses, seed=0, z=0.0, ground=None):
    """n posed / animated people in region (x0, x1, y0, y1); ground: callable(x, y) -> z or objects (relief)."""
    rnd = random.Random(seed)
    gz = None
    if ground is not None:
        from worldkit import locomotion
        gz = locomotion.ground_z(ground)
    for i in range(n):
        x, y = rnd.uniform(region[0], region[1]), rnd.uniform(region[2], region[3])
        zz = gz(x, y) if gz is not None else None
        P.person(rnd.choice(BODIES), rnd.choice(poses), (x, y, z if zz is None else zz),
                 rnd.uniform(0, 6.28), seed=rnd.randrange(10 ** 6))


def block_piles(n, region, seed=0, white=False):
    rnd = random.Random(seed)
    m = M_white_block() if white else M_block()
    for i in range(n):
        x, y = rnd.uniform(region[0], region[1]), rnd.uniform(region[2], region[3])
        o = box(f"pile{i}", x - 0.65, x + 0.65, y - 0.5, y + 0.5, 0, 0.85, m)
        o.rotation_euler = (0, 0, rnd.uniform(0, 3.14))


HARBOUR = (330.0, 230.0)                  # compressed toward the pyramid so the aerials show it (site layout reconstructed)


def site(height, n_teams=6, ramp_teams=8, town_on=True, harbour_on=True, nile_on=True, chunks=1, porters=60, seed=0):
    """The building site c. 2560 BCE: pyramid core at `height`, crews, porters, blocks, workers' town, harbour, canal, Nile."""
    rnd = random.Random(seed)
    ground()
    cores = pyramid_core(height, chunks=chunks)
    w_top = G.HALF * (1 - height / G.HEIGHT)
    for i in range(ramp_teams):                                    # crews hauling up the ramp (north side)
        y = w_top + 20 + i * (2.2 * height) / max(1, ramp_teams)
        z = height * (w_top + 2.2 * height + 40 - y) / (2.2 * height + 40)
        g, *_ = crew(f"ramp{i}", (rnd.uniform(-5, 5), y, z), (0, -1), n=5, seed=rnd.randrange(999), step=False)
    for i in range(n_teams):                                       # crews converging on the ramp foot
        x, y = rnd.uniform(40, 240), rnd.uniform(w_top + 2.2 * height + 30, w_top + 2.2 * height + 160)
        crew(f"team{i}", (x, y, 0), (rnd.uniform(-1, -0.3), rnd.uniform(-0.3, 0.3)), n=rnd.randint(5, 7), seed=rnd.randrange(999), step=False)
    yb = w_top + 2.2 * height + 40
    scatter_people((-45, 55, yb - 15, yb + 55), porters * 2, ("walk", "carry_head", "stand", "walk", "point"), seed=seed + 1)   # dense work zone at the ramp foot
    for i in range(6):                                             # crews queuing to go up the ramp
        crew(f"queue{i}", (rnd.uniform(-30, 30), yb + 8 + i * 9, 0), (0, -1), n=5, seed=rnd.randrange(999), step=False)
    block_piles(60, (-45, 55, yb - 10, yb + 55), seed=seed + 5)
    # south porters: outside the pyramid's base (G.HALF), not its top's half-width (they stood inside the core)
    scatter_people((-G.HALF - 20, G.HALF + 20, -G.HALF - 30, -G.HALF - 5), porters // 3, ("walk", "carry_head", "stand"), seed=seed + 9)
    block_piles(70, (-50, 220, yb - 10, yb + 160), seed=seed + 2)
    if town_on:
        town(150, -260, rows=7, cols=8, seed=seed + 3)
    if harbour_on or nile_on:
        hx, hy = HARBOUR
        water("harbour", hx, hx + 140, hy - 70, hy + 70)
        box("quay", hx - 6, hx, hy - 70, hy + 70, 0, 1.6, M_block())
        water("canal", hx + 140, 1600, hy - 22, hy + 22)
        water("nile", 1600, 2300, -4000, 4000)
        fields(560, 1590, -1500, 1500)
        fields(2310, 2590, -4000, 4000, seed=seed + 7)               # the far bank: farmland, so the Nile reads as a river
        palms_along([(x, hy + rnd.choice((-30, 30))) for x in range(600, 1600, 40)] + [(1590, y) for y in range(-900, 900, 45)] +
                    [(hx + rnd.uniform(0, 140), hy + rnd.choice((-80, 80))) for _ in range(14)] +
                    [(2318 + random.Random(y).uniform(0, 30), y) for y in range(-3000, 3000, 38)], seed=seed + 4)
        for i in range(6):
            boat(f"hboat{i}", (hx + 20 + i * 20, hy + rnd.uniform(-40, 40), 0), rnd.uniform(-0.3, 0.3), L=18, seed=rnd.randrange(999), crew=3)
    return cores


def sky(az, el, strength=0.15, key=7.0, colour=(1.0, 0.7, 0.45), mist=(60, 2500, 0.2, (0.95, 0.8, 0.66))):
    so = sun_key(az, el, key, colour)
    S.nishita_world(az, el, strength=strength)
    S.mist_haze(start=mist[0], depth=mist[1], amount=mist[2], colour=mist[3])
    return so


def look(view="AgX", exposure=0.15):
    sc.view_settings.view_transform = view
    sc.view_settings.look = "AgX - Punchy" if view == "AgX" else "None"
    sc.view_settings.exposure = exposure


def k8(t, cam, tgt, lens):
    return (t, cam[0], cam[1], cam[2], tgt[0], tgt[1], tgt[2], lens)


# ================================================================== segments
def seg_A():
    look()
    site(62, n_teams=6, ramp_teams=7, porters=70)
    c0 = Vector((260, 30, 0))
    g, front, d, side, facing = crew("hero", tuple(c0), (1.0, 0.45), n=7, seed=3, step=False, t0=0.0, t1=9.2, speed=0.35, mocap=True)
    pr = P.person(BODIES[2], "pour", tuple(front + d * 0.9 + side * 1.1), math.atan2(side.x, -side.y), seed=21, parent=g)
    P.person(BODIES[4], "point", tuple(c0 + front + Vector((-3.0, 2.5, 0))), facing - 0.9, seed=31)
    # a procession of crews, porters and stone between the hero crew and the ramp foot: the flight never crosses empty sand
    rnd = random.Random(77)
    foot = Vector((45, 285, 0))
    for k in range(1, 9):
        p = c0.lerp(foot, k / 9) + Vector((rnd.uniform(-22, 22), rnd.uniform(-22, 22), 0))
        dd = (foot - p).normalized()
        crew(f"proc{k}", tuple(p), (dd.x, dd.y), n=rnd.randint(5, 7), seed=rnd.randrange(999), step=False)
        scatter_people((p.x - 18, p.x + 18, p.y - 18, p.y + 18), 10, ("walk", "carry_head", "stand", "walk"), seed=100 + k)
        block_piles(5, (p.x - 20, p.x + 20, p.y - 20, p.y + 20), seed=200 + k)
    for k, off in enumerate((-12.0, 13.0)):                       # two more crews behind the hero crew (background)
        crew(f"flank{k}", tuple(c0 + side * off - d * 22), (d.x, d.y), n=6, seed=50 + k, step=False)
    scatter_people((c0.x - 40, c0.x + 10, c0.y - 35, c0.y + 30), 18, ("walk", "carry_head", "stand", "point"), seed=91)
    block_piles(10, (c0.x - 45, c0.x - 8, c0.y - 35, c0.y + 30), seed=92)
    sky(115, 12)
    lead = c0 + front + d * 8.0
    cam0 = lead + d * 3.2 + Vector((0, 0, 1.25)) - side * 1.6
    tgt0 = c0 + front + d * 1.0 + Vector((0, 0, 1.4)) + side * 2.5
    pyr = Vector((0, 0, 30))
    keys = [k8(0.0, cam0, tgt0, 22),
            k8(1.6, cam0 + d * 1.0 + Vector((0, 0, 0.4)), tgt0 + d * 0.5, 22),
            # crane up over the crew: they stay in the lower frame, the procession and the pyramid rise behind them
            k8(3.4, c0 + front + d * 22.0 - side * 4.0 + Vector((0, 0, 11.0)), c0 - d * 12.0 + Vector((0, 0, 1.0)), 24),
            k8(6.5, (150, 330, 34), (20, 250, 8), 24),
            k8(9.175, (95, 345, 30), (0, 200, 14), 24)]                           # low drone over the crowded ramp foot, pyramid behind
    return keys, [(0, 0.15)]


def seg_B():
    look(exposure=0.25)
    ground()
    water("river", -2000, 2000, -70, 90)
    fields(-2000, 2000, 90, 220)
    fields(-2000, 2000, -220, -70)
    palms_along([(x, 100 + (x * 7) % 25) for x in range(-400, 700, 9)] + [(x, -80 - (x * 5) % 20) for x in range(-400, 700, 12)], seed=5, spacing_jitter=4)
    town(-120, 130, rows=2, cols=6, seed=9)
    mb = boat("merer", (0, 10, 0), 0.0, L=24, cargo=5, crew=7, seed=1)
    obj_key(mb, "location", Vector((-20, 10, 0)), 8.8)
    obj_key(mb, "location", Vector((40, 10, 0)), 16.0)
    for i, (x, y, hd, sp) in enumerate(((50, -35, 0.05, 3.0), (-60, 45, 0.0, 3.5), (110, 40, math.pi, 4.0), (-120, -25, 0.02, 2.5), (190, -40, math.pi, 3.0), (30, 60, math.pi, 3.2))):
        b = boat(f"nb{i}", (x, y, 0), hd, L=RND.uniform(14, 20), cargo=RND.randint(2, 5), crew=3, seed=10 + i)
        v = Vector((math.cos(hd), math.sin(hd), 0)) * sp
        obj_key(b, "location", Vector((x, y, 0)), 8.8)
        obj_key(b, "location", Vector((x, y, 0)) + v * 7.2, 16.0)
    sky(165, 24, strength=0.16, key=6.0, colour=(1.0, 0.78, 0.55), mist=(60, 1800, 0.2, (0.9, 0.82, 0.72)))
    keys = [k8(8.825, (-35, -26, 4.5), (-12, 12, 6), 24),
            k8(12.0, (-5, -24, 5.5), (12, 12, 7), 24),
            k8(16.0, (25, -26, 7.5), (40, 14, 6), 24)]
    return keys, [(8.8, 0.25)]


def seg_C():
    """The lost Nile branch: a low drone flight along the canal into the busy harbour under the plateau."""
    look(exposure=0.1)
    site(70, n_teams=4, ramp_teams=5, porters=40, town_on=True)
    hx, hy = HARBOUR
    for i in range(8):                                             # boats coming up the canal
        x = hx + 200 + i * 75
        b = boat(f"cboat{i}", (x, hy + RND.uniform(-10, 10), 0), math.pi, L=16, crew=2, seed=40 + i)
        obj_key(b, "location", Vector((x, hy, 0)), 16.0)
        obj_key(b, "location", Vector((x - 45, hy, 0)), 22.0)
    scatter_people((hx - 40, hx + 5, hy - 70, hy + 70), 45, ("walk", "carry_head", "stand", "point"), seed=33)   # quay workers
    block_piles(25, (hx - 40, hx - 8, hy - 60, hy + 60), seed=34, white=True)
    sky(150, 48, strength=0.2, key=7.0, colour=(1.0, 0.92, 0.82), mist=(150, 3000, 0.15, (0.85, 0.82, 0.78)))
    keys = [k8(16.0, (hx + 420, hy - 40, 30), (hx + 60, hy + 10, 4), 26),
            k8(19.0, (hx + 230, hy - 30, 22), (hx - 40, hy + 20, 6), 26),
            k8(22.0, (hx + 110, hy - 95, 34), (0, 60, 40), 26)]                   # beside the harbour (clear of the sails), the pyramid beyond
    return keys, [(16.0, 0.1)]


def seg_D():
    look(exposure=0.05)
    ground()
    S.stepped_pyramid(S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.80, 0.55), tint_mix=0.6, bright=1.3),
                      height=75, cx=-240, cy=60)
    c0 = Vector((0, 0, 0))
    d = Vector((-1, 0.12, 0)).normalized()
    g, front, d, side, facing = crew("wet", tuple(c0), tuple(d), n=6, seed=8, step=False, t0=24.0, t1=33.0, speed=0.45, mocap=True)
    # the block lands on the sledge (22.0-22.45 s), with a dust burst
    blk = [o for o in bpy.data.objects if o.name.startswith("Cube") and o.parent and o.parent.name.startswith("wet_sledge")]
    if blk:
        b = blk[0]
        z1 = b.location.z
        obj_key(b, "location", Vector((b.location.x, b.location.y, z1 + 1.4)), 22.0, "QUAD")
        obj_key(b, "location", Vector((b.location.x, b.location.y, z1)), 22.45, "LINEAR")
    # the pourer walks with the sledge, pouring water on the sand in front of it; the wet strip grows ahead
    pr = P.person(BODIES[2], "pour", tuple(front + d * 0.9 + side * 1.1), math.atan2(side.x, -side.y), seed=21, parent=g)
    wet = S.pbr("wet_sand", "sandy_gravel", 1.6, tint=(0.62, 0.48, 0.32), tint_mix=0.8, bright=0.75, rough_add=-0.45)
    strip = box("wet_strip", -0.9, 0.9, 0, 1, 0.02, 0.03, wet)
    strip.rotation_euler = (0, 0, facing)                         # extends ahead of the sledge, under the crew
    strip.location = c0 + front + d * 0.6
    obj_key(strip, "scale", Vector((1, 0.2, 1)), 24.0)
    obj_key(strip, "scale", Vector((1, 0.45 * 9.0 + 2.5, 1)), 33.0)
    stream = kit.rope("water", [(0, 0, 1.0), (0.1, 0, 0.6), (0.14, 0, 0.0)], radius=0.03)
    stream.data.materials.clear()
    stream.data.materials.append(mat("water_stream", (0.75, 0.85, 0.9), 0.05, trans=0.9, ior=1.33))
    hand = (P.joint(pr, "wristL") + P.joint(pr, "wristR")) / 2
    stream.parent = g
    stream.location = hand - side * 0.3 - Vector((0, 0, 0.1)) - c0
    stream.scale = (1, 1, (hand.z - 0.1))
    vis_key(stream, 0, False)
    vis_key(stream, 24.3, True)
    jar = bpy.data.objects.get("ceramic_vase_02")
    scatter_people((-60, 40, 15, 80), 20, ("walk", "carry_head", "stand"), seed=12)
    crew("bg1", (-40, 30, 0), (-1, 0.2), n=5, seed=13, step=False)
    sky(150, 58, strength=0.2, key=7.5, colour=(1.0, 0.93, 0.84), mist=(30, 900, 0.35, (0.95, 0.88, 0.78)))   # harsh noon
    keys = [k8(22.0, (-3.0, -6.0, 1.6), (0.2, 0.0, 0.8), 30),
            k8(24.0, (-5.5, -7.5, 1.4), (-2.5, 0.0, 1.0), 26),
            k8(30.0, (-9.0, -7.0, 1.6), (-5.5, 0.4, 1.0), 26),
            k8(33.0, (-10.5, -6.6, 2.4), (-6.5, 0.6, 1.0), 26)]
    return keys, [(22.0, 0.05)]


def seg_E():
    look(exposure=0.1)
    site(95, n_teams=14, ramp_teams=12, porters=90, seed=4)
    sky(140, 40, strength=0.18, key=7.0, colour=(1.0, 0.85, 0.65))
    keys = [k8(33.0, (232, 2, 3.0), (220, 12, 1.0), 24),
            k8(34.2, (250, 330, 22), (120, 290, 4), 24),
            k8(36.0, (110, 470, 45), (0, 250, 20), 24)]
    return keys, [(33.0, 0.1)]


def seg_F():
    look(exposure=0.1)
    cores = site(138, n_teams=10, ramp_teams=0, porters=60, chunks=24, seed=6)
    chunks = [o for o in cores if o.name.startswith("core")]
    ramp = bpy.data.objects.get("ramp")
    # course bands appear one after another (36.3 -> 43.8 s); the first third is already built
    for k, o in enumerate(chunks):
        t_on = 36.3 + 7.5 * max(0, k - 7) / (len(chunks) - 8)
        vis_key(o, 0, k < 8)
        if k >= 8:
            vis_key(o, t_on, True)
    if ramp:
        obj_key(ramp, "scale", Vector((1, 1, 0.35)), 36.0)
        obj_key(ramp, "scale", Vector((1, 1, 1.0)), 44.0)
    # days race by: the sun lamp and the sky turn ~5 times
    so = sun_key(90, 30, 7.0, (1.0, 0.82, 0.6))
    S.nishita_world(90, 30, strength=0.18)
    skyn = sc.world.node_tree.nodes["Sky Texture"]
    for i in range(0, 91):
        t = 36.0 + 9.0 * i / 90
        ph = (t - 36.0) / 1.8 * 2 * math.pi - 1.25 * math.pi         # one day every 1.8 s; ends near midday
        el = 31 + 27 * math.sin(ph)                                  # 4..58 deg: low gold dawn <-> noon (no black nights)
        az = 90 + 180 * ((t - 36.0) / 1.8 % 1.0)
        so.rotation_quaternion = (-sun_dir(az, el)).to_track_quat("-Z", "Y")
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
    barge = boat("granite_barge", (HARBOUR[0] + 900, HARBOUR[1], 0), math.pi, L=34, cargo=3, crew=6, seed=77, white=False)
    obj_key(barge, "location", Vector((HARBOUR[0] + 900, HARBOUR[1], 0)), 36.0)
    obj_key(barge, "location", Vector((HARBOUR[0] + 80, HARBOUR[1], 0)), 45.0)
    keys = []
    for i in range(7):
        t = 36.0 + 9.0 * i / 6
        a = math.radians(-60 + 50 * i / 6)
        keys.append(k8(t, (360 * math.cos(a), 360 * math.sin(a), 130), (0, 0, 50), 26))
    return keys, [(36.0, 0.1)]


def seg_G():
    look(exposure=0.2)
    H = 136.0
    # the whole site around the top: ramp and its crews, the work zone, the workers' town, harbour, fields, the Nile
    site(H, n_teams=10, ramp_teams=10, porters=70, seed=8)
    w = G.HALF * (1 - H / G.HEIGHT) - 1.2
    # the final stones at the top, workers cheering around them
    cap = box("last_block", -1.0, 1.0, -0.8, 0.8, H, H + 1.1, M_block())
    rnd = random.Random(9)
    for i in range(12):
        a = i / 12 * 2 * math.pi + rnd.uniform(-0.1, 0.1)
        r = rnd.uniform(2.0, w - 0.6)
        P.person(rnd.choice(BODIES), rnd.choice(("cheer", "cheer", "point", "stand")), (r * math.cos(a), r * math.sin(a), H),
                 a + math.pi / 2 + rnd.uniform(-0.6, 0.6), seed=rnd.randrange(10 ** 6))
    sky(230, 18, strength=0.18, key=7.0, colour=(1.0, 0.72, 0.45), mist=(200, 9000, 0.22, (0.86, 0.80, 0.74)))
    # from the west edge looking east, down over the cheering crew to the harbour, the green valley and the Nile
    keys = [k8(45.0, (-11, -6, H + 2.5), (0, 0, H + 1.0), 20),
            k8(46.8, (-10, -5, H + 5.5), (2, 0.5, H + 0.6), 20),
            k8(48.3, (-9, -4.5, H + 10.0), (4, 1.0, H - 0.5), 20)]
    return keys, [(45.0, 0.2)]


def white_pyramid():
    """The finished pyramid: smooth faces of polished Tura limestone (reconstructed), a faint block grid."""
    m = S.pbr("casing", "white_sandstone_blocks_02", 9.0, tint=(1.0, 0.96, 0.88), tint_mix=0.35, bright=1.35, rough_add=-0.35)
    W, Hh = G.HALF, G.HEIGHT
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((-W, -W, 0), (W, -W, 0), (W, W, 0), (-W, W, 0), (0, 0, Hh))]
    for f in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)):
        bm.faces.new([vs[i] for i in f])
    return S.mesh_obj("white_pyramid", bm, m)


H_KEYS = [k8(47.7, (470, -150, 26), (0, 0, 62), 28), k8(51.5, (455, 20, 34), (0, 0, 64), 28), k8(55.5, (430, 170, 40), (0, 0, 60), 28),
          k8(58.5, (420, 300, 30), (0, 0, 52), 28), k8(62.0, (156 * 2.6, 136 * 2.6, 6.0), (10, 5, 56), 26)]


def seg_H():
    look(exposure=-0.1)
    ground()
    white_pyramid()
    # the valley temple and causeway (simplified), Nile, fields, palms, boats
    cw = S.pbr("causeway_stone", "white_sandstone_blocks_02", 3.0, tint=(1.0, 0.95, 0.86), tint_mix=0.3, bright=1.2)
    box("causeway", 118, 330, -4, 4, 0, 1.4, cw)
    fields(340, 2000, -2000, 2000)
    block_piles(40, (125, 240, -60, 60), seed=23, white=True)
    water("canal_h", 350, 900, -14, 14)
    palms_along([(x, y) for x in range(270, 440, 16) for y in range(-420, 440, 30) if abs(y) > 40], seed=21, spacing_jitter=9)
    for i in range(5):
        b = boat(f"wboat{i}", (520 + i * 70, RND.uniform(-6, 6), 0), math.pi, L=14, crew=2, seed=60 + i)
        obj_key(b, "location", Vector((520 + i * 70, 0, 0)), 47.7)
        obj_key(b, "location", Vector((520 + i * 70 - 25, 0, 0)), 55.5)
    scatter_people((380, 460, -60, 60), 20, ("walk", "stand", "carry_head"), seed=22)
    sky(215, 34, strength=0.2, key=8.0, colour=(1.0, 0.92, 0.82), mist=(200, 6000, 0.3, (0.88, 0.86, 0.82)))
    S.glare(threshold=1.2, size=9, mix=-0.4) if False else None
    return H_KEYS, [(47.7, -0.1)]


def seg_I():
    """Today, same flight as H: the stepped ruin at sunrise (the loop back to the opening)."""
    S.build_exterior(H_KEYS[0][1:4], H_KEYS[0][4:7], (115, 100, 20), lens=30, light="sunrise", people=False)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("Plane"):
            o.data.transform(Matrix.Scale(7, 4))                 # in mesh space: the object-space texture keeps its tile size
    fill = bpy.data.lights.new("sky_fill", "SUN")                 # north sky fill: shaded faces were pure black (Khafre)
    fill.energy, fill.color, fill.angle = 0.9, (0.72, 0.82, 1.0), math.radians(30)
    fill.use_shadow = False
    fo = bpy.data.objects.new("sky_fill", fill)
    fo.rotation_mode = "QUATERNION"
    fo.rotation_quaternion = (-sun_dir(340, 35)).to_track_quat("-Z", "Y")
    sc.collection.objects.link(fo)
    return H_KEYS, [(54.5, 0.15)]



def pchip(keys, t):
    """Monotone cubic (PCHIP) through camera keys: smooth like Catmull-Rom but never overshoots a key
    (Catmull-Rom swung the target off the crew when a tiny move preceded a huge crane move)."""
    ts = [k[0] for k in keys]
    if t <= ts[0]:
        return keys[0][1:]
    if t >= ts[-1]:
        return keys[-1][1:]
    i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
    out = []
    for c in range(1, len(keys[0])):
        ys = [k[c] for k in keys]
        h = [ts[j + 1] - ts[j] for j in range(len(ts) - 1)]
        dl = [(ys[j + 1] - ys[j]) / h[j] for j in range(len(h))]
        def slope(j):
            if j == 0:
                return dl[0]
            if j == len(ts) - 1:
                return dl[-1]
            a, b = dl[j - 1], dl[j]
            if a * b <= 0:
                return 0.0
            w1, w2 = 2 * h[j] + h[j - 1], h[j] + 2 * h[j - 1]
            return (w1 + w2) / (w1 / a + w2 / b)
        m0, m1 = slope(i), slope(i + 1)
        s = (t - ts[i]) / h[i]
        h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
        out.append(h00 * ys[i] + h10 * h[i] * m0 + h01 * ys[i + 1] + h11 * h[i] * m1)
    return tuple(out)

# ================================================================== animate + render
def animate(keys, span, exposure_keys):
    cam = sc.camera
    tgt = bpy.data.objects["Target"]
    foc = bpy.data.objects.get("Focus")
    f0, f1 = F(span[0]), F(span[1])
    sc.frame_start, sc.frame_end = f0, f1 - 1
    sc.render.fps = FPS
    keys = sorted(keys)
    for f in range(f0, f1):
        t = min(max(f / FPS, keys[0][0]), keys[-1][0])
        v = pchip(keys, t)
        cam.location = v[0:3]
        tgt.location = v[3:6]
        cam.data.lens = v[6]
        cam.keyframe_insert("location", frame=f)
        tgt.keyframe_insert("location", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        if foc is not None:
            foc.location = Vector(v[0:3]).lerp(Vector(v[3:6]), 0.5)
            foc.keyframe_insert("location", frame=f)
    e = exposure_keys
    sc.view_settings.exposure = e[0][1]
    return f0, f1


def setup_camera():
    if sc.camera is None:
        S.camera((0, -10, 2), (0, 0, 1), 24, fstop=8, clip=(0.1, 45000))
    sc.camera.data.clip_end = 45000
    sc.camera.data.clip_start = 0.1 if SEG in ("A", "D", "G") else 0.5


if os.environ.get("PYRAMID_IMPORT") != "1":        # reel_gpu.py imports the segments without rendering
    BODIES = P.body_variants(6, seed=11)
    kit_keys = None
    seg = {"A": seg_A, "B": seg_B, "C": seg_C, "D": seg_D, "E": seg_E, "F": seg_F, "G": seg_G, "H": seg_H, "I": seg_I}[SEG]
    keys, expo = seg()
    setup_camera()
    f0, f1 = animate(keys, SPANS[SEG], expo)
    sc.eevee.taa_render_samples = SAMPLES
    sc.eevee.shadow_pool_size = "1024"
    sc.eevee.volumetric_end = 600
    sc.render.resolution_percentage = SCALE
    sc.render.image_settings.file_format = "PNG"
    os.makedirs(OUTDIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTDIR, f"seg_{SEG}.blend"))
    frames = [int(x) for x in opt("--only", "").split(",")] if "--only" in argv else range(f0, f1)
    for f in frames:
        out = os.path.join(OUTDIR, f"f_{f:04d}.png")
        if "--resume" in argv and os.path.exists(out):
            continue
        sc.frame_set(f)
        sc.render.filepath = out
        bpy.ops.render.render(write_still=True)
    print(f"SEGMENT {SEG} DONE frames {f0}-{f1 - 1}")
