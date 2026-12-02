"""Look-dev stills for "The room no one has entered" (pyramid/SCENARIO_v2.md).

  blender -b -P blender/build_still.py -- <hook|gallery|xray> out/stills/<name>.png [samples]

Skills applied:
  space-art-direction  preflight (AgX for lit stone, Standard for the self-luminous X-ray), 9:16 FOV maths,
                       backlit HDRI rotation for ground scenes, foreground silhouettes, truth layer
  real-sky             Hipparcos stars rotated into Giza's local sky (lat 29.98 N), Orion over the pyramid at dusk
  polyhaven-*          CC0 scanned PBR textures + HDRI (downloaded via the Poly Haven API, applied headlessly)
  crane-shot/slow-zoom the hook = first frame of a slow push-in; the gallery = start of a crane rise
Geometry: pyramid/geometry.py (validated against the published survey).
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import geometry as G  # noqa: E402

SKILLS = os.path.join(os.path.dirname(HERE), ".claude", "skills")
sys.path.insert(0, os.path.join(SKILLS, "real-sky", "scripts"))
PH = os.path.join(HERE, "assets", "polyhaven")
# GPU edition (pyramid/blender/reel_gpu.py sets these): texture resolution and true displacement.
# Missing resolutions are fetched once from the Poly Haven API (CC0) into PH; 2k stays the fallback.
TEX_RES = os.environ.get("PYRAMID_TEX_RES", "2k")
DISPLACE = os.environ.get("PYRAMID_DISPLACE") == "1"
# displacement height (m) per scan: sand ripples and pebbles, stone joints, mud brick
DISP_M = {"rock_face_03": 0.25, "sandy_gravel": 0.03, "large_sandstone_blocks": 0.04, "clay_block_wall": 0.035,
          "white_sandstone_blocks_02": 0.012, "granite_wall": 0.02, "granite_tile_02": 0.01}
_PH_KEYS = {"diff": "Diffuse", "rough": "Rough", "nor_gl": "nor_gl", "disp": "Displacement"}


def ph_texture(tex, kind, res=None):
    """Path of a Poly Haven map (kind: diff/rough/nor_gl/disp) at `res`, downloading it if needed."""
    res = res or TEX_RES
    path = os.path.join(PH, tex, f"{tex}_{kind}_{res}.jpg")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    if True:                                        # any missing map: fetch it (CC0, cached in PH)
        try:
            import json
            import urllib.request
            ua = {"User-Agent": "engineering-reels-pyramid/1.0"}
            req = urllib.request.Request(f"https://api.polyhaven.com/files/{tex}", headers=ua)
            files = json.loads(urllib.request.urlopen(req, timeout=60).read())
            url = files[_PH_KEYS[kind]][res]["jpg"]["url"]
            os.makedirs(os.path.dirname(path), exist_ok=True)
            data = urllib.request.urlopen(urllib.request.Request(url, headers=ua), timeout=300).read()
            with open(path + ".part", "wb") as fh:
                fh.write(data)
            os.replace(path + ".part", path)
            print("GET", os.path.basename(path), flush=True)
            return path
        except Exception as e:                      # offline or missing: fall back to 2k
            print(f"[pbr] {tex} {kind} {res} unavailable ({type(e).__name__}); using 2k", flush=True)
    fallback = os.path.join(PH, tex, f"{tex}_{kind}_2k.jpg")
    return fallback if os.path.exists(fallback) else None

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
AS_MODULE = __name__ != "__main__"                     # imported by build_anim.py: build scenes, don't render a still
SHOT = argv[0] if argv and not AS_MODULE else ""
OUT = os.path.abspath(argv[1]) if len(argv) > 1 and not AS_MODULE else os.path.abspath("still.png")
SAMPLES = int(argv[2]) if len(argv) > 2 and not AS_MODULE else 64
random.seed(4)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.use_shadows = True
sc.eevee.use_raytracing = True
sc.eevee.fast_gi_method = "GLOBAL_ILLUMINATION"
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = OUT


# ------------------------------------------------------------------ materials
def pbr(name, tex, tile_m, tint=(1, 1, 1), tint_mix=0.0, bright=1.0, coord_obj=None, rough_add=0.0):
    """Poly Haven PBR set, box-projected in object (or `coord_obj`) space at real-world size `tile_m`."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    if coord_obj is not None:
        tc.object = coord_obj
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tile_m,) * 3
    # per-course random window into the texture (from the "shade" attribute): no repeating seams
    sh = N.new("ShaderNodeAttribute")
    sh.attribute_name = "shade"
    off = N.new("ShaderNodeVectorMath")
    off.operation = "MULTIPLY"
    off.inputs[1].default_value = (53.0 * tile_m, 31.0 * tile_m, 71.0 * tile_m)
    L.new(sh.outputs["Fac"], off.inputs[0])
    addv = N.new("ShaderNodeVectorMath")
    addv.operation = "ADD"
    L.new(tc.outputs["Object"], addv.inputs[0])
    L.new(off.outputs["Vector"], addv.inputs[1])
    L.new(addv.outputs["Vector"], mp.inputs["Vector"])

    def img(kind, colour):
        n = N.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(ph_texture(tex, kind), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        n.projection = "BOX"
        n.projection_blend = 0.25
        L.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n
    diff = img("diff", True)
    col = diff.outputs["Color"]
    if tint_mix > 0 or bright != 1.0:
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = tint_mix
        L.new(col, mix.inputs[6])
        mix.inputs[7].default_value = (*tint, 1)
        hsv = N.new("ShaderNodeHueSaturation")
        hsv.inputs["Value"].default_value = bright
        L.new(mix.outputs[2], hsv.inputs["Color"])
        col = hsv.outputs["Color"]
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "shade"
    mul = N.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    L.new(col, mul.inputs[6])
    gt = N.new("ShaderNodeMath")                    # shade 0 (attribute absent) -> 1
    gt.operation = "COMPARE"
    gt.inputs[1].default_value = 0.0
    gt.inputs[2].default_value = 0.001
    L.new(at.outputs["Fac"], gt.inputs[0])
    mx = N.new("ShaderNodeMath")
    mx.operation = "ADD"
    L.new(at.outputs["Fac"], mx.inputs[0])
    L.new(gt.outputs[0], mx.inputs[1])
    cmb = N.new("ShaderNodeCombineColor")
    for ch in ("Red", "Green", "Blue"):
        L.new(mx.outputs[0], cmb.inputs[ch])
    L.new(cmb.outputs["Color"], mul.inputs[7])
    L.new(mul.outputs[2], bsdf.inputs["Base Color"])
    r = img("rough", False)
    if rough_add:
        ad = N.new("ShaderNodeMath")
        ad.operation = "ADD"
        ad.inputs[1].default_value = rough_add
        L.new(r.outputs["Color"], ad.inputs[0])
        L.new(ad.outputs[0], bsdf.inputs["Roughness"])
    else:
        L.new(r.outputs["Color"], bsdf.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.8
    L.new(img("nor_gl", False).outputs["Color"], nm.inputs["Color"])
    L.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if DISPLACE and tex in DISP_M and ph_texture(tex, "disp"):
        # true micro-displacement on objects with adaptive subdivision (Cycles), bump everywhere else
        dsp = N.new("ShaderNodeDisplacement")
        dsp.inputs["Midlevel"].default_value = 0.5
        dsp.inputs["Scale"].default_value = DISP_M[tex]
        L.new(img("disp", False).outputs["Color"], dsp.inputs["Height"])
        L.new(dsp.outputs["Displacement"], N["Material Output"].inputs["Displacement"])
        m.displacement_method = "BOTH"
    return m


def emission(name, rgb, strength, alpha=1.0, rim=0.0):
    """Emission; rim>0 makes faces seen edge-on brighter than faces seen head-on (X-ray look, reads as 3D)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*rgb, 1)
    e.inputs["Strength"].default_value = strength
    if rim > 0:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.35
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = strength * (1 - rim)
        mr.inputs["To Max"].default_value = strength * (1 + rim)
        nt.links.new(lw.outputs["Facing"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], e.inputs["Strength"])
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    if alpha < 1:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        mx.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(e.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], o.inputs["Surface"])
        m.surface_render_method = "BLENDED"
    else:
        nt.links.new(e.outputs[0], o.inputs["Surface"])
    return m


# ------------------------------------------------------------------ geometry helpers
def mesh_obj(name, bm, mat=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    if mat:
        me.materials.append(mat)
    return o


def add_box(bm, x0, x1, y0, y1, z0, z1):
    vs = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])


# ------------------------------------------------------------------ the pyramids: one builder (worldkit kit)
HERO_COURSE = (135.15, 0.85)      # our block's course (z0, h): the summit stage's top course (G), pinned in the table
_SPECS = {}


def _kit():
    """worldkit.kits.egypt_ok.pyramid when the engine is on the path (GPU builds), else None (legacy stills)."""
    try:
        from worldkit.kits.egypt_ok import pyramid
        return pyramid
    except ImportError:
        return None


def khufu_spec():
    """Khufu as one monument for every shot: base 230.33 m, 146.6 m high (51.84 deg), 138.5 m today, one seeded
    course table (~203 courses to today's top) with our block's course pinned."""
    if "khufu" not in _SPECS:
        _SPECS["khufu"] = _kit().Spec(base=G.BASE, apex=G.HEIGHT, today=G.HEIGHT_TODAY, seed=2560, pins=[HERO_COURSE],
                                      name="khufu")
    return _SPECS["khufu"]


def pyramid_spec(half, full_h, today, inset=1.2):
    """Another pyramid by its size (Khafre: half 107.7, 143.5 m, 136.4 m today), seeded by its size."""
    key = (round(half, 2), round(full_h, 2))
    if key not in _SPECS:
        _SPECS[key] = _kit().Spec(base=2 * half, apex=full_h, today=today, seed=int(half * 10 + full_h), today_inset=inset,
                                  name=f"pyramid_{int(2 * half)}")
    return _SPECS[key]


def course_heights(total):
    """Khufu's course heights up to `total` m (the kit's table: thick low, thin high, irregular, deterministic)."""
    PY = _kit()
    if PY is None:
        hs, z = [], 0.0
        while z < total:
            h = (1.42 - 0.85 * z / total) * random.uniform(0.85, 1.15)
            h = min(h, total - z)
            hs.append(h)
            z += h
        return hs
    return [min(h, total - z) for z, h in khufu_spec().courses() if z < total - 1e-6]


def stepped_pyramid(mat, height=G.HEIGHT_TODAY, cx=0.0, cy=0.0, half=G.HALF, full_h=G.HEIGHT, inset=1.2, notch=None):
    """Today's core: stepped courses of weathered blocks (casing gone), top courses missing, through the kit's one
    builder (worldkit.kits.egypt_ok.pyramid). notch=(x0, x1, depth, z0, z1): a recess cut into the north face.
    `mat` is used only by the legacy fallback (no engine on the path)."""
    PY = _kit()
    if PY is not None:
        spec = khufu_spec() if abs(half - G.HALF) < 0.5 else pyramid_spec(half, full_h, height, inset)
        r = PY.build("Pyramid", spec, PY.Stage(reached=height, ring="core", today=True, partial=False), at=(cx, cy, 0.0),
                     notch=notch)
        return r["objects"][0]
    bm = bmesh.new()
    shade = bm.faces.layers.float.new("shade")
    z = 0.0
    for h in course_heights(height):
        w = half * (1 - (z + h) / full_h) - inset
        n0 = len(bm.faces)
        if notch and z + h > notch[3] and z < notch[4]:
            x0, x1, depth = notch[0], notch[1], notch[2]
            yb = cy + w - depth                                       # back wall of the recess
            add_box(bm, cx - w, cx + w, cy - w, yb, z, z + h)          # everything south of the recess
            add_box(bm, cx - w, x0, yb, cy + w, z, z + h)              # west of it
            add_box(bm, x1, cx + w, yb, cy + w, z, z + h)              # east of it
        else:
            add_box(bm, cx - w, cx + w, cy - w, cy + w, z, z + h)
        v = random.uniform(0.72, 1.12)              # every course a slightly different stone
        for f in list(bm.faces)[n0:]:
            f[shade] = v
        z += h
    return mesh_obj("Pyramid", bm, mat)


def sloped_box(bm, p0, length, angle_deg, w, h):
    """A passage: floor centre-line from p0 going south and up at `angle_deg`, width w, vertical height h."""
    a = math.radians(angle_deg)
    d = Vector((0, -math.cos(a), math.sin(a)))
    p0 = Vector(p0)
    p1 = p0 + d * length
    vs = []
    for p in (p0, p1):
        for dx, dz in ((-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)):
            vs.append(bm.verts.new((p.x + dx, p.y, p.z + dz)))
    for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([vs[i] for i in f])


def gallery_profile():
    """Half cross-section of the Grand Gallery (x across from the centre, z up), inner surface,
    floor channel -> ramp -> vertical wall -> 7 corbels -> roof (Petrie values in geometry.py)."""
    pts = [(0.0, 0.0), (G.GALLERY_W_FLOOR / 2 - G.GALLERY_RAMP_W, 0.0),
           (G.GALLERY_W_FLOOR / 2 - G.GALLERY_RAMP_W, G.GALLERY_RAMP_H), (G.GALLERY_W_FLOOR / 2, G.GALLERY_RAMP_H),
           (G.GALLERY_W_FLOOR / 2, G.GALLERY_WALL_H)]
    step_h = (G.GALLERY_HEIGHT - G.GALLERY_WALL_H) / G.GALLERY_CORBELS
    step_in = (G.GALLERY_W_FLOOR - G.GALLERY_W_TOP) / 2 / G.GALLERY_CORBELS
    x, zz = G.GALLERY_W_FLOOR / 2, G.GALLERY_WALL_H
    for _ in range(G.GALLERY_CORBELS):
        x -= step_in
        pts.append((x + step_in, zz))
        pts.append((x, zz))           # each corbel steps in...
        zz += step_h
        pts.append((x, zz))           # ...then rises
    pts.append((0.0, G.GALLERY_HEIGHT))
    return pts


def gallery_mesh(mat, start, length):
    """Extrude the profile (mirrored) along the 26 deg slope; faces point inward (camera inside)."""
    half = gallery_profile()
    prof = [(-x, z) for x, z in reversed(half)] + [(x, z) for x, z in half[1:]]
    a = math.radians(G.ASC_ANGLE)
    d = Vector((0, -math.cos(a), math.sin(a)))
    bm = bmesh.new()
    rings = []
    for s in (0.0, length):
        p = Vector(start) + d * s
        rings.append([bm.verts.new((p.x + x, p.y, p.z + z)) for x, z in prof])
    n = len(prof)
    for i in range(n - 1):
        bm.faces.new((rings[0][i], rings[0][i + 1], rings[1][i + 1], rings[1][i]))
    return mesh_obj("GrandGallery", bm, mat)



def rock(name, loc, size, mat, flat=0.55):
    """An irregular rubble stone: a jittered icosphere, flattened, half-buried."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in bm.verts:
        v.co *= random.uniform(0.7, 1.2)
        v.co.z *= flat
    o = mesh_obj(name, bm, mat)
    o.location = (loc[0], loc[1], size * flat * 0.35)
    o.scale = (size * random.uniform(0.8, 1.3), size, size)
    o.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0, 6.28))
    return o


