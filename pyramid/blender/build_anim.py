"""Animation segments for "The room no one has entered" (shots.json), built from the same scenes as the stills.

  blender -b -P blender/build_anim.py -- <segment> <out_dir> [--samples N] [--scale 50] [--frames a-b] [--resume]

Segments (one continuous camera flight each, space-transitions/camera_paths.keyed: velocity-continuous splines):
  A  exterior 0-8 s:    hook push-in -> around to the north face -> rise to the entrance, hold on the chevrons
                        -> dive into the dark passage mouth (the black frame hides the hand-off to B)
  B  interior 8-21 s:   inside the ascending passage (1.05 x 1.2 m, 26 deg) racing up -> burst into the Grand
                        Gallery (exposure adapts like an eye) -> crane up its 47 m length
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SKILLS = os.path.join(os.path.dirname(os.path.dirname(HERE)), ".claude", "skills")
sys.path.insert(0, os.path.join(SKILLS, "space-transitions", "scripts"))
import build_still as S          # noqa: E402  (resets the scene, defines the builders)
import camera_paths as CP        # noqa: E402
G = S.G

argv = sys.argv[sys.argv.index("--") + 1:]
SEG, OUTDIR = argv[0], os.path.abspath(argv[1])
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
SAMPLES, SCALE = int(opt("--samples", 12)), int(opt("--scale", 50))
FPS = 30
sc = S.sc

ent = Vector(G.ENTRANCE)
fy = G.north_face_y(ent.z)
REC_BACK = G.half_width(ent.z) - 1.2 - 3.2
a26 = math.radians(G.ASC_ANGLE)
D_ASC = Vector((0, -math.cos(a26), math.sin(a26)))


def segment_A():
    """Exterior: keys are (t, cam xyz, target xyz, lens)."""
    S.build_exterior((156, 136, 1.4), (10, 5, 56), (115, 100, 20), lens=24, light="sunrise", fstop=8)
    keys = [
        (0.0, 156, 136, 1.4, 10, 5, 56, 24),                                   # = the hook still
        (1.6, 118, 162, 3.0, 8, 30, 46, 24),
        (3.0, 62, 172, 6.0, ent.x, fy, ent.z + 12, 24),                         # swinging round to the north face
        (5.0, ent.x + 1.5, fy + 13, ent.z + 0.5, ent.x, fy - 3, ent.z + 4.4, 22),  # = the entrance still
        (6.2, ent.x + 0.6, fy + 5.5, ent.z + 1.2, ent.x, REC_BACK + 1.2, ent.z + 4.6, 22),   # look up at the chevrons
        (7.2, ent.x + 0.2, REC_BACK + 3.0, ent.z + 0.7, ent.x, REC_BACK - 4, ent.z - 1.0, 22),
        (8.0, ent.x, REC_BACK - 1.5, ent.z + 0.3, ent.x, REC_BACK - 12, ent.z - 5.5, 22),   # inside the black mouth
    ]
    # once the camera is inside the passage mouth, hide the stepped courses (their slabs cut through the passage):
    # only the black passage remains around the camera = the wipe that hides the hand-off to segment B
    inside = round(7.55 * FPS)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name != "descending":
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=inside - 1)
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=inside)
    return keys, (0.0, 8.0), [(0.0, 0.15)]


def open_tunnel(name, p0, length, ang, w, h, mat):
    """The same passage geometry as the stills (S.sloped_box), with its top end face removed so it opens into the
    next space (the camera flies out of it into the gallery)."""
    a = math.radians(ang)
    d = Vector((0, -math.cos(a), math.sin(a)))
    bm = bmesh.new()
    S.sloped_box(bm, p0, length, ang, w, h)
    bm.faces.ensure_lookup_table()
    top = max(bm.faces, key=lambda f: f.calc_center_median().dot(d))   # the end cap furthest along the passage
    bm.faces.remove(top)
    return S.mesh_obj(name, bm, mat)


def segment_B():
    """Interior: the ascending passage opening into the Grand Gallery (one continuous space)."""
    S.shot_gallery()                                            # gallery, slots, person, torches, dust, camera
    axis = bpy.data.objects.new("AscAxis", None)
    axis.location = G.ASC_JUNCTION
    axis.rotation_euler = (-a26, 0, 0)
    sc.collection.objects.link(axis)
    open_tunnel("ascending", G.ASC_JUNCTION, G.ASC_LEN + 0.3, G.ASC_ANGLE, 1.05, 1.2, S.limestone(axis, tile=4.0))
    for s in range(1, 39, 4):                                   # work lights every 4 m along the tunnel
        p = Vector(G.ASC_JUNCTION) + D_ASC * s
        lo = S.point(f"tl{s}", (p.x + 0.35, p.y, p.z + 1.0), 26.0, (1.0, 0.6, 0.32), 0.05)
        lo.data.use_shadow = False                              # small fill lights: no shadow maps needed
    # an explorer's torch: soft warm fill travelling with the camera, so the near walls always read
    torch = S.point("cam_torch", (0, 0, 0), 9.0, (1.0, 0.72, 0.45), 0.3)
    torch.data.use_shadow = False
    torch.parent = sc.camera
    torch.location = (0.0, -0.15, -0.6)                         # just behind and below the lens (camera space)
    J, GS = Vector(G.ASC_JUNCTION), Vector(G.GALLERY_START)
    up = Vector((0, 0, 1))
    def k(t, cam, tgt, lens):
        return (t, cam.x, cam.y, cam.z, tgt.x, tgt.y, tgt.z, lens)
    keys = [
        k(8.0, J + D_ASC * 2.0 + up * 0.6, J + D_ASC * 30 + up * 0.6, 16),
        k(11.0, J + D_ASC * 17.0 + up * 0.6, J + D_ASC * 45 + up * 0.7, 16),
        k(13.6, J + D_ASC * 36.5 + up * 0.6, GS + D_ASC * 20 + up * 2.5, 16),     # tunnel mouth: the burst
        k(14.6, GS + D_ASC * 2.0 + up * 1.4, GS + D_ASC * 28 + up * 5.0, 14),     # = start of the gallery still
        k(17.5, GS + D_ASC * 10.0 + up * 3.0, GS + D_ASC * 36 + up * 5.5, 14),     # crane up the gallery
        k(21.0, GS + D_ASC * 22.0 + up * 5.2, GS + D_ASC * 46 + up * 1.8, 14),     # toward the top doorway
    ]
    # exposure: the tunnel is dim (eye open), the gallery bright (eye adapts)
    return keys, (8.0, 21.0), [(8.0, 1.0), (13.4, 1.0), (14.4, 0.45), (21.0, 0.45)]


def k8(t, cam, tgt, lens):
    return (t, cam[0], cam[1], cam[2], tgt[0], tgt[1], tgt[2], lens)


K = G.KINGS
KC = Vector(((K["x0"] + K["x1"]) / 2, (K["y0"] + K["y1"]) / 2, K["z0"]))
SX0, SY0 = K["x0"] + 1.6, (K["y0"] + K["y1"]) / 2 - 0.49              # sarcophagus corner (as in the still)
TOP_RELIEF = G.RELIEVING[-1]["z1"]
# shared camera path for C1 (inside the granite) and C2 (the same flight seen in X-ray): the dissolve is a material change
KEYS_C = [
    k8(21.0, (K["x1"] - 0.6, K["y1"] - 0.6, K["z0"] + 1.6), (SX0 + 1.0, SY0 + 0.4, K["z0"] + 1.1), 17),
    k8(23.0, (SX0 + 3.6, SY0 - 1.0, K["z0"] + 1.3), (SX0 + 0.9, SY0 + 0.6, K["z0"] + 0.9), 17),
    k8(24.3, (KC.x + 0.8, KC.y - 0.4, K["z0"] + 2.2), (KC.x + 0.6, KC.y + 0.2, K["z1"] + 6), 17),   # tilt up
    k8(26.0, (KC.x + 0.6, KC.y - 0.2, K["z1"] + 4.0), (KC.x + 0.5, KC.y + 0.1, K["z1"] + 30), 17),  # through the ceilings
    k8(27.5, (KC.x + 0.6, KC.y - 2.0, TOP_RELIEF + 5), (KC.x, KC.y + 2, TOP_RELIEF + 40), 20),
    k8(29.5, (70, 60, 80), (G.PASSAGE_X, 15, 45), 28),                                             # out: the known map
    k8(31.5, (150, 135, 125), (10, 10, 210), 28),                                                  # tilt up to the sky
]


def segment_C1():
    """King's Chamber -> rise through the five relieving chambers (granite interiors, dark stone between them)."""
    S.shot_kings()
    granite = bpy.data.materials["aswan_granite"]
    for i, r in enumerate(G.RELIEVING):
        bm = bmesh.new()
        S.add_box(bm, r["x0"], r["x1"], r["y0"], r["y1"], r["z0"], r["z1"])
        S.mesh_obj(f"relieving{i + 1}", bm, granite)
        for dx in (-3.0, 0.0, 3.0):
            lo = S.point(f"rl{i}_{dx}", (KC.x + dx, KC.y, (r["z0"] + r["z1"]) / 2), 40, (1.0, 0.6, 0.32), 0.2)
            lo.data.use_shadow = False
    up = S.point("ceiling_wash", (KC.x + 0.5, KC.y, K["z0"] + 0.4), 160, (1.0, 0.62, 0.36), 0.5)   # reveals the beamed ceiling on the tilt-up
    up.data.use_shadow = False
    return KEYS_C, (21.0, 27.5), [(21.0, 0.85)]


