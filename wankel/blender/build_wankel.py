"""Builds the Wankel engine in Blender (Eevee) and renders the 15 s seamless loop.

  blender -b --factory-startup -P blender/build_wankel.py -- [--frames 1,40] [--samples 32] [--save]

Renders out/blender/frames/f_####.png (no text) and out/blender/labels.json
(projected label positions per frame, consumed by the HTML text layer).
Kinematics come from wankel_geom.py (a checked port of geometry.js).
"""
import bpy, math, os, sys, json
from mathutils import Vector, Color
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wankel_geom as G

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out', 'blender')
FRAMES_DIR = os.path.join(OUT, 'frames')
os.makedirs(FRAMES_DIR, exist_ok=True)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default

FPS, DURATION, SHAFT_REVS = 30, 15, 6
NFRAMES = FPS * DURATION
D, ROTOR_D = 3.0, 2.7
SE_A, SE_B, SE_N = 9.7, 8.0, 3.6
PORT_T = {'intake': -math.pi / 2 + 0.36, 'exhaust': -math.pi / 2 - 0.36}
PLUG_T = [math.pi / 2 - 0.13, math.pi / 2 + 0.13]
N_CH = 80  # chamber polygon resolution (constant topology: 2*N_CH vertices per ring)

# ---------------------------------------------------------------- reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, NFRAMES

def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

PHASE_HEX = {'intake': '#3d9bff', 'compression': '#ffbe2e', 'power': '#ff4a26', 'exhaust': '#a77bff'}
PHASE_COL = {k: srgb(v) for k, v in PHASE_HEX.items()}
HOT = srgb('#fff1b0')