def human(name, loc, mat, height=1.75, facing=0.0):
    """A simple silhouette for scale (stylised): legs, body, head."""
    k = height / 1.75
    parts = []
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07 * k, depth=0.85 * k, location=(side * 0.09 * k, 0, 0.43 * k), vertices=8)
        parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.17 * k, depth=0.62 * k, location=(0, 0, 1.17 * k), vertices=10)
    parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11 * k, location=(0, 0, 1.62 * k), segments=12, ring_count=8)
    parts.append(bpy.context.object)
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.05 * k, depth=0.62 * k, location=(side * 0.23 * k, 0, 1.15 * k), vertices=8)
        parts.append(bpy.context.object)
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
        o.data.materials.append(mat)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    o.location = loc
    o.rotation_euler = (0, 0, facing)
    return o


def belt_of_venus(world, strength=0.6):
    """Sunrise/sunset anti-twilight arch: a pink band 4-20 deg above the horizon (real phenomenon, tinted lightly)."""
    nt = world.node_tree
    bg = nt.nodes["Background"]
    src = bg.inputs["Color"].links[0].from_socket
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    band = nt.nodes.new("ShaderNodeMapRange")              # z (=sin elevation) 0.0..0.12..0.4 -> 0..1..0
    band.interpolation_type = "SMOOTHERSTEP"
    band.inputs["From Min"].default_value = 0.02
    band.inputs["From Max"].default_value = 0.16
    up = nt.nodes.new("ShaderNodeMapRange")
    up.interpolation_type = "SMOOTHERSTEP"
    up.inputs["From Min"].default_value = 0.42
    up.inputs["From Max"].default_value = 0.16
    nt.links.new(sep.outputs["Z"], band.inputs["Value"])
    nt.links.new(sep.outputs["Z"], up.inputs["Value"])
    fac = nt.nodes.new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    nt.links.new(band.outputs["Result"], fac.inputs[0])
    nt.links.new(up.outputs["Result"], fac.inputs[1])
    f2 = nt.nodes.new("ShaderNodeMath")
    f2.operation = "MULTIPLY"
    f2.inputs[1].default_value = strength
    nt.links.new(fac.outputs[0], f2.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "SCREEN"
    nt.links.new(f2.outputs[0], mix.inputs["Factor"])
    nt.links.new(src, mix.inputs[6])
    mix.inputs[7].default_value = (0.95, 0.55, 0.62, 1)
    nt.links.new(mix.outputs[2], bg.inputs["Color"])


def haze(world, density=0.00022, colour=(1.0, 0.86, 0.70)):
    """Aerial perspective: thin scattering air (dawn haze over the plateau)."""
    nt = world.node_tree
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = 0.55
    vol.inputs["Color"].default_value = (*colour, 1)
    nt.links.new(vol.outputs[0], nt.nodes["World Output"].inputs["Volume"])

# ------------------------------------------------------------------ world / sky
def hdri_world(strength, sun_azimuth_deg):
    """Poly Haven HDRI, rotated so its brightest point (the sun/glow) sits at `sun_azimuth_deg`
    (0 = north, 90 = east): art-direction fix for flat skies behind ground scenes."""
    path = os.path.join(PH, "qwantani_sunset_puresky", "qwantani_sunset_puresky_2k.hdr")
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[..., :3].sum(-1)
    yy, xx = np.unravel_index(np.argmax(lum), lum.shape)
    u = (xx + 0.5) / w                       # Blender equirect: u=0.5 looks along -Y?  measure: dir angle = (u-0.5)*2pi from +X? use atan2 below
    lon_src = (u - 0.5) * 2 * math.pi        # longitude of the bright spot in Blender's env mapping (from +X towards +Y, negative)
    # Blender env: direction (x,y) -> u = atan2(dir.y, -dir.x)/(2pi) + 0.5 ; so bright dir angle phi (from +X, CCW) = pi - u*2pi
    phi_src = math.pi - u * 2 * math.pi
    phi_dst = math.radians(90 - sun_azimuth_deg)          # azimuth (from north, clockwise) -> angle from +X, CCW
    world = bpy.data.worlds.new("Dusk")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = im
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, phi_dst - phi_src)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    print(f"HDRI bright spot at u={u:.3f} (row {yy}) -> rotated to azimuth {sun_azimuth_deg} deg")
    return world


