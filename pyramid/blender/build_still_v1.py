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

argv = sys.argv[sys.argv.index("--") + 1:]
SHOT, OUT = argv[0], os.path.abspath(argv[1])
SAMPLES = int(argv[2]) if len(argv) > 2 else 64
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
        n.image = bpy.data.images.load(os.path.join(PH, tex, f"{tex}_{kind}_2k.jpg"))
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


def course_heights(total):
    """~203 courses, thick at the bottom (~1.4 m) and thin near the top (~0.55 m), with irregularity."""
    hs, z = [], 0.0
    while z < total:
        h = (1.42 - 0.85 * z / total) * random.uniform(0.85, 1.15)
        h = min(h, total - z)
        hs.append(h)
        z += h
    return hs


def stepped_pyramid(mat, height=G.HEIGHT_TODAY, cx=0.0, cy=0.0, half=G.HALF, full_h=G.HEIGHT, inset=1.2):
    """Today's core: stepped courses (casing gone), top courses missing."""
    bm = bmesh.new()
    shade = bm.faces.layers.float.new("shade")
    z = 0.0
    for h in course_heights(height):
        w = half * (1 - (z + h) / full_h) - inset
        n0 = len(bm.faces)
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


# ------------------------------------------------------------------ shots
def shot_hook():
    """Row 1: blue hour, low over the plateau north of the pyramid, first frame of a fast push-in."""
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = -0.2
    stone = pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.78, 0.52), tint_mix=0.6, bright=1.3)
    stepped_pyramid(stone)
    # Khafre in the background (approximate position SW, base 215 m, height 136 m today, casing cap kept)
    stepped_pyramid(stone, height=136.4, cx=-260, cy=-420, half=107.7, full_h=143.5, inset=0.6)
    # entrance area: chevron gables above the entrance on the north face
    ent = Vector(G.ENTRANCE)
    ch = pbr("chevron", "large_sandstone_blocks", 4.0, tint=(1.0, 0.86, 0.62), tint_mix=0.5, bright=1.35)
    for k, (zoff, size) in enumerate(((3.2, 2.0), (5.0, 2.6))):
        for side in (-1, 1):
            bm = bmesh.new()
            add_box(bm, -0.45, 0.45, -1.2, 1.2, -size, size)
            o = mesh_obj(f"chevron{k}{side}", bm, ch)
            o.location = (ent.x + side * size * 0.48, G.north_face_y(ent.z + zoff) - 2.0, ent.z + zoff)
            o.rotation_euler = (0, math.radians(side * 50), 0)
    # dark opening of the descending passage
    dark = emission("dark", (0.0, 0.0, 0.0), 0.0)
    bm = bmesh.new()
    sloped_box(bm, (ent.x, ent.y + 1.5, ent.z), 25, -G.DESC_ANGLE, 1.05, 1.2)
    mesh_obj("descending", bm, dark)
    # plateau
    sand = pbr("plateau", "sandy_gravel", 2.1, tint=(1.0, 0.84, 0.62), tint_mix=0.5, bright=1.1)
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
    # light: the dusk sky behind-right (WSW glow = backlight / rim on the NW edge) + a faint moon-ish key
    SUN_AZ, SUN_EL = 115.0, 9.0                         # winter sunrise at Giza (ESE), low and golden
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 4.5
    sun.angle = math.radians(0.6)
    sun.color = (1.0, 0.66, 0.38)
    so = bpy.data.objects.new("Sun", sun)
    # a SUN lamp shines along its local -Z: point it from (az, el) towards the scene
    d = Vector((math.sin(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)),
                math.cos(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)), math.sin(math.radians(SUN_EL))))
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    sc.collection.objects.link(so)
    # diagonal view from the NE, looking SW (az ~229): the winter sunset sun (az 245) sits just past the west edge
    cam = camera((156, 136, 1.4), (10, 5, 56), 24, fstop=5.6, focus=(115, 100, 20))
    # real-sky: Hipparcos stars in Giza's sky (Orion near the meridian), faint at blue hour
    import blender_sky as bs
    bs.set_scene(sc, cam)
    bs.build_sky(R=giza_sky_matrix(lst_hours=5.3), radius=4000, milky=0.0, size_k=0.6)
    hdri_world(strength=0.8, sun_azimuth_deg=115)          # build_sky replaced the world: HDRI sun aligned with the key
    glare(threshold=1.5, size=9, mix=-0.6)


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
    door = emission("door_glow", (1.0, 0.62, 0.32), 6.0)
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


def shot_xray():
    """Row 9: the X-ray pyramid, every known room glowing gold, the Big Void glowing magenta above the gallery."""
    sc.view_settings.view_transform = "Standard"            # art direction: self-luminous scene
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.3
    world = bpy.data.worlds.new("Night")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.007, 0.018, 1)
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
    void_m = emission("void", (1.0, 0.03, 0.40), 2.6, rim=0.7)
    b = G.BIG_VOID
    bm = bmesh.new()
    add_box(bm, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
    mesh_obj("BigVoid", bm, void_m)
    nfc_m = emission("nfc", (0.2, 0.95, 0.85), 2.5)
    b = G.NFC
    bm = bmesh.new()
    add_box(bm, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
    mesh_obj("NFC", bm, nfc_m)
    glare(threshold=0.9, size=8, mix=-0.2)
    # cross-section view from the east (slightly north and above): true slopes, the void above the gallery
    tgt = (G.PASSAGE_X, 14, 53)
    camera((96, 30, 64), tgt, 30)


{"hook": shot_hook, "gallery": shot_gallery, "xray": shot_xray}[SHOT]()
bpy.ops.wm.save_as_mainfile(filepath=OUT.rsplit(".", 1)[0] + ".blend")
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
