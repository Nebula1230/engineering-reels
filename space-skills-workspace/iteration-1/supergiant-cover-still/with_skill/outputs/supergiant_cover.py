"""Red supergiant (Betelgeuse-like) cover still, 1080x1920, Blender 4.5 Eevee.

Run:  blender -b --factory-startup -P supergiant_cover.py -- --out cover.png [--key value ...]

Truth layer
  Real    : background stars = ESA Hipparcos, true positions/colours, camera aimed at
            Betelgeuse's real RA/Dec (88.793 deg, +7.407 deg) so the Milky Way band is the
            real one behind Orion (galactic anticentre side, b = -9 deg).
  Derived : surface colour = blackbody 2700-4100 K around Teff ~3500 K; a few giant
            convection cells (~7 across the disc, as interferometry shows); limb darkening.
  Stylised: extended atmosphere / dust plumes (exaggerated brightness), companion point
            (alpha Ori B "Siwarha", projected position chosen on its orbit, glow exaggerated).
"""
import bpy, sys, os, math, argparse
import numpy as np
from mathutils import Vector

SK = os.path.expanduser('~/Documents/engineering-reels/.claude/skills')
sys.path.insert(0, SK + '/celestial-bodies/scripts'); sys.path.insert(0, SK + '/real-sky/scripts')

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cover_raw_render.png'))
ap.add_argument('--res', type=float, default=1.0)       # resolution scale for quick previews
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--exposure', type=float, default=-0.3)
ap.add_argument('--strength', type=float, default=1.35)   # surface emission
ap.add_argument('--halo', type=float, default=0.45)      # atmosphere emission per stellar radius of path
ap.add_argument('--dust', type=float, default=22.0)      # dust optical depth scale per stellar radius
ap.add_argument('--milky', type=float, default=0.08)
ap.add_argument('--size_k', type=float, default=0.85)
ap.add_argument('--roll', type=float, default=-35.0)     # sky roll about the view axis (deg)
ap.add_argument('--star_px', type=float, default=585.0)  # star radius in pixels
ap.add_argument('--star_y', type=float, default=1080.0)  # star centre, pixels from top
ap.add_argument('--star_x', type=float, default=560.0)
ap.add_argument('--companion', type=int, default=1)
ap.add_argument('--bloom', type=float, default=0.45)
a = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
W, H = 1080, 1920
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = int(100 * a.res)
scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.eevee.taa_render_samples = a.samples

# ---------------- camera: at origin, looking along +Y, Z up ----------------
VFOV = math.radians(50.0)
cd = bpy.data.cameras.new('Cam'); cd.sensor_fit = 'VERTICAL'; cd.angle = VFOV
cd.clip_start = 1.0; cd.clip_end = 1.0e6
cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
cam.rotation_euler = (math.radians(90), 0, 0)

import bodies as B
import blender_sky as S
B.set_scene(scene, cam); S.set_scene(scene, cam)
node_mat, math_node, link = B.node_mat, B.math_node, B.link

# ---------------- real sky, rotated so Betelgeuse's direction = +Y ----------------
def eq2ecl(ra, de):
    v = S.sph(np.radians(ra), np.radians(de)); e = S.EPS
    return np.array([v[0], math.cos(e) * v[1] + math.sin(e) * v[2], -math.sin(e) * v[1] + math.cos(e) * v[2]])
f = eq2ecl(88.79287161, 7.40703634); f /= np.linalg.norm(f)
up = S.GNP - np.dot(S.GNP, f) * f; up /= np.linalg.norm(up)
r_ = math.radians(a.roll)                         # roll the frame so the Milky Way runs diagonally
up = math.cos(r_) * up + math.sin(r_) * np.cross(f, up); up /= np.linalg.norm(up)
right = np.cross(f, up)
R = np.array([right, f, up])                      # R @ f = +Y, R @ up = +Z
S.build_sky(R=R, radius=9.0e5, milky=a.milky, size_k=a.size_k)

# ---------------- star placement from pixel targets ----------------
D = 1000.0
t = math.tan(VFOV / 2) / (H / 2)                  # tan per pixel (vertical sensor fit, square pixels)
ang_r = math.atan(a.star_px * t)
Rs = D * math.sin(ang_r)                          # sphere whose silhouette has that angular radius
cx, cz = (a.star_x - W / 2) * t * D, -(a.star_y - H / 2) * t * D
C = Vector((cx, D, cz))