def giza_sky_matrix(lst_hours, lat_deg=29.98):
    """Ecliptic (real-sky frame) -> local ENU at Giza (x east, y north, z up) for a local sidereal time."""
    eps, phi, L = math.radians(23.4393), math.radians(lat_deg), math.radians(15 * lst_hours)
    A = np.array([[1, 0, 0], [0, math.cos(eps), math.sin(eps)], [0, -math.sin(eps), math.cos(eps)]])   # eq -> ecl
    Rz = np.array([[math.cos(L), math.sin(L), 0], [-math.sin(L), math.cos(L), 0], [0, 0, 1]])           # eq -> hour frame
    M = np.array([[0, 1, 0], [-math.sin(phi), 0, math.cos(phi)], [math.cos(phi), 0, math.sin(phi)]])     # hour frame -> ENU
    return M @ Rz @ A.T


def camera(loc, target, lens, fstop=None, focus=None, clip=(0.1, 5000)):
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 36
    cd.clip_start, cd.clip_end = clip
    cam = bpy.data.objects.new("Cam", cd)
    cam.location = loc
    sc.collection.objects.link(cam)
    tgt = bpy.data.objects.new("Target", None)
    tgt.location = target
    sc.collection.objects.link(tgt)
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    sc.camera = cam
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        f = bpy.data.objects.new("Focus", None)
        f.location = focus or target
        sc.collection.objects.link(f)
        cd.dof.focus_object = f
    # art-direction preflight: framing report (horizontal half-FOV is narrow in 9:16)
    vfov = 2 * math.atan(18 / lens)
    hfov = 2 * math.atan(18 * 1080 / 1920 / lens)
    print(f"camera lens {lens} mm: vertical FOV {math.degrees(vfov):.1f} deg, horizontal {math.degrees(hfov):.1f} deg")
    return cam


def glare(threshold=0.8, size=8, mix=0.0):
    sc.use_nodes = True
    nt = sc.node_tree
    rl, comp = nt.nodes["Render Layers"], nt.nodes["Composite"]
    g = nt.nodes.new("CompositorNodeGlare")
    g.glare_type = "FOG_GLOW"
    g.threshold = threshold
    g.size = size
    g.mix = mix
    nt.links.new(rl.outputs["Image"], g.inputs["Image"])
    nt.links.new(g.outputs["Image"], comp.inputs["Image"])



