"""Cinematic look on top of build_wankel.py's validated scene:
close/low camera with depth of field, moody lighting, cutaway front cover,
fiery ignition (noise-modulated gas + combustion light that lights the metal).

  blender -b --factory-startup -P blender/build_cinematic.py -- --stills A:21,B:38,C:60 [--samples 64]
"""
import bpy, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'build_wankel.py')
g = {'__name__': 'wankel_build', '__file__': SRC}
try:
    exec(compile(open(SRC).read(), SRC, 'exec'), g)
except SystemExit:
    pass

G, scene, root, M, GAS = g['G'], g['scene'], g['root'], g['M'], g['GAS']
srgb, arg, argv = g['srgb'], g['arg'], g['argv']
D, ROTOR_D, N_CH = g['D'], g['ROTOR_D'], g['N_CH']
OUT = os.path.join(g['OUT'], 'cinematic')
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- moody lighting
world_nodes = scene.world.node_tree.nodes
world_nodes['Background'].inputs['Strength'].default_value = 0.45
L = {o.name: o for o in scene.objects if o.type == 'LIGHT'}
L['Key'].location = (-22, -14, 16);  L['Key'].data.energy = 17000; L['Key'].data.size = 8
L['Key'].data.color = (1.0, 0.93, 0.85)
L['Rim'].location = (18, 20, 12);    L['Rim'].data.energy = 11000; L['Rim'].data.size = 9
L['Rim'].data.color = (0.55, 0.7, 1.0)
L['Fill'].data.energy = 2500
L['Top'].data.energy = 3500
bd = bpy.data.materials['BackdropMat'].node_tree.nodes['Color Ramp'].color_ramp
bd.elements[0].color = (*srgb('#030407'), 1)
bd.elements[1].color = (*srgb('#141c2a'), 1)

# ---------------------------------------------------------------- cutaway front cover (right part), cut faces painted red
SE_A, SE_B, SE_N = g['SE_A'], g['SE_B'], g['SE_N']
X_CUT = 4.4
pts = []
for i in range(400):
    t = -math.pi / 2 + math.pi * i / 399
    c, s = math.cos(t), math.sin(t)
    x = (SE_A + 0.35) * math.copysign(abs(c) ** (2 / SE_N), c)
    y = (SE_B + 0.35) * math.copysign(abs(s) ** (2 / SE_N), s)
    if x >= X_CUT:
        pts.append((x, y))
cover = g['curve_solid']('FrontCover', pts, [], 0.4, D / 2 + 0.22, M['housing'], bevel=0.0, smooth=False)
bpy.context.view_layer.objects.active = cover
cover.select_set(True)
bpy.ops.object.convert(target='MESH')
cover = bpy.context.active_object
cut = bpy.data.materials.new('CutFace'); cut.use_nodes = True
cp = cut.node_tree.nodes['Principled BSDF']
cp.inputs['Base Color'].default_value = (*srgb('#c4281c'), 1); cp.inputs['Roughness'].default_value = 0.55
cover.data.materials.append(cut)
for poly in cover.data.polygons:
    if poly.normal.x < -0.9:
        poly.material_index = 1
cover.select_set(False)

# ---------------------------------------------------------------- fiery gas: noise-modulated emission + combustion light
for k, m in enumerate(GAS):
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Alpha'].default_value = 0.62
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.name = 'Fire'; noise.noise_dimensions = '4D'
    noise.inputs['Scale'].default_value = 0.9
    noise.inputs['Detail'].default_value = 8
    noise.inputs['Distortion'].default_value = 1.2
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.name = 'FireAmt'
    ramp.inputs['From Min'].default_value = 0.3; ramp.inputs['From Max'].default_value = 0.75
    ramp.inputs['To Min'].default_value = 1.0;   ramp.inputs['To Max'].default_value = 1.0   # set per frame
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Value'])
    rgb = nt.nodes.new('ShaderNodeRGB'); rgb.name = 'GasColor'
    mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'SCALE'
    nt.links.new(rgb.outputs['Color'], mul.inputs[0]); nt.links.new(ramp.outputs['Result'], mul.inputs['Scale'])
    nt.links.new(mul.outputs['Vector'], p.inputs['Emission Color'])

