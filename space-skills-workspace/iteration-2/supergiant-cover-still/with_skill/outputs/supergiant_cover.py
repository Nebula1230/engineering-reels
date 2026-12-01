"""Red supergiant (Betelgeuse-like) cover still, 1080x1920, Blender 4.5 Eevee.

Run:
  blender -b --factory-startup -P supergiant_cover.py -- --out cover.png [--samples 64]

Truth layer (see notes.md):
  REAL     background stars: ESA Hipparcos (true RA/Dec/V/B-V), sky oriented with Betelgeuse straight ahead, north up
           (directions as seen from the Sun's side; nearby foreground stars would sit elsewhere from Betelgeuse: approximation)
  DERIVED  a few giant convection cells across the disc (interferometry: Betelgeuse shows a handful of huge cells),
           strong limb darkening/reddening, lumpy non-spherical limb (ALMA/VLTI), gas plume to the NE-ish (VLT/NACO plume)
  STYLISED colours enhanced (cinematic red ramp from celestial-bodies, not pure blackbody), plume and wisp density/extent,
           glow halo brightness
Built on the space skills: scene_kit.render_setup (Standard view transform for a self-luminous hero, bloom, vignette),
real-sky blender_sky.build_sky (Hipparcos), celestial-bodies star recipe (SMOOTH_F1 cells / radius, limb darkening, red ramp).
"""
import bpy, sys, math, os
import numpy as np
from mathutils import Vector

SK = os.path.expanduser('~/Documents/engineering-reels/.claude/skills')
sys.path.insert(0, SK + '/celestial-bodies/scripts'); sys.path.insert(0, SK + '/real-sky/scripts')
import scene_kit as K
import blender_sky as bs
from scene_kit import G, srgb, new_material

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default):
    return type(default)(argv[argv.index(name) + 1]) if name in argv else default
OUT = arg('--out', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cover.png'))
SAMPLES = arg('--samples', 64)
STRENGTH = arg('--strength', 1.3)      # star emission (calibrated 0.9 in the skill; 1.3 = blazing, clips above)
EXPOSURE = arg('--exposure', 0.0)
VOL_E = arg('--vol_e', 0.03)           # plume/wisp emission per unit length
VOL_D = arg('--vol_d', 0.0)           # plume/wisp extinction (dust) per unit length
HALO = arg('--halo', 1.0)

R = 100.0                               # star radius (scene units); everything else scales with it
W, H = 1080, 1920
# Composition: star centre at pixel (980, 1500), radius 1050 px -> limb runs diagonally from the left edge
# (y~1120) to the upper right (y~450); space + plume in the upper-left triangle, hero band y 450-1450.
CX, CY, RPX = 980, 1500, 1050
LENS = 35.0
f_px = LENS / 36.0 * H                  # sensor fit AUTO -> 36 mm spans the longer (vertical) side
ang = math.atan(RPX / f_px)             # angular radius of the disc
D = R / math.sin(ang)                   # camera distance from the star centre

scene, cam, look = K.new_scene()
cam.data.clip_start = 1.0; cam.data.clip_end = 1e6      # ratio 1e6 (preflight #2)
K.cam_set(cam, look, (0, -D, 0), (0, 0, 0), lens=LENS)
cam.data.shift_x = -(CX - W / 2) / H                     # star appears right of centre
cam.data.shift_y = (CY - H / 2) / H                      # ...and below centre
K.render_setup(scene, kind='glowing', samples=SAMPLES, motion_blur=False, bloom=0.4, vignette=0.4,
               dispersion=0.004, exposure=EXPOSURE)
ee = scene.eevee
for k, v in (('volumetric_tile_size', '2'), ('volumetric_samples', 128), ('volumetric_start', 1.0),
             ('volumetric_end', 2 * D + 400), ('use_volumetric_shadows', False), ('volumetric_sample_distribution', 0.6)):
    try: setattr(ee, k, v)
    except (AttributeError, TypeError): pass

# ------------------------------------------------------------------ real sky (Hipparcos), Betelgeuse straight ahead
EPS = math.radians(23.4393)
def eq2ecl(v): return np.array([v[0], math.cos(EPS) * v[1] + math.sin(EPS) * v[2], -math.sin(EPS) * v[1] + math.cos(EPS) * v[2]])
ra, de = math.radians(88.7929), math.radians(7.4071)    # Betelgeuse (HIP 27989)
fwd = eq2ecl(np.array([math.cos(de) * math.cos(ra), math.cos(de) * math.sin(ra), math.sin(de)]))
north = eq2ecl(np.array([0.0, 0.0, 1.0]))
up = north - north.dot(fwd) * fwd; up /= np.linalg.norm(up)
right = np.cross(fwd, up)
Rsky = np.stack([right, fwd, up])                       # world x=right, y=forward(into screen), z=up
bs.set_scene(scene, cam)
bs.build_sky(R=Rsky, radius=9e5, milky=0.07, size_k=1.0)

# ------------------------------------------------------------------ the star
bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=320, ring_count=160, location=(0, 0, 0))
star = bpy.context.active_object; star.name = 'Supergiant'; bpy.ops.object.shade_smooth()
star.rotation_euler = (math.radians(12), math.radians(-8), math.radians(35))
tex = bpy.data.textures.new('Lumps', 'CLOUDS'); tex.noise_scale = 0.55 * R; tex.noise_depth = 2
dm = star.modifiers.new('Lumps', 'DISPLACE'); dm.texture = tex; dm.strength = 0.012 * R   # lumpy, non-spherical limb
m = new_material('SupergiantSurface'); g = G(m)
tc = g.node('ShaderNodeTexCoord')
P = g.vmath('SCALE', tc.outputs['Object'], scale=1.0 / R)               # unit-sphere coords: cell sizes per disc, not per unit
wn = g.node('ShaderNodeTexNoise'); wn.inputs['Scale'].default_value = 1.4; wn.inputs['Detail'].default_value = 4; g.link(P, wn.inputs['Vector'])
Pw = g.vmath('ADD', P, g.vmath('SCALE', g.vmath('SUBTRACT', wn.outputs['Color'], (0.5, 0.5, 0.5)), scale=0.3))   # domain warp: organic cells
def cells(scale, smooth, rand=1.0):
    v = g.node('ShaderNodeTexVoronoi', feature='SMOOTH_F1'); v.inputs['Scale'].default_value = scale
    v.inputs['Smoothness'].default_value = smooth; v.inputs['Randomness'].default_value = rand; g.link(Pw, v.inputs['Vector'])
    return g.math('POWER', g.math('MAXIMUM', g.math('SUBTRACT', 1.0, g.math('MULTIPLY', v.outputs['Distance'], 1.25)), 0.0), 1.6)