def mist_haze(start, depth, amount, colour, glare_threshold=1.5):
    """Aerial perspective via the mist pass (depth-based fade to a haze colour) + a light glare, in the compositor."""
    sc.view_layers[0].use_pass_mist = True
    sc.world.mist_settings.start = start
    sc.world.mist_settings.depth = depth
    sc.world.mist_settings.falloff = "LINEAR"
    sc.use_nodes = True
    nt = sc.node_tree
    rl, comp = nt.nodes["Render Layers"], nt.nodes["Composite"]
    notsky = nt.nodes.new("CompositorNodeMath")             # mist = 1.0 on the sky: keep the sky out of the haze
    notsky.operation = "LESS_THAN"
    notsky.inputs[1].default_value = 0.999
    nt.links.new(rl.outputs["Mist"], notsky.inputs[0])
    m1 = nt.nodes.new("CompositorNodeMath")
    m1.operation = "MULTIPLY"
    nt.links.new(rl.outputs["Mist"], m1.inputs[0])
    nt.links.new(notsky.outputs[0], m1.inputs[1])
    mul = nt.nodes.new("CompositorNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = amount
    nt.links.new(m1.outputs[0], mul.inputs[0])
    mix = nt.nodes.new("CompositorNodeMixRGB")
    nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    nt.links.new(rl.outputs["Image"], mix.inputs[1])
    mix.inputs[2].default_value = (*colour, 1)
    g = nt.nodes.new("CompositorNodeGlare")
    g.glare_type = "FOG_GLOW"
    g.threshold = glare_threshold
    g.size = 9
    g.mix = -0.6
    nt.links.new(mix.outputs["Image"], g.inputs["Image"])
    nt.links.new(g.outputs["Image"], comp.inputs["Image"])


def nishita_world(sun_az, sun_el, strength=0.25, dust=1.0, air=1.0):
    """Physical sky (Blender Nishita: real Rayleigh/Mie/ozone model) for a given sun azimuth/elevation.
    sun_rotation = compass azimuth (verified: brightest direction = sun_rotation, clockwise from north)."""
    world = bpy.data.worlds.new("PhysicalSky")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(sun_el)
    sky.sun_rotation = math.radians(sun_az)
    sky.sun_disc = False
    sky.dust_density = dust
    sky.air_density = air
    nt.links.new(sky.outputs[0], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = strength
    return world


def horizon_glow(world, colour, strength):
    """A warm band just above the horizon (city light dome), screened over the sky."""
    nt = world.node_tree
    bg = nt.nodes["Background"]
    src = bg.inputs["Color"].links[0].from_socket
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    band = nt.nodes.new("ShaderNodeMapRange")
    band.interpolation_type = "SMOOTHERSTEP"
    band.inputs["From Min"].default_value = 0.14
    band.inputs["From Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], band.inputs["Value"])
    f = nt.nodes.new("ShaderNodeMath")
    f.operation = "MULTIPLY"
    f.inputs[1].default_value = strength
    nt.links.new(band.outputs["Result"], f.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "SCREEN"
    nt.links.new(f.outputs[0], mix.inputs["Factor"])
    nt.links.new(src, mix.inputs[6])
    mix.inputs[7].default_value = (*colour, 1)
    nt.links.new(mix.outputs[2], bg.inputs["Color"])


def void_glow_layer(strength=0.7):
    """Render the Big Void alone in a second view layer (everything else excluded, so nothing occludes it)
    and add it, blurred, over the main image: the void "glowing through the stone" (stylised, labelled)."""
    world_col = bpy.data.collections.new("World")
    sc.collection.children.link(world_col)
    for o in list(sc.collection.objects):
        world_col.objects.link(o)
        sc.collection.objects.unlink(o)
    fx = bpy.data.collections.new("VoidFX")
    sc.collection.children.link(fx)
    b = G.BIG_VOID
    bm = bmesh.new()
    add_box(bm, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
    me = bpy.data.meshes.new("void_glow")
    bm.to_mesh(me)
    bm.free()
    vo = bpy.data.objects.new("void_glow", me)
    me.materials.append(emission("void_glow_m", (1.0, 0.05, 0.45), 6.0))
    fx.objects.link(vo)
    sc.view_layers[0].layer_collection.children["VoidFX"].exclude = True
    vl = sc.view_layers.new("void")
    vl.layer_collection.children["World"].exclude = True
    nt = sc.node_tree
    comp = nt.nodes["Composite"]
    prev = comp.inputs["Image"].links[0].from_socket
    rl2 = nt.nodes.new("CompositorNodeRLayers")
    rl2.layer = "void"
    blur = nt.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.size_x = blur.size_y = 170
    nt.links.new(rl2.outputs["Image"], blur.inputs["Image"])
    add = nt.nodes.new("CompositorNodeMixRGB")
    add.blend_type = "ADD"
    add.inputs["Fac"].default_value = strength
    nt.links.new(prev, add.inputs[1])
    nt.links.new(blur.outputs["Image"], add.inputs[2])
    nt.links.new(add.outputs["Image"], comp.inputs["Image"])

# ------------------------------------------------------------------ shots
def build_exterior(CAM, TGT, FOC, lens=24, light="sunrise", fstop=5.6, people=True):
    """The Giza plateau world: Khufu (stepped core, entrance recess, chevrons), Khafre, rubble, sky and light.
    light: "sunrise" (winter sunrise key from the ESE) or "bluehour" (sun 6 deg below the horizon, real stars)."""
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.15 if light == "sunrise" else -0.1
    stone = pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.78, 0.52), tint_mix=0.6, bright=1.3)
    ent = Vector(G.ENTRANCE)
    fy = G.north_face_y(ent.z)
    khufu = stepped_pyramid(stone, notch=(ent.x - 3.4, ent.x + 3.4, 3.2, ent.z - 0.6, ent.z + 9.5))
    REC_BACK = G.half_width(ent.z) - 1.2 - 3.2            # recess back wall (core face is ~1.2 m inside the casing line)
    # Khafre in the background (approximate position SW, base 215 m, height 136 m today, casing cap kept)
    stepped_pyramid(stone, height=136.4, cx=-260, cy=-420, half=107.7, full_h=143.5, inset=0.6)
    # chevrons: two pairs of huge gabled limestone beams over the entrance (inverted V), set in the recess
    ch = pbr("chevron", "large_sandstone_blocks", 14.0, tint=(1.0, 0.86, 0.62), tint_mix=0.5, bright=1.35)   # monolith beams: no joints
    A = math.radians(45)                                           # gable beams at ~45 deg
    thick = 0.9
    for k, (apex, half_len) in enumerate(((ent.z + 4.3, 1.55), (ent.z + 4.3 + thick / math.cos(A), 1.55 + 0.8))):
        for side in (-1, 1):
            bm = bmesh.new()
            add_box(bm, -thick / 2, thick / 2, -1.2, 1.2, -half_len, half_len)
            o = mesh_obj(f"chevron{k}{side}", bm, ch)
            o.location = (ent.x + side * half_len * math.sin(A), REC_BACK + 1.2, apex - half_len * math.cos(A))
            o.rotation_euler = (0, -side * A, 0)
    # lintel blocks over the passage mouth
    bm = bmesh.new()
    add_box(bm, ent.x - 1.4, ent.x + 1.4, REC_BACK, REC_BACK + 1.8, ent.z + 1.2, ent.z + 2.3)
    mesh_obj("lintel", bm, ch)
    # dark opening of the descending passage
    dark = emission("dark", (0.0, 0.0, 0.0), 0.0)
    bm = bmesh.new()
    sloped_box(bm, (ent.x, REC_BACK + 0.05, ent.z), 25, -G.DESC_ANGLE, 1.05, 1.2)
    mesh_obj("descending", bm, dark)
    # plateau
    sand = pbr("plateau", "sandy_gravel", 1.6, tint=(1.0, 0.82, 0.58), tint_mix=0.55, bright=1.15)
    sand.node_tree.nodes["Normal Map"].inputs["Strength"].default_value = 2.2       # raking dawn light reveals relief
    bpy.ops.mesh.primitive_plane_add(size=6000, location=(0, 0, 0))
    bpy.context.object.data.materials.append(sand)
    # foreground fallen blocks (silhouettes for depth)
    fg = pbr("fallen", "large_sandstone_blocks", 3.0, tint=(1.0, 0.8, 0.55), tint_mix=0.55, bright=1.0)
    blocks = [(141.0, 118.0, 1.1, 0.9, 0.8, -24), (137.5, 124.5, 0.8, 0.7, 0.6, 40), (133.0, 116.0, 1.3, 1.0, 1.0, 8)]
    for _ in range(40):                                       # rubble at the foot of the pyramid
        blocks.append((random.uniform(95, 135), random.uniform(95, 135), *(random.uniform(0.5, 1.6),) * 2,
                       random.uniform(0.4, 1.2), random.uniform(0, 90)))
    for (x, y, sx, sy, sz, rz) in blocks:
        bpy.ops.mesh.primitive_cube_add(location=(x, y, sz / 2 - 0.15))
        o = bpy.context.object
        o.scale = (sx, sy, sz / 2)
        o.rotation_euler = (math.radians(random.uniform(-4, 4)), math.radians(random.uniform(-6, 6)), math.radians(rz))
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width = 0.12
        bv.segments = 3
        o.data.materials.append(fg)
    # light: winter sunrise key from the ESE (warm, low, hard), or blue hour (sun below the horizon, cool sky light)
    if light == "sunrise":
        SUN_AZ, SUN_EL, SUN_E, SUN_C = 115.0, 9.0, 7.5, (1.0, 0.66, 0.38)
    else:
        SUN_AZ, SUN_EL, SUN_E, SUN_C = 250.0, -6.0, 0.0, (1, 1, 1)
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = SUN_E
    sun.angle = math.radians(0.6)
    sun.color = SUN_C
    so = bpy.data.objects.new("Sun", sun)
    # a SUN lamp shines along its local -Z: point it from (az, el) towards the scene
    d = Vector((math.sin(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)),
                math.cos(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)), math.sin(math.radians(SUN_EL))))
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    sc.collection.objects.link(so)

    if light == "bluehour":                                  # cool moonlight from the east: east face lit, north face dark
        mo = bpy.data.lights.new("Moon", "SUN")
        mo.energy = 1.6
        mo.color = (0.62, 0.74, 1.0)
        mob = bpy.data.objects.new("Moon", mo)
        md = Vector((math.sin(math.radians(100)) * math.cos(math.radians(25)),
                     math.cos(math.radians(100)) * math.cos(math.radians(25)), math.sin(math.radians(25))))
        mob.rotation_mode = "QUATERNION"
        mob.rotation_quaternion = (-md).to_track_quat("-Z", "Y")
        sc.collection.objects.link(mob)
    cam = camera(CAM, TGT, lens, fstop=fstop, focus=FOC)
    # real-sky: Hipparcos stars in Giza's sky (Orion near the meridian); only when the sun is down
    if light == "bluehour" or os.environ.get("STARS") == "1":
        import blender_sky as bs
        bs.set_scene(sc, cam)
        bs.build_sky(R=giza_sky_matrix(lst_hours=5.3), radius=4000, milky=0.0, size_k=0.6)
    # build_sky replaced the world: physical sky with the same sun as the key light (Poly Haven skies were too hazy)
    w = nishita_world(SUN_AZ, SUN_EL, strength=float(os.environ.get("SKY", "0.15" if light == "sunrise" else "1.2")))
    if light == "bluehour":
        horizon_glow(w, (1.0, 0.55, 0.25), 0.12)              # Cairo's light dome on the horizon (real)
        sand_night = bpy.data.materials.get("plateau")
        hsvn = [n for n in sand_night.node_tree.nodes if n.type == "HUE_SAT"][0]
        hsvn.inputs["Value"].default_value = 0.6                # night: the plateau must not outshine the stone
    mist_haze(start=30, depth=700, amount=0.45 if light == "sunrise" else 0.35,
              colour=(0.95, 0.80, 0.72) if light == "sunrise" else (0.10, 0.14, 0.24))
    # foreground life: rubble in the near field casting long sunrise shadows, and people for scale
    rk = pbr("rubble", "large_sandstone_blocks", 2.0, tint=(1.0, 0.82, 0.58), tint_mix=0.6, bright=1.6)
    dv = Vector((TGT[0] - CAM[0], TGT[1] - CAM[1], 0)).normalized()   # view direction, horizontal
    vx, vy = dv.x, dv.y
    for i in range(26):
        tt = random.uniform(5, 45)
        lat = random.uniform(-0.55, 0.55) * tt
        rock(f"rk{i}", (CAM[0] + vx * tt - vy * lat, CAM[1] + vy * tt + vx * lat), random.uniform(0.15, 0.7) * (0.6 + tt / 45), rk, flat=0.42)
    ppl = bpy.data.materials.new("people")
    ppl.diffuse_color = (0.06, 0.05, 0.05, 1)
    ppl.use_nodes = True
    ppl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.04, 0.04, 1)
    for i, (x, y) in enumerate(((121, 104), (123.5, 102), (118, 109)) if people else ()):
        human(f"person{i}", (x, y, 0), ppl, height=random.uniform(1.6, 1.85), facing=random.uniform(0, 6.28))