# ---------------------------------------------------------------- materials
def material(name, color, metallic=0.0, roughness=0.4, emission=None, strength=0.0, alpha=1.0, bump=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = roughness
    if emission is not None:
        p.inputs['Emission Color'].default_value = (*emission, 1)
        p.inputs['Emission Strength'].default_value = strength
    if alpha < 1:
        p.inputs['Alpha'].default_value = alpha
        m.surface_render_method = 'BLENDED'
        m.use_transparency_overlap = False
    if bump:
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 60
        noise.inputs['Detail'].default_value = 6
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = bump
        nt.links.new(noise.outputs['Fac'], b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
    return m

M = {
    'housing': material('Housing', srgb('#b9c1cc'), 1.0, 0.33, bump=0.06),
    'plate': material('SidePlate', srgb('#2a303b'), 0.7, 0.45, bump=0.03),
    'rotor': material('Rotor', srgb('#8a94a3'), 1.0, 0.24, bump=0.02),
    'seal': material('ApexSeal', srgb('#d88b4a'), 1.0, 0.25),
    'gear': material('Gear', srgb('#a8b0ba'), 1.0, 0.28),
    'brass': material('Brass', srgb('#caa25a'), 1.0, 0.22),
    'shaft': material('Shaft', srgb('#dfe4ea'), 1.0, 0.12),
    'ceramic': material('Ceramic', srgb('#f2efe8'), 0.0, 0.3),
    'bolt': material('Bolt', srgb('#4a515c'), 1.0, 0.3),
    'pipe': material('Pipe', srgb('#8c96a3'), 1.0, 0.3),
    'marker': material('Marker', srgb('#ff4a26'), 0.0, 0.4, emission=srgb('#ff4a26'), strength=2.0),
    'spark': material('Spark', srgb('#ffe2a0'), 0.0, 0.5, emission=srgb('#ffe2a0'), strength=40.0),
    'glow_intake': material('GlowIntake', PHASE_COL['intake'], emission=PHASE_COL['intake'], strength=3.0),
    'glow_exhaust': material('GlowExhaust', PHASE_COL['exhaust'], emission=PHASE_COL['exhaust'], strength=3.0),
}
GAS = [material(f'Gas{k}', (0, 0, 0), 0.0, 0.2, emission=(1, 1, 1), strength=1.0, alpha=0.8) for k in range(3)]
for g in GAS:
    g.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0.25

# ---------------------------------------------------------------- object helpers
root = bpy.data.objects.new('Engine', None)
scene.collection.objects.link(root)
root.rotation_euler = (math.radians(90), 0, 0)    # engine plane XY -> stands up in Blender's XZ
root.location = (0, 0, 0.6)

def adopt(obj, parent=root):
    obj.parent = parent
    return obj

def curve_solid(name, outer, holes, depth, z, mat, bevel=0.06, smooth=True):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'
    cu.fill_mode = 'BOTH'
    cu.extrude = max(depth / 2 - bevel, 0.001)
    cu.bevel_depth = bevel
    cu.bevel_resolution = 3
    for loop in [outer] + holes:
        sp = cu.splines.new('POLY')
        sp.points.add(len(loop) - 1)
        for p, (x, y) in zip(sp.points, loop):
            p.co = (x, y, 0, 1)
        sp.use_cyclic_u = True
        sp.use_smooth = smooth
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    ob.location.z = z
    ob.data.materials.append(mat)
    return adopt(ob)

def prim(kind, name, mat, parent=root, smooth=True, **kw):
    getattr(bpy.ops.mesh, f'primitive_{kind}_add')(**kw)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if smooth:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return adopt(ob, parent)

def circle(r, n=64, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(i / n * G.TAU), cy + r * math.sin(i / n * G.TAU)) for i in range(n)]

def superellipse(grow=0.0, n=220):
    pts = []
    for i in range(n):
        t = i / n * G.TAU
        c, s = math.cos(t), math.sin(t)
        pts.append(((SE_A + grow) * math.copysign(abs(c) ** (2 / SE_N), c),
                    (SE_B + grow) * math.copysign(abs(s) ** (2 / SE_N), s)))
    return pts

def se_y(x):
    return SE_B * (1 - (abs(x) / SE_A) ** SE_N) ** (1 / SE_N)

# ---------------------------------------------------------------- housing
def bore(offset):
    """Epitrochoid bore with port / plug recesses, pushed out by `offset` (compensates the bevel)."""
    def recess(t, t0, width, depth):
        d = abs(math.atan2(math.sin(t - t0), math.cos(t - t0))) / width
        return depth * math.cos(d * math.pi / 2) ** 0.6 if d < 1 else 0.0
    pts = []
    for i in range(900):
        t = i / 900 * G.TAU
        x, y = G.housing_point(t)
        nx, ny = G.housing_normal(t)
        r = offset + recess(t, PORT_T['intake'], 0.13, 0.9) + recess(t, PORT_T['exhaust'], 0.13, 0.9) \
            + recess(t, PLUG_T[0], 0.04, 0.35) + recess(t, PLUG_T[1], 0.04, 0.35)
        pts.append((x + nx * r, y + ny * r))
    return pts

curve_solid('Housing', superellipse(), [bore(0.1)], D, 0.0, M['housing'], bevel=0.1)
curve_solid('SidePlate', superellipse(0.35), [], 0.6, -D / 2 - 0.3, M['plate'], bevel=0.08)

for i in range(10):
    t = i / 10 * G.TAU + 0.31
    c, s = math.cos(t), math.sin(t)
    x = (SE_A - 0.75) * math.copysign(abs(c) ** (2 / SE_N), c)
    y = (SE_B - 0.75) * math.copysign(abs(s) ** (2 / SE_N), s)
    prim('cylinder', f'Bolt{i}', M['bolt'], smooth=False, vertices=6, radius=0.3, depth=0.3, location=(x, y, D / 2 + 0.12))

# ---------------------------------------------------------------- ports
flow_cones = []
port_ends = {}
for kind in ('intake', 'exhaust'):
    px, _ = G.housing_point(PORT_T[kind])
    y_out, length = -se_y(px), 2.6
    pipe = prim('cylinder', f'Pipe_{kind}', M['pipe'], vertices=48, radius=0.85, depth=length,
                location=(px, y_out - length / 2 + 0.6, 0), rotation=(math.radians(90), 0, 0))
    mod = pipe.modifiers.new('wall', 'SOLIDIFY'); mod.thickness = 0.12
    # open the pipe: delete caps
    me = pipe.data
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    caps = [f for f in bm.faces if len(f.verts) > 4]
    bmesh.ops.delete(bm, geom=caps, context='FACES_ONLY'); bm.to_mesh(me); bm.free()
    prim('torus', f'Flange_{kind}', M['housing'], major_radius=0.9, minor_radius=0.14,
         location=(px, y_out - length + 0.6, 0), rotation=(math.radians(90), 0, 0))
    prim('circle', f'PortGlow_{kind}', M['glow_' + kind], smooth=False, vertices=48, radius=0.78, fill_type='NGON',
         location=(px, y_out - length + 0.7, 0), rotation=(math.radians(90), 0, 0))
    port_ends[kind] = (px, y_out - length + 0.6)
    for i in range(3):
        cone = prim('cone', f'Flow_{kind}{i}', M['glow_' + kind], vertices=32, radius1=0.42, depth=0.75,
                    location=(px, 0, 0), rotation=(math.radians(-90 if kind == 'intake' else 90), 0, 0))
        flow_cones.append((cone, kind, i, px, y_out - length + 0.2))

# ---------------------------------------------------------------- spark plugs
sparks = []
for j, t in enumerate(PLUG_T):
    px, py = G.housing_point(t)
    yw = se_y(px)
    def up(h):  # plug parts stand along +y (engine plane)
        return dict(location=(px, yw + h, 0), rotation=(math.radians(-90), 0, 0))
    prim('cylinder', f'PlugHex{j}', M['bolt'], smooth=False, vertices=6, radius=0.42, depth=0.7, **up(0.35))
    prim('cone', f'PlugIns{j}', M['ceramic'], vertices=32, radius1=0.32, radius2=0.26, depth=1.5, **up(1.45))
    prim('cylinder', f'PlugCap{j}', M['shaft'], vertices=24, radius=0.16, depth=0.4, **up(2.4))
    glow = prim('uv_sphere', f'SparkGlow{j}', M['spark'], segments=24, ring_count=12, radius=0.45,
                location=(px, py - 0.25, D / 2 - 0.3))
    ld = bpy.data.lights.new(f'SparkLight{j}', 'POINT'); ld.color = (1.0, 0.8, 0.45); ld.shadow_soft_size = 0.2
    lo = bpy.data.objects.new(f'SparkLight{j}', ld); scene.collection.objects.link(lo); adopt(lo)
    lo.location = (px, py - 0.4, 0.6)
    sparks.append((glow, ld))
plug_top = (0.0, se_y(0) + 2.6)

# ---------------------------------------------------------------- gears, shaft, eccentric
MOD = 0.2
curve_solid('FixedGear', G.gear_profile(20, 2 * G.E, MOD, False), [circle(0.62)], D / 2 - 0.05, -D / 4 - 0.02,
            M['gear'], bevel=0.03, smooth=False)
shaft_len = D + 4.2
prim('cylinder', 'Shaft', M['shaft'], vertices=48, radius=0.55, depth=shaft_len, location=(0, 0, -D / 2 - 0.6 + shaft_len / 2))
lobe = prim('cylinder', 'EccentricLobe', M['brass'], vertices=96, radius=1.75, depth=D / 2 - 0.1, location=(0, 0, D / 4))

out_disc = adopt(bpy.data.objects.new('OutputDisc', None)); scene.collection.objects.link(out_disc)
out_disc.location = (0, 0, D / 2 + 1.55)
prim('cylinder', 'Disc', M['shaft'], parent=out_disc, vertices=96, radius=1.35, depth=0.35)
prim('cube', 'Marker', M['marker'], parent=out_disc, smooth=False, size=1, location=(0.72, 0, 0.2), scale=(1.05, 0.3, 0.12))

# ---------------------------------------------------------------- rotor
rotor = adopt(bpy.data.objects.new('Rotor', None)); scene.collection.objects.link(rotor)
body = curve_solid('RotorBody', G.rotor_outline_local(64), [G.gear_profile(30, 3 * G.E, MOD, True)], ROTOR_D, 0.0,
                   M['rotor'], bevel=0.05)
body.parent = rotor
for k in range(3):
    a = k * G.TAU / 3
    seal = prim('cube', f'Seal{k}', M['seal'], parent=rotor, smooth=False, size=1,
                location=((G.R - 0.2) * math.cos(a), (G.R - 0.2) * math.sin(a), 0),
                rotation=(0, 0, a), scale=(0.5, 0.18, ROTOR_D + 0.02))

# ---------------------------------------------------------------- chambers (constant topology, updated per frame)
chambers = []
NV = 2 * N_CH
for k in range(3):
    me = bpy.data.meshes.new(f'Chamber{k}')
    verts = [(0, 0, 0)] * (2 * NV)
    faces = [list(range(NV))[::-1], list(range(NV, 2 * NV))]
    faces += [[i, (i + 1) % NV, NV + (i + 1) % NV, NV + i] for i in range(NV)]
    me.from_pydata(verts, [], faces)
    me.materials.append(GAS[k])
    ob = bpy.data.objects.new(f'Chamber{k}', me)
    scene.collection.objects.link(ob)
    chambers.append(adopt(ob))

# ---------------------------------------------------------------- world, lights, backdrop, camera
world = bpy.data.worlds.new('World'); scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links
bg = wn['Background']
env_dir = bpy.utils.system_resource('DATAFILES', path='studiolights/world')
hdr = next((os.path.join(env_dir, f) for f in ('interior.exr', 'studio.exr', 'courtyard.exr') if os.path.exists(os.path.join(env_dir, f))), None)
if hdr:
    env = wn.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(hdr)
    wl.new(env.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 1.3
print('HDRI', hdr)
lp = wn.new('ShaderNodeLightPath'); dark = wn.new('ShaderNodeBackground')
dark.inputs['Color'].default_value = (*srgb('#0b0f17'), 1)
mix = wn.new('ShaderNodeMixShader')
wl.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
wl.new(bg.outputs['Background'], mix.inputs[1]); wl.new(dark.outputs['Background'], mix.inputs[2])
wl.new(mix.outputs['Shader'], wn['World Output'].inputs['Surface'])

def area_light(name, loc, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.size = size; ld.color = color
    ob = bpy.data.objects.new(name, ld); scene.collection.objects.link(ob)
    ob.location = loc
    con = ob.constraints.new('TRACK_TO'); con.target = root
    return ob

area_light('Key', (-16, -30, 20), 30000, 14)
area_light('Fill', (22, -26, 4), 9000, 16, (0.85, 0.9, 1.0))
area_light('Rim', (20, 14, -10), 14000, 10, (0.6, 0.72, 1.0))
area_light('Top', (6, -8, 30), 9000, 18)

# backdrop: radial gradient plane far behind the engine
bd = bpy.data.meshes.new('Backdrop')
bd.from_pydata([(-90, 0, -90), (90, 0, -90), (90, 0, 90), (-90, 0, 90)], [], [[0, 1, 2, 3]])
bdo = bpy.data.objects.new('Backdrop', bd); scene.collection.objects.link(bdo)
bdo.location = (0, 18, 0)
bm_ = bpy.data.materials.new('BackdropMat'); bm_.use_nodes = True
nt = bm_.node_tree; nt.nodes.clear()
tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
mp.inputs['Scale'].default_value = (1 / 40, 1 / 40, 1 / 40)
grad = nt.nodes.new('ShaderNodeTexGradient'); grad.gradient_type = 'SPHERICAL'
ramp = nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color = (*srgb('#07090e'), 1)
ramp.color_ramp.elements[1].color = (*srgb('#33445e'), 1)
ramp.color_ramp.elements[1].position = 0.85
em = nt.nodes.new('ShaderNodeEmission'); out = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], grad.inputs['Vector'])
nt.links.new(grad.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
bd.materials.append(bm_)
bdo.visible_shadow = False

cam_data = bpy.data.cameras.new('Camera')
cam_data.sensor_fit = 'VERTICAL'
cam_data.angle_y = math.radians(30)
cam_data.clip_end = 400
cam = bpy.data.objects.new('Camera', cam_data); scene.collection.objects.link(cam)
scene.camera = cam
target = bpy.data.objects.new('CamTarget', None); scene.collection.objects.link(target)
target.location = (0, 0, -0.6)
con = cam.constraints.new('TRACK_TO'); con.target = target
con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'

# ---------------------------------------------------------------- animation (frame handler)
def three_to_blender(x, y, z):      # three.js (y up, z to viewer) -> Blender (z up, -y to viewer)
    return (x, -z, y)

def mix_col(a, b, w):
    return tuple(a[i] + (b[i] - a[i]) * w for i in range(3))

def chamber_style(phase, progress):
    col, glow = PHASE_COL[phase], 1.6
    if phase == 'power':
        col = mix_col(col, HOT, 0.65 * (1 - progress) ** 4)
        glow = 1.6 + 7.0 * (1 - progress) ** 2.2
    return col, glow

def set_gas(k, col, glow, phase, progress):
    p = GAS[k].node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0, 0, 0, 1)      # unlit: colour comes from emission only
    p.inputs['Emission Color'].default_value = (*col, 1)
    p.inputs['Emission Strength'].default_value = glow

def update(scn, *_):
    f = scn.frame_current + scn.frame_subframe
    t = (f - 1) / FPS
    u = (t % DURATION) / DURATION
    a = u * SHAFT_REVS * G.TAU

    yaw = 0.36 * math.sin(u * G.TAU)
    pitch = 0.2 + 0.05 * math.sin(u * G.TAU * 2)
    dist = 83
    cam.location = three_to_blender(dist * math.sin(yaw) * math.cos(pitch), dist * math.sin(pitch),
                                    dist * math.cos(yaw) * math.cos(pitch))

    cx, cy = G.rotor_centre(a)
    rotor.location = (cx, cy, 0)
    rotor.rotation_euler = (0, 0, a / 3)
    lobe.location.x, lobe.location.y = cx, cy
    out_disc.rotation_euler = (0, 0, a)

    spark = 0.0
    half = (ROTOR_D - 0.1) / 2
    for k, ob in enumerate(chambers):
        poly = G.chamber_polygon(a, k, N_CH)
        co = [c for (x, y) in poly for c in (x, y, -half)] + [c for (x, y) in poly for c in (x, y, half)]
        ob.data.vertices.foreach_set('co', co)
        ob.data.update()
        phase, progress, _ = G.chamber_phase(a, k)
        col, glow = chamber_style(phase, progress)
        set_gas(k, col, glow, phase, progress)
        if phase == 'power':
            spark = max(spark, max(0.0, 1 - progress / 0.12))
        if phase == 'compression' and progress > 0.94:
            spark = max(spark, (progress - 0.94) / 0.06)
    for glow_ob, ld in sparks:
        glow_ob.scale = (spark + 1e-4,) * 3
        ld.energy = 6000 * spark

    fu = (t % 1.5) / 1.5
    for cone, kind, i, x, y0 in flow_cones:
        s = (fu + i / 3) % 1
        if kind == 'exhaust':
            s = 1 - s
        cone.location = (x, y0 - 2.2 + s * 2.0, 0)
        cone.scale = (max(math.sin(s * math.pi), 1e-3),) * 3

bpy.app.handlers.frame_change_pre.clear()
bpy.app.handlers.frame_change_pre.append(update)

# ---------------------------------------------------------------- render settings
r = scene.render
r.engine = 'BLENDER_EEVEE_NEXT'
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.use_motion_blur = True
r.motion_blur_shutter = 0.5
ee = scene.eevee
ee.taa_render_samples = int(arg('--samples', 32))
ee.use_raytracing = True
ee.use_shadows = True
scene.view_settings.view_transform = arg('--view', 'AgX')
scene.view_settings.look = 'AgX - Punchy'
scene.view_settings.exposure = float(arg('--exposure', 0.0))

# compositor: soft bloom
scene.use_nodes = True
ct = scene.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers'); comp = ct.nodes.new('CompositorNodeComposite')
glare = ct.nodes.new('CompositorNodeGlare'); glare.glare_type = 'FOG_GLOW'
for attr, val in (('threshold', 1.0), ('size', 8), ('quality', 'HIGH'), ('mix', -0.5)):
    try:
        setattr(glare, attr, val)
    except (AttributeError, TypeError):
        pass
ct.links.new(rl.outputs['Image'], glare.inputs['Image'])
ct.links.new(glare.outputs['Image'], comp.inputs['Image'])

# ---------------------------------------------------------------- labels (projected positions for the HTML text layer)
if __name__ != '__main__':      # imported by build_cinematic.py: scene only
    raise SystemExit
def project_local(x, y, z):
    w = root.matrix_world @ Vector((x, y, z))
    p = world_to_camera_view(scene, cam, w)
    return [round(p.x * 1080, 1), round((1 - p.y) * 1920, 1)]

def labels_for_frame(fr):
    scene.frame_set(fr)
    bpy.context.view_layer.update()
    t = (fr - 1) / FPS
    a = (t % DURATION) / DURATION * SHAFT_REVS * G.TAU
    chs = []
    for k in range(3):
        _, gx, gy = G.area_centroid(G.chamber_polygon(a, k, N_CH))
        phase, _, _ = G.chamber_phase(a, k)
        chs.append({'phase': phase, 'xy': project_local(gx, gy, ROTOR_D / 2 + 0.1)})
    return {
        'chambers': chs,
        'intake': project_local(port_ends['intake'][0], port_ends['intake'][1] - 2.6, 0),
        'exhaust': project_local(port_ends['exhaust'][0], port_ends['exhaust'][1] - 2.6, 0),
        'plugs': project_local(plug_top[0] + 1.6, plug_top[1] - 0.6, 0),
    }

frames_arg = arg('--frames')
frames = [int(x) for x in frames_arg.split(',')] if frames_arg else list(range(1, NFRAMES + 1))

labels = {fr: labels_for_frame(fr) for fr in (range(1, NFRAMES + 1) if not frames_arg else frames)}
with open(os.path.join(OUT, 'labels.json'), 'w') as fh:
    json.dump(labels, fh)

if '--save' in argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'wankel.blend'))

import time
for fr in frames:
    t0 = time.time()
    if '--resume' in argv and os.path.exists(os.path.join(FRAMES_DIR, f'f_{fr:04d}.png')):
        continue
    scene.frame_set(fr)
    r.filepath = os.path.join(FRAMES_DIR, f'f_{fr:04d}.png')
    bpy.ops.render.render(write_still=True)
    print(f'FRAME {fr} {time.time() - t0:.1f}s', flush=True)
