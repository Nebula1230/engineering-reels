"""Saturn flyby, 5 s, 1080x1920 (Instagram Reel). Preview stills only.

  blender -b --factory-startup -P saturn_flyby.py -- --out <dir> [--times 0.6,4.4] [--samples 32] [--scale 100]

Units: 1 BU = 10 km (Saturn units); the probe is a stylised foreground object (see notes.md).
World frame = Saturn frame: +Z = Saturn's true spin pole, +X = projection of the Sun direction on the
equator plane. Sun direction and star orientation come from real data (JPL Horizons, Saturn pole
RA/Dec from IAU, Hipparcos stars), for 2017-05-24 (northern summer solstice, sun 26.7 deg above the rings).
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion

SK = os.path.expanduser('~/Documents/engineering-reels/.claude/skills')
sys.path.insert(0, SK + '/real-sky/scripts'); sys.path.insert(0, SK + '/celestial-bodies/scripts')
import blender_sky as bs
import bodies as bd

ASSETS = os.path.expanduser('~/Documents/engineering-reels/voyager/assets')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d):
    return argv[argv.index(k) + 1] if k in argv else d
OUT = arg('--out', '.')
TIMES = [float(x) for x in arg('--times', '0.6,4.4').split(',')]
FPS, DUR = 30, 5.0

# ------------------------------------------------------------------ real geometry (truth layer)
EPS = math.radians(23.4393)
def eq2ecl(ra, dec):
    ra, dec = math.radians(ra), math.radians(dec)
    x, y, z = math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)
    return np.array([x, math.cos(EPS) * y + math.sin(EPS) * z, -math.sin(EPS) * y + math.cos(EPS) * z])
POLE = eq2ecl(40.589, 83.537)                                       # Saturn north pole (IAU), ecliptic frame
SAT_HELIO = np.array([-1.123054476769834, -9.991784126410122, 0.2183699282913393])   # JPL Horizons, 2017-05-24 (AU)
SUN_DIR = -SAT_HELIO / np.linalg.norm(SAT_HELIO)                    # direction Saturn -> Sun, ecliptic
ex = SUN_DIR - POLE * SUN_DIR.dot(POLE); ex /= np.linalg.norm(ex)
ey = np.cross(POLE, ex)
R = np.stack([ex, ey, POLE])                                         # ecliptic -> Saturn frame (rows)
L = Vector(tuple(R @ SUN_DIR))                                       # sun direction in Saturn frame
SUN_ELEV = math.degrees(math.asin(L.z))
print(f'[geom] sun elevation above ring plane = {SUN_ELEV:.2f} deg (expected ~26.7 at the 2017 solstice)')

R_EQ, R_POL = 6026.8, 5436.4                                         # 1-bar radii, 10 km units
R_IN, R_OUT = 7450.0, 14022.0                                        # ring texture span (74,500 - 140,220 km)

# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = int(arg('--scale', 100))
scene.render.fps = FPS; scene.frame_start, scene.frame_end = 1, int(FPS * DUR)
scene.eevee.taa_render_samples = int(arg('--samples', 32))
scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Punchy'
scene.view_settings.exposure = float(arg('--exposure', 0.0))
scene.render.image_settings.file_format = 'PNG'

cam_data = bpy.data.cameras.new('Camera'); cam_data.clip_start = 0.5; cam_data.clip_end = 1e6
cam_data.sensor_fit = 'VERTICAL'; cam_data.angle = math.radians(float(arg('--vfov', 52)))
cam = bpy.data.objects.new('Camera', cam_data); scene.collection.objects.link(cam); scene.camera = cam
bs.set_scene(scene, cam); bd.set_scene(scene, cam)

# real sky, rotated into the Saturn frame; sparse because the planet is the hero
sky = bs.build_sky(R=R, radius=9e5, milky=float(arg('--milky', 0.08)), size_k=0.55)

sun = bd.add_sun(tuple(L), strength=float(arg('--sun', 4.5)), color=(1.0, 0.98, 0.95))

def nm(nt, op, a, b=None):
    return bd.math_node(nt, op, a, b)

def vmath(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeVectorMath'); n.operation = op
    for i, v in ((0, a), (1, b)):
        if v is None: continue
        if isinstance(v, (tuple, list)): n.inputs[i].default_value = v
        else: nt.links.new(v, n.inputs[i])
    return n

# ---- Saturn: textured oblate globe, poles on Z, analytic ring shadow
bpy.ops.mesh.primitive_uv_sphere_add(radius=R_EQ, segments=256, ring_count=128, location=(0, 0, 0))
sat = bpy.context.active_object; sat.name = 'Saturn'; bpy.ops.object.shade_smooth()
sat.scale = (1, 1, R_POL / R_EQ); sat.rotation_euler = (0, 0, math.radians(200))   # spin only; never tilt the poles off Z
m, nt = bd.node_mat('SaturnMat')
img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(ASSETS + '/8k_saturn.jpg')
geo = nt.nodes.new('ShaderNodeNewGeometry')
sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Position'], sep.inputs[0])
# t = -P.z / L.z ; H = P + t L ; r = |H.xy| ; u = (r - R_IN)/(R_OUT - R_IN)
tpar = nm(nt, 'DIVIDE', nm(nt, 'MULTIPLY', sep.outputs['Z'], -1.0), L.z)
hx = nm(nt, 'ADD', sep.outputs['X'], nm(nt, 'MULTIPLY', tpar, L.x))
hy = nm(nt, 'ADD', sep.outputs['Y'], nm(nt, 'MULTIPLY', tpar, L.y))
rr = nm(nt, 'SQRT', nm(nt, 'ADD', nm(nt, 'MULTIPLY', hx, hx), nm(nt, 'MULTIPLY', hy, hy)))
u = nm(nt, 'DIVIDE', nm(nt, 'SUBTRACT', rr, R_IN), R_OUT - R_IN)
cmb = nt.nodes.new('ShaderNodeCombineXYZ'); nt.links.new(u, cmb.inputs['X']); cmb.inputs['Y'].default_value = 0.5
rimg = nt.nodes.new('ShaderNodeTexImage'); rimg.image = bpy.data.images.load(ASSETS + '/8k_saturn_ring_alpha.png'); rimg.extension = 'CLIP'
nt.links.new(cmb.outputs[0], rimg.inputs['Vector'])
front = nm(nt, 'GREATER_THAN', tpar, 0.0)
occl = nm(nt, 'MULTIPLY', nm(nt, 'MULTIPLY', rimg.outputs['Alpha'], front), 0.92)
shadow = nm(nt, 'SUBTRACT', 1.0, occl)
cmul = nt.nodes.new('ShaderNodeMix'); cmul.data_type = 'RGBA'; cmul.blend_type = 'MULTIPLY'; cmul.inputs[0].default_value = 1.0
nt.links.new(img.outputs['Color'], cmul.inputs[6])
sh3 = nt.nodes.new('ShaderNodeCombineXYZ')
for k in ('X', 'Y', 'Z'): nt.links.new(shadow, sh3.inputs[k])
nt.links.new(sh3.outputs[0], cmul.inputs[7])
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.inputs['Roughness'].default_value = 0.95
nt.links.new(cmul.outputs[2], bsdf.inputs['Base Color'])
lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.1
em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*bd.srgb('#ffdcae'), 1)
nt.links.new(nm(nt, 'MULTIPLY', lw.outputs['Fresnel'], float(arg('--rim', 0.12))), em.inputs['Strength'])
ad = nt.nodes.new('ShaderNodeAddShader'); nt.links.new(bsdf.outputs[0], ad.inputs[0]); nt.links.new(em.outputs[0], ad.inputs[1])
o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(ad.outputs[0], o.inputs['Surface'])
sat.data.materials.append(m); sat.visible_shadow = False

# ---- Rings: radial-UV annulus in the equatorial plane, analytic planet shadow, forward-scatter translucency
rings = bd.ring_mesh(R_IN, R_OUT, ASSETS + '/8k_saturn_ring_alpha.png', segs=720)
rings.visible_shadow = False
rm = rings.data.materials[0]; nt = rm.node_tree
rimg2 = [n for n in nt.nodes if n.type == 'TEX_IMAGE'][0]
pb = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
geo = nt.nodes.new('ShaderNodeNewGeometry')
Ls = Vector((L.x, L.y, L.z * R_EQ / R_POL))                         # oblate globe -> unit sphere space
a_ = Ls.dot(Ls)
b = vmath(nt, 'DOT_PRODUCT', geo.outputs['Position'], tuple(Ls)).outputs['Value']
p2 = vmath(nt, 'DOT_PRODUCT', geo.outputs['Position'], geo.outputs['Position']).outputs['Value']
dperp = nm(nt, 'SQRT', nm(nt, 'MAXIMUM', nm(nt, 'SUBTRACT', p2, nm(nt, 'DIVIDE', nm(nt, 'MULTIPLY', b, b), a_)), 0.0))
lit_geo = nm(nt, 'MINIMUM', nm(nt, 'MAXIMUM', nm(nt, 'DIVIDE', nm(nt, 'SUBTRACT', dperp, R_EQ - 25.0), 50.0), 0.0), 1.0)
behind = nm(nt, 'GREATER_THAN', b, 0.0)                              # b > 0: sunward of the planet, never shadowed
rshadow = nm(nt, 'MAXIMUM', lit_geo, behind)
tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0
nt.links.new(rimg2.outputs['Color'], tint.inputs[6])
s3 = nt.nodes.new('ShaderNodeCombineXYZ')
gain = nm(nt, 'MULTIPLY', rshadow, float(arg('--ringgain', 3.0)))
for k in ('X', 'Y', 'Z'): nt.links.new(gain, s3.inputs[k])
nt.links.new(s3.outputs[0], tint.inputs[7])
nt.links.new(tint.outputs[2], pb.inputs['Base Color'])
tr = nt.nodes.new('ShaderNodeBsdfTranslucent'); nt.links.new(tint.outputs[2], tr.inputs['Color'])
mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = float(arg('--ringtrans', 0.35))
nt.links.new(pb.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
for l_ in list(pb.inputs['Alpha'].links): nt.links.remove(l_)
pb.inputs['Alpha'].default_value = 1.0                               # coverage applied once, after the BSDF mix
tp = nt.nodes.new('ShaderNodeBsdfTransparent'); cov = nt.nodes.new('ShaderNodeMixShader')
nt.links.new(rimg2.outputs['Alpha'], cov.inputs['Fac']); nt.links.new(tp.outputs[0], cov.inputs[1]); nt.links.new(mx.outputs[0], cov.inputs[2])
nt.links.new(cov.outputs[0], out.inputs['Surface'])

# ---- Voyager-class probe (NASA model), stylised foreground; dish (+Z of the model) points at the Sun/Earth
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=ASSETS + '/Voyager_NASA.glb')
parts = [o_ for o_ in bpy.data.objects if o_ not in before]
probe = bpy.data.objects.new('Probe', None); scene.collection.objects.link(probe)
for o_ in parts:
    if o_.name.split('.')[0] in ('Cube', '_root'):
        o_.hide_render = True; o_.hide_viewport = True
    if o_.parent is None: o_.parent = probe
    if o_.type == 'MESH':
        for slot in o_.material_slots:
            mm = slot.material
            p_ = mm.node_tree.nodes.get('Principled BSDF') if mm and mm.use_nodes else None
            if p_: p_.inputs['Roughness'].default_value = min(p_.inputs['Roughness'].default_value, 0.5)
PROBE_SCALE = float(arg('--probescale', 0.14))
probe.scale = (PROBE_SCALE,) * 3
# low fill (10 % of key) on the probe only, via light linking, so it never becomes a black hole in frame
fill = bd.add_sun((0, 0, 1), strength=float(arg('--fill', 0.35)), color=bd.srgb('#d2e0ff'))
fill.data.use_shadow = False
pcol = bpy.data.collections.new('ProbeOnly'); scene.collection.children.link(pcol)
for o_ in parts:
    if o_.type == 'MESH': pcol.objects.link(o_)
fill.light_linking.receiver_collection = pcol
# split key: the probe is stylised (oversized, near camera), so its shadow must never land on the rings/globe
probe_key = bd.add_sun(tuple(L), strength=sun.data.energy, color=tuple(sun.data.color))
probe_key.light_linking.receiver_collection = pcol
bcol = bpy.data.collections.new('Bodies'); scene.collection.children.link(bcol)
for o_ in (sat, rings): bcol.objects.link(o_)
sun.light_linking.receiver_collection = bcol
sun.data.use_shadow = False   # bodies are shadowed analytically; without this the probe still blocks the key sun (dark dot on the rings in iter 4)
probe.rotation_mode = 'QUATERNION'
probe.rotation_quaternion = L.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), math.radians(float(arg('--probespin', 35))))

# ------------------------------------------------------------------ flyby trajectory (straight line past Saturn)
PHI_C, EL_C, D_C, HALF = (math.radians(float(arg('--phic', 88))), math.radians(float(arg('--elc', 15))),
                          float(arg('--dc', 20000)), float(arg('--half', 26000)))
C = Vector((math.cos(EL_C) * math.cos(PHI_C), math.cos(EL_C) * math.sin(PHI_C), math.sin(EL_C))) * D_C
V = Vector((0, 0, 1)).cross(C).normalized()
ROLL0, ROLL1 = float(arg('--roll0', -28)), float(arg('--roll1', -34))
PITCH = float(arg('--pitch', 2))       # deg: positive tilts the camera down -> Saturn rides higher in frame
YAW = float(arg('--yaw', 0))
PROBE_OFF0 = Vector((float(arg('--px', -0.72)), float(arg('--py', -1.3)), -6.0))
PROBE_OFF1 = Vector((float(arg('--px1', -0.38)), float(arg('--py1', -1.2)), -5.6))

def place(t):
    s = (t / DUR) * 2 - 1
    pos = C + V * (HALF * s)
    q = (-pos).normalized().to_track_quat('-Z', 'Y')
    w = t / DUR; ease = w * w * (3 - 2 * w)
    roll = math.radians(ROLL0 + (ROLL1 - ROLL0) * ease)
    q = q @ Quaternion((0, 0, 1), roll) @ Quaternion((1, 0, 0), math.radians(-PITCH)) @ Quaternion((0, 1, 0), math.radians(YAW))
    cam.location = pos; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q
    off = PROBE_OFF0.lerp(PROBE_OFF1, ease)
    probe.location = pos + q @ off
    fill.rotation_euler = (q @ Vector((0.4, 0.3, 1.0))).normalized().to_track_quat('Z', 'Y').to_euler()   # light travels from behind the camera
    phase = math.degrees(math.acos(max(-1, min(1, pos.normalized().dot(L)))))
    print(f'[shot] t={t:.2f}s dist={pos.length * 10:,.0f} km phase={phase:.1f} deg cam_elev={math.degrees(math.asin(pos.z / pos.length)):.1f} deg')
    return pos

os.makedirs(OUT, exist_ok=True)
names = arg('--names', 'still_start,still_end').split(',')
for t, nme in zip(TIMES, names):
    place(t)
    scene.frame_set(int(round(t * FPS)) + 1)
    bpy.context.view_layer.update()
    scene.render.filepath = os.path.join(OUT, nme + '.png')
    bpy.ops.render.render(write_still=True)
    print('[saved]', scene.render.filepath)