def shot_hook():
    """Row 1: sunrise, low over the plateau NE of the pyramid, first frame of a fast push-in."""
    build_exterior((156, 136, 1.4), (10, 5, 56), (115, 100, 20), lens=24, light="sunrise")


def shot_entrance():
    """Row 2: halfway up the rise to the entrance: the recess, the chevron gables, the dark mouth (north face, shade)."""
    ent = Vector(G.ENTRANCE)
    fy = G.north_face_y(ent.z)
    build_exterior((ent.x + 1.5, fy + 13, ent.z + 0.5), (ent.x, fy - 3, ent.z + 4.4), (ent.x, fy - 3, ent.z + 4),
                   lens=22, light="sunrise", fstop=8, people=False)
    sc.view_settings.exposure = 1.1                       # the north face is in shade at sunrise: expose for it


def shot_ending():
    """Row 11: blue hour from the hook viewpoint, real stars (the loop-back frame)."""
    build_exterior((156, 136, 1.4), (10, 5, 56), (115, 100, 20), lens=24, light="bluehour", people=False)
    void_glow_layer(0.75)


def dark_world():
    world = bpy.data.worlds.new("Dark")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)


def dust(center, size, density=0.03):
    vol = bpy.data.materials.new("dust")
    vol.use_nodes = True
    vn = vol.node_tree
    vn.nodes.remove(vn.nodes["Principled BSDF"])
    pv = vn.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = density
    pv.inputs["Anisotropy"].default_value = 0.4
    vn.links.new(pv.outputs[0], vn.nodes["Material Output"].inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(location=center)
    cube = bpy.context.object
    cube.scale = size
    cube.data.materials.append(vol)


def point(name, loc, energy, colour, soft=0.1):
    L = bpy.data.lights.new(name, "POINT")
    L.energy = energy
    L.color = colour
    L.shadow_soft_size = soft
    o = bpy.data.objects.new(name, L)
    o.location = loc
    sc.collection.objects.link(o)
    return o


def limestone(coord_obj=None, tile=5.5):
    return pbr("tura_limestone", "large_sandstone_blocks", tile, tint=(1.0, 0.90, 0.74), tint_mix=0.6, bright=1.45,
               coord_obj=coord_obj, rough_add=-0.1)


def shot_ascending():
    """Row 3: inside the ascending passage (1.05 x 1.2 m, 26 deg), racing up toward the light of the gallery."""
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 1.0
    dark_world()
    a = math.radians(G.ASC_ANGLE)
    d = Vector((0, -math.cos(a), math.sin(a)))
    axis = bpy.data.objects.new("AscAxis", None)
    axis.location = G.ASC_JUNCTION
    axis.rotation_euler = (math.radians(-G.ASC_ANGLE), 0, 0)
    sc.collection.objects.link(axis)
    lime = limestone(axis, tile=4.0)
    bm = bmesh.new()
    sloped_box(bm, G.ASC_JUNCTION, G.ASC_LEN + 0.2, G.ASC_ANGLE, 1.05, 1.2)
    mesh_obj("ascending", bm, lime)
    gallery_mesh(limestone(), Vector(G.GALLERY_START), G.GALLERY_LEN)      # its light spills down the tunnel
    for s in np.arange(2.0, G.GALLERY_LEN, 6.0):
        p = Vector(G.GALLERY_START) + d * s
        point(f"gl{s}", (p.x, p.y, p.z + 1.0), 60, (1.0, 0.58, 0.28), 0.2)
    for s in (8.0, 20.0, 31.0):                                              # dim work lights in the tunnel
        p = Vector(G.ASC_JUNCTION) + d * s
        point(f"tl{s}", (p.x + 0.35, p.y, p.z + 1.0), 22.0, (1.0, 0.6, 0.32), 0.05)
    p0 = Vector(G.ASC_JUNCTION) + d * 6.0
    dust(Vector(G.ASC_JUNCTION) + d * (G.ASC_LEN / 2) + Vector((0, 0, 0.6)), (0.6, G.ASC_LEN / 2, 10), 0.02)
    camera(p0 + Vector((0, 0, 0.55)), Vector(G.GALLERY_START) + Vector((0, 0, 0.9)), 16, fstop=4,
           focus=Vector(G.ASC_JUNCTION) + d * 20)


def shot_kings():
    """Row 5: the King's Chamber: red Aswan granite, flat beamed ceiling, the lidless sarcophagus."""
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.85
    dark_world()
    K = G.KINGS
    granite = pbr("aswan_granite", "granite_wall", 10.5, tint=(0.95, 0.50, 0.42), tint_mix=0.65, bright=1.15, rough_add=-0.25)
    bm = bmesh.new()
    add_box(bm, K["x0"], K["x1"], K["y0"], K["y1"], K["z0"], K["z1"])
    mesh_obj("kings_chamber", bm, granite)
    # nine ceiling beams (slightly proud of the ceiling)
    for i in range(9):
        x0 = K["x0"] + i * (K["x1"] - K["x0"]) / 9
        bm = bmesh.new()
        add_box(bm, x0 + 0.02, x0 + (K["x1"] - K["x0"]) / 9 - 0.02, K["y0"], K["y1"], K["z1"] - 0.08, K["z1"])
        mesh_obj(f"beam{i}", bm, granite)
    # the sarcophagus: ~2.28 x 0.98 x 1.05 m outside, lidless, near the west wall (Petrie)
    sx0, sy0 = K["x0"] + 1.6, (K["y0"] + K["y1"]) / 2 - 0.49
    bm = bmesh.new()
    t_ = 0.16
    for (a0, a1, b0, b1, c0, c1) in ((0, 2.28, 0, 0.98, 0, 0.2),                       # floor of the box
                                     (0, 2.28, 0, t_, 0, 1.05), (0, 2.28, 0.98 - t_, 0.98, 0, 1.05),
                                     (0, t_, 0, 0.98, 0, 1.05), (2.28 - t_, 2.28, 0, 0.98, 0, 1.05)):
        add_box(bm, sx0 + a0, sx0 + a1, sy0 + b0, sy0 + b1, K["z0"] + c0, K["z0"] + c1)
    sarc_m = pbr("sarc_granite", "granite_wall", 16.0, tint=(0.72, 0.42, 0.38), tint_mix=0.7, bright=0.9, rough_add=-0.35)   # one polished block
    mesh_obj("sarcophagus", bm, sarc_m)
    # the two "air shaft" openings (~0.2 x 0.2 m) in the north and south walls, ~0.9 m above the floor
    dark = emission("shaft", (0, 0, 0), 0)
    sxm = (K["x0"] + K["x1"]) / 2 + 1.0
    for yy in (K["y1"] - 0.005, K["y0"] + 0.005):
        bm = bmesh.new()
        add_box(bm, sxm - 0.1, sxm + 0.1, yy - 0.004, yy + 0.004, K["z0"] + 0.9, K["z0"] + 1.1)
        mesh_obj("shaft", bm, dark)
    # torch beam from the doorway (NE corner) raking across the chamber through the dust
    spot = bpy.data.lights.new("torch_beam", "SPOT")
    spot.energy = 900
    spot.color = (1.0, 0.62, 0.32)
    spot.spot_size = math.radians(38)
    spot.spot_blend = 0.5
    spot.shadow_soft_size = 0.15
    so = bpy.data.objects.new("torch_beam", spot)
    so.location = (K["x1"] - 0.7, K["y1"] - 0.25, K["z0"] + 2.0)
    aim = Vector((sx0 + 1.1, sy0 + 0.5, K["z0"] + 0.6)) - Vector(so.location)
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = aim.to_track_quat("-Z", "Y")
    sc.collection.objects.link(so)
    point("rim", (K["x0"] + 0.5, sy0 + 0.49, K["z0"] + 1.4), 45, (1.0, 0.55, 0.3), 0.3)     # warm rim behind the sarcophagus
    point("fill", ((K["x0"] + K["x1"]) / 2, (K["y0"] + K["y1"]) / 2, K["z1"] - 0.4), 6, (0.9, 0.7, 0.55), 1.0)
    ppl = bpy.data.materials.new("people")
    ppl.use_nodes = True
    ppl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1)
    human("person", (sx0 + 0.6, K["y1"] - 0.7, K["z0"]), ppl, facing=math.radians(160))
    dust(((K["x0"] + K["x1"]) / 2, (K["y0"] + K["y1"]) / 2, K["z0"] + 3), ((K["x1"] - K["x0"]) / 2, 2.6, 2.9), 0.045)
    # low and close: the sarcophagus is the hero, the beamed ceiling and walls frame it
    camera((sx0 + 4.1, sy0 - 1.2, K["z0"] + 1.45), (sx0 + 0.9, sy0 + 0.7, K["z0"] + 0.95), 17, fstop=2.8,
           focus=(sx0 + 1.6, sy0 + 0.3, K["z0"] + 0.9))