def xray_world(show_void, show_nfc, cam_loc=(150, 150, 100)):
    S.shot_xray(camera_override=(cam_loc, (0, 0, 40), 28))
    for name in ("BigVoid", "BigVoidOutline"):
        bpy.data.objects[name].hide_render = not show_void
    bpy.data.objects["NFC"].hide_render = not show_nfc
    sc.eevee.volumetric_tile_size = "4"


def segment_C2():
    """The same flight in X-ray: pull out of the stone to the whole known map (void hidden), tilt up to the sky."""
    xray_world(False, False)
    return KEYS_C, (26.5, 31.5), [(26.5, -0.3)]


def segment_D1():
    """Cosmic-ray muons raining through the X-ray pyramid (zenith angle ~ cos^2, stylised slow speed)."""
    xray_world(False, False)
    rng = __import__("numpy").random.default_rng(3)
    streak = S.emission("muon", (0.55, 0.9, 1.0), 6.0)
    V = 160.0                                                    # m/s on screen (real muons ~ c: slowed for the eye)
    for i in range(520):
        th = math.acos(rng.uniform(0, 1) ** (1 / 3))
        ph = rng.uniform(0, 2 * math.pi)
        d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), -math.cos(th)))
        hit = Vector((rng.uniform(-170, 170), rng.uniform(-170, 170), -30))
        top = hit - d * ((480) / math.cos(th))
        t0 = rng.uniform(28.0, 40.5)
        t1 = t0 + (top - hit).length / V
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=30, location=top, vertices=6)
        o = bpy.context.object
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = d.to_track_quat("Z", "Y")
        o.data.materials.append(streak)
        o.location = top
        o.keyframe_insert("location", frame=t0 * FPS)
        o.location = hit
        o.keyframe_insert("location", frame=t1 * FPS)
        for fr, hidden in ((0, True), (t0 * FPS, False), (t1 * FPS, True)):   # visible only while falling
            o.hide_render = hidden
            o.keyframe_insert("hide_render", frame=round(fr))
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    # detectors in the Queen's Chamber flash as muons cross them
    det = S.emission("detector", (0.6, 1.0, 0.95), 2.0)
    Q = G.QUEENS
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.6, location=((Q["x0"] + Q["x1"]) / 2, (Q["y0"] + Q["y1"]) / 2, Q["z0"] + 1))
    bpy.context.object.data.materials.append(det)
    es = det.node_tree.nodes["Emission"].inputs["Strength"]
    for f in range(round(30.5 * FPS), round(40.5 * FPS)):
        es.default_value = 25.0 if rng.uniform() < 0.18 else 2.0
        es.keyframe_insert("default_value", frame=f)
    keys = [k8(30.5, (430, 330, 175), (0, 10, 75), 30), k8(40.5, (360, 280, 140), (0, 10, 70), 30)]
    return keys, (30.5, 40.5), [(30.5, -0.3)]


