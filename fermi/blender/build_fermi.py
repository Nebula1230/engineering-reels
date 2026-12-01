"""Fermi paradox reel: a procedural spiral galaxy colonised by self-replicating probes.

  blender -b --factory-startup -P blender/build_fermi.py -- [--stills 2.0,9.0,16.0] [--samples 32] [--save] [--resume]

Scale: 1 Blender unit = 1,000 light-years (disc ~100 units across).
Spread: Dijkstra over a k-nearest-neighbour star graph (hop = travel + stopover to build copies),
rescaled so the 99.5th-percentile star is reached at 10 million years.
Writes out/frames/f_####.png and out/frames.json (sim time + projected marker per frame).
"""
import bpy, math, os, sys, json, time, heapq
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out')
FRAMES = os.path.join(OUT, 'frames')
os.makedirs(FRAMES, exist_ok=True)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default

FPS, DURATION = 30, 35.0
NFRAMES = int(FPS * DURATION)
SIM_START, SIM_END, SIM_MYR = 7.5, 17.5, 10.0     # video seconds -> 0..10 Myr
FADE_START, FADE_END = 21.5, 23.5                 # colonised lights go out

def sim_time(t):
    s = min(max((t - SIM_START) / (SIM_END - SIM_START), 0.0), 1.0)
    return SIM_MYR * s ** 2.4

def visible(t):
    return 1.0 - min(max((t - FADE_START) / (FADE_END - FADE_START), 0.0), 1.0)

def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

# ======================================================================== galaxy
rng = np.random.default_rng(7)
B = math.tan(math.radians(13))          # spiral pitch
R0 = 4.0

def arm_stars(n, offset, spread):
    r = np.clip(R0 + rng.exponential(13, n), R0, 52)
    th = np.log(r / R0) / B + offset + rng.normal(0, 1, n) * (0.10 + spread / r)
    z = rng.normal(0, 1, n) * (0.3 + 0.6 * np.exp(-r / 6))
    return np.c_[r * np.cos(th), r * np.sin(th), z]

parts = []
for off, n in ((0, 15000), (math.pi, 15000), (math.pi / 2, 5000), (3 * math.pi / 2, 5000)):
    parts.append(arm_stars(n, off, 2.6))
n_arm = sum(len(p) for p in parts)
r = 1 + rng.exponential(15, 12000); th = rng.uniform(0, 2 * math.pi, 12000)
parts.append(np.c_[np.clip(r, 0, 55) * np.cos(th), np.clip(r, 0, 55) * np.sin(th), rng.normal(0, 0.45, 12000)])
bul = rng.normal(0, 1, (7000, 3)) * [4.6, 2.9, 2.3]
rot = math.radians(25)
bul[:, :2] = bul[:, :2] @ np.array([[math.cos(rot), math.sin(rot)], [-math.sin(rot), math.cos(rot)]])
parts.append(bul)
P = np.vstack(parts).astype(np.float64)
N = len(P)
kind = np.r_[np.zeros(n_arm), np.ones(12000), 2 * np.ones(7000)]

pal_arm = np.array([srgb('#a9c4ff'), srgb('#fff4e8'), srgb('#ffb36b')])
pal_core = np.array([srgb('#ffd9a0'), srgb('#ffe9c9'), srgb('#ffb36b')])
pick = rng.choice(3, N, p=[0.4, 0.42, 0.18])
COL = np.where((kind == 2)[:, None], pal_core[pick], pal_arm[pick])
SIZE = np.clip(rng.lognormal(math.log(0.075), 0.45, N), 0.035, 0.32)
giants = rng.random(N) < 0.012
SIZE[giants] *= 2.2
print('STARS', N)

# ======================================================================== spread simulation
t0 = time.time()
K = 7
CELL = 1.5
keys = np.floor(P[:, :2] / CELL).astype(np.int64)
grid = {}
for i, (gx, gy) in enumerate(keys):
    grid.setdefault((gx, gy), []).append(i)