def shot_nfc():
    """Row 10: inside the North Face Corridor (~9 x 2 x 2 m, gabled roof), lit only by a tiny cold endoscope light."""
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 1.1
    dark_world()
    N = G.NFC
    lime = pbr("nfc_limestone", "large_sandstone_blocks", 6.5, tint=(1.0, 0.80, 0.56), tint_mix=0.6, bright=1.35)
    lime.node_tree.nodes["Normal Map"].inputs["Strength"].default_value = 1.0
    bm = bmesh.new()
    add_box(bm, N["x0"], N["x1"], N["y0"], N["y1"], N["z0"], N["z1"])
    mesh_obj("nfc_walls", bm, lime)
    for side in (-1, 1):                                                     # gabled roof beams along the corridor
        bm = bmesh.new()
        add_box(bm, -0.25, 0.25, N["y0"], N["y1"], -0.9, 0.9)
        o = mesh_obj(f"nfc_gable{side}", bm, lime)
        o.location = ((N["x0"] + N["x1"]) / 2 + side * 0.55, 0, N["z1"] + 0.45)
        o.rotation_euler = (0, math.radians(-side * 55), 0)
    point("endoscope", ((N["x0"] + N["x1"]) / 2 + 0.3, N["y1"] - 0.3, N["z1"] - 0.3), 70, (0.82, 0.9, 1.0), 0.02)
    dust(((N["x0"] + N["x1"]) / 2, (N["y0"] + N["y1"]) / 2, N["z0"] + 1.5), (1.0, 4.5, 2.0), 0.05)
    deb = pbr("debris", "large_sandstone_blocks", 1.5, tint=(1.0, 0.80, 0.56), tint_mix=0.6, bright=1.2)
    for i in range(14):                                                      # loose stones on the corridor floor
        o = rock(f"deb{i}", (random.uniform(N["x0"] + 0.2, N["x1"] - 0.2), random.uniform(N["y0"] + 0.3, N["y1"] - 1.5)),
                 random.uniform(0.06, 0.22), deb, flat=0.5)
        o.location.z += N["z0"]
    camera(((N["x0"] + N["x1"]) / 2 - 0.2, N["y1"] - 0.2, N["z0"] + 1.3), ((N["x0"] + N["x1"]) / 2, N["y0"], N["z0"] + 1.0),
           14, fstop=6.0, focus=((N["x0"] + N["x1"]) / 2, N["y0"] + 3, N["z0"] + 1))


