"""Voyager 1 reel: shot builders (Eevee). One shot per run.

  blender -b --factory-startup -P blender/build_voyager.py -- --shot A --stills 0,2 [--samples 48]

Assets (see assets/LICENSES.md):
- Sky: 115k real Hipparcos stars (ICRS -> ecliptic), colour from B-V through a blackbody, with a Milky Way band
  computed in galactic coordinates.
- Planets: Solar System Scope textures. Probe: NASA's official Voyager model.
- PolyHaven metals, desert ground and dusk HDRI: assets/polyhaven_library.blend, made with the polyhaven-* skills.
Shot timing (seconds) is local to each shot; the edit assembles shots later.
"""
import bpy, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
A = lambda *p: os.path.join(ROOT, 'assets', *p)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
SHOT = arg('--shot', 'A')
FPS = 30
OUT = os.path.join(ROOT, 'out', f'shot_{SHOT}')
os.makedirs(OUT, exist_ok=True)

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS

def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); return m, nt

def emission_mat(name, color, strength):
    m, nt = node_mat(name)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
    return m

# ============================================================== camera + render
cam_data = bpy.data.cameras.new('Camera'); cam_data.clip_start = 0.5; cam_data.clip_end = 1e6
cam = bpy.data.objects.new('Camera', cam_data); scene.collection.objects.link(cam); scene.camera = cam
look = bpy.data.objects.new('Look', None); scene.collection.objects.link(look)
tt = cam.constraints.new('TRACK_TO'); tt.target = look; tt.track_axis = 'TRACK_NEGATIVE_Z'; tt.up_axis = 'UP_Y'

r = scene.render
r.engine = 'BLENDER_EEVEE_NEXT'
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
scene.eevee.taa_render_samples = int(arg('--samples', 48))
scene.eevee.use_raytracing = True
scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Punchy'
scene.use_nodes = True
ct = scene.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers'); comp = ct.nodes.new('CompositorNodeComposite')
glare = ct.nodes.new('CompositorNodeGlare'); glare.glare_type = 'FOG_GLOW'
for k_, v_ in (('threshold', 1.0), ('size', 8), ('quality', 'HIGH'), ('mix', -0.55)):
    try: setattr(glare, k_, v_)
    except (AttributeError, TypeError): pass
ct.links.new(rl.outputs['Image'], glare.inputs['Image']); ct.links.new(glare.outputs['Image'], comp.inputs['Image'])

# ============================================================== real sky
EPS = math.radians(23.4393)
def eq_to_ecl(v):
    x, y, z = v[..., 0], v[..., 1], v[..., 2]
    return np.stack([x, math.cos(EPS) * y + math.sin(EPS) * z, -math.sin(EPS) * y + math.cos(EPS) * z], -1)
def sph(lon, lat):
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)