VOID_C = Vector(((G.BIG_VOID["x0"] + G.BIG_VOID["x1"]) / 2, (G.BIG_VOID["y0"] + G.BIG_VOID["y1"]) / 2,
                 (G.BIG_VOID["z0"] + G.BIG_VOID["z1"]) / 2))


def orbit_keys(t0, t1, r, el_deg, a0_deg, a1_deg, lens, n=6):
    keys = []
    for i in range(n + 1):
        u = i / n
        a = math.radians(a0_deg + (a1_deg - a0_deg) * u)
        el = math.radians(el_deg)
        cam = VOID_C + Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * r
        keys.append(k8(t0 + (t1 - t0) * u, cam, VOID_C - Vector((0, 0, 6)), lens))
    return keys


def segment_E():
    """The Big Void lights up above the gallery; slow orbit (its shape is approximate: labelled in the text layer)."""
    xray_world(True, False)
    vm = bpy.data.materials["void_volume"]
    mr = [n for n in vm.node_tree.nodes if n.type == "MAP_RANGE"][0]
    ol = bpy.data.materials["void_outline"].node_tree.nodes["Emission"].inputs["Strength"]
    for f, a in ((round(43.0 * FPS), 0.0), (round(44.4 * FPS), 1.0)):
        mr.inputs["To Min"].default_value = 0.15 * a
        mr.inputs["To Max"].default_value = 1.3 * a
        ol.default_value = 0.9 * a
        mr.inputs["To Min"].keyframe_insert("default_value", frame=f)
        mr.inputs["To Max"].keyframe_insert("default_value", frame=f)
        ol.keyframe_insert("default_value", frame=f)
    return orbit_keys(43.0, 50.2, 75, 18, 10, 70, 30), (43.0, 50.2), [(43.0, -0.3)]