def shot_muons():
    """Row 7: high above Giza: muon streaks (zenith angle ~ cos^2) raining through the X-ray pyramid."""
    shot_xray(camera_override=((390, 300, 150), (0, 10, 75), 30))
    rng = np.random.default_rng(3)
    streak = emission("muon", (0.55, 0.9, 1.0), 6.0)
    n = 0
    while n < 260:
        th = math.acos(rng.uniform(0, 1) ** (1 / 3))          # dN/dcos(th) ~ cos^2(th)  ->  cos(th) = U^(1/3)
        ph = rng.uniform(0, 2 * math.pi)
        dvec = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), -math.cos(th)))
        hit = Vector((rng.uniform(-160, 160), rng.uniform(-160, 160), 0))
        # where along its path is this streak right now (a 35 m dash somewhere between z=420 and the ground)
        s_end = rng.uniform(0, 1) ** 0.6 * (420 / math.cos(th))
        p1 = hit - dvec * s_end
        p0 = p1 - dvec * 35
        if p0.z > 450:
            continue
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=35, location=(p0 + p1) / 2, vertices=6)
        o = bpy.context.object
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (p1 - p0).to_track_quat("Z", "Y")
        o.data.materials.append(streak)
        n += 1
    det = emission("detector", (0.6, 1.0, 0.95), 20.0)
    Q = G.QUEENS
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.6, location=((Q["x0"] + Q["x1"]) / 2, (Q["y0"] + Q["y1"]) / 2, Q["z0"] + 1))
    bpy.context.object.data.materials.append(det)