def build_sky(radius=4e5, milky=0.35):  # radius < clip_end
    rows = []
    for line in open(A('hipparcos.tsv')):
        p = line.rstrip('\n').split('\t')
        if len(p) < 5 or not p[0].strip().isdigit():
            continue
        try:
            rows.append((float(p[1]), float(p[2]), float(p[3]), float(p[4]) if p[4].strip() else 0.6))
        except ValueError:
            continue
    d = np.array(rows)
    v = eq_to_ecl(sph(np.radians(d[:, 0]), np.radians(d[:, 1]))) * radius
    V, BV = d[:, 2], np.clip(d[:, 3], -0.4, 2.0)
    temp = 4600 * (1 / (0.92 * BV + 1.7) + 1 / (0.92 * BV + 0.62))      # Ballesteros (2012)
    size = radius * 0.00042 * np.clip(10 ** (-0.11 * (V - 4)), 0.35, 3.2)
    bright = np.clip(10 ** (-0.32 * (V - 6.5)), 0.08, 60)
    me = bpy.data.meshes.new('SkyPoints'); me.vertices.add(len(v))
    me.vertices.foreach_set('co', v.astype(np.float32).ravel())
    for name, data in (('size', size), ('temp', temp), ('bright', bright)):
        a = me.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', data.astype(np.float32))
    sky = bpy.data.objects.new('Sky', me); scene.collection.objects.link(sky)
    m, nt = node_mat('StarMat')
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_type = 'INSTANCER'; at.attribute_name = 'temp'
    ab = nt.nodes.new('ShaderNodeAttribute'); ab.attribute_type = 'INSTANCER'; ab.attribute_name = 'bright'
    bb = nt.nodes.new('ShaderNodeBlackbody'); nt.links.new(at.outputs['Fac'], bb.inputs['Temperature'])
    e = nt.nodes.new('ShaderNodeEmission'); nt.links.new(bb.outputs[0], e.inputs['Color']); nt.links.new(ab.outputs['Fac'], e.inputs['Strength'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
    gn = bpy.data.node_groups.new('SkyInst', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = gn.nodes.new('NodeGroupInput'), gn.nodes.new('NodeGroupOutput')
    ico = gn.nodes.new('GeometryNodeMeshIcoSphere'); ico.inputs['Radius'].default_value = 1; ico.inputs['Subdivisions'].default_value = 1
    sm = gn.nodes.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = m
    na = gn.nodes.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'size'
    ins = gn.nodes.new('GeometryNodeInstanceOnPoints')
    gn.links.new(gi.outputs[0], ins.inputs['Points']); gn.links.new(ico.outputs['Mesh'], sm.inputs['Geometry'])
    gn.links.new(sm.outputs['Geometry'], ins.inputs['Instance']); gn.links.new(na.outputs['Attribute'], ins.inputs['Scale'])
    gn.links.new(ins.outputs['Instances'], go.inputs[0])
    sky.modifiers.new('Sky', 'NODES').node_group = gn
    c = sky.constraints.new('COPY_LOCATION'); c.target = cam          # infinitely far: follows the camera
    # world: black space + Milky Way band in galactic coordinates
    world = bpy.data.worlds.new('Space'); scene.world = world; world.use_nodes = True
    wn, wl = world.node_tree.nodes, world.node_tree.links; wn.clear()
    gc = sph(np.radians(266.84), np.radians(-5.54)); gnp = sph(np.radians(180.02), np.radians(29.81))   # galactic centre / north pole (ecliptic)
    tc = wn.new('ShaderNodeTexCoord')
    dot_n = wn.new('ShaderNodeVectorMath'); dot_n.operation = 'DOT_PRODUCT'; dot_n.inputs[1].default_value = tuple(gnp)
    wl.new(tc.outputs['Generated'] if False else tc.outputs['Normal'], dot_n.inputs[0])
    dot_c = wn.new('ShaderNodeVectorMath'); dot_c.operation = 'DOT_PRODUCT'; dot_c.inputs[1].default_value = tuple(gc)
    wl.new(tc.outputs['Normal'], dot_c.inputs[0])
    def math_(op, a, b):
        n = wn.new('ShaderNodeMath'); n.operation = op
        for s_, v_ in ((0, a), (1, b)):
            if isinstance(v_, (int, float)): n.inputs[s_].default_value = v_
            else: wl.new(v_, n.inputs[s_])
        return n.outputs[0]
    band = math_('EXPONENT', math_('MULTIPLY', math_('ABSOLUTE', dot_n.outputs['Value'], 0), -9.0), 0)
    core = math_('ADD', math_('MULTIPLY', math_('MAXIMUM', dot_c.outputs['Value'], 0.0), 1.6), 0.35)
    noise = wn.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 3.0; noise.inputs['Detail'].default_value = 10
    wl.new(tc.outputs['Normal'], noise.inputs['Vector'])
    dust = math_('POWER', noise.outputs['Fac'], 2.2)
    glow = math_('MULTIPLY', math_('MULTIPLY', math_('MULTIPLY', band, core), dust), milky)
    bg = wn.new('ShaderNodeBackground'); bg.inputs['Color'].default_value = (*srgb('#cfd8ff'), 1)
    wl.new(glow, bg.inputs['Strength'])
    out = wn.new('ShaderNodeOutputWorld'); wl.new(bg.outputs[0], out.inputs['Surface'])
    return sky

# ============================================================== Voyager model (NASA) + PolyHaven metals
def load_polyhaven(kind, names):
    with bpy.data.libraries.load(A('polyhaven_library.blend'), link=False) as (src, dst):
        setattr(dst, kind, [n for n in getattr(src, kind) if n in names])
    return {x.name: x for x in getattr(bpy.data, kind) if x.name in names}

def build_voyager(loc=(0, 0, 0)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=A('Voyager_NASA.glb'))
    parts = [o for o in bpy.data.objects if o not in before]
    rig = bpy.data.objects.new('Voyager', None); scene.collection.objects.link(rig)
    for o in parts:
        if o.name.split('.')[0] in ('Cube', '_root') and o.type == 'MESH':
            o.hide_render = True; o.hide_viewport = True     # helper meshes in NASA's file
        if o.parent is None:
            o.parent = rig
    rig.location = loc
    mats = load_polyhaven('materials', {'metal_plate_material_ProbeMetal'})
    metal = mats.get('metal_plate_material_ProbeMetal')
    for o in parts:
        if o.type != 'MESH':
            continue
        for slot in o.material_slots:
            m = slot.material
            if m is None or not m.use_nodes:
                continue
            p = m.node_tree.nodes.get('Principled BSDF')
            if p is None:
                continue
            col = p.inputs['Base Color'].default_value
            lum = 0.3 * col[0] + 0.6 * col[1] + 0.1 * col[2]
            if metal and lum < 0.6 and not p.inputs['Base Color'].is_linked:
                slot.material = metal                     # bare structure -> PolyHaven metal plate
            else:
                p.inputs['Roughness'].default_value = min(p.inputs['Roughness'].default_value, 0.45)
    return rig

def add_sun(direction, strength=4.0, disc_dist=None, disc_size=1.0):
    ld = bpy.data.lights.new('Sun', 'SUN'); ld.energy = strength; ld.angle = math.radians(0.6)
    so = bpy.data.objects.new('Sun', ld); scene.collection.objects.link(so)
    so.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler()
    if disc_dist:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=disc_size, location=Vector(direction).normalized() * disc_dist)
        d = bpy.context.active_object; d.name = 'SunDisc'
        d.data.materials.append(emission_mat('SunGlow', srgb('#fff4e0'), 400))
        d.visible_shadow = False
    return so

def planet(name, tex, radius, loc, rings=None, tilt=0.0, spin=0.0, rim='#ffe3c0', rim_k=0.6):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=256, ring_count=128, location=loc)
    p = bpy.context.active_object; p.name = name
    bpy.ops.object.shade_smooth()
    m, nt = node_mat(name + 'Mat')
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(A(tex))
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.inputs['Roughness'].default_value = 0.9
    nt.links.new(img.outputs['Color'], bs.inputs['Base Color'])
    # thin atmosphere rim
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.12
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*srgb(rim), 1)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = rim_k
    nt.links.new(lw.outputs['Fresnel'], mul.inputs[0]); nt.links.new(mul.outputs[0], em.inputs['Strength'])
    add = nt.nodes.new('ShaderNodeAddShader'); nt.links.new(bs.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(add.outputs[0], o.inputs['Surface'])
    p.data.materials.append(m)
    p.rotation_euler = (math.radians(tilt), 0, spin)          # poles along Z, bands horizontal
    return p

# ============================================================== DSN 70 m antenna (original model, real proportions)
def build_dsn(loc=(0, 0, 0), elevation=38.0, azimuth=20.0):
    root = bpy.data.objects.new('DSN', None); scene.collection.objects.link(root); root.location = loc
    paint = bpy.data.materials.new('DSNPaint'); paint.use_nodes = True
    pb = paint.node_tree.nodes['Principled BSDF']; pb.inputs['Base Color'].default_value = (*srgb('#e9e7e1'), 1); pb.inputs['Roughness'].default_value = 0.42
    steel = bpy.data.materials.new('DSNSteel'); steel.use_nodes = True
    sb = steel.node_tree.nodes['Principled BSDF']; sb.inputs['Base Color'].default_value = (*srgb('#bfc3c7'), 1); sb.inputs['Metallic'].default_value = 0.6; sb.inputs['Roughness'].default_value = 0.4
    def obj(o, m, parent):
        o.data.materials.append(m); o.parent = parent; return o
    # pedestal + alidade
    bpy.ops.mesh.primitive_cylinder_add(radius=12, depth=8, location=(0, 0, 4)); obj(bpy.context.active_object, paint, root)
    yaw = bpy.data.objects.new('Azimuth', None); scene.collection.objects.link(yaw); yaw.parent = root
    yaw.location = (0, 0, 8); yaw.rotation_euler = (0, 0, math.radians(azimuth))
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(sx * 11, 0, 14), scale=(3, 14, 28)); obj(bpy.context.active_object, steel, yaw)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2), scale=(26, 18, 4)); obj(bpy.context.active_object, steel, yaw)
    pitch = bpy.data.objects.new('Elevation', None); scene.collection.objects.link(pitch); pitch.parent = yaw
    pitch.location = (0, 0, 28); pitch.rotation_euler = (math.radians(90 - elevation), 0, 0)
    # 70 m paraboloid, f/D ~ 0.31
    R, f = 35.0, 21.7
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=1, fill_type='NOTHING')
    dish = bpy.context.active_object
    import bmesh
    bm = bmesh.new()
    rings, segs = 40, 128
    verts = []
    for i in range(rings + 1):
        rr = R * i / rings
        row = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), rr * rr / (4 * f))))
        verts.append(row)
    for i in range(rings):
        for j in range(segs):
            bm.faces.new((verts[i][j], verts[i][(j + 1) % segs], verts[i + 1][(j + 1) % segs], verts[i + 1][j]))
    bm.to_mesh(dish.data); bm.free()
    dish.name = 'Dish'
    sol = dish.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = 0.5
    bpy.ops.object.shade_smooth()
    obj(dish, paint, pitch)
    # quadripod + subreflector
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p0 = Vector((R * 0.72 * math.cos(a), R * 0.72 * math.sin(a), (R * 0.72) ** 2 / (4 * f)))
        p1 = Vector((0, 0, f * 0.92))
        mid = (p0 + p1) / 2; dvec = p1 - p0
        bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=dvec.length, location=mid)
        leg = bpy.context.active_object; leg.rotation_euler = dvec.to_track_quat('Z', 'Y').to_euler()
        obj(leg, steel, pitch)
    bpy.ops.mesh.primitive_cylinder_add(radius=4.2, depth=1.2, location=(0, 0, f * 0.92)); obj(bpy.context.active_object, paint, pitch)
    bpy.ops.mesh.primitive_cone_add(radius1=2.2, radius2=1.2, depth=5, location=(0, 0, 3)); obj(bpy.context.active_object, paint, pitch)
    # back-up structure: 32 radial ribs following the paraboloid, 4 hoops, a hub and the elevation wheel
    def beam(p0, p1, r_, m_):
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=r_, depth=d.length, location=(p0 + p1) / 2)
        b = bpy.context.active_object; b.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); return obj(b, m_, pitch)
    zb = lambda rr: rr * rr / (4 * f) - 0.6 - 3.2 * (1 - rr / R)        # rib depth behind the surface
    for k in range(32):
        a_ = 2 * math.pi * k / 32
        pts = [Vector((rr * math.cos(a_), rr * math.sin(a_), zb(rr))) for rr in (4, 14, 25, R - 0.3)]
        for q0, q1 in zip(pts, pts[1:]):
            beam(q0, q1, 0.28, steel)
        beam(pts[-1], Vector((pts[-1].x, pts[-1].y, (R - 0.3) ** 2 / (4 * f))), 0.2, steel)
    for rr in (8, 16, 25, R - 0.5):
        n_ = 64
        for k in range(n_):
            a0, a1 = 2 * math.pi * k / n_, 2 * math.pi * (k + 1) / n_
            beam((rr * math.cos(a0), rr * math.sin(a0), zb(rr)), (rr * math.cos(a1), rr * math.sin(a1), zb(rr)), 0.22, steel)
    bpy.ops.mesh.primitive_cylinder_add(radius=6, depth=7, location=(0, 0, -4)); obj(bpy.context.active_object, steel, pitch)
    return root