grid = {k: np.array(v) for k, v in grid.items()}
nbrs = [[] for _ in range(N)]
for (gx, gy), idx in grid.items():
    cand = np.concatenate([grid[(gx + dx, gy + dy)] for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (gx + dx, gy + dy) in grid])
    d = np.linalg.norm(P[idx][:, None, :] - P[cand][None, :, :], axis=2)
    d[d == 0] = np.inf
    kk = min(K, len(cand) - 1)
    if kk <= 0:
        continue
    near = np.argpartition(d, kk - 1, axis=1)[:, :kk]
    for row, i in enumerate(idx):
        for j in near[row]:
            dist = d[row, j]
            if np.isfinite(dist):
                nbrs[i].append((int(cand[j]), float(dist)))
                nbrs[int(cand[j])].append((int(i), float(dist)))   # symmetric

# origin: an arm star ~26,000 ly from the centre
target = np.array([26 * math.cos(math.log(26 / R0) / B), 26 * math.sin(math.log(26 / R0) / B), 0])
arm_idx = np.where(kind == 0)[0]
ORIGIN = int(arm_idx[np.argmin(np.linalg.norm(P[arm_idx] - target, axis=1))])

sun_target = np.array([26 * math.cos(math.radians(-58)), 26 * math.sin(math.radians(-58)), 0])
disc_idx = np.where(kind == 1)[0]
SUN = int(disc_idx[np.argmin(np.linalg.norm(P[disc_idx] - sun_target, axis=1))])
STOP = 0.18 * rng.uniform(0.5, 1.6, N)        # time to build new probes at each star
T = np.full(N, np.inf); T[ORIGIN] = 0.0
parent = np.full(N, -1)
heap = [(0.0, ORIGIN)]
while heap:
    tc, i = heapq.heappop(heap)
    if tc > T[i]:
        continue
    for j, dist in nbrs[i]:
        tj = tc + STOP[i] + dist
        if tj < T[j]:
            T[j] = tj; parent[j] = i
            heapq.heappush(heap, (tj, j))
finite = np.isfinite(T)
scale = SIM_MYR / np.percentile(T[finite], 99.5)
T[finite] *= scale
T[~finite] = SIM_MYR * rng.uniform(0.97, 1.0, (~finite).sum())
T = np.minimum(T, SIM_MYR * rng.uniform(0.985, 1.0, N))
print(f'SIM {time.time() - t0:.1f}s reached={finite.mean():.4f} origin={ORIGIN} at {P[ORIGIN].round(2)} sun={SUN} at {P[SUN].round(2)} r={np.linalg.norm(P[SUN][:2]):.1f}')

# first probe flights (for the close-up)
order = np.argsort(T)
FLIGHTS = []
for j in order[1:90]:
    i = parent[j]
    if i < 0:
        continue
    dist = float(np.linalg.norm(P[j] - P[i]))
    FLIGHTS.append((P[i].copy(), P[j].copy(), T[j] - dist * scale, T[j]))

# ======================================================================== scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, NFRAMES

def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    return m, nt

# ---- stars: points + geometry nodes instancing
me = bpy.data.meshes.new('StarPoints')
me.vertices.add(N)
me.vertices.foreach_set('co', P.astype(np.float32).ravel())
for name, data, typ in (('tcol', T, 'FLOAT'), ('size', SIZE, 'FLOAT')):
    a = me.attributes.new(name, typ, 'POINT'); a.data.foreach_set('value', data.astype(np.float32))
ca = me.attributes.new('col', 'FLOAT_COLOR', 'POINT')
ca.data.foreach_set('color', np.c_[COL, np.ones(N)].astype(np.float32).ravel())
stars = bpy.data.objects.new('Stars', me); scene.collection.objects.link(stars)