# ---------------- surface: giant convection cells, blackbody, limb darkening ----------------
bpy.ops.mesh.primitive_uv_sphere_add(radius=Rs, segments=256, ring_count=128, location=C)
star = bpy.context.active_object; star.name = 'Betelgeuse'; bpy.ops.object.shade_smooth()
star.rotation_euler = (math.radians(20), math.radians(-15), math.radians(40))
tex = bpy.data.textures.new('Lumps', 'CLOUDS'); tex.noise_scale = Rs * 0.9; tex.noise_depth = 2
dm = star.modifiers.new('Lumps', 'DISPLACE'); dm.texture = tex; dm.strength = Rs * 0.035; dm.mid_level = 0.5
m, nt = node_mat('StarSurface')
tc = nt.nodes.new('ShaderNodeTexCoord')
sc = nt.nodes.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; sc.inputs['Scale'].default_value = 1.0 / Rs
link(nt, tc.outputs['Object'], sc.inputs[0]); p = sc.outputs['Vector']            # unit-sphere coordinates
wn = nt.nodes.new('ShaderNodeTexNoise'); wn.inputs['Scale'].default_value = 1.6; wn.inputs['Detail'].default_value = 4
link(nt, p, wn.inputs['Vector'])
wc = nt.nodes.new('ShaderNodeVectorMath'); wc.operation = 'SUBTRACT'; wc.inputs[1].default_value = (0.5, 0.5, 0.5)
link(nt, wn.outputs['Color'], wc.inputs[0])
ws = nt.nodes.new('ShaderNodeVectorMath'); ws.operation = 'SCALE'; ws.inputs['Scale'].default_value = 0.3
link(nt, wc.outputs[0], ws.inputs[0])
pw = nt.nodes.new('ShaderNodeVectorMath'); pw.operation = 'ADD'; link(nt, p, pw.inputs[0]); link(nt, ws.outputs[0], pw.inputs[1])
warped = pw.outputs[0]                                                                  # domain warp: irregular cells

