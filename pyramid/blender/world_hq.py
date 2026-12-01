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
from mathutils import Matrix, Vector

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
# Old Kingdom river cargo boat (4th dynasty reliefs and models, the Khufu boat, the Wadi al-Jarf finds):
# a planked hull with rising ends, a bipod mast (two legs joined at the top, with rungs) carrying a tall,
# narrow linen sail between a top yard and a bottom boom held up by many lifts, forestay and backstays,
# rowers standing on deck facing the stern with long oars on rope tholes, and steering oars on each
# quarter. Everything that moves is cheap: the hull rides a "float" empty with noise on its heave, roll
# and pitch; the sail breathes through two shape keys on a 160-vertex grid; each oar is a rigid object
# keyed over one rowing loop (cyclic), its grip on the rower's hands, its loom through the thole.
WATER_Z = 0.4                                     # build_reel_v2.water(): surface 0.4 m above the boat origin
NOMINAL_HANDS = Vector((0.0, -0.40, 1.50))        # agent space (-Y forward): mid-stroke grip when unknown
IDLE_KINDS = ("talkA", "talkB", "point")
LIFT = 1.6
ROW_STATS = {"hands": 0, "synthetic": 0}             # oars driven by the rowers' own hands / a stand-in cycle
_TRACKS = {}


def _agents():
    """The agents module when its library is loaded (reel_gpu), else None (Eevee builds, tests)."""
    try:
        import agents as A
    except ImportError:
        return None
    return A if A.LIB.get("row") else None