def segment_F1():
    """Whip back to the north face: the chevrons (callback to shot 2), then slide between the stones."""
    S.build_exterior((ent.x + 3, fy + 16, ent.z + 7), (ent.x, fy - 3, ent.z + 5), (ent.x, fy - 3, ent.z + 5),
                     lens=22, light="sunrise", fstop=8, people=False)
    keys = [k8(49.8, (ent.x + 3, fy + 16, ent.z + 7), (ent.x, REC_BACK, ent.z + 5.5), 22),
            k8(51.3, (ent.x + 0.6, fy + 3, ent.z + 6.6), (ent.x, REC_BACK, ent.z + 6.8), 22),
            k8(52.3, (ent.x, REC_BACK - 1.0, G.NFC_Z + 1.0), (ent.x, REC_BACK - 10, G.NFC_Z + 1.0), 22)]
    inside = round(52.05 * FPS)                                   # inside the stone: black (the wipe into the corridor)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=inside - 1)
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=inside)
    return keys, (49.8, 52.3), [(49.8, 1.1)]


def segment_F2():
    """Inside the North Face Corridor, a slow push south in the cold endoscope light."""
    S.shot_nfc()
    N = G.NFC
    endo = bpy.data.objects["endoscope"]                          # the real endoscope carried its own light:
    endo.parent = sc.camera                                       # it travels with the camera
    endo.location = (0.12, 0.08, 0.0)
    xm = (N["x0"] + N["x1"]) / 2
    keys = [k8(52.3, (xm - 0.2, N["y1"] - 0.2, N["z0"] + 1.3), (xm, N["y0"], N["z0"] + 1.0), 14),
            k8(55.0, (xm, N["y1"] - 3.2, N["z0"] + 1.15), (xm, N["y0"], N["z0"] + 0.9), 14)]
    return keys, (52.3, 55.0), [(52.3, 1.1)]


HOOK_CAM, HOOK_TGT = (156, 136, 1.4), (10, 5, 56)
KEYS_G = [k8(55.0, VOID_C + Vector((40, 30, 12)), VOID_C, 30),
          k8(58.0, (120, 108, 22), HOOK_TGT, 26),
          k8(62.0, HOOK_CAM, HOOK_TGT, 24)]                       # = frame 1's framing: the loop


def segment_G1():
    xray_world(True, False)
    return KEYS_G, (55.0, 58.0), [(55.0, -0.3)]


def segment_G2():
    S.build_exterior(HOOK_CAM, HOOK_TGT, (115, 100, 20), lens=24, light="bluehour", people=False)
    S.void_glow_layer(0.75)
    return KEYS_G, (57.0, 62.0), [(57.0, -0.1)]


def animate(keys, span, exposure_keys):
    cam = sc.camera
    tgt = bpy.data.objects["Target"]
    foc = bpy.data.objects.get("Focus")
    f0, f1 = round(span[0] * FPS), round(span[1] * FPS)
    sc.frame_start, sc.frame_end = f0, f1 - 1
    sc.render.fps = FPS
    for f in range(f0, f1):
        t = f / FPS
        v = CP.keyed(keys, t)
        cam.location = v[0:3]
        tgt.location = v[3:6]
        cam.data.lens = v[6]
        cam.keyframe_insert("location", frame=f)
        tgt.keyframe_insert("location", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        if foc is not None:                                     # focus follows a point ~1/3 of the way to the target
            foc.location = Vector(v[0:3]).lerp(Vector(v[3:6]), 0.35)
            foc.keyframe_insert("location", frame=f)
        e = [x for x in exposure_keys]
        ex = e[-1][1] if t >= e[-1][0] else next(
            e[i][1] + (e[i + 1][1] - e[i][1]) * (t - e[i][0]) / (e[i + 1][0] - e[i][0]) for i in range(len(e) - 1) if e[i][0] <= t < e[i + 1][0]) \
            if len(e) > 1 else e[0][1]
        sc.view_settings.exposure = ex
        sc.view_settings.keyframe_insert("exposure", frame=f)
    return f0, f1


keys, span, expo = {"A": segment_A, "B": segment_B, "C1": segment_C1, "C2": segment_C2, "D1": segment_D1,
                    "E": segment_E, "F1": segment_F1, "F2": segment_F2, "G1": segment_G1, "G2": segment_G2}[SEG]()
f0, f1 = animate(keys, span, expo)
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.shadow_pool_size = "1024"                             # many torch lights: a full pool leaves lights black
sc.render.resolution_percentage = SCALE
sc.render.image_settings.file_format = "PNG"
os.makedirs(OUTDIR, exist_ok=True)
if "--frames" in argv:
    a_, b_ = map(int, opt("--frames", "").split("-"))
    f0, f1 = max(f0, a_), min(f1, b_ + 1)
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