def shot_gallery():
    """Row 4: inside the Grand Gallery, low at its foot, looking up its 47 m length (start of a crane rise)."""
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.45
    start = Vector(G.GALLERY_START)
    axis = bpy.data.objects.new("GalleryAxis", None)          # texture space aligned with the slope
    axis.location = start
    axis.rotation_euler = (math.radians(-G.ASC_ANGLE), 0, 0)
    sc.collection.objects.link(axis)
    lime = pbr("tura_limestone", "large_sandstone_blocks", 5.5, tint=(1.0, 0.90, 0.74), tint_mix=0.6, bright=1.45,
               coord_obj=axis, rough_add=-0.1)
    gallery_mesh(lime, start, G.GALLERY_LEN)
    # close the bottom behind the camera and put the top doorway (great step) at the far end
    a = math.radians(G.ASC_ANGLE)
    d = Vector((0, -math.cos(a), math.sin(a)))
    top = start + d * G.GALLERY_LEN
    bm = bmesh.new()
    add_box(bm, start.x - 1.2, start.x + 1.2, top.y - 3.0, top.y, top.z - 0.2, top.z + 0.9)    # the great step
    mesh_obj("great_step", bm, lime)
    bm = bmesh.new()
    add_box(bm, start.x - 1.2, start.x + 1.2, top.y - 3.2, top.y - 3.0, top.z + 0.9, top.z + 9)  # end wall
    mesh_obj("end_wall", bm, lime)
    door = emission("door_glow", (1.0, 0.62, 0.32), 14.0)
    # the 27 pairs of slots cut into the top of the side ramps (real detail), dark recesses
    slot = emission("slot", (0.0, 0.0, 0.0), 0.0)
    for k in range(27):
        s = 1.2 + k * (G.GALLERY_LEN - 2.4) / 26
        p = start + d * s
        for side in (-1, 1):
            bm = bmesh.new()
            xc = p.x + side * (G.GALLERY_W_FLOOR / 2 - G.GALLERY_RAMP_W / 2)
            sloped_box(bm, (xc, p.y, p.z + G.GALLERY_RAMP_H + 0.003), 0.56, G.ASC_ANGLE, 0.34, 0.002)   # lies on the sloped ramp
            mesh_obj(f"slot{k}{side}", bm, slot)
    # a person for scale (stylised silhouette), a third of the way up, against the light
    ppl = bpy.data.materials.new("people")
    ppl.use_nodes = True
    ppl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1)
    ph = start + d * 9.0
    human("person", (ph.x + 0.05, ph.y, ph.z + 0.02), ppl, height=1.75, facing=0.0)
    bm = bmesh.new()
    add_box(bm, start.x - 0.52, start.x + 0.52, top.y - 3.05, top.y - 2.99, top.z + 0.9, top.z + 2.0)
    mesh_obj("doorway", bm, door)
    # warm "torch" lights along both ramps (stylised; the real gallery has modern strip lights)
    for s in np.arange(2.0, G.GALLERY_LEN, 6.0):
        p = start + d * s
        for side in (-1, 1):
            L = bpy.data.lights.new(f"torch{s}{side}", "POINT")
            L.energy = 55
            L.color = (1.0, 0.58, 0.28)
            L.shadow_soft_size = 0.15
            o = bpy.data.objects.new(L.name, L)
            o.location = (p.x + side * 0.72, p.y, p.z + G.GALLERY_RAMP_H + 0.25)
            sc.collection.objects.link(o)
        up = bpy.data.lights.new(f"up{s}", "POINT")          # soft warm bounce to reveal the corbelled roof
        up.energy = 30
        up.color = (1.0, 0.7, 0.45)
        up.shadow_soft_size = 0.8
        uo = bpy.data.objects.new(up.name, up)
        uo.location = (p.x, p.y, p.z + 5.5)
        sc.collection.objects.link(uo)
    # dust in the air (volumetric), very thin
    sc.eevee.volumetric_tile_size = "4"
    world = bpy.data.worlds.new("Dark")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    vol = bpy.data.materials.new("dust")
    vol.use_nodes = True
    vn = vol.node_tree
    vn.nodes.remove(vn.nodes["Principled BSDF"])
    pv = vn.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = 0.035
    pv.inputs["Anisotropy"].default_value = 0.4
    vn.links.new(pv.outputs[0], vn.nodes["Material Output"].inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(location=(start + d * (G.GALLERY_LEN / 2)) + Vector((0, 0, 4)))
    cube = bpy.context.object
    cube.scale = (1.2, G.GALLERY_LEN * 0.5, 16)
    cube.data.materials.append(vol)
    cam_loc = start + d * 0.6 + Vector((0, 0, 1.25))
    tgt = start + d * 30 + Vector((0, 0, 5.2))
    camera(cam_loc, tgt, 14, fstop=4.0, focus=start + d * 12 + Vector((0, 0, 3)))


def shot_xray(camera_override=None):
    """Row 9: the X-ray pyramid, every known room glowing gold, the Big Void glowing magenta above the gallery."""
    sc.view_settings.view_transform = "Standard"            # art direction: self-luminous scene
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.3
    world = bpy.data.worlds.new("Night")
    sc.world = world
    world.use_nodes = True
    wn = world.node_tree
    wbg = wn.nodes["Background"]
    wtc = wn.nodes.new("ShaderNodeTexCoord")
    wsep = wn.nodes.new("ShaderNodeSeparateXYZ")
    wn.links.new(wtc.outputs["Generated"], wsep.inputs["Vector"])
    wramp = wn.nodes.new("ShaderNodeValToRGB")                # dark vignette-like gradient (navy up, near black down)
    wramp.color_ramp.elements[0].position = 0.25
    wramp.color_ramp.elements[0].color = (0.001, 0.002, 0.006, 1)
    wramp.color_ramp.elements[1].position = 0.75
    wramp.color_ramp.elements[1].color = (0.006, 0.014, 0.035, 1)
    mapz = wn.nodes.new("ShaderNodeMapRange")
    mapz.inputs["From Min"].default_value = -1
    mapz.inputs["From Max"].default_value = 1
    wn.links.new(wsep.outputs["Z"], mapz.inputs["Value"])
    wn.links.new(mapz.outputs["Result"], wramp.inputs["Fac"])
    wn.links.new(wramp.outputs["Color"], wbg.inputs["Color"])
    # translucent shell: faint faces + bright edges + course lines every ~10 m
    shell_m = emission("shell", (0.15, 0.40, 1.0), 0.10, alpha=0.30, rim=0.9)
    edge_m = emission("edges", (0.20, 0.55, 1.0), 0.8)
    line_m = emission("courses", (0.15, 0.45, 1.0), 0.25)
    H, W = G.HEIGHT, G.HALF
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((-W, -W, 0), (W, -W, 0), (W, W, 0), (-W, W, 0), (0, 0, H))]
    for f in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)):
        bm.faces.new([vs[i] for i in f])
    shell = mesh_obj("Shell", bm, shell_m)
    shell.visible_shadow = False
    def tube(p0, p1, r, mat, name):
        p0, p1 = Vector(p0), Vector(p1)
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(p1 - p0).length, location=(p0 + p1) / 2, vertices=8)
        o = bpy.context.object
        o.name = name
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (p1 - p0).to_track_quat("Z", "Y")
        o.data.materials.append(mat)
        return o
    for a_, b_ in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 4), (2, 4), (3, 4)):
        tube(vs[a_].co if False else [(-W, -W, 0), (W, -W, 0), (W, W, 0), (-W, W, 0), (0, 0, H)][a_],
             [(-W, -W, 0), (W, -W, 0), (W, W, 0), (-W, W, 0), (0, 0, H)][b_], 0.35, edge_m, "edge")
    for z in np.arange(20, H - 5, 20.0):
        w = G.half_width(z)
        for c0, c1 in (((-w, -w), (w, -w)), ((w, -w), (w, w)), ((w, w), (-w, w)), ((-w, w), (-w, -w))):
            tube((*c0, z), (*c1, z), 0.10, line_m, "course")
    # known spaces: gold
    gold = emission("known", (1.0, 0.38, 0.04), 1.5, rim=0.8)
    bm = bmesh.new()
    sloped_box(bm, G.ENTRANCE, 45, -G.DESC_ANGLE, 1.05, 1.2)                 # descending passage (upper part)
    sloped_box(bm, G.ASC_JUNCTION, G.ASC_LEN, G.ASC_ANGLE, 1.05, 1.2)
    sloped_box(bm, G.GALLERY_START, G.GALLERY_LEN, G.ASC_ANGLE, G.GALLERY_W_FLOOR, G.GALLERY_HEIGHT)
    for b in [G.KINGS, G.QUEENS, G.QUEENS_PASSAGE] + G.RELIEVING:
        add_box(bm, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b.get("apex", b["z1"]))
    mesh_obj("Known", bm, gold)
    # the discoveries: magenta (Big Void, approximate) and cyan-white (North Face Corridor)
    b = G.BIG_VOID
    # shape is approximate: a glowing, softly varying volume (not a hard box) + a faint dashed-looking outline
    vm = bpy.data.materials.new("void_volume")
    vm.use_nodes = True
    vn = vm.node_tree
    vn.nodes.remove(vn.nodes["Principled BSDF"])
    pv = vn.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = 0.0
    pv.inputs["Emission Color"].default_value = (1.0, 0.04, 0.42, 1)
    nz = vn.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.35
    nz.inputs["Detail"].default_value = 4
    mr = vn.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.35
    mr.inputs["From Max"].default_value = 0.7
    mr.inputs["To Min"].default_value = 0.15
    mr.inputs["To Max"].default_value = 1.3
    vn.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    vn.links.new(mr.outputs["Result"], pv.inputs["Emission Strength"])
    vn.links.new(pv.outputs[0], vn.nodes["Material Output"].inputs["Volume"])
    bm = bmesh.new()
    add_box(bm, b["x0"] - 0.6, b["x1"] + 0.6, b["y0"] - 1.5, b["y1"] + 1.5, b["z0"] - 0.8, b["z1"] + 0.8)
    mesh_obj("BigVoid", bm, vm)
    outline = emission("void_outline", (1.0, 0.15, 0.55), 0.9)
    bm = bmesh.new()
    add_box(bm, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
    vo = mesh_obj("BigVoidOutline", bm, outline)
    wf = vo.modifiers.new("wire", "WIREFRAME")
    wf.thickness = 0.12
    sc.eevee.volumetric_tile_size = "2"
    sc.eevee.volumetric_samples = 96
    nfc_m = emission("nfc", (0.2, 0.95, 0.85), 2.5)
    b = G.NFC
    bm = bmesh.new()
    add_box(bm, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
    mesh_obj("NFC", bm, nfc_m)
    glare(threshold=0.6, size=9, mix=0.0)
    if camera_override:
        loc, tgt, lens = camera_override
        camera(loc, tgt, lens, clip=(1, 8000))
        return
    # cross-section view from the east (slightly north and above): true slopes, the void above the gallery
    tgt = (G.PASSAGE_X, 14, 53)
    camera((96, 30, 64), tgt, 30)


if not AS_MODULE:
    {"hook": shot_hook, "entrance": shot_entrance, "ascending": shot_ascending, "gallery": shot_gallery,
     "kings": shot_kings, "xray": shot_xray, "muons": shot_muons, "nfc": shot_nfc, "ending": shot_ending}[SHOT]()
    bpy.ops.wm.save_as_mainfile(filepath=OUT.rsplit(".", 1)[0] + ".blend")
    bpy.ops.render.render(write_still=True)
    print("wrote", OUT)