# ============================================================== shots
def cam_set(pos, target, lens, fstop=None, focus=None):
    cam.location = pos; look.location = target; cam_data.lens = lens
    cam_data.dof.use_dof = fstop is not None
    if fstop:
        cam_data.dof.aperture_fstop = fstop
        cam_data.dof.focus_distance = focus or (Vector(pos) - Vector(target)).length

def ease(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)

SHOTS = {}

def shot_A():
    """Hook: slow push in on Voyager drifting in the dark, the Sun a bright star behind it (slow-zoom recipe)."""
    build_sky()
    v = build_voyager()
    sun_dir = Vector((-0.35, 1.0, 0.18))
    add_sun(sun_dir, strength=9.0, disc_dist=3e4, disc_size=40)
    for name, loc, e, col in (('Rim', (16, 12, 9), 9000, (0.6, 0.75, 1.0)), ('Fill', (-18, -16, 2), 2500, (1.0, 0.92, 0.85))):
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = e; ld.size = 10; ld.color = col
        lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo); lo.location = loc
        lo.constraints.new('TRACK_TO').target = v
    def anim(t):
        u = ease(t / 4.0)
        cam_set(tuple(Vector((-17, -9, 6.5)).lerp(Vector((-9.5, -5.5, 3.6)), u)), (0.4, -1.6, 1.6), 38 + 8 * u, fstop=3.5)
        v.rotation_euler = (0, 0, math.radians(8 * t))
    return anim, 4.0
SHOTS['A'] = shot_A

def shot_B():
    """Jupiter flyby: the planet fills the frame and rushes past, with the probe in the foreground (dolly-rotate recipe)."""
    build_sky(milky=0.15)
    RJ = 7000.0
    jup = planet('Jupiter', '8k_jupiter.jpg', RJ, (-4000, 32000, -5000), tilt=3.1)
    v = build_voyager((0, 0, 0))
    add_sun(Vector((-0.8, -0.45, 0.3)), strength=6.0)
    for o in v.children_recursive:
        o.visible_shadow = False        # its parallel-light shadow would show as a dot on Jupiter
    def anim(t):
        u = ease(t / 8.0)
        v.rotation_euler = (0, 0, math.radians(-25 + 10 * u))
        jup.rotation_euler[2] = math.radians(20 * t)
        # dolly-rotate recipe: behind the probe, pushing forward while orbiting a little; Jupiter looms beyond
        cp = Vector((-5 + 7 * u, -27 + 9 * u, 5.5 - 2.5 * u))
        cam_set(tuple(cp), (-300 + 400 * u, 9000, -1700), 30, fstop=8.0, focus=(cp - Vector((0, -1.5, 1.5))).length)
    return anim, 8.0
SHOTS['B'] = shot_B

def shot_C():
    """Goldstone at dusk: a 70 m Deep Space Network dish slews and locks on (PolyHaven HDRI + ground via the skills)."""
    worlds = load_polyhaven('worlds', {'PolyHaven belfast_sunset_puresky'})
    scene.world = worlds['PolyHaven belfast_sunset_puresky']
    mats = load_polyhaven('materials', {'dry_ground_rocks'})
    bpy.ops.mesh.primitive_plane_add(size=800)
    g = bpy.context.active_object; g.name = 'Ground'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.smart_project(); bpy.ops.object.mode_set(mode='OBJECT')
    for poly in g.data.uv_layers.active.data:
        poly.uv = poly.uv * 60
    g.data.materials.append(mats['dry_ground_rocks'])
    dsn = build_dsn(elevation=35)
    az = bpy.data.objects['Azimuth']; el = bpy.data.objects['Elevation']
    bgn = scene.world.node_tree.nodes.get('Background')
    if bgn: bgn.inputs['Strength'].default_value = 1.2
    for n in scene.world.node_tree.nodes:                    # turn the HDRI so its sun sits behind the dish
        if n.type == 'MAPPING': n.inputs['Rotation'].default_value[2] = math.radians(float(arg('--hdri-rot', 140)))
    sun = add_sun(Vector((-0.35, -1.0, 0.06)), strength=5.0)    # low sun in front of the camera: dish in silhouette
    sun.data.color = (1.0, 0.58, 0.3)
    scene.view_settings.exposure = float(arg('--exposure', -0.6))
    def anim(t):
        u = ease(t / 5.0)
        az.rotation_euler[2] = math.radians(-35 + 55 * u)
        el.rotation_euler[0] = math.radians(90 - (25 + 22 * u))
        cam_set((26 - 6 * u, 74 - 8 * u, 1.8), (-6, 0, 30 + 4 * u), 24)       # behind the dish, looking into the sunset
    return anim, 5.0
SHOTS['C'] = shot_C