big = cells(2.8, 0.35)       # a handful of giant cells across the disc
mid = cells(10.0, 0.4)        # sub-structure inside the giant cells
fine = g.node('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 30; fine.inputs['Detail'].default_value = 8
fine.inputs['Roughness'].default_value = 0.6; g.link(Pw, fine.inputs['Vector'])
t = g.math('ADD', g.math('ADD', g.math('MULTIPLY', big, 0.80), g.math('MULTIPLY', mid, 0.22)),
           g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', fine.outputs['Fac'], 0.5), 0.30), 0.14))
lw = g.node('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
facing = lw.outputs['Facing']                                           # 0 at disc centre, 1 at the limb
tl = g.math('MULTIPLY', t, g.math('SUBTRACT', 1.0, g.math('MULTIPLY', g.math('POWER', facing, 3.0), 0.5)), clamp=True)  # limb reddens
cr = g.node('ShaderNodeValToRGB'); g.link(tl, cr.inputs['Fac'])
RAMP = ['#3a0500', '#a82400', '#ff5a0a', '#ffa040']                     # celestial-bodies cinematic 'red' ramp (enhanced colours)
els = cr.color_ramp.elements
els[0].position, els[0].color = 0.0, (*srgb(RAMP[0]), 1)
els[1].position, els[1].color = 1.0, (*srgb(RAMP[3]), 1)
for pos_, hx in ((0.35, RAMP[1]), (0.75, RAMP[2])):
    el = els.new(pos_); el.color = (*srgb(hx), 1)
limb = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', g.math('POWER', facing, 2.5), 0.6))   # limb darkening (outer rim)
stren = g.math('MULTIPLY', g.math('MULTIPLY', g.math('ADD', 0.3, g.math('MULTIPLY', tl, 0.85)), limb), STRENGTH)
e = g.node('ShaderNodeEmission'); g.link(cr.outputs['Color'], e.inputs['Color']); g.link(stren, e.inputs['Strength'])
o = g.node('ShaderNodeOutputMaterial'); g.link(e.outputs[0], o.inputs['Surface'])
star.data.materials.append(m); star.visible_shadow = False

# ------------------------------------------------------------------ glow halos (far hemisphere only, exact falloff from the limb)
def halo(name, Rs, h, color, strength, noisy=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=Rs, segments=128, ring_count=64)
    s = bpy.context.active_object; s.name = name; bpy.ops.object.shade_smooth()
    mm = new_material(name); mm.surface_render_method = 'BLENDED'; mm.use_backface_culling = False; gg = G(mm)
    geo = gg.node('ShaderNodeNewGeometry')
    c = gg.math('ABSOLUTE', gg.vmath('DOT_PRODUCT', geo.outputs['Normal'], geo.outputs['Incoming']))
    rho = gg.math('MULTIPLY', gg.math('SQRT', gg.math('MAXIMUM', gg.math('SUBTRACT', 1.0, gg.math('MULTIPLY', c, c)), 0.0)), Rs)
    fall = gg.math('EXPONENT', gg.math('DIVIDE', gg.math('MAXIMUM', gg.math('SUBTRACT', rho, R), 0.0), -h))
    k = gg.math('MULTIPLY', fall, geo.outputs['Backfacing'])
    if noisy:
        nz = gg.node('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.5; nz.inputs['Detail'].default_value = 6
        gg.link(gg.vmath('SCALE', geo.outputs['Position'], scale=1.0 / R), nz.inputs['Vector'])
        k = gg.math('MULTIPLY', k, gg.math('ADD', 1.0 - noisy, gg.math('MULTIPLY', nz.outputs['Fac'], 2 * noisy)))
    em = gg.node('ShaderNodeEmission'); em.inputs['Color'].default_value = (*srgb(color), 1)
    gg.link(gg.math('MULTIPLY', k, strength * HALO), em.inputs['Strength'])
    tr = gg.node('ShaderNodeBsdfTransparent'); ad = gg.node('ShaderNodeAddShader')
    gg.link(tr.outputs[0], ad.inputs[0]); gg.link(em.outputs[0], ad.inputs[1])
    oo = gg.node('ShaderNodeOutputMaterial'); gg.link(ad.outputs[0], oo.inputs['Surface'])
    s.data.materials.append(mm); s.visible_shadow = False
    return s
halo('HaloInner', 1.35 * R, 0.035 * R, '#ff4a0c', 0.9)                 # hot thin chromosphere-like glow hugging the limb
halo('HaloOuter', 3.2 * R, 0.35 * R, '#b81c03', 0.07, noisy=0.5)       # wide molecular/dust envelope haze (camera is inside it)

# ------------------------------------------------------------------ volumetric plume + wisps (lumpy mass loss)
bpy.ops.mesh.primitive_ico_sphere_add(radius=1.9 * R, subdivisions=4)
vo = bpy.context.active_object; vo.name = 'Envelope'
vm = new_material('Envelope'); g = G(vm)
tc = g.node('ShaderNodeTexCoord')
P = g.vmath('SCALE', tc.outputs['Object'], scale=1.0 / R)
r = g.vmath('LENGTH', P)
dirn = g.vmath('NORMALIZE', P)
plume_dir = Vector((-0.72, -0.15, 0.68)).normalized()                  # towards the empty upper-left of the frame
lobe = g.math('POWER', g.math('MAXIMUM', g.vmath('DOT_PRODUCT', dirn, tuple(plume_dir)), 0.0), 6.0)
h = g.math('ADD', 0.05, g.math('MULTIPLY', lobe, 0.32))
shell = g.math('EXPONENT', g.math('DIVIDE', g.math('MAXIMUM', g.math('SUBTRACT', r, 1.0), 0.0), g.math('MULTIPLY', h, -1.0)))
inside = g.math('MULTIPLY', g.math('GREATER_THAN', r, 1.0), g.math('SUBTRACT', 1.0, g.smooth(1.4, 1.88, r)))   # taper: no cut at the domain edge
n2 = g.node('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 1.1; n2.inputs['Detail'].default_value = 3; g.link(P, n2.inputs['Vector'])
Pw = g.vmath('ADD', P, g.vmath('SCALE', g.vmath('SUBTRACT', n2.outputs['Color'], (0.5, 0.5, 0.5)), scale=1.2))
n3 = g.node('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 3.2; n3.inputs['Detail'].default_value = 10
n3.inputs['Roughness'].default_value = 0.62; n3.inputs['Distortion'].default_value = 0.4; g.link(Pw, n3.inputs['Vector'])
wisp = g.math('POWER', g.smooth(0.5, 0.76, n3.outputs['Fac']), 2.0)
near = g.math('EXPONENT', g.math('DIVIDE', g.math('MAXIMUM', g.math('SUBTRACT', r, 1.0), 0.0), -0.05))
far = g.math('MULTIPLY', lobe, g.math('EXPONENT', g.math('DIVIDE', g.math('MAXIMUM', g.math('SUBTRACT', r, 1.0), 0.0), -0.38)))
dens = g.math('MULTIPLY', g.math('MULTIPLY', wisp, g.math('ADD', g.math('MULTIPLY', near, 0.3), g.math('MULTIPLY', far, 2.5))), inside)   # thin layer on the face, strong plume
ramp = g.node('ShaderNodeValToRGB'); g.link(shell, ramp.inputs['Fac'])
ramp.color_ramp.elements[0].color = (*srgb('#7a0e02'), 1)
ramp.color_ramp.elements[1].color = (*srgb('#ff6a14'), 1)
mm_ = ramp.color_ramp.elements.new(0.45); mm_.color = (*srgb('#e0360a'), 1)
vol = g.node('ShaderNodeVolumePrincipled')
vol.inputs['Color'].default_value = (0, 0, 0, 1)
g.link(g.math('MULTIPLY', dens, VOL_D), vol.inputs['Density'])
g.link(ramp.outputs['Color'], vol.inputs['Emission Color'])
g.link(g.math('MULTIPLY', dens, VOL_E), vol.inputs['Emission Strength'])
oo = g.node('ShaderNodeOutputMaterial'); g.link(vol.outputs[0], oo.inputs['Volume'])
vo.data.materials.append(vm); vo.visible_shadow = False

scene.render.filepath = OUT
print(f'camera D={D:.1f}  disc angular radius={math.degrees(ang):.1f} deg  shift=({cam.data.shift_x:.3f},{cam.data.shift_y:.3f})')
bpy.ops.render.render(write_still=True)
print('WROTE', OUT)