fire_light_data = bpy.data.lights.new('Combustion', 'POINT')
fire_light_data.color = (1.0, 0.42, 0.12); fire_light_data.shadow_soft_size = 1.5
fire_light = bpy.data.objects.new('Combustion', fire_light_data)
scene.collection.objects.link(fire_light); fire_light.parent = root
fire_power = {'level': 0.0, 'pos': (0, 0), 'a': 0.0}
FIRE = srgb('#ff7a1a')

def set_gas(k, col, glow, phase, progress):
    nt = GAS[k].node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0, 0, 0, 1)
    if phase == 'power':
        heat = (1 - progress) ** 1.6
        col = tuple(col[i] + (FIRE[i] - col[i]) * 0.5 * heat for i in range(3))
        nt.nodes['FireAmt'].inputs['To Min'].default_value = 1 - 0.75 * heat   # flame texture strongest at ignition
        nt.nodes['FireAmt'].inputs['To Max'].default_value = 1 + 1.5 * heat
        nt.nodes['Fire'].inputs['W'].default_value = progress * 6
        _, cx, cy = G.area_centroid(G.chamber_polygon(fire_power['a'], k, 24))
        fire_power['level'] = max(fire_power['level'], heat)
        fire_power['pos'] = (cx, cy)
    else:
        nt.nodes['FireAmt'].inputs['To Min'].default_value = 0.85
        nt.nodes['FireAmt'].inputs['To Max'].default_value = 1.1
    nt.nodes['GasColor'].outputs['Color'].default_value = (*col, 1)
    p.inputs['Emission Strength'].default_value = glow

g['set_gas'] = set_gas          # update() looks this up at call time

# ---------------------------------------------------------------- camera shots
cam, target = g['cam'], g['target']
cam.data.sensor_fit = 'AUTO'
cam.data.dof.use_dof = True
SHOTS = {  # Blender coords: engine front faces -Y, up is Z, centre ~ (0, 0, 0.6)
    'A': dict(pos=(-17, -32, 9), look=(0.8, -1.0, 0.9), lens=42, fstop=1.4),     # 3/4 hero
    'B': dict(pos=(-28, -12, -3.5), look=(0, -0.5, 0.6), lens=55, fstop=1.4),    # low side: depth + thickness
    'C': dict(pos=(-8, -23, 7), look=(0.2, -1.6, 4.6), lens=80, fstop=0.8),      # close on ignition / plugs
}
shot = {'cur': None}

def cinematic(scn, *_):
    fire_power['level'] = 0.0
    # base update already ran (registered first); re-run gas styling with the shaft angle known
    t = (scn.frame_current + scn.frame_subframe - 1) / g['FPS']
    a = (t % g['DURATION']) / g['DURATION'] * g['SHAFT_REVS'] * G.TAU
    fire_power['a'] = a
    for k in range(3):
        phase, progress, _ = G.chamber_phase(a, k)
        col, glow = g['chamber_style'](phase, progress)
        set_gas(k, col, glow, phase, progress)
    cx, cy = fire_power['pos']
    fire_light.location = (cx, cy, 0.4)
    fire_light_data.energy = 45000 * fire_power['level']
    s = SHOTS[shot['cur']]
    cam.location = s['pos']
    target.location = s['look']
    cam.data.lens = s['lens']
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = s['fstop']

bpy.app.handlers.frame_change_pre.append(cinematic)
scene.eevee.taa_render_samples = int(arg('--samples', 64))

import time
for item in arg('--stills', 'A:21').split(','):
    name, fr = item.split(':')
    shot['cur'] = name
    t0 = time.time()
    scene.frame_set(int(fr))
    scene.render.filepath = os.path.join(OUT, f'shot_{name}_{fr}.png')
    bpy.ops.render.render(write_still=True)
    print(f'STILL {name}:{fr} {time.time() - t0:.1f}s', flush=True)