# ============================================================== smoke puffs (geometry nodes, time-driven)
def puffs(name, P, birth, size, vel, mat):
    me = bpy.data.meshes.new(name); me.vertices.add(len(P)); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel())
    for n_, d_ in (('birth', birth), ('size', size)):
        a_ = me.attributes.new(n_, 'FLOAT', 'POINT'); a_.data.foreach_set('value', np.asarray(d_, np.float32))
    a_ = me.attributes.new('vel', 'FLOAT_VECTOR', 'POINT'); a_.data.foreach_set('vector', np.asarray(vel, np.float32).ravel())
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    gn = bpy.data.node_groups.new(name + 'GN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ts = gn.interface.new_socket('T', in_out='INPUT', socket_type='NodeSocketFloat')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = gn.nodes; L = gn.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    def attr(n_, t_='FLOAT'):
        a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = t_; a.inputs['Name'].default_value = n_; return a.outputs['Attribute']
    def m(op, x, y):
        k = N.new('ShaderNodeMath'); k.operation = op
        for i_, v_ in ((0, x), (1, y)):
            if isinstance(v_, (int, float)): k.inputs[i_].default_value = v_
            else: L.new(v_, k.inputs[i_])
        return k.outputs[0]
    age = m('SUBTRACT', gi.outputs['T'], attr('birth'))
    alive = m('GREATER_THAN', age, 0.0)
    off = N.new('ShaderNodeVectorMath'); off.operation = 'SCALE'; L.new(attr('vel', 'FLOAT_VECTOR'), off.inputs[0]); L.new(m('POWER', m('MAXIMUM', age, 0.0), 0.65), off.inputs['Scale'])
    sp = N.new('GeometryNodeSetPosition'); L.new(gi.outputs[0], sp.inputs['Geometry']); L.new(off.outputs[0], sp.inputs['Offset'])
    grow = m('MINIMUM', m('ADD', m('MULTIPLY', m('POWER', m('MAXIMUM', age, 0.0), 0.5), 0.9), 0.3), 2.4)
    sc = m('MULTIPLY', m('MULTIPLY', attr('size'), grow), alive)
    ico = N.new('GeometryNodeMeshIcoSphere'); ico.inputs['Radius'].default_value = 1; ico.inputs['Subdivisions'].default_value = 3
    sm = N.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = mat
    ss = N.new('GeometryNodeSetShadeSmooth'); L.new(ico.outputs['Mesh'], ss.inputs['Geometry']); L.new(ss.outputs['Geometry'], sm.inputs['Geometry'])
    ins = N.new('GeometryNodeInstanceOnPoints'); L.new(sp.outputs['Geometry'], ins.inputs['Points']); L.new(sm.outputs['Geometry'], ins.inputs['Instance']); L.new(sc, ins.inputs['Scale'])
    L.new(ins.outputs['Instances'], go.inputs[0])
    mod = ob.modifiers.new('Puffs', 'NODES'); mod.node_group = gn
    return ob, mod, ts.identifier

def smoke_material(name='Smoke'):
    m_, nt = node_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.5; nz.inputs['Detail'].default_value = 8
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 0.6; nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
    pb = nt.nodes.new('ShaderNodeBsdfPrincipled'); pb.inputs['Base Color'].default_value = (*srgb('#cbc6bd'), 1); pb.inputs['Roughness'].default_value = 1.0; pb.inputs['Specular IOR Level'].default_value = 0.1
    pb.inputs['Subsurface Weight'].default_value = 0.25; pb.inputs['Subsurface Radius'].default_value = (1.0, 0.8, 0.6)
    nt.links.new(bump.outputs['Normal'], pb.inputs['Normal'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(pb.outputs[0], o.inputs['Surface'])
    return m_

def shake(t, amp):
    return Vector((amp * (math.sin(t * 37.1) * 0.6 + math.sin(t * 53.7 + 1.3) * 0.4),
                   amp * 0.5 * math.sin(t * 41.3 + 2.1),
                   amp * (math.sin(t * 47.9 + 0.7) * 0.6 + math.sin(t * 29.3 + 2.9) * 0.4)))

# ============================================================== Titan IIIE-Centaur (original model, real proportions)
def build_titan():
    root = bpy.data.objects.new('TitanIIIE', None); scene.collection.objects.link(root)
    white = bpy.data.materials.new('RocketWhite'); white.use_nodes = True
    w = white.node_tree.nodes['Principled BSDF']; w.inputs['Base Color'].default_value = (*srgb('#eeeeea'), 1); w.inputs['Roughness'].default_value = 0.45
    grey = bpy.data.materials.new('RocketGrey'); grey.use_nodes = True
    g = grey.node_tree.nodes['Principled BSDF']; g.inputs['Base Color'].default_value = (*srgb('#a7aaa8'), 1); g.inputs['Roughness'].default_value = 0.5; g.inputs['Metallic'].default_value = 0.3
    dark = bpy.data.materials.new('RocketDark'); dark.use_nodes = True
    d_ = dark.node_tree.nodes['Principled BSDF']; d_.inputs['Base Color'].default_value = (*srgb('#1c1c1c'), 1); d_.inputs['Roughness'].default_value = 0.6
    def part(op, mat, **kw):
        getattr(bpy.ops.mesh, op)(**kw); o = bpy.context.active_object; o.data.materials.append(mat); o.parent = root
        bpy.ops.object.shade_smooth(); return o
    nozzles = []
    for sx in (-1, 1):                     # two 5-segment UA1205 solid rocket motors, 3.05 m wide
        x = sx * 3.4
        part('primitive_cylinder_add', white, vertices=48, radius=1.52, depth=25.9, location=(x, 0, 1.2 + 12.95))
        part('primitive_cone_add', white, vertices=48, radius1=1.52, radius2=0.2, depth=3.6, location=(x, 0, 1.2 + 25.9 + 1.8))
        for zb_ in (6.2, 11.4, 16.6, 21.8):
            part('primitive_cylinder_add', dark, vertices=48, radius=1.535, depth=0.35, location=(x, 0, zb_))
        part('primitive_cone_add', dark, vertices=32, radius1=1.25, radius2=0.7, depth=1.6, location=(x, 0, 0.6))
        nozzles.append(Vector((x, 0, -0.2)))
    part('primitive_cylinder_add', grey, vertices=48, radius=1.52, depth=31.0, location=(0, 0, 3.0 + 15.5))     # Titan core
    part('primitive_cylinder_add', white, vertices=48, radius=2.15, depth=14.0, location=(0, 0, 34.0 + 7.0))    # Centaur shroud
    part('primitive_cone_add', white, vertices=48, radius1=2.15, radius2=0.25, depth=5.5, location=(0, 0, 48.0 + 2.75))
    part('primitive_cone_add', grey, vertices=48, radius1=2.15, radius2=1.52, depth=1.6, location=(0, 0, 33.2))
    return root, nozzles

def flame(loc, parent):
    m_, nt = node_mat('Flame')
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
    cr = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(lw.outputs['Facing'], cr.inputs['Fac'])
    cr.color_ramp.elements[0].color = (*srgb('#fff7d6'), 1); cr.color_ramp.elements[1].color = (*srgb('#ff7a1a'), 1)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Strength'].default_value = 60; nt.links.new(cr.outputs['Color'], e.inputs['Color'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=2.4, radius2=1.0, depth=16, location=loc + Vector((0, 0, -8)))
    f_ = bpy.context.active_object; f_.data.materials.append(m_); f_.parent = parent; f_.visible_shadow = False
    ld = bpy.data.lights.new('FlameLight', 'POINT'); ld.color = (1.0, 0.55, 0.2); ld.shadow_soft_size = 3
    lo = bpy.data.objects.new('FlameLight', ld); scene.collection.objects.link(lo); lo.parent = parent; lo.location = loc + Vector((0, 0, -6))
    return f_, ld

def ground(material, size=900, uv=70):
    bpy.ops.mesh.primitive_plane_add(size=size)
    g = bpy.context.active_object; g.name = 'Ground'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.smart_project(); bpy.ops.object.mode_set(mode='OBJECT')
    for l_ in g.data.uv_layers.active.data:
        l_.uv = l_.uv * uv
    g.data.materials.append(material)
    return g

def hdri_sun_rotation(world, toward):
    """Rotation (rad, about Z) that puts the HDRI's brightest pixel (its sun) in the horizontal direction `toward`."""
    env = next(n for n in world.node_tree.nodes if n.type == 'TEX_ENVIRONMENT')
    img = env.image; w_, h_ = img.size
    px = np.empty(w_ * h_ * 4, np.float32); img.pixels.foreach_get(px)
    lum = px.reshape(h_, w_, 4)[..., :3].sum(-1)
    yy, xx = np.unravel_index(np.argmax(lum), lum.shape)
    phi_s = 2 * math.pi * (xx / w_ - 0.5)                       # Blender equirect: u = atan2(y, -x)/2pi + 0.5
    phi_t = math.atan2(toward[1], -toward[0])
    return phi_s - phi_t, yy / h_

def shot_L():
    """COLD OPEN: Titan IIIE-Centaur liftoff, 5 Sep 1977. Slow-motion ignition, then a speed ramp as it clears the pad."""
    worlds = load_polyhaven('worlds', {'PolyHaven qwantani_mid_morning_puresky'})
    world = worlds['PolyHaven qwantani_mid_morning_puresky']; scene.world = world
    mats = load_polyhaven('materials', {'concrete_floor_02_material_PadConcrete'})
    ground(mats['concrete_floor_02_material_PadConcrete'], size=1200, uv=120)
    rocket, nozzles = build_titan()
    flames = [flame(n, rocket) for n in nozzles]
    add_sun(Vector((0.6, -0.5, 0.55)), strength=4.5)
    for m_ in bpy.data.materials:                      # matte concrete (the PolyHaven set is quite glossy at grazing sun)
        pb_ = m_.node_tree.nodes.get('Principled BSDF') if m_.use_nodes else None
        if pb_ and 'concrete' in m_.name: pb_.inputs['Specular IOR Level'].default_value = 0.15
    rng = np.random.default_rng(3)
    zT = lambda T: 4.5 * max(T - 0.75, 0.0) ** 2
    ng, nc = 1600, 900
    bg_ = np.sort(rng.uniform(0.05, 2.8, ng))                      # ground cloud: rolls outward from the flame trench
    srcg = rng.integers(0, 2, ng)
    Pg = np.array([nozzles[k] for k in srcg]) + rng.normal(0, 0.8, (ng, 3)) * [1, 1, 0.2]
    ang = rng.uniform(0, 2 * math.pi, ng); sp_ = rng.uniform(5, 16, ng)
    vg = np.c_[np.cos(ang) * sp_, np.sin(ang) * sp_ * 0.7, rng.uniform(0.6, 3.0, ng)]
    bc = np.sort(rng.uniform(0.8, 4.5, nc))                        # column: left behind by the rising rocket
    srcc = rng.integers(0, 2, nc)
    Pc = np.array([nozzles[k] for k in srcc]) + rng.normal(0, 0.7, (nc, 3))
    Pc[:, 2] += [zT(b) - 6.0 for b in bc]
    vc = np.c_[rng.normal(0, 1.2, nc), rng.normal(0, 1.2, nc), rng.uniform(-3, -0.5, nc)]
    P = np.r_[Pg, Pc]; birth = np.r_[bg_, bc]; vel = np.r_[vg, vc]
    size = np.r_[rng.uniform(1.2, 2.6, ng), rng.uniform(1.0, 2.2, nc)]
    ob, mod, tsock = puffs('LaunchSmoke', P, birth, size, vel, smoke_material())
    def tau(t):                                 # speed ramp: slow-motion until 2 s, then 1.8x
        return 0.45 * t if t < 2.0 else 0.9 + (t - 2.0) * 1.8
    def anim(t):
        T = tau(t)
        lift = max(T - 0.75, 0.0)
        z = zT(T)                                                   # ~1 g net acceleration off the pad
        rocket.location = (0, 0, z)
        ign = min(max((T - 0.05) / 0.25, 0.0), 1.0)
        for (f_, ld), nz in zip(flames, nozzles):
            f_.scale = (1, 1, 0.2 + 0.8 * ign * (1 + 0.08 * math.sin(T * 90)))
            ld.energy = 6e6 * ign
        # puffs born at the nozzle position *at birth time*: approximate with current altitude for late puffs
        mod[tsock] = T
        ob.location = (0, 0, 0)
        u = ease(t / 4.0)
        base = Vector((-62 + 8 * u, -104 + 10 * u, 2.6))
        cam_set(tuple(base + shake(t, 0.45 * ign)), (0, 0, 20 + z * 0.9), 32)
        ob.data.update()
    return anim, 4.0
SHOTS['L'] = shot_L

def shot_C():
    """Goldstone at dusk: a 70 m Deep Space Network dish slews and locks on. Backlit silhouette (PolyHaven sky + ground via the skills)."""
    worlds = load_polyhaven('worlds', {'PolyHaven qwantani_dusk_2_puresky'})
    world = worlds['PolyHaven qwantani_dusk_2_puresky']; scene.world = world
    mats = load_polyhaven('materials', {'dry_ground_rocks'})
    ground(mats['dry_ground_rocks'], size=1500, uv=110)
    dsn = build_dsn(elevation=35)
    az = bpy.data.objects['Azimuth']; el = bpy.data.objects['Elevation']
    cam0 = Vector((30, 78, 1.8)); tgt = Vector((-6, 0, 30))
    rot, v_ = hdri_sun_rotation(world, tuple((tgt - cam0).normalized()))
    for n_ in world.node_tree.nodes:
        if n_.type == 'MAPPING': n_.inputs['Rotation'].default_value[2] = rot
    bg = world.node_tree.nodes.get('Background')
    if bg: bg.inputs['Strength'].default_value = 1.6
    sdir = -(tgt - cam0).normalized(); sdir.z = 0.05
    sun = add_sun(-sdir, strength=4.0); sun.data.color = (1.0, 0.58, 0.3)
    scene.view_settings.exposure = float(arg('--exposure', -0.4))
    def anim(t):
        u = ease(t / 6.0)
        lock = ease((t - 3.2) / 0.8)                       # slews hard, then locks
        az.rotation_euler[2] = math.radians(-40 + 52 * ease(t / 3.2) + 2 * lock)
        el.rotation_euler[0] = math.radians(90 - (22 + 24 * ease(t / 3.2)))
        cam_set(tuple(cam0 + Vector((-5 * u, -7 * u, 0)) + shake(t, 0.08 * (1 - lock))), tuple(tgt + Vector((0, 0, 4 * u))), 24)
    return anim, 6.0
SHOTS['C'] = shot_C


# ============================================================== more helpers
def handler_points(name, n, mat, radius=1.0, subdiv=1):
    """A point mesh whose vertices the frame handler rewrites; each point becomes a small sphere."""
    me = bpy.data.meshes.new(name); me.vertices.add(n)
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    gn = bpy.data.node_groups.new(name + 'GN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = gn.nodes.new('NodeGroupInput'), gn.nodes.new('NodeGroupOutput')
    ico = gn.nodes.new('GeometryNodeMeshIcoSphere'); ico.inputs['Radius'].default_value = radius; ico.inputs['Subdivisions'].default_value = subdiv
    sm = gn.nodes.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = mat
    ins = gn.nodes.new('GeometryNodeInstanceOnPoints')
    gn.links.new(gi.outputs[0], ins.inputs['Points']); gn.links.new(ico.outputs['Mesh'], sm.inputs['Geometry'])
    gn.links.new(sm.outputs['Geometry'], ins.inputs['Instance']); gn.links.new(ins.outputs['Instances'], go.inputs[0])
    ob.modifiers.new('Pts', 'NODES').node_group = gn
    def set_points(P):
        me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel()); me.update()
    return ob, set_points

def glare_mode(kind, **kw):
    glare.glare_type = kind
    for k_, v_ in kw.items():
        try: setattr(glare, k_, v_)
        except (AttributeError, TypeError): pass

def shot_S():
    """Separation above Earth: the Centaur drops away, RCS puffs, a whip-pan around Voyager (dynamic-full-loop whip)."""
    build_sky(milky=0.2)
    earth = planet('Earth', '8k_earth_daymap.jpg', 20000, (0, 6000, -21500), tilt=-23, rim='#6fb6ff', rim_k=0.5)
    v = build_voyager()
    add_sun(Vector((-0.9, 0.45, 0.25)), strength=6.0)
    steel = bpy.data.materials.new('Centaur'); steel.use_nodes = True
    cb = steel.node_tree.nodes['Principled BSDF']; cb.inputs['Base Color'].default_value = (*srgb('#d6d8da'), 1); cb.inputs['Metallic'].default_value = 0.55; cb.inputs['Roughness'].default_value = 0.42
    cen = bpy.data.objects.new('CentaurStage', None); scene.collection.objects.link(cen)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.5, depth=9.0, location=(0, 0, -4.5)); c1 = bpy.context.active_object; c1.data.materials.append(steel); c1.parent = cen
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.9, radius2=0.35, depth=1.6, location=(0, 0, -9.6)); c2 = bpy.context.active_object; c2.data.materials.append(steel); c2.parent = cen
    puffm = emission_mat('RCS', (0.9, 0.95, 1.0), 6.0)
    pts, setp = handler_points('RCS', 60, puffm, radius=0.12)
    rng = np.random.default_rng(5); dirs = rng.normal(0, 1, (60, 3)); dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    def anim(t):
        sep = max(t - 0.6, 0.0)
        cen.location = (0.4 * sep, 1.2 * sep, -3.5 - 4.0 * sep * sep); cen.rotation_euler = (0.35 * sep, 0.2 * sep, 0)
        burst = max(0.0, 1 - abs(t - 0.8) / 0.5)
        setp(np.array([0.0, 0.0, -1.0]) + dirs * (0.4 + 6 * max(t - 0.6, 0)) * (burst > 0) + np.array([0, 0, 0]) * 0)
        pts.scale = (max(burst, 1e-4),) * 3
        # whip: fast 120-degree orbit between 1.4 s and 2.4 s, then slow drift
        w = ease((t - 1.4) / 1.0)
        a_ = math.radians(-150 + 120 * w + 6 * t)
        R_ = 22 - 4 * ease(t / 5)
        cam_set((R_ * math.cos(a_), -1.6 + R_ * math.sin(a_), 6.5 - 3 * w), (0, -1.5, 0.8), 34, fstop=5.6)
    return anim, 5.0
SHOTS['S'] = shot_S

def io_material():
    m_, nt = node_mat('IoSurface')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.004; nz.inputs['Detail'].default_value = 14; nz.inputs['Distortion'].default_value = 0.6
    vr = nt.nodes.new('ShaderNodeTexVoronoi'); vr.inputs['Scale'].default_value = 0.012
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector']); nt.links.new(tc.outputs['Object'], vr.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(nz.outputs['Fac'], cr.inputs['Fac'])
    els = cr.color_ramp.elements
    els[0].position = 0.3; els[0].color = (*srgb('#b8862f'), 1); els[1].position = 0.7; els[1].color = (*srgb('#f2e6a6'), 1)
    e3 = els.new(0.5); e3.color = (*srgb('#d9b443'), 1)
    spots = nt.nodes.new('ShaderNodeMath'); spots.operation = 'LESS_THAN'; spots.inputs[1].default_value = 0.09
    nt.links.new(vr.outputs['Distance'], spots.inputs[0])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    nt.links.new(spots.outputs[0], mix.inputs[0]); nt.links.new(cr.outputs['Color'], mix.inputs[6]); mix.inputs[7].default_value = (*srgb('#3a2a1c'), 1)
    pb = nt.nodes.new('ShaderNodeBsdfPrincipled'); pb.inputs['Roughness'].default_value = 0.95
    nt.links.new(mix.outputs[2], pb.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.4; nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], pb.inputs['Normal'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(pb.outputs[0], o.inputs['Surface'])
    return m_

def shot_I():
    """Io erupting: a ~300 km umbrella plume silhouetted on the limb, Jupiter looming behind. Units: km."""
    build_sky(radius=9e5, milky=0.12)
    RI = 1821.6
    bpy.ops.mesh.primitive_uv_sphere_add(radius=RI, segments=256, ring_count=128, location=(0, 0, 0))
    io = bpy.context.active_object; bpy.ops.object.shade_smooth(); io.data.materials.append(io_material())
    planet('Jupiter', '8k_jupiter.jpg', 69911, (70000, 400000, 40000), tilt=3.1)
    add_sun(Vector((-0.55, -1.0, 0.45)), strength=5.0)        # light from behind the camera: Io's sulphur colours and Jupiter's bands
    vent = Vector((0.0, 0.0, 1.0)).normalized() * RI
    rng = np.random.default_rng(9); n = 16000
    t0 = rng.uniform(0, 30, n)                                  # launch phases (plume steady-state)
    th = rng.uniform(0, 2 * math.pi, n); el_ = np.radians(rng.uniform(55, 88, n)); v0 = rng.normal(0.95, 0.08, n)
    vdir = np.c_[np.cos(el_) * np.cos(th), np.cos(el_) * np.sin(th), np.sin(el_)]
    plume_m = emission_mat('Plume', srgb('#b4cbff'), 2.2)
    pts, setp = handler_points('Plume', n, plume_m, radius=1.3)
    g = 1.0 / (2 * 1.0)                                         # scaled ballistic: apex ~ v0^2/(2g) * 300 km
    def anim(t):
        age = (t * 1.6 + t0) % 3.2                              # each particle loops every 3.2 s of flight
        h = vdir * v0[:, None] * age[:, None] - np.c_[0 * age, 0 * age, 0.5 * 0.6 * age ** 2]
        setp(np.array(vent) + h * 300)
        u = ease(t / 4.5)
        cam_set((-900 + 500 * u, -3600 + 600 * u, 1900 + 60 * u), (0, 0, 1700 + 80 * u), 50)
        io.rotation_euler[2] = math.radians(2 * t)
    return anim, 4.5
SHOTS['I'] = shot_I

def ring_mesh(r_in, r_out, segs=512):
    import bmesh
    me = bpy.data.meshes.new('Rings'); bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    vi, vo = [], []
    for j in range(segs):
        a_ = 2 * math.pi * j / segs
        vi.append(bm.verts.new((r_in * math.cos(a_), r_in * math.sin(a_), 0))); vo.append(bm.verts.new((r_out * math.cos(a_), r_out * math.sin(a_), 0)))
    for j in range(segs):
        k = (j + 1) % segs
        f_ = bm.faces.new((vi[j], vi[k], vo[k], vo[j]))
        for l_, (u_, v_) in zip(f_.loops, ((0, 0), (0, 1), (1, 1), (1, 0))): l_[uv].uv = (u_, v_)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('Rings', me); scene.collection.objects.link(ob)
    m_, nt = node_mat('RingMat'); m_.surface_render_method = 'BLENDED'
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(A('8k_saturn_ring_alpha.png'))
    pb = nt.nodes.new('ShaderNodeBsdfPrincipled'); pb.inputs['Roughness'].default_value = 0.8
    nt.links.new(img.outputs['Color'], pb.inputs['Base Color']); nt.links.new(img.outputs['Alpha'], pb.inputs['Alpha'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(pb.outputs[0], o.inputs['Surface'])
    ob.data.materials.append(m_)
    return ob

def shot_R():
    """Saturn: a dive through the ring plane, ice chunks streaking past. Units: 10 km."""
    build_sky(radius=9e5, milky=0.15)
    sat = planet('Saturn', '8k_saturn.jpg', 5823, (0, 0, 0), tilt=0)
    rings = ring_mesh(7450, 14022); sat.rotation_euler = (0, 0, 0)
    tilt = bpy.data.objects.new('SaturnTilt', None); scene.collection.objects.link(tilt)
    for o_ in (sat, rings): o_.parent = tilt
    tilt.rotation_euler = (math.radians(20), math.radians(-8), 0)
    add_sun(Vector((-0.9, -0.2, 0.45)), strength=5.0)
    ice = bpy.data.materials.new('Ice'); ice.use_nodes = True
    ib = ice.node_tree.nodes['Principled BSDF']; ib.inputs['Base Color'].default_value = (*srgb('#e8e4dc'), 1); ib.inputs['Roughness'].default_value = 0.6
    rng = np.random.default_rng(11); n = 1600
    cross = Vector((0, -12600, 0))
    chunks = rng.uniform(-1, 1, (n, 3)) * [220, 220, 2.5]
    pts, setp = handler_points('IceChunks', n, ice, radius=0.35, subdiv=1)
    pts.parent = tilt
    setp(np.array(cross) + chunks)
    def anim(t):
        u = t / 4.0
        # camera falls through the ring plane at about t = 2.2 s, along the tilt frame's local z
        local = Vector((40 * math.sin(u * 3), -12600 - 30 * u, 60 - 55 * u * 1.0 * 2.2 + 0 * u))
        local.z = 70 * (1 - u / 0.55) if u < 1 else -70
        w = tilt.matrix_world
        cam_set(tuple(w @ local), tuple(w @ Vector((0, 0, 0)) * 0.7 + (w @ local) * 0.3), 24, fstop=None)
    return anim, 4.0
SHOTS['R'] = shot_R

def shot_T():
    """Titan whip: the probe swings past Titan's orange haze and is flung up out of the ecliptic (speed ramp + shake). Units: km."""
    build_sky(radius=9e5, milky=0.25)
    m_, nt = node_mat('TitanHaze')
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.25
    pb = nt.nodes.new('ShaderNodeBsdfPrincipled'); pb.inputs['Base Color'].default_value = (*srgb('#d49a45'), 1); pb.inputs['Roughness'].default_value = 1.0
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*srgb('#e8b060'), 1)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 1.5
    nt.links.new(lw.outputs['Fresnel'], mul.inputs[0]); nt.links.new(mul.outputs[0], em.inputs['Strength'])
    add = nt.nodes.new('ShaderNodeAddShader'); nt.links.new(pb.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(add.outputs[0], o.inputs['Surface'])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=2575, segments=192, ring_count=96, location=(0, 0, 0))
    titan = bpy.context.active_object; bpy.ops.object.shade_smooth(); titan.data.materials.append(m_)
    titan.location = (0, 9000, -2200)
    v = build_voyager(); v.scale = (9, 9, 9)                   # stylised scale so the probe reads against the moon
    add_sun(Vector((-0.45, -1.0, 0.5)), strength=5.0)
    def anim(t):
        f = 0.25 * t if t < 1.4 else 0.35 + (t - 1.4) * 0.65      # slow approach, then the whip (speed ramp)
        p_ = Vector((-260 + 520 * f, 700 - 120 * f, 60 + 260 * f * f))
        v.location = p_; v.rotation_euler = (math.radians(15), 0, math.radians(-70 + 50 * f))
        tgt = p_.lerp(titan.location, 0.06)                       # the camera whips to keep the probe in frame
        cam_set(tuple(Vector((0, 0, 140)) + shake(t, 6 * max(0.0, t - 1.4))), tuple(tgt), 28)
    return anim, 3.0
SHOTS['T'] = shot_T

def shot_P():
    """Pale Blue Dot, 14 Feb 1990: looking back past the probe at the Sun; Earth 1.39 deg away inside the sunbeam."""
    build_sky(milky=0.1)
    glare_mode('STREAKS', streaks=6, angle_offset=math.radians(18), fade=0.92, threshold=1.5, mix=-0.4)
    v = build_voyager()
    D = 2.0e5
    sun_dir = Vector((0.0, 1.0, 0.0)); earth_dir = Matrix.Rotation(math.radians(1.39), 3, 'Z') @ sun_dir
    add_sun(-sun_dir * -1, strength=3.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=D * 0.0006, location=sun_dir * D)
    sd = bpy.context.active_object; sd.data.materials.append(emission_mat('SunPoint', srgb('#fff6e8'), 2500)); sd.visible_shadow = False
    bpy.ops.mesh.primitive_uv_sphere_add(radius=D * 0.00028, location=earth_dir * D)
    ed = bpy.context.active_object; ed.data.materials.append(emission_mat('PaleBlueDot', srgb('#7fb2ff'), 600)); ed.visible_shadow = False
    def anim(t):
        u = ease(t / 6.0)
        cam_set((-1.2, -24 + 4 * u, 2.6), tuple(Vector((0, 0, 1.2)).lerp(sun_dir * D, 0.02 + 0.98 * ease((t - 1.2) / 3.5))), 50 + 85 * ease((t - 1.2) / 3.5), fstop=None)
    return anim, 6.0
SHOTS['P'] = shot_P

def shot_H():
    """Heliopause: Voyager punches through the edge of the Sun's bubble; shockwave ripple, flash, shake."""
    build_sky(milky=0.3)
    v = build_voyager(); add_sun(Vector((0.2, -1.0, 0.3)), strength=4.0)
    m_, nt = node_mat('Heliopause'); m_.surface_render_method = 'BLENDED'
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'; nz.name = 'Turb'
    nz.inputs['Scale'].default_value = 0.035; nz.inputs['Detail'].default_value = 8; nz.inputs['Distortion'].default_value = 1.5
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(nz.outputs['Fac'], cr.inputs['Fac'])
    cr.color_ramp.elements[0].color = (*srgb('#1b2b8f'), 1); cr.color_ramp.elements[1].color = (*srgb('#d66bff'), 1)
    rip = nt.nodes.new('ShaderNodeValue'); rip.name = 'Ripple'
    dist = nt.nodes.new('ShaderNodeVectorMath'); dist.operation = 'LENGTH'; nt.links.new(tc.outputs['Object'], dist.inputs[0])
    def mth(op, a_, b_):
        k = nt.nodes.new('ShaderNodeMath'); k.operation = op
        for i_, x_ in ((0, a_), (1, b_)):
            if isinstance(x_, (int, float)): k.inputs[i_].default_value = x_
            else: nt.links.new(x_, k.inputs[i_])
        return k.outputs[0]
    ring = mth('EXPONENT', mth('MULTIPLY', mth('POWER', mth('SUBTRACT', dist.outputs['Value'], rip.outputs[0]), 2.0), -0.02), 0)
    stren = mth('ADD', mth('MULTIPLY', nz.outputs['Fac'], 0.9), mth('MULTIPLY', ring, 12.0))
    em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(cr.outputs['Color'], em.inputs['Color']); nt.links.new(stren, em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(em.outputs[0], add.inputs[0]); nt.links.new(tr.outputs[0], add.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(add.outputs[0], o.inputs['Surface'])
    bpy.ops.mesh.primitive_plane_add(size=1600, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
    wall = bpy.context.active_object; wall.data.materials.append(m_); wall.visible_shadow = False
    flash = bpy.data.lights.new('Flash', 'POINT'); flash.color = (0.8, 0.6, 1.0)
    fo = bpy.data.objects.new('Flash', flash); scene.collection.objects.link(fo)
    T_HIT = 3.0
    def anim(t):
        y_ = -60 + 20 * t                                     # probe crosses the wall (y = 0) at t = 3 s
        v.location = (0, y_, 0); v.rotation_euler = (0, 0, math.radians(180 + 4 * t))
        nt.nodes['Turb'].inputs['W'].default_value = t * 0.15
        rip.outputs[0].default_value = max(t - T_HIT, 0) * 140 if t > T_HIT else -500
        hit = math.exp(-max(t - T_HIT, 0) * 4) * (t > T_HIT)
        flash.energy = 4e6 * hit; fo.location = (0, 2, 0)
        cam_set(tuple(Vector((10, y_ - 34, 7)) + shake(t, 1.2 * hit)), (0, y_ + 30, 0), 28)
    return anim, 7.0
SHOTS['H'] = shot_H

def shot_X():
    """The race: chasing Voyager's signal home at light speed. Dust streaks, a pulse ahead, Earth growing at the end."""
    build_sky(milky=0.35)
    pulse_m = emission_mat('Pulse', srgb('#9fe0ff'), 60)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0); pulse = bpy.context.active_object; pulse.data.materials.append(pulse_m); pulse.scale = (0.6, 0.6, 7.0)
    dust_m = emission_mat('Dust', srgb('#cfe6ff'), 4.0)
    rng = np.random.default_rng(13); n = 5000
    P = np.c_[rng.normal(0, 40, n), rng.normal(0, 40, n), rng.uniform(-200, 6200, n)]
    P = P[np.hypot(P[:, 0], P[:, 1]) > 4]
    pts, setp = handler_points('Dust', len(P), dust_m, radius=0.08); setp(P)
    earth = planet('EarthEnd', '8k_earth_daymap.jpg', 120, (0, 0, 6900), tilt=-23, rim='#6fb6ff', rim_k=2.0)
    add_sun(Vector((1, 0.3, 0.6)), strength=4)
    def anim(t):
        z = 6000 * ease(t / 10.0) ** 1.1
        pulse.location = (0, -2.0, z + 22); pulse.rotation_euler = (0, 0, 0)
        cam_set((0, -6, z), (0, -2.5, z + 100), 24)
    return anim, 10.0
SHOTS['X'] = shot_X

def shot_E():
    """Ending: Voyager alone, slowly pulling away; the Sun just a bright star (slow-zoom, reversed)."""
    build_sky()
    v = build_voyager()
    add_sun(Vector((-0.35, 1.0, 0.18)), strength=7.0, disc_dist=3e5, disc_size=60)
    for name, loc, e, col in (('Rim', (16, 12, 9), 8000, (0.6, 0.75, 1.0)), ('Fill', (-18, -16, 2), 2000, (1.0, 0.92, 0.85))):
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = e; ld.size = 10; ld.color = col
        lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo); lo.location = loc
        lo.constraints.new('TRACK_TO').target = v
    def anim(t):
        u = ease(t / 6.0)
        cam_set(tuple(Vector((-9.5, -5.5, 3.6)).lerp(Vector((-30, -22, 10)), u)), (0.4, -1.6, 1.6), 46 - 12 * u, fstop=4.0)
        v.rotation_euler = (0, 0, math.radians(-6 * t))
    return anim, 6.0
SHOTS['E'] = shot_E

anim, dur = SHOTS[SHOT]()
scene.frame_start, scene.frame_end = 1, int(dur * FPS)

# ============================================================== transitions between shots (edit.json "cuts")
# The outgoing shot whips into the cut, the incoming one whips out of it: same direction, same angular speed
# (2 * WHIP / WIN) on both sides, with heavy motion blur, so the cut is hidden inside the blur.
import json
from mathutils import Quaternion
EDIT = json.load(open(os.path.join(HERE, 'edit.json')))
names = [s_ for s_, _ in EDIT['shots']]
cuts = EDIT.get('cuts', [])
WIN = float(arg('--twin', 0.4))                          # seconds of whip on each side of a cut
WHIP = math.radians(float(arg('--twhip', 100)))           # whip angle on each side
FLASH = float(arg('--tflash', 4.0))                       # exposure stops added at the cut by "+flash"
edur, cut_in, cut_out = dur, None, None
if SHOT in names:
    k_ = names.index(SHOT); edur = EDIT['shots'][k_][1]
    cut_in = cuts[k_ - 1] if 0 < k_ <= len(cuts) else None
    cut_out = cuts[k_] if k_ < len(cuts) else None
AXES = {'right': ((0, 1, 0), -1), 'left': ((0, 1, 0), 1), 'up': ((1, 0, 0), 1), 'down': ((1, 0, 0), -1)}
base_exposure, base_shutter = scene.view_settings.exposure, r.motion_blur_shutter

def transition(t):
    """(spec, whip angle, flash 0..1) at shot time t, or (None, 0, 0) outside the transition windows."""
    if cut_out and t > edur - WIN:
        s_ = min((t - (edur - WIN)) / WIN, 1.0); return cut_out, WHIP * s_ * s_, s_ ** 3
    if cut_in and t < WIN:
        s_ = max(t / WIN, 0.0); return cut_in, -WHIP * (1 - s_) ** 2, (1 - s_) ** 3
    return None, 0.0, 0.0

def handler(scn, *_):
    t = (scn.frame_current + scn.frame_subframe - 1) / FPS
    anim(t)
    spec, ang, _ = transition(t)
    if spec is None:
        tt.mute = False; return
    axis, sgn = AXES[spec.split('+')[0]]
    base = (Vector(look.location) - Vector(cam.location)).to_track_quat('-Z', 'Y')    # what TRACK_TO gives
    cam.rotation_mode = 'QUATERNION'; tt.mute = True
    cam.rotation_quaternion = base @ Quaternion(Vector(axis), sgn * ang)            # whip about the camera's own axis
bpy.app.handlers.frame_change_pre.clear(); bpy.app.handlers.frame_change_pre.append(handler)

def window_frames():
    n_ = int(round(WIN * FPS)); last = int(round(edur * FPS))
    return sorted(set((list(range(1, n_ + 1)) if cut_in else []) + (list(range(last - n_ + 1, last + 1)) if cut_out else [])))

if '--save' in argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f'shot_{SHOT}.blend'))
stills = arg('--stills')
until = float(arg('--until', dur))                       # render only the part of the shot the edit uses
todo = [int(round(float(s) * FPS)) + 1 for s in stills.split(',')] if stills else range(1, int(round(until * FPS)) + 1)
if '--transitions' in argv:                              # re-render only the frames inside the cut windows
    todo = window_frames()
if arg('--frames'):                                      # explicit frame list, e.g. --frames 1,2,150
    todo = [int(x) for x in arg('--frames').split(',')]
outdir = arg('--outdir', OUT); os.makedirs(outdir, exist_ok=True)
for fr in todo:
    path = os.path.join(outdir, f'f_{fr:04d}.png')
    if '--resume' in argv and os.path.exists(path):
        continue
    spec, _, fl = transition((fr - 1) / FPS)              # exposure and shutter are read once per frame, not per subframe
    scene.view_settings.exposure = base_exposure + (FLASH * fl if spec and 'flash' in spec else 0.0)
    r.motion_blur_shutter = 1.0 if spec else base_shutter
    scene.eevee.motion_blur_steps = 4 if spec else 1
    t0 = time.time(); scene.frame_set(fr); r.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f'FRAME {SHOT}:{fr} {time.time() - t0:.1f}s', flush=True)