def cells(scale, smooth):
    v = nt.nodes.new('ShaderNodeTexVoronoi'); v.feature = 'SMOOTH_F1'
    v.inputs['Scale'].default_value = scale; v.inputs['Smoothness'].default_value = smooth; v.inputs['Randomness'].default_value = 1.0
    link(nt, warped, v.inputs['Vector'])
    return math_node(nt, 'POWER', math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', v.outputs['Distance'], 1.25)), 0.0), 1.6)

c1 = cells(3.4, 0.7)      # ~7 giant cells across the disc
c2 = cells(13.0, 0.5)     # sub-structure
fn = nt.nodes.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 24.0; fn.inputs['Detail'].default_value = 5; fn.inputs['Roughness'].default_value = 0.6
link(nt, warped, fn.inputs['Vector'])
g = math_node(nt, 'ADD', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', c1, 0.9), math_node(nt, 'MULTIPLY', c2, 0.25)),
              math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', fn.outputs['Fac'], 0.5), 0.22))
g = math_node(nt, 'MINIMUM', math_node(nt, 'MAXIMUM', g, 0.0), 1.2)
lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
mu = math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), 0.0)      # ~cos(angle to the normal)
limb = math_node(nt, 'ADD', 0.15, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', mu, 0.9), 0.85))
inten = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', 0.12, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', g, 1.3), 1.1)), limb), a.strength)
temp = math_node(nt, 'SUBTRACT', math_node(nt, 'ADD', 2250.0, math_node(nt, 'MULTIPLY', g, 1500.0)),
                 math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', 1.0, mu), 500.0))       # cooler lanes and limb
bb = nt.nodes.new('ShaderNodeBlackbody'); link(nt, temp, bb.inputs['Temperature'])
e = nt.nodes.new('ShaderNodeEmission'); link(nt, bb.outputs[0], e.inputs['Color']); link(nt, inten, e.inputs['Strength'])
o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface'])
star.data.materials.append(m); star.visible_shadow = False

# ---------------- extended atmosphere: emissive plumes + absorbing dust (volume) ----------------
HR = 2.3
bpy.ops.mesh.primitive_ico_sphere_add(radius=Rs * HR, subdivisions=5, location=C)
halo = bpy.context.active_object; halo.name = 'Atmosphere'
m2, nt = node_mat('Atmosphere')
tc = nt.nodes.new('ShaderNodeTexCoord')
sc = nt.nodes.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; sc.inputs['Scale'].default_value = 1.0 / Rs
link(nt, tc.outputs['Object'], sc.inputs[0]); p = sc.outputs['Vector']
ln = nt.nodes.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; link(nt, p, ln.inputs[0]); r = ln.outputs['Value']
h = math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', r, 1.0), 0.0)                     # height above the photosphere (in R)
fall = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', h, -10.0))
fall2 = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', h, -4.5))
edge = math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'POWER', math_node(nt, 'DIVIDE', r, HR), 6.0))   # fade before the shell
edge = math_node(nt, 'MAXIMUM', edge, 0.0)
pn = nt.nodes.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 1.4; pn.inputs['Detail'].default_value = 9
pn.inputs['Roughness'].default_value = 0.62; pn.inputs['Distortion'].default_value = 1.2; link(nt, p, pn.inputs['Vector'])
plume = math_node(nt, 'POWER', math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', pn.outputs['Fac'], 0.45), 0.0), 2.0)
emd = math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', fall, 0.9), math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', fall2, plume), 22.0)), edge)
sv = nt.nodes.new('ShaderNodeSeparateXYZ'); link(nt, p, sv.inputs[0])
rho = math_node(nt, 'SQRT', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', sv.outputs['X'], sv.outputs['X']), math_node(nt, 'MULTIPLY', sv.outputs['Z'], sv.outputs['Z'])))
front = math_node(nt, 'ADD', 0.15, math_node(nt, 'MULTIPLY', math_node(nt, 'MINIMUM', math_node(nt, 'MAXIMUM', math_node(nt, 'DIVIDE', math_node(nt, 'SUBTRACT', rho, 0.8), 0.22), 0.0), 1.0), 0.85))
emd = math_node(nt, 'MULTIPLY', emd, front)   # stylised: dim optically-thin foreground glow over the disc (camera looks along +Y)
emd = math_node(nt, 'MULTIPLY', emd, a.halo / Rs)   # densities are per unit length: normalise by R
dn = nt.nodes.new('ShaderNodeTexNoise'); dn.inputs['Scale'].default_value = 2.2; dn.inputs['Detail'].default_value = 8
dn.inputs['Distortion'].default_value = 0.6; link(nt, p, dn.inputs['Vector'])
sep = nt.nodes.new('ShaderNodeSeparateXYZ'); link(nt, p, sep.inputs[0])
south = math_node(nt, 'ADD', 0.35, math_node(nt, 'MULTIPLY', math_node(nt, 'MAXIMUM', math_node(nt, 'MULTIPLY', sep.outputs['Z'], -1.0), 0.0), 1.3))  # Great-Dimming-like dust, southern side
clump = math_node(nt, 'POWER', math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', dn.outputs['Fac'], 0.45), 0.0), 1.5)
dd = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', clump, fall2), math_node(nt, 'MULTIPLY', south, edge)), a.dust / Rs)
ve = nt.nodes.new('ShaderNodeEmission'); bbh = nt.nodes.new('ShaderNodeBlackbody')
link(nt, math_node(nt, 'SUBTRACT', 2600.0, math_node(nt, 'MULTIPLY', math_node(nt, 'MINIMUM', h, 0.6), 1000.0)), bbh.inputs['Temperature'])   # gas reddens with height
link(nt, bbh.outputs[0], ve.inputs['Color']); link(nt, emd, ve.inputs['Strength'])
va = nt.nodes.new('ShaderNodeVolumeAbsorption'); va.inputs['Color'].default_value = (0.55, 0.32, 0.2, 1); link(nt, dd, va.inputs['Density'])
ad = nt.nodes.new('ShaderNodeAddShader'); link(nt, ve.outputs[0], ad.inputs[0]); link(nt, va.outputs[0], ad.inputs[1])
o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, ad.outputs[0], o.inputs['Volume'])
halo.data.materials.append(m2); halo.visible_shadow = False

ee = scene.eevee
ee.volumetric_start = D - Rs * (HR + 0.2); ee.volumetric_end = D + Rs * (HR + 0.2)
ee.volumetric_tile_size = '4'; ee.volumetric_samples = 96; ee.volumetric_sample_distribution = 0.5

# ---------------- companion (alpha Ori B): a point, not a ball ----------------
if a.companion:
    ang = math.radians(118)
    sep_px = 1.32 * a.star_px
    px, py = a.star_x + sep_px * math.cos(ang), a.star_y - sep_px * math.sin(ang)
    P = Vector(((px - W / 2) * t * D * 0.98, D * 0.98, -(py - H / 2) * t * D * 0.98))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.9 * t * D, segments=24, ring_count=12, location=P)
    comp = bpy.context.active_object; comp.name = 'Companion'
    comp.data.materials.append(B.emission_mat('Comp', (0.75, 0.85, 1.0), 80.0)); comp.visible_shadow = False
    # soft glow sprite around it (stylised, stands in for lens glow)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=14 * t * D, segments=32, ring_count=16, location=P)
    gl = bpy.context.active_object; gl.name = 'CompGlow'
    mg, nt = node_mat('CompGlow'); mg.surface_render_method = 'BLENDED'
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    k = math_node(nt, 'POWER', math_node(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), 6.0)
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.6, 0.75, 1.0, 1); link(nt, math_node(nt, 'MULTIPLY', k, 0.9), em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); add = nt.nodes.new('ShaderNodeAddShader')
    link(nt, em.outputs[0], add.inputs[0]); link(nt, tr.outputs[0], add.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, add.outputs[0], o.inputs['Surface'])
    gl.data.materials.append(mg); gl.visible_shadow = False