smat, nt = node_mat('StarMat')
def nn(t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n
def attr(name):
    return nn('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name=name)
def math_(op, a=None, b=None):
    n = nn('ShaderNodeMath', operation=op)
    for sock, v in ((0, a), (1, b)):
        if isinstance(v, (int, float)):
            n.inputs[sock].default_value = v
        elif v is not None:
            nt.links.new(v, n.inputs[sock])
    return n.outputs[0]
sim = nn('ShaderNodeValue', name='SimTime', label='SimTime')
vis = nn('ShaderNodeValue', name='Visible', label='Visible'); vis.outputs[0].default_value = 1
a_col, a_t = attr('col'), attr('tcol')
colonised = math_('GREATER_THAN', sim.outputs[0], a_t.outputs['Fac'])
age = math_('SUBTRACT', sim.outputs[0], a_t.outputs['Fac'])
flash = math_('MULTIPLY', math_('EXPONENT', math_('MULTIPLY', age, -1 / 0.25)), colonised)
c = math_('MULTIPLY', colonised, vis.outputs[0])
f = math_('MULTIPLY', flash, vis.outputs[0])
GREEN = srgb('#39ff9f')
# ShaderNodeMix (RGBA): inputs[0]=Factor, [6]=A colour, [7]=B colour; outputs[2]=colour Result
mix1 = nn('ShaderNodeMix', data_type='RGBA')
nt.links.new(c, mix1.inputs[0]); nt.links.new(a_col.outputs['Color'], mix1.inputs[6])
mix1.inputs[7].default_value = (*GREEN, 1)
mix2 = nn('ShaderNodeMix', data_type='RGBA')
nt.links.new(math_('MULTIPLY', f, 0.7), mix2.inputs[0]); nt.links.new(mix1.outputs[2], mix2.inputs[6])
mix2.inputs[7].default_value = (1, 1, 1, 1)
strength = math_('MULTIPLY', math_('ADD', math_('MULTIPLY', f, 6.0), 1.0), math_('ADD', math_('MULTIPLY', c, 0.9), 1.0))
boost = nn('ShaderNodeValue', name='Boost', label='Boost'); boost.outputs[0].default_value = 1
strength = math_('MULTIPLY', math_('MULTIPLY', strength, 4.0), boost.outputs[0])
em = nn('ShaderNodeEmission')
nt.links.new(mix2.outputs[2], em.inputs['Color']); nt.links.new(strength, em.inputs['Strength'])
out = nn('ShaderNodeOutputMaterial'); nt.links.new(em.outputs[0], out.inputs['Surface'])

gn = bpy.data.node_groups.new('StarInstancer', 'GeometryNodeTree')
gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
size_sock = gn.interface.new_socket('SizeMul', in_out='INPUT', socket_type='NodeSocketFloat')
size_sock.default_value = 1.0
gi, go = gn.nodes.new('NodeGroupInput'), gn.nodes.new('NodeGroupOutput')
ico = gn.nodes.new('GeometryNodeMeshIcoSphere'); ico.inputs['Radius'].default_value = 1; ico.inputs['Subdivisions'].default_value = 2
sz = gn.nodes.new('GeometryNodeInputNamedAttribute'); sz.data_type = 'FLOAT'; sz.inputs['Name'].default_value = 'size'
inst = gn.nodes.new('GeometryNodeInstanceOnPoints')
setm = gn.nodes.new('GeometryNodeSetMaterial'); setm.inputs['Material'].default_value = smat
gn.links.new(gi.outputs[0], inst.inputs['Points'])
gn.links.new(ico.outputs['Mesh'], setm.inputs['Geometry'])
gn.links.new(setm.outputs['Geometry'], inst.inputs['Instance'])
smul = gn.nodes.new('ShaderNodeMath'); smul.operation = 'MULTIPLY'
gn.links.new(sz.outputs['Attribute'], smul.inputs[0]); gn.links.new(gi.outputs['SizeMul'], smul.inputs[1])
gn.links.new(smul.outputs[0], inst.inputs['Scale'])
gn.links.new(inst.outputs['Instances'], go.inputs[0])
mod = stars.modifiers.new('Stars', 'NODES'); mod.node_group = gn

# ---- diffuse galaxy glow: procedural spiral on a disc (additive)
bpy.ops.mesh.primitive_plane_add(size=130)
glow = bpy.context.active_object; glow.name = 'GalaxyGlow'
gm, nt = node_mat('GlowMat')
gm.surface_render_method = 'BLENDED'
tc = nn('ShaderNodeTexCoord')
sep = nn('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
x, y = sep.outputs['X'], sep.outputs['Y']
rr = math_('SQRT', math_('ADD', math_('MULTIPLY', x, x), math_('MULTIPLY', y, y)))
ang = math_('ARCTAN2', y, x)
phase = math_('SUBTRACT', ang, math_('DIVIDE', math_('LOGARITHM', math_('DIVIDE', math_('MAXIMUM', rr, 0.5), R0), math.e), B))
arms = math_('POWER', math_('ADD', math_('MULTIPLY', math_('COSINE', math_('MULTIPLY', phase, 2.0)), 0.5), 0.5), 5.0)
disc = math_('EXPONENT', math_('MULTIPLY', rr, -1 / 13))
noise = nn('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.09; noise.inputs['Detail'].default_value = 8
nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
dust = math_('ADD', math_('MULTIPLY', noise.outputs['Fac'], 1.2), -0.1)
dens = math_('MULTIPLY', math_('MULTIPLY', disc, math_('ADD', math_('MULTIPLY', arms, 1.0), 0.18)), dust)
bulge = math_('EXPONENT', math_('MULTIPLY', math_('MULTIPLY', rr, rr), -1 / 22))
col_mix = nn('ShaderNodeMix', data_type='RGBA')
nt.links.new(bulge, col_mix.inputs[0])
col_mix.inputs[6].default_value = (*srgb('#6f8fd6'), 1); col_mix.inputs[7].default_value = (*srgb('#ffcf8a'), 1)
gstrength = math_('MULTIPLY', math_('ADD', dens, math_('MULTIPLY', bulge, 2.2)), 0.55)
gem = nn('ShaderNodeEmission'); nt.links.new(col_mix.outputs[2], gem.inputs['Color']); nt.links.new(gstrength, gem.inputs['Strength'])
tr = nn('ShaderNodeBsdfTransparent'); add = nn('ShaderNodeAddShader')
nt.links.new(gem.outputs[0], add.inputs[0]); nt.links.new(tr.outputs[0], add.inputs[1])
gout = nn('ShaderNodeOutputMaterial'); nt.links.new(add.outputs[0], gout.inputs['Surface'])
glow.data.materials.append(gm)

# ---- distant background stars
bg_n = 4000
v = rng.normal(0, 1, (bg_n, 3)); v /= np.linalg.norm(v, axis=1)[:, None]; v *= 320
bme = bpy.data.meshes.new('BgPoints'); bme.vertices.add(bg_n); bme.vertices.foreach_set('co', v.astype(np.float32).ravel())
a = bme.attributes.new('tcol', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.full(bg_n, 1e9, np.float32))
a = bme.attributes.new('size', 'FLOAT', 'POINT'); a.data.foreach_set('value', rng.uniform(0.12, 0.35, bg_n).astype(np.float32))
a = bme.attributes.new('col', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.tile([0.6, 0.65, 0.8, 1], bg_n).astype(np.float32))
bgo = bpy.data.objects.new('Background', bme); scene.collection.objects.link(bgo)
m2 = bgo.modifiers.new('Stars', 'NODES'); m2.node_group = gn

# ---- origin marker ring + probes
O = Vector(P[ORIGIN])
bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.025, location=O)
ring = bpy.context.active_object; ring.name = 'OriginRing'
rm, nt = node_mat('RingMat'); e = nn('ShaderNodeEmission'); e.inputs['Color'].default_value = (*GREEN, 1)
e.inputs['Strength'].default_value = 8; o = nn('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
ring.data.materials.append(rm)

S = Vector(P[SUN])
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, segments=24, ring_count=12, location=S)
sun = bpy.context.active_object; sun.name = 'Sun'
sm_, nt = node_mat('SunMat'); e = nn('ShaderNodeEmission'); e.inputs['Color'].default_value = (*srgb('#ffd27a'), 1)
e.inputs['Strength'].default_value = 30; o = nn('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
sun.data.materials.append(sm_)
bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.02, location=S)
sun_ring = bpy.context.active_object; sun_ring.name = 'SunRing'
sr, nt = node_mat('SunRingMat'); e = nn('ShaderNodeEmission'); e.inputs['Color'].default_value = (*srgb('#ffd166'), 1)
e.inputs['Strength'].default_value = 6; o = nn('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
sun_ring.data.materials.append(sr)

pm, nt = node_mat('ProbeMat'); e = nn('ShaderNodeEmission'); e.inputs['Color'].default_value = (0.85, 1, 0.92, 1)
e.inputs['Strength'].default_value = 25; o = nn('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
probes = []
for k in range(len(FLIGHTS)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, segments=12, ring_count=6)
    p = bpy.context.active_object; p.name = f'Probe{k}'; p.data.materials.append(pm)
    probes.append(p)

# ---- world, camera
world = bpy.data.worlds.new('World'); scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (*srgb('#020306'), 1)
cam_data = bpy.data.cameras.new('Camera'); cam_data.sensor_fit = 'AUTO'; cam_data.clip_end = 1000
cam = bpy.data.objects.new('Camera', cam_data); scene.collection.objects.link(cam); scene.camera = cam
look = bpy.data.objects.new('Look', None); scene.collection.objects.link(look)
tt = cam.constraints.new('TRACK_TO'); tt.target = look; tt.track_axis = 'TRACK_NEGATIVE_Z'; tt.up_axis = 'UP_Y'
cam_data.dof.use_dof = True; cam_data.dof.focus_object = look; cam_data.dof.aperture_blades = 0

Ov = np.array(O)
Sv = P[SUN].copy()
KEYS = [  # t, camera pos, look-at, lens, f-stop
    (0.0,  np.array([56, -78, 11]),            np.array([0, 0, 0]),   28, 3.0),
    (3.5,  np.array([30, -112, 52]),           np.array([0, 0, 0]),   28, 2.0),
    (7.5,  Ov + np.array([7, -17, 7.5]),       Ov,                    35, 2.2),
    (10.5, Ov + np.array([13, -30, 16]),       Ov * 0.8,              35, 3.0),
    (17.5, np.array([0, -78, 98]),             np.array([0, -3, 0]),  28, 2.5),
    (21.5, np.array([-34, -84, 80]),           np.array([0, 0, 0]),   28, 2.5),
    (26.0, np.array([-70, -88, 26]),           np.array([0, 0, 0]),   28, 2.5),
    (30.5, Sv + np.array([-15, -27, 13]),      Sv * 0.6,              30, 2.5),   # glide towards the Sun
    (35.0, Sv + np.array([-4.5, -9, 3.8]),     Sv,                    40, 2.0),   # alone with the Sun
]
def catmull(p0, p1, p2, p3, s):
    return 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s * s + (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3)
def cam_at(t):
    i = max(0, min(len(KEYS) - 2, max(j for j in range(len(KEYS)) if KEYS[j][0] <= t)))
    k0, k1, k2, k3 = KEYS[max(i - 1, 0)], KEYS[i], KEYS[i + 1], KEYS[min(i + 2, len(KEYS) - 1)]
    s = (t - k1[0]) / (k2[0] - k1[0])
    s = s * s * (3 - 2 * s) * 0.35 + s * 0.65          # gentle ease inside each segment
    return [catmull(k0[n], k1[n], k2[n], k3[n], s) for n in (1, 2, 3, 4)]

def update(scn, *_):
    t = (scn.frame_current + scn.frame_subframe - 1) / FPS
    T_now, V = sim_time(t), visible(t)
    smat.node_tree.nodes['SimTime'].outputs[0].default_value = T_now
    smat.node_tree.nodes['Visible'].outputs[0].default_value = V
    pos, lk, lens, fstop = cam_at(t)
    cam.location = tuple(pos); look.location = tuple(lk)
    cam_data.lens = float(lens); cam_data.dof.aperture_fstop = float(fstop)
    # stars are points of light: shrink them when the camera is close, brighten to compensate
    mul = min(max(np.linalg.norm(pos - lk) / 110, 0.16), 1.0)
    mod[size_sock.identifier] = mul
    dim = 1 - 0.5 * min(max((t - 30.0) / 3.0, 0.0), 1.0)          # isolate the Sun at the end
    smat.node_tree.nodes['Boost'].outputs[0].default_value = mul ** -0.6 * dim
    on = min(max((t - 26.0) / 1.0, 0.0), 1.0)
    sun.scale = (max(on, 1e-4) * (1 + 0.6 * mul),) * 3
    pulse = 1 + 0.12 * math.sin(t * 2.4)
    sun_ring.scale = ((0.25 + 0.9 * mul) * pulse * max(on, 1e-4),) * 3
    rs = min(max((t - 6.3) / 1.4, 0.0), 1.0)
    ring.scale = (0.3 + 2.2 * rs,) * 3 if 6.3 < t < 9.5 else (1e-4,) * 3
    rm.node_tree.nodes['Emission'].inputs['Strength'].default_value = 8 * (1 - rs) + 1.5
    for p, (a, b, dep, arr) in zip(probes, FLIGHTS):
        if dep <= T_now <= arr and t < 13:
            u = (T_now - dep) / max(arr - dep, 1e-9)
            p.location = tuple(a + (b - a) * u); p.scale = (1, 1, 1)
        else:
            p.scale = (1e-4,) * 3

bpy.app.handlers.frame_change_pre.clear()
bpy.app.handlers.frame_change_pre.append(update)

# ---- render settings
r = scene.render
r.engine = 'BLENDER_EEVEE_NEXT'
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
scene.eevee.taa_render_samples = int(arg('--samples', 32))
scene.eevee.use_shadows = False
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Punchy'
scene.use_nodes = True
ct = scene.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers'); comp = ct.nodes.new('CompositorNodeComposite')
glare = ct.nodes.new('CompositorNodeGlare'); glare.glare_type = 'FOG_GLOW'
for k_, v_ in (('threshold', 0.6), ('size', 9), ('quality', 'HIGH'), ('mix', -0.2)):
    try:
        setattr(glare, k_, v_)
    except (AttributeError, TypeError):
        pass
ct.links.new(rl.outputs['Image'], glare.inputs['Image']); ct.links.new(glare.outputs['Image'], comp.inputs['Image'])

if '--save' in argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'fermi.blend'))

# ---- per-frame data for the text layer
def proj(vec):
    p = world_to_camera_view(scene, cam, Vector(vec))
    return [round(p.x * 1080, 1), round((1 - p.y) * 1920, 1), p.z > 0]
frames_meta = {}
for fr in range(1, NFRAMES + 1):
    t = (fr - 1) / FPS
    pos, lk, lens, fstop = cam_at(t)
    cam.location = tuple(pos); look.location = tuple(lk); cam_data.lens = float(lens)
    bpy.context.view_layer.update()
    frames_meta[fr] = {'sim': round(sim_time(t), 5), 'origin': proj(O), 'sun': proj(S)}
with open(os.path.join(OUT, 'frames.json'), 'w') as fh:
    json.dump(frames_meta, fh)

# ---- render
stills = arg('--stills')
todo = [int(round(float(s) * FPS)) + 1 for s in stills.split(',')] if stills else range(1, NFRAMES + 1)
for fr in todo:
    path = os.path.join(FRAMES, f'f_{fr:04d}.png')
    if '--resume' in argv and os.path.exists(path):
        continue
    t1 = time.time()
    scene.frame_set(fr)
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f'FRAME {fr} {time.time() - t1:.1f}s', flush=True)