def linen():
    m = bpy.data.materials.get("sail_linen_hq")
    if m is None:
        m = bpy.data.materials.new("sail_linen_hq")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.84, 0.78, 0.64, 1)
        b.inputs["Roughness"].default_value = 0.8
        b.inputs["Sheen Weight"].default_value = 0.35
        w = nt.nodes.new("ShaderNodeTexWave")                 # the weave and seams of sewn linen strips
        w.wave_type = "BANDS"
        w.bands_direction = "Z"
        w.inputs["Scale"].default_value = 3.0
        w.inputs["Distortion"].default_value = 0.6
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.08
        nt.links.new(w.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
        tl = nt.nodes.new("ShaderNodeBsdfTranslucent")         # thin linen: the sun glows through it
        tl.inputs["Color"].default_value = (0.95, 0.80, 0.55, 1)
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.3
        nt.links.new(b.outputs[0], mix.inputs[1])
        nt.links.new(tl.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


def _noise(owner, path, index, strength, scale, phase, base=None, frame=0):
    """Key `path[index]` once and add a noise modifier: a cheap, endless, never-repeating motion."""
    if base is not None:
        getattr(owner, path)[index] = base
    owner.keyframe_insert(path, index=index, frame=frame)
    ad = owner.animation_data
    fc = next(c for c in ad.action.fcurves if c.data_path == path and c.array_index == index)
    m = fc.modifiers.new("NOISE")
    m.strength, m.scale, m.phase, m.depth = strength, scale, phase, 1
    return fc


def _oar_mesh(name, length, blade=1.1, bw=0.22, r=0.04, back=0.3):
    """An oar along +X, origin at the grip: loom from -back to the blade, a lanceolate blade (plane XZ)
    ending at +length."""
    me = bpy.data.meshes.get(name)
    if me:
        return me
    bm = bmesh.new()
    x_b = length - blade
    seg = 8
    rings = []
    for x in (-back, x_b + 0.1):
        rings.append([bm.verts.new((x, r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg))) for k in range(seg)])
    for k in range(seg):
        bm.faces.new((rings[0][k], rings[0][(k + 1) % seg], rings[1][(k + 1) % seg], rings[1][k]))
    bm.faces.new(list(reversed(rings[0])))
    prof = []
    for i in range(9):
        u = i / 8
        prof.append((x_b + blade * u, bw * 0.5 * math.sin(math.pi * min(1.0, u * 1.15)) ** 0.7 + 0.02))
    top = [bm.verts.new((x, 0.012, h)) for x, h in prof] + [bm.verts.new((x, 0.012, -h)) for x, h in reversed(prof)]
    bot = [bm.verts.new((x, -0.012, h)) for x, h in prof] + [bm.verts.new((x, -0.012, -h)) for x, h in reversed(prof)]
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    n = len(top)
    for k in range(n):
        bm.faces.new((top[k], bot[k], bot[(k + 1) % n], top[(k + 1) % n]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(rough_wood())
    return me


def _hands(col, frames):
    """Mid-point of an agent's two hands (agent space) at each scene frame in `frames`, or None.
    Sampled in a throwaway scene holding only that agent, so the shot itself is never re-evaluated.
    The agent loops (NLA) may have a fractional period: sampling the shot's own frames stays exact."""
    got = _TRACKS.setdefault(col.name, {})
    if got.get("none"):
        return None
    need = [f for f in frames if f not in got]
    if need:
        rig = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
        if rig is None or "LeftHand" not in rig.pose.bones:
            got["none"] = True
            return None
        tmp = bpy.data.scenes.new("wk_hand_track")
        tmp.collection.children.link(col)
        off = Vector(col.instance_offset)
        try:
            for f in need:
                tmp.frame_set(f)
                r = rig.evaluated_get(tmp.view_layers[0].depsgraph)
                M = r.matrix_world
                got[f] = (M @ r.pose.bones["LeftHand"].head + M @ r.pose.bones["RightHand"].head) / 2 - off
        finally:
            bpy.data.scenes.remove(tmp)
    return [got[f] for f in frames]


def _synthetic_hands(frames, fps=30):
    period = 2.6 * fps
    out = []
    for f in frames:
        ph = 2 * math.pi * f / period
        out.append(NOMINAL_HANDS + Vector((0.0, -0.28 * math.cos(ph), 0.12 * math.sin(ph))))
    return out


def _rower(name, loc, facing, seed, parent):
    """A rower facing the stern: an animated "row" agent when the library is loaded, else a posed person."""
    A = _agents()
    if A is not None:
        return A.person("row", loc, facing, seed=seed, parent=parent)
    import people as P
    p = P.person(None, "lever", loc, facing, seed=seed)
    p.parent = parent
    return p


def _grips(rower):
    """Where the rower's hands go over his loop (parent space): the oar's rest pose and its length."""
    col = getattr(rower, "instance_collection", None)
    hands = _hands(col, range(0, 150, 2)) if col is not None and _agents() is not None else None
    hands = hands or _synthetic_hands(range(0, 150, 2))
    return [rower.matrix_basis @ h for h in hands]


def _grip_mean(rower):
    g = _grips(rower)
    return sum(g, Vector()) / len(g)


def boat(name, loc, heading, L=20.0, cargo=4, crew=5, sail=True, seed=0, white=True):
    rnd = random.Random(seed + 101)
    root = _ORIG["boat"](name, (0, 0, 0), 0.0, L=L, cargo=cargo, crew=max(1, crew // 2), sail=False, seed=seed, white=white)
    W, Dp = L * 0.16, L * 0.08
    fl = bpy.data.objects.new(f"{name}_float", None)              # bob, roll and pitch ride on this
    bpy.context.scene.collection.objects.link(fl)
    fl.empty_display_size = 0.5
    for ch in list(root.children):
        ch.parent = fl
    fl.parent = root
    A = _agents()
    if A is not None:                                             # the deck crew stands, talks, points: only the
        idle = [c for k in IDLE_KINDS for c in A.LIB.get(k, [])]  # rowers at the oars row
        for ch in fl.children:
            col = getattr(ch, "instance_collection", None)
            if idle and col is not None and col.get("kind") in ("row", "push"):
                ch.instance_collection = idle[rnd.randrange(len(idle))]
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
        r.parent = fl
    # steering oars on each quarter (one a side on small boats, two on big ones), swaying as the helmsman steers
    n_steer = 1 if L < 20 else 2
    for s in (-1, 1):
        for k in range(n_steer):
            u = 0.10 + 0.045 * k
            w, z = sheer(u)
            th = Vector((-L / 2 + L * u, s * w * 0.95, z + 0.25))
            d = Vector((-0.80, s * 0.32, -0.62)).normalized()
            out = (th.z - (WATER_Z - 0.6)) / -d.z + 0.6
            me = _oar_mesh(f"steer_oar_{out:.1f}", out, blade=1.9, bw=0.42, r=0.07, back=1.8)   # pivot: the thole
            so = bpy.data.objects.new(f"{name}_steer{s}{k}", me)
            bpy.context.scene.collection.objects.link(so)
            so.parent = fl
            so.location = th
            so.rotation_mode = "XYZ"
            e = d.to_track_quat("X", "Z").to_euler("XYZ")
            so.rotation_euler = e
            so["wk_steer"] = 1
            ph = rnd.uniform(0, 500)
            _noise(so, "rotation_euler", 2, 0.12, 140.0, ph, base=e.z)                 # yaw about the thole
            _noise(so, "rotation_euler", 0, 0.10, 90.0, ph + 31, base=e.x)             # blade twist
    # rowing stations: a rower standing on deck facing the stern, an oar from his hands through a rope thole
    n_oars = max(2, int(L / 4.5))
    xm = L * 0.12                                            # bipod mast step
    for i in range(n_oars):
        u = 0.36 + 0.42 * i / max(1, n_oars - 1)
        x = -L / 2 + L * u
        if sail and abs(x - xm) < 0.9:                       # keep the oar looms clear of the mast legs
            x = xm + (0.9 if x >= xm else -0.9)
            u = 0.5 + x / L
        w, z = sheer(u)
        inboard = max(0.9, min(1.6, w - 0.85))
        for s in (-1, 1):
            thole = Vector((x, s * w, z + 0.12))
            facing = math.pi / 2                             # 0 = +Y: facing -X, the stern
            rw = _rower(f"{name}_rower{i}{s}", (x, s * (w - inboard), Dp), facing, seed * 31 + i * 2 + (s > 0), fl)
            # stand him so his mean grip falls level with the thole, `inboard` metres in from the gunwale
            g = _grip_mean(rw)
            rw.location += Vector((thole.x - g.x, s * (w - inboard) - g.y, 0.0))
            grips = _grips(rw)
            grip = sum(grips, Vector()) / len(grips)
            d = thole - grip
            d_in = max((thole - g).length for g in grips) + 0.1
            d.normalize()
            # length: at the deepest point of the drive the whole blade is under; at the reach, when the hands
            # drop, the blade rises toward the surface (hands high = blade deep: the rower's own kinematics)
            steep = max(0.25, max(-(thole - g).normalized().z for g in grips))
            out = min(4.5, (thole.z - (WATER_Z - 0.5)) / steep)
            me = _oar_mesh(f"oar_{d_in + out:.1f}", d_in + out)
            oar = bpy.data.objects.new(f"{name}_oar{i}{s}", me)
            bpy.context.scene.collection.objects.link(oar)
            oar.parent = fl
            oar.rotation_mode = "QUATERNION"
            oar.location = grip
            oar.rotation_quaternion = d.to_track_quat("X", "Z")
            stow = Vector((x - 0.4, s * (w - 0.42 - 0.1 * (i % 2)), Dp + 0.12))
            oar["wk_oar"] = dict(thole=list(thole), rower=rw.name, stow=list(stow))
    if sail:
        _rig(name, fl, L, W, Dp, xm, sheer, wood, rnd)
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
        cab.parent = fl
        for cx in (x0, x1):
            for cy in (-W * 0.47, W * 0.47):
                _cyl(f"{name}_post", (cx, cy, Dp), (cx, cy, Dp + 1.7), 0.05, wood, fl, 6)
    # the hull rides the water: heave, roll and pitch (noise, a different phase on every boat)
    ph = rnd.uniform(0, 1000)
    _noise(fl, "location", 2, 0.07 * min(1.0, 18.0 / L), 75.0, ph)
    _noise(fl, "rotation_euler", 0, 0.035 * min(1.0, 18.0 / L), 105.0, ph + 17)
    _noise(fl, "rotation_euler", 1, 0.014, 140.0, ph + 41)
    root["wk_boat"] = dict(L=L, W=W, Dp=Dp, water=WATER_Z, beam=2 * W + 0.1)
    root.location = loc
    root.rotation_euler = (0, 0, heading)
    return root


def _rig(name, fl, L, W, Dp, xm, sheer, wood, rnd):
    """Bipod mast with rungs, top yard and bottom boom, a tall narrow sail that breathes, standing and
    running rigging (forestay, backstays, a fan of lifts under the boom, braces and sheets)."""
    um = 0.5 + xm / L
    wm = sheer(um)[0]
    Hm = L * 0.55
    apex = Vector((xm, 0.0, Dp + Hm))
    feet = [Vector((xm - 0.25, s * wm * 0.78, Dp)) for s in (-1, 1)]
    for k, f in enumerate(feet):
        _cyl(f"{name}_mastleg{k}", f, apex, 0.11, wood, fl, 10)
    for t in (0.22, 0.42, 0.62):                                  # rungs between the legs
        a, b = feet[0].lerp(apex, t), feet[1].lerp(apex, t)
        _cyl(f"{name}_rung", a, b, 0.045, wood, fl, 6)
    zt, zb = Dp + Hm - 0.45, Dp + 1.9
    Hs = zt - zb
    Ws = min(0.5 * Hs, 1.8 * wm)
    xs = xm + 0.30
    _cyl(f"{name}_yard", (xs, -Ws / 2 - 0.35, zt), (xs, Ws / 2 + 0.35, zt), 0.075, wood, fl, 8)
    _cyl(f"{name}_boom", (xs, -Ws / 2 - 0.35, zb), (xs, Ws / 2 + 0.35, zb), 0.075, wood, fl, 8)
    # the sail: a grid between yard and boom, billowing forward (+X); breathing = two shape keys
    nu, nv = 10, 16
    bm = bmesh.new()
    vs = []
    for j in range(nv + 1):
        row = []
        for i in range(nu + 1):
            row.append(bm.verts.new((xs + 0.08, -Ws / 2 + Ws * i / nu, zb + Hs * j / nv)))
        vs.append(row)
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    me = bpy.data.meshes.new(f"{name}_sail")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(linen())
    for p in me.polygons:
        p.use_smooth = True
    sl = bpy.data.objects.new(f"{name}_sail", me)
    bpy.context.scene.collection.objects.link(sl)
    sl.parent = fl

    def belly(co):
        u = (co.y + Ws / 2) / Ws
        v = (co.z - zb) / Hs
        return (1 - 0.75 * (2 * u - 1) ** 2) * max(0.0, math.sin(math.pi * v)) ** 0.7, u, v
    basis = sl.shape_key_add(name="Basis")
    for kv in basis.data:
        bl, u, v = belly(kv.co)
        kv.co.x += 0.06 * Ws * bl
    full = sl.shape_key_add(name="full", from_mix=False)
    for kv in full.data:
        bl, u, v = belly(kv.co)
        kv.co.x += 0.16 * Ws * bl
        kv.co.z -= 0.03 * Hs * bl * (1 - v)                    # the belly pulls the cloth in a little
    fu = sl.shape_key_add(name="flutter", from_mix=False)
    for kv in fu.data:
        bl, u, v = belly(kv.co)
        edge = (2 * u - 1) ** 2
        kv.co.x += 0.05 * Ws * math.sin(2 * math.pi * (1.6 * v + 0.8 * u)) * (0.3 + edge) * math.sin(math.pi * v)
    for kb in (full, fu):
        kb.slider_min = -1.0
    for v, kv in zip(me.vertices, basis.data):
        v.co = kv.co
    ph = rnd.uniform(0, 1000)
    full.value = 0.75
    key = me.shape_keys
    full.keyframe_insert("value", frame=0)
    fu.keyframe_insert("value", frame=0)
    for kb, (strength, scale) in ((full, (0.9, 55.0)), (fu, (1.4, 7.0))):
        fc = next(c for c in key.animation_data.action.fcurves if c.data_path == f'key_blocks["{kb.name}"].value')
        m = fc.modifiers.new("NOISE")
        m.strength, m.scale, m.phase, m.depth = strength, scale, ph + len(kb.name), 1
    # rigging
    rope = []
    rope.append([tuple(apex), (L * 0.47, 0.0, sheer(0.97)[1] + 0.1)])                     # forestay
    for s in (-1, 1):
        w, z = sheer(0.16)
        rope.append([tuple(apex), (-L * 0.34, s * w * 0.85, z + 0.1)])                     # backstays
        rope.append([(xs, s * (Ws / 2 + 0.3), zt), (-L * 0.36, s * w * 0.7, z + 0.4)])     # braces
        w2, z2 = sheer(0.38)
        rope.append([(xs, s * (Ws / 2 + 0.3), zb), (-L * 0.12, s * w2 * 0.85, z2 + 0.3)])  # sheets
    for k in range(6):                                                                     # lifts
        y = -Ws / 2 - 0.2 + (Ws + 0.4) * k / 5
        rope.append([tuple(apex + Vector((0.05, 0, -0.1))), (xs, y, zb + 0.05)])
    rope.append([tuple(apex + Vector((0.05, 0, -0.05))), (xs, 0.0, zt + 0.05)])           # halyard
    for k, pts in enumerate(rope):
        r = kit.rope(f"{name}_rig{k}", pts, radius=0.016)
        r.parent = fl


def _oar_keys(oar, frames, locs, quats):
    """Key an oar on every frame of the shot (its grip follows the rower's hands frame by frame)."""
    oar.animation_data_clear()
    oar.keyframe_insert("location", frame=frames[0])
    oar.keyframe_insert("rotation_quaternion", frame=frames[0])
    act = oar.animation_data.action
    for path, n, vals in (("location", 3, locs), ("rotation_quaternion", 4, quats)):
        for k in range(n):
            fc = next(c for c in act.fcurves if c.data_path == path and c.array_index == k)
            fc.keyframe_points.add(len(frames) - 1)
            co = []
            for f, v in zip(frames, vals):
                co += [f, v[k]]
            fc.keyframe_points.foreach_set("co", co)
            fc.keyframe_points.foreach_set("interpolation", [1] * len(frames))       # LINEAR
            fc.update()


def bring_to_life(root, moving, frame_start, frame_end):
    """Rowing when the boat travels, oars shipped and the crew idle when it does not (called once the shot's
    animation is known, see water_hq.install)."""
    A = _agents()
    fps = bpy.context.scene.render.fps
    n = 0
    for oar in [o for o in root.children_recursive if o.get("wk_oar")]:
        info = oar["wk_oar"]
        rower = bpy.data.objects.get(info["rower"])
        thole = Vector(info["thole"])
        if not moving:
            oar.animation_data_clear()
            oar.location = Vector(info["stow"])
            oar.rotation_quaternion = Vector((1.0, 0.0, 0.03)).normalized().to_track_quat("X", "Z")
            col = getattr(rower, "instance_collection", None) if rower else None
            if A is not None and col is not None and col.get("kind") == "row":
                idle = [c for k in IDLE_KINDS for c in A.LIB.get(k, [])]
                rower.instance_collection = random.Random(rower.name).choice(idle)
            continue
        frames = list(range(frame_start - 2, frame_end + 3))
        col = getattr(rower, "instance_collection", None) if rower else None
        hands = _hands(col, frames) if A is not None and col is not None else None
        ROW_STATS["hands" if hands else "synthetic"] += 1
        hands = hands or _synthetic_hands(frames, fps)
        M = rower.matrix_basis if rower else Matrix.Identity(4)
        zm = sum(h.z for h in hands) / len(hands)
        locs, quats, prev = [], [], None
        for h in hands:
            # the handle follows the hands, its rise and fall a little exaggerated (x1.6, <= ~0.1 m off the
            # hands) so the blade clearly lifts at the reach and digs in on the drive
            g = M @ Vector((h.x, h.y, zm + LIFT * (h.z - zm)))
            q = (thole - g).normalized().to_track_quat("X", "Z")
            if prev is not None and prev.dot(q) < 0:
                q.negate()
            prev = q
            locs.append(g)
            quats.append(q)
        _oar_keys(oar, frames, locs, quats)
        n += 1
    return n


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