# ---------------- colour management: Standard (self-luminous scene) ----------------
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = a.exposure
scene.render.film_transparent = False

# ---------------- compositor: bloom + gentle vignette ----------------
scene.use_nodes = True; ct = scene.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers')
gla = ct.nodes.new('CompositorNodeGlare')
def setp(node, attr, sock, val):
    if sock in node.inputs: node.inputs[sock].default_value = val
    elif hasattr(node, attr): setattr(node, attr, val)
gla.glare_type = 'BLOOM'
try: gla.quality = 'HIGH'
except Exception: pass
setp(gla, 'threshold', 'Threshold', 1.0)
setp(gla, 'size', 'Size', 9)
setp(gla, 'mix', 'Mix', 0.0)
if 'Strength' in gla.inputs: gla.inputs['Strength'].default_value = a.bloom
if 'Smoothness' in gla.inputs: gla.inputs['Smoothness'].default_value = 0.5
ct.links.new(rl.outputs['Image'], gla.inputs['Image'])
ell = ct.nodes.new('CompositorNodeEllipseMask')
try:
    ell.width, ell.height = 1.25, 1.05
except Exception:
    pass
bl = ct.nodes.new('CompositorNodeBlur'); bl.filter_type = 'GAUSS'
try: bl.size_x, bl.size_y = 400, 400
except Exception: pass
if 'Size' in bl.inputs:
    try: bl.inputs['Size'].default_value = (400, 400)
    except Exception: pass
ct.links.new(ell.outputs['Mask'], bl.inputs['Image'])
vg = ct.nodes.new('CompositorNodeMapRange')
ct.links.new(bl.outputs[0], vg.inputs['Value'])
vg.inputs['From Min'].default_value = 0.0; vg.inputs['From Max'].default_value = 1.0
vg.inputs['To Min'].default_value = 0.72; vg.inputs['To Max'].default_value = 1.0
mx = ct.nodes.new('CompositorNodeMixRGB'); mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.0
ct.links.new(gla.outputs['Image'], mx.inputs[1]); ct.links.new(vg.outputs[0], mx.inputs[2])
comp_out = ct.nodes.new('CompositorNodeComposite'); ct.links.new(mx.outputs[0], comp_out.inputs['Image'])
scene.render.use_compositing = True

scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_depth = '8'
scene.render.filepath = a.out
print('STAR radius px', a.star_px, 'Rs', Rs, 'centre', tuple(C))
bpy.ops.render.render(write_still=True)
print('WROTE', a.out)
