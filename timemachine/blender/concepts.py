"""Concept stills for "The sky is a time machine". One part per run:
  blender -b --factory-startup -P blender/concepts.py -- --part 3 [--samples 48]   -> out/part_03.png
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REELS = os.path.dirname(ROOT)
A = lambda *p: os.path.join(ROOT, 'assets', *p)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
arg = lambda n, d=None: argv[argv.index(n) + 1] if n in argv else d
PART = int(arg('--part', 1))

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return m, nt
def link(nt, a, b): nt.links.new(a, b)
def emission_mat(name, color, strength):
    m, nt = node_mat(name)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface']); return m
def math_node(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op
    for i, v in ((0, a), (1, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = v
        else: link(nt, v, n.inputs[i])
    return n.outputs[0]

# ---- camera, render, bloom
cam_data = bpy.data.cameras.new('Cam'); cam_data.clip_start = 0.1; cam_data.clip_end = 2e6
cam = bpy.data.objects.new('Cam', cam_data); scene.collection.objects.link(cam); scene.camera = cam
look = bpy.data.objects.new('Look', None); scene.collection.objects.link(look)
tt = cam.constraints.new('TRACK_TO'); tt.target = look; tt.track_axis = 'TRACK_NEGATIVE_Z'; tt.up_axis = 'UP_Y'
def cam_set(pos, target, lens, fstop=None, focus=None):
    cam.location = pos; look.location = target; cam_data.lens = lens
    cam_data.dof.use_dof = fstop is not None
    if fstop: cam_data.dof.aperture_fstop = fstop; cam_data.dof.focus_distance = focus or (Vector(pos) - Vector(target)).length
r = scene.render; r.engine = 'BLENDER_EEVEE_NEXT'
r.resolution_x, r.resolution_y = 1080, 1920; r.image_settings.file_format = 'PNG'
scene.eevee.taa_render_samples = int(arg('--samples', 48))
scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Punchy'
scene.use_nodes = True; ct = scene.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers'); comp = ct.nodes.new('CompositorNodeComposite')
glare = ct.nodes.new('CompositorNodeGlare'); glare.glare_type = 'FOG_GLOW'
def glare_set(**kw):
    for k_, v_ in kw.items():
        try: setattr(glare, k_, v_)
        except (AttributeError, TypeError): pass
glare_set(threshold=0.9, size=9, quality='HIGH', mix=-0.35)
ct.links.new(rl.outputs['Image'], glare.inputs['Image']); ct.links.new(glare.outputs['Image'], comp.inputs['Image'])

# ---- real sky (Hipparcos) + Milky Way band, in an arbitrary rotated frame `R` (3x3, sky -> world)
EPS = math.radians(23.4393)
def sph(lon, lat): return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)
GC = sph(np.radians(266.84), np.radians(-5.54)); GNP = sph(np.radians(180.02), np.radians(29.81))   # ecliptic frame
def build_sky(R=np.eye(3), radius=9e5, milky=0.4, size_k=1.0):
    rows = []
    for line in open(os.path.join(REELS, 'voyager', 'assets', 'hipparcos.tsv')):
        p = line.rstrip('\n').split('\t')
        if len(p) < 5 or not p[0].strip().isdigit(): continue
        try: rows.append((float(p[1]), float(p[2]), float(p[3]), float(p[4]) if p[4].strip() else 0.6))
        except ValueError: pass
    d = np.array(rows)
    v = sph(np.radians(d[:, 0]), np.radians(d[:, 1]))
    v = np.stack([v[:, 0], math.cos(EPS) * v[:, 1] + math.sin(EPS) * v[:, 2], -math.sin(EPS) * v[:, 1] + math.cos(EPS) * v[:, 2]], -1)
    v = (v @ R.T) * radius
    V, BV = d[:, 2], np.clip(d[:, 3], -0.4, 2.0)
    temp = 4600 * (1 / (0.92 * BV + 1.7) + 1 / (0.92 * BV + 0.62))
    size = radius * 0.00045 * size_k * np.clip(10 ** (-0.11 * (V - 4)), 0.35, 3.2)
    bright = np.clip(10 ** (-0.32 * (V - 6.5)), 0.08, 60)
    me = bpy.data.meshes.new('SkyPts'); me.vertices.add(len(v)); me.vertices.foreach_set('co', v.astype(np.float32).ravel())
    for n_, data in (('size', size), ('temp', temp), ('bright', bright)):
        a = me.attributes.new(n_, 'FLOAT', 'POINT'); a.data.foreach_set('value', data.astype(np.float32))
    sky = bpy.data.objects.new('Sky', me); scene.collection.objects.link(sky)
    m, nt = node_mat('Star')
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_type = 'INSTANCER'; at.attribute_name = 'temp'
    ab = nt.nodes.new('ShaderNodeAttribute'); ab.attribute_type = 'INSTANCER'; ab.attribute_name = 'bright'
    bb = nt.nodes.new('ShaderNodeBlackbody'); link(nt, at.outputs['Fac'], bb.inputs['Temperature'])
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, bb.outputs[0], e.inputs['Color']); link(nt, ab.outputs['Fac'], e.inputs['Strength'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface'])
    gn = bpy.data.node_groups.new('SkyGN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = gn.nodes.new('NodeGroupInput'), gn.nodes.new('NodeGroupOutput')
    ico = gn.nodes.new('GeometryNodeMeshIcoSphere'); ico.inputs['Subdivisions'].default_value = 1
    sm = gn.nodes.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = m
    na = gn.nodes.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'size'
    ins = gn.nodes.new('GeometryNodeInstanceOnPoints')
    gn.links.new(gi.outputs[0], ins.inputs['Points']); gn.links.new(ico.outputs['Mesh'], sm.inputs['Geometry'])
    gn.links.new(sm.outputs['Geometry'], ins.inputs['Instance']); gn.links.new(na.outputs['Attribute'], ins.inputs['Scale'])
    gn.links.new(ins.outputs['Instances'], go.inputs[0])
    sky.modifiers.new('Sky', 'NODES').node_group = gn
    sky.constraints.new('COPY_LOCATION').target = cam
    world = bpy.data.worlds.new('Space'); scene.world = world; world.use_nodes = True
    wn = world.node_tree.nodes; wl = world.node_tree.links; wn.clear()
    tc = wn.new('ShaderNodeTexCoord')
    gnp_w, gc_w = tuple(R @ GNP), tuple(R @ GC)
    def wm(op, a, b):
        n = wn.new('ShaderNodeMath'); n.operation = op
        for i, v_ in ((0, a), (1, b)):
            if isinstance(v_, (int, float)): n.inputs[i].default_value = v_
            else: wl.new(v_, n.inputs[i])
        return n.outputs[0]
    dn = wn.new('ShaderNodeVectorMath'); dn.operation = 'DOT_PRODUCT'; dn.inputs[1].default_value = gnp_w; wl.new(tc.outputs['Normal'], dn.inputs[0])
    dc = wn.new('ShaderNodeVectorMath'); dc.operation = 'DOT_PRODUCT'; dc.inputs[1].default_value = gc_w; wl.new(tc.outputs['Normal'], dc.inputs[0])
    band = wm('EXPONENT', wm('MULTIPLY', wm('ABSOLUTE', dn.outputs['Value'], 0), -8.0), 0)
    core = wm('ADD', wm('MULTIPLY', wm('POWER', wm('MAXIMUM', dc.outputs['Value'], 0.0), 3.0), 2.4), 0.3)
    nz = wn.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 4.0; nz.inputs['Detail'].default_value = 12; wl.new(tc.outputs['Normal'], nz.inputs['Vector'])
    lane = wm('SUBTRACT', 1.0, wm('MULTIPLY', wm('EXPONENT', wm('MULTIPLY', wm('ABSOLUTE', dn.outputs['Value'], 0), -22.0), 0), wm('MULTIPLY', wm('POWER', nz.outputs['Fac'], 1.5), 0.8)))
    glow = wm('MULTIPLY', wm('MULTIPLY', wm('MULTIPLY', band, core), wm('POWER', nz.outputs['Fac'], 1.8)), wm('MULTIPLY', lane, milky))
    cm = wn.new('ShaderNodeMix'); cm.data_type = 'RGBA'; wl.new(wm('POWER', wm('MAXIMUM', dc.outputs['Value'], 0.0), 3.0), cm.inputs[0])
    cm.inputs[6].default_value = (*srgb('#aebcff'), 1); cm.inputs[7].default_value = (*srgb('#ffe1b3'), 1)
    bg = wn.new('ShaderNodeBackground'); wl.new(cm.outputs[2], bg.inputs['Color']); wl.new(glow, bg.inputs['Strength'])
    out = wn.new('ShaderNodeOutputWorld'); wl.new(bg.outputs[0], out.inputs['Surface'])
    return sky

def add_sun(direction, strength=4.0, color=(1, 1, 1)):
    ld = bpy.data.lights.new('Sun', 'SUN'); ld.energy = strength; ld.color = color; ld.angle = math.radians(0.5)
    so = bpy.data.objects.new('Sun', ld); scene.collection.objects.link(so)
    so.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler(); return so

def textured_sphere(name, tex, radius, loc, rim=None, rim_k=0.0, segs=256, rough=0.95):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=segs, ring_count=segs // 2, location=loc)
    p = bpy.context.active_object; p.name = name; bpy.ops.object.shade_smooth()
    m, nt = node_mat(name)
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(tex)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.inputs['Roughness'].default_value = rough
    link(nt, img.outputs['Color'], bs.inputs['Base Color'])
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    if rim:
        lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.1
        em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*srgb(rim), 1)
        link(nt, math_node(nt, 'MULTIPLY', lw.outputs['Fresnel'], rim_k), em.inputs['Strength'])
        ad = nt.nodes.new('ShaderNodeAddShader'); link(nt, bs.outputs[0], ad.inputs[0]); link(nt, em.outputs[0], ad.inputs[1])
        link(nt, ad.outputs[0], o.inputs['Surface'])
    else:
        link(nt, bs.outputs[0], o.inputs['Surface'])
    p.data.materials.append(m); return p

def star_surface(name, radius, loc, T, cell_scale, cell_contrast, strength, wobble=0.0):
    """Self-luminous star: blackbody colour, convection cells (Voronoi + noise), limb darkening."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=192, ring_count=96, location=loc)
    s = bpy.context.active_object; s.name = name; bpy.ops.object.shade_smooth()
    if wobble:
        tex = bpy.data.textures.new(name + 'Bump', 'CLOUDS'); tex.noise_scale = 0.6
        d = s.modifiers.new('Shape', 'DISPLACE'); d.texture = tex; d.strength = radius * wobble
    m, nt = node_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vr = nt.nodes.new('ShaderNodeTexVoronoi'); vr.feature = 'SMOOTH_F1'; vr.inputs['Scale'].default_value = cell_scale / radius   # cells across the disc, not per unit
    vr.inputs['Smoothness'].default_value = 0.6; vr.inputs['Randomness'].default_value = 0.9
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = cell_scale * 0.35 / radius; nz.inputs['Detail'].default_value = 10
    link(nt, tc.outputs['Object'], vr.inputs['Vector']); link(nt, tc.outputs['Object'], nz.inputs['Vector'])
    cells = math_node(nt, 'POWER', math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', vr.outputs['Distance'], 1.25)), 0.0), 1.6)
    gran = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', cells, cell_contrast), math_node(nt, 'MULTIPLY', nz.outputs['Fac'], 0.6))
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    limb = math_node(nt, 'POWER', lw.outputs['Facing'], 0.0) if False else math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', lw.outputs['Facing'], 0.75))
    stren = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', gran, limb), strength)
    bb = nt.nodes.new('ShaderNodeBlackbody'); bb.inputs['Temperature'].default_value = T
    hot = nt.nodes.new('ShaderNodeBlackbody'); hot.inputs['Temperature'].default_value = T * 1.25
    cm = nt.nodes.new('ShaderNodeMix'); cm.data_type = 'RGBA'; link(nt, cells, cm.inputs[0]); link(nt, bb.outputs[0], cm.inputs[6]); link(nt, hot.outputs[0], cm.inputs[7])
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, cm.outputs[2], e.inputs['Color']); link(nt, stren, e.inputs['Strength'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface'])
    s.data.materials.append(m); s.visible_shadow = False
    return s

def prominence(center, radius, height, angle, color, strength, thick):
    """An arc of glowing plasma standing on the limb."""
    cu = bpy.data.curves.new('Prom', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = thick; cu.bevel_resolution = 4
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
    c = Vector(center); up = Vector((math.cos(angle), 0, math.sin(angle)))
    side = Vector((0, 1, 0))
    pts = [c + up * radius - side * height * 0.8, c + up * (radius + height), c + up * radius + side * height * 0.8]
    for bp, p_ in zip(sp.bezier_points, pts):
        bp.co = p_; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    ob = bpy.data.objects.new('Prom', cu); scene.collection.objects.link(ob)
    m, nt = node_mat('PromMat'); m.surface_render_method = 'BLENDED'
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.08; nz.inputs['Detail'].default_value = 8
    link(nt, tc.outputs['Object'], nz.inputs['Vector'])
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1)
    link(nt, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', nz.outputs['Fac'], 3.0), strength), e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
    link(nt, math_node(nt, 'POWER', nz.outputs['Fac'], 2.0), mx.inputs['Fac']); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, e.outputs[0], mx.inputs[2])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, mx.outputs[0], o.inputs['Surface'])
    ob.data.materials.append(m); return ob

def galaxy_points(n, R_, arms, pitch, rng, spread=2.4, thick=0.35):
    B = math.tan(math.radians(pitch)); r0 = R_ * 0.08
    r = r0 + rng.exponential(R_ * 0.26, n); r = np.where(r > R_, r0 + rng.uniform(0, R_ - r0, n), r)
    k = rng.integers(0, arms, n)
    th = np.log(r / r0) / B + k * 2 * math.pi / arms + rng.normal(0, 1, n) * (0.12 + spread * r0 / r)
    z = rng.normal(0, 1, n) * (thick + 0.8 * np.exp(-r / (R_ * 0.1))) * R_ * 0.02
    return np.c_[r * np.cos(th), r * np.sin(th), z]

def instanced_points(name, P, size, color, strength, subdiv=1):
    me = bpy.data.meshes.new(name); me.vertices.add(len(P)); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel())
    a = me.attributes.new('size', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(size, np.float32))
    c_ = me.attributes.new('col', 'FLOAT_COLOR', 'POINT'); c_.data.foreach_set('color', np.c_[color, np.ones(len(P))].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    m, nt = node_mat(name + 'Mat')
    ac = nt.nodes.new('ShaderNodeAttribute'); ac.attribute_type = 'INSTANCER'; ac.attribute_name = 'col'
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, ac.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface'])
    gn = bpy.data.node_groups.new(name + 'GN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = gn.nodes.new('NodeGroupInput'), gn.nodes.new('NodeGroupOutput')
    ico = gn.nodes.new('GeometryNodeMeshIcoSphere'); ico.inputs['Subdivisions'].default_value = subdiv
    sm = gn.nodes.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = m
    na = gn.nodes.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'size'
    ins = gn.nodes.new('GeometryNodeInstanceOnPoints')
    gn.links.new(gi.outputs[0], ins.inputs['Points']); gn.links.new(ico.outputs['Mesh'], sm.inputs['Geometry'])
    gn.links.new(sm.outputs['Geometry'], ins.inputs['Instance']); gn.links.new(na.outputs['Attribute'], ins.inputs['Scale'])
    gn.links.new(ins.outputs['Instances'], go.inputs[0])
    ob.modifiers.new('GN', 'NODES').node_group = gn
    return ob

def glow_disc(name, R_, arms, pitch, core_col, arm_col, strength, dust=True):
    """Additive spiral glow + dark dust lanes on a disc, in the galaxy's local frame."""
    bpy.ops.mesh.primitive_plane_add(size=R_ * 2.6); g = bpy.context.active_object; g.name = name
    m, nt = node_mat(name); m.surface_render_method = 'BLENDED'
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); link(nt, tc.outputs['Object'], sep.inputs[0])
    x, y = sep.outputs['X'], sep.outputs['Y']
    rr = math_node(nt, 'SQRT', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', x, x), math_node(nt, 'MULTIPLY', y, y)))
    ang = math_node(nt, 'ARCTAN2', y, x)
    B = math.tan(math.radians(pitch)); r0 = R_ * 0.08
    ph = math_node(nt, 'SUBTRACT', ang, math_node(nt, 'DIVIDE', math_node(nt, 'LOGARITHM', math_node(nt, 'DIVIDE', math_node(nt, 'MAXIMUM', rr, r0 * 0.3), r0), math.e), B))
    armv = math_node(nt, 'POWER', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', math_node(nt, 'COSINE', math_node(nt, 'MULTIPLY', ph, float(arms))), 0.5), 0.5), 4.0)
    disc = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', rr, -3.2 / R_))
    bulge = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', rr, rr), -1.0 / (R_ * 0.12) ** 2))
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6.0 / R_; nz.inputs['Detail'].default_value = 10
    link(nt, tc.outputs['Object'], nz.inputs['Vector'])
    dens = math_node(nt, 'MULTIPLY', disc, math_node(nt, 'ADD', armv, 0.25))
    if dust:   # dust lanes: absorb on the inner edge of the arms
        lane = math_node(nt, 'POWER', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', math_node(nt, 'COSINE', math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', ph, 0.55), float(arms))), 0.5), 0.5), 10.0)
        dens = math_node(nt, 'MULTIPLY', dens, math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', lane, math_node(nt, 'MULTIPLY', nz.outputs['Fac'], 1.4))))
    cm = nt.nodes.new('ShaderNodeMix'); cm.data_type = 'RGBA'; link(nt, bulge, cm.inputs[0])
    cm.inputs[6].default_value = (*arm_col, 1); cm.inputs[7].default_value = (*core_col, 1)
    st = math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', dens, math_node(nt, 'ADD', nz.outputs['Fac'], 0.4)), math_node(nt, 'MULTIPLY', bulge, 3.0)), strength)
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, cm.outputs[2], e.inputs['Color']); link(nt, st, e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader')
    link(nt, e.outputs[0], ad.inputs[0]); link(nt, tr.outputs[0], ad.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, ad.outputs[0], o.inputs['Surface'])
    g.data.materials.append(m); g.visible_shadow = False
    return g

# ======================================================================= parts
def night_ridge(rise=False):
    # orient the sky so the Milky Way core stands ~28 deg above the horizon
    g = GC / np.linalg.norm(GC); n = GNP - np.dot(GNP, g) * g; n /= np.linalg.norm(n)
    el = math.radians(28)
    Z = math.sin(el) * g + math.cos(el) * n * 0.82 + math.cos(el) * np.cross(g, n) * 0.57; Z /= np.linalg.norm(Z)
    X = np.cross(Z, g); X /= np.linalg.norm(X); Y = np.cross(Z, X)
    R = np.stack([X, Y, Z])                                    # sky frame -> local horizon frame (z up)
    build_sky(R, milky=3.2, size_k=1.3)
    gdir = R @ g
    # terrain: dark ridges with distance haze
    rock = bpy.data.materials.new('Rock'); rock.use_nodes = True
    rb = rock.node_tree.nodes['Principled BSDF']; rb.inputs['Base Color'].default_value = (*srgb('#0d0f14'), 1); rb.inputs['Roughness'].default_value = 1
    for dist, height, scale_, seed in ((-60, 9, 0.02, 1), (-900, 110, 0.003, 2), (-2600, 340, 0.0012, 3)):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=400, y_subdivisions=60, size=1)
        t = bpy.context.active_object; t.scale = (abs(dist) * 6 + 400, abs(dist) * 0.8 + 60, 1)
        heading = math.atan2(gdir[1], gdir[0])
        t.location = (math.cos(heading) * -dist * 1.0, math.sin(heading) * -dist * 1.0, -2)
        t.rotation_euler = (0, 0, heading + math.pi / 2)
        tex = bpy.data.textures.new(f'Ridge{seed}', 'CLOUDS'); tex.noise_scale = 0.18; tex.noise_depth = 6
        d = t.modifiers.new('D', 'DISPLACE'); d.texture = tex; d.strength = height; d.texture_coords = 'GLOBAL'
        t.data.materials.append(rock)
    # a lone figure on the near ridge, looking up at the core
    fig = bpy.data.materials.new('Figure'); fig.use_nodes = True; fig.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.004, 0.004, 0.005, 1)
    hd = math.atan2(gdir[1], gdir[0]); fx, fy = math.cos(hd) * 40, math.sin(hd) * 40
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.15, location=(fx, fy, 6.5)); bpy.context.active_object.data.materials.append(fig)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(fx, fy, 7.25)); bpy.context.active_object.data.materials.append(fig)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.9, location=(fx - 0.12, fy, 5.6)); bpy.context.active_object.data.materials.append(fig)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.9, location=(fx + 0.12, fy, 5.6)); bpy.context.active_object.data.materials.append(fig)
    # faint green airglow on the horizon
    bpy.ops.mesh.primitive_cylinder_add(radius=8000, depth=900, location=(0, 0, 250), end_fill_type='NOTHING')
    ag = bpy.context.active_object
    m, nt = node_mat('Airglow'); m.surface_render_method = 'BLENDED'
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); link(nt, tc.outputs['Generated'], sep.inputs[0])
    fall = math_node(nt, 'POWER', math_node(nt, 'SUBTRACT', 1.0, sep.outputs['Z']), 6.0)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*srgb('#5f9e86'), 1); link(nt, math_node(nt, 'MULTIPLY', fall, 0.35), e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader'); link(nt, e.outputs[0], ad.inputs[0]); link(nt, tr.outputs[0], ad.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, ad.outputs[0], o.inputs['Surface']); ag.data.materials.append(m)
    back = Vector((-math.cos(hd), -math.sin(hd), 0))
    cpos = Vector((fx, fy, 5.2)) + back * (5.5 if not rise else 4.0) + Vector((1.2, 0, 0.0 if not rise else 2.5))
    cam_set(tuple(cpos), tuple(Vector((fx, fy, 6.5)) + Vector(gdir) * 40 + Vector((0, 0, 14 if not rise else 22))), 18 if not rise else 15)
    scene.view_settings.exposure = 1.0

def moon():
    build_sky(milky=0.15)
    mn = textured_sphere('Moon', A('8k_moon.jpg'), 1737, (0, 0, 0))
    mn.rotation_euler = (math.radians(90), 0, math.radians(200))
    textured_sphere('Earth', A('8k_earth_daymap.jpg'), 6371, (-14000, 52000, 9000), rim='#6fb6ff', rim_k=1.0, rough=0.6)
    add_sun(Vector((-0.75, -0.55, 0.35)), strength=5.0)
    cam_set((-1300, -4300, 900), (-2600, 12000, 2600), 30, fstop=None)

def sun():
    build_sky(milky=0.05)
    star_surface('Sun', 100, (0, 0, 0), 3900, 90, 1.6, 0.75)
    for ang, h, th in ((math.radians(64), 22, 1.6), (math.radians(108), 14, 1.1)):
        prominence((0, 0, 0), 99, h, ang, srgb('#ff5a1f'), 30, th)
    # corona: soft additive shell
    bpy.ops.mesh.primitive_uv_sphere_add(radius=118, segments=96, ring_count=48)
    co = bpy.context.active_object
    m, nt = node_mat('Corona'); m.surface_render_method = 'BLENDED'
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.6
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*srgb('#ffd8a8'), 1)
    link(nt, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', math_node(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), 4.0), 1.0), e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader'); link(nt, e.outputs[0], ad.inputs[0]); link(nt, tr.outputs[0], ad.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, ad.outputs[0], o.inputs['Surface']); co.data.materials.append(m)
    # Earth to scale (Sun radius / 109) between us and the Sun
    textured_sphere('Earth', A('8k_earth_daymap.jpg'), 100 / 109 * 1.0, (-10, -170, 25), rim='#6fb6ff', rim_k=1.2)
    add_sun(Vector((0.05, 1.0, -0.1)), strength=3.0)
    glare_set(threshold=1.2, mix=-0.4)
    cam_set((-30, -210, 150), (0, 0, 92), 46)

def proxima():
    build_sky(milky=0.3)
    star_surface('Proxima', 100, (0, 0, 0), 2500, 40, 1.8, 1.1)
    for ang, h, th in ((math.radians(30), 40, 2.6),):
        prominence((0, 0, 0), 99, h, ang, srgb('#ffb08a'), 45, th)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=8, location=(46, -60, 95))
    fl = bpy.context.active_object; fl.data.materials.append(emission_mat('Flare', srgb('#fff2e0'), 40)); fl.visible_shadow = False
    # Proxima b: dark rocky crescent in the foreground, lit red
    bpy.ops.mesh.primitive_uv_sphere_add(radius=60, segments=192, ring_count=96, location=(-70, -330, -95))
    pb = bpy.context.active_object; bpy.ops.object.shade_smooth()
    m, nt = node_mat('ProximaB')
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.08; nz.inputs['Detail'].default_value = 14
    link(nt, tc.outputs['Object'], nz.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); link(nt, nz.outputs['Fac'], cr.inputs['Fac'])
    cr.color_ramp.elements[0].color = (*srgb('#3b2a26'), 1); cr.color_ramp.elements[1].color = (*srgb('#a08070'), 1)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.inputs['Roughness'].default_value = 0.9; link(nt, cr.outputs['Color'], bs.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.6; link(nt, nz.outputs['Fac'], bump.inputs['Height']); link(nt, bump.outputs['Normal'], bs.inputs['Normal'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, bs.outputs[0], o.inputs['Surface']); pb.data.materials.append(m)
    sl = add_sun(Vector((0.15, 1.0, 0.45)), strength=4.0, color=(1.0, 0.45, 0.25))
    cam_set((-110, -520, -30), (5, 0, 20), 32)

def betelgeuse():
    build_sky(milky=0.25)
    star_surface('Betelgeuse', 100, (0, 0, 0), 2900, 7, 2.6, 1.0, wobble=0.035)
    # dusty envelope (volume)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=190, segments=64, ring_count=32)
    sh = bpy.context.active_object
    m, nt = node_mat('Dust')
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.02; nz.inputs['Detail'].default_value = 6
    link(nt, tc.outputs['Object'], nz.inputs['Vector'])
    vol = nt.nodes.new('ShaderNodeVolumePrincipled'); vol.inputs['Color'].default_value = (*srgb('#c0603a'), 1)
    vol.inputs['Emission Color'].default_value = (*srgb('#ff6a2a'), 1)
    link(nt, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', nz.outputs['Fac'], 3.0), 0.03), vol.inputs['Density'])
    link(nt, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', nz.outputs['Fac'], 4.0), 0.08), vol.inputs['Emission Strength'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, vol.outputs[0], o.inputs['Volume']); sh.data.materials.append(m)
    scene.eevee.volumetric_tile_size = '4'
    cam_set((-60, -520, 120), (0, 0, 10), 38)

def andromeda():
    build_sky(milky=0.12)
    gal = bpy.data.objects.new('M31', None); scene.collection.objects.link(gal)
    rng = np.random.default_rng(31); R_ = 100.0
    P = galaxy_points(60000, R_, 2, 12, rng, spread=3.0)
    bul = rng.normal(0, 1, (14000, 3)) * [R_ * 0.09, R_ * 0.07, R_ * 0.05]
    P = np.r_[P, bul]
    rr = np.hypot(P[:, 0], P[:, 1])
    col = np.where((rr < R_ * 0.18)[:, None], np.array(srgb('#ffe2b0'))[None, :], np.array(srgb('#bcd0ff'))[None, :])
    col = col * rng.uniform(0.6, 1.2, (len(P), 1))
    pts = instanced_points('M31Stars', P, rng.uniform(0.06, 0.16, len(P)), col, 3.0)
    glow = glow_disc('M31Glow', R_, 2, 12, srgb('#ffd9a0'), srgb('#7f9fe0'), 0.9)
    for o in (pts, glow): o.parent = gal
    gal.rotation_euler = (math.radians(13), math.radians(38), 0)    # disc normal 77 deg from the line of sight (M31), major axis diagonal
    for loc, sc, nm in (((22, 10, 30), (6, 5, 4), 'M32'), ((-40, 15, -70), (14, 7, 6), 'M110')):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=loc); s = bpy.context.active_object; s.scale = sc
        m, nt = node_mat(nm); m.surface_render_method = 'BLENDED'
        lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
        e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*srgb('#ffe6c4'), 1)
        link(nt, math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', math_node(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), 5.0), 0.9), e.inputs['Strength'])
        tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader'); link(nt, e.outputs[0], ad.inputs[0]); link(nt, tr.outputs[0], ad.inputs[1])
        o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, ad.outputs[0], o.inputs['Surface']); s.data.materials.append(m)
    cam_set((0, -330, 0), (0, 0, 0), 30)

def deep_field():
    rng = np.random.default_rng(13)
    world = bpy.data.worlds.new('Black'); scene.world = world; world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0005, 0.0005, 0.001, 1)
    n = 2600
    P = np.c_[rng.uniform(-1, 1, n), rng.uniform(-1, 1, n), rng.uniform(0, 1, n)]
    depth = 30 + P[:, 2] ** 1.6 * 2400
    P = np.c_[P[:, 0] * depth * 0.32, depth, P[:, 1] * depth * 0.58]
    red = np.clip(depth / 2400, 0, 1)
    me = bpy.data.meshes.new('Gal'); me.vertices.add(n); me.vertices.foreach_set('co', P.astype(np.float32).ravel())
    for nm, data in (('size', rng.lognormal(math.log(4), 0.5, n)), ('red', red), ('kind', (rng.random(n) < 0.55).astype(float)), ('seed', rng.random(n))):
        a = me.attributes.new(nm, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(data, np.float32))
    ob = bpy.data.objects.new('Galaxies', me); scene.collection.objects.link(ob)
    m, nt = node_mat('GalSprite'); m.surface_render_method = 'BLENDED'
    def at(nm):
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_type = 'INSTANCER'; a.attribute_name = nm; return a.outputs['Fac']
    uva = nt.nodes.new('ShaderNodeAttribute'); uva.attribute_type = 'GEOMETRY'; uva.attribute_name = 'guv'
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); link(nt, uva.outputs['Vector'], sep.inputs[0])
    x = math_node(nt, 'SUBTRACT', sep.outputs['X'], 0.5); y = math_node(nt, 'SUBTRACT', sep.outputs['Y'], 0.5)
    rr = math_node(nt, 'SQRT', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', x, x), math_node(nt, 'MULTIPLY', y, y)))
    ang = math_node(nt, 'ARCTAN2', y, x)
    spiral = math_node(nt, 'POWER', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', math_node(nt, 'COSINE', math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', ang, math_node(nt, 'MULTIPLY', math_node(nt, 'LOGARITHM', math_node(nt, 'MAXIMUM', rr, 0.01), math.e), 3.0)), 2.0)), 0.5), 0.5), 3.0)
    core = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', rr, rr), -140.0))
    halo = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', rr, -11.0))
    shape = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', at('kind'), math_node(nt, 'MULTIPLY', spiral, halo)), math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', 1.0, at('kind')), math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', rr, -9.0))))
    inten = math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', shape, 1.2), math_node(nt, 'MULTIPLY', core, 2.5)), math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'SMOOTH_MIN', math_node(nt, 'MULTIPLY', rr, 2.0), 1.0) if False else math_node(nt, 'POWER', math_node(nt, 'MINIMUM', math_node(nt, 'MULTIPLY', rr, 2.0), 1.0), 4.0)))
    cm = nt.nodes.new('ShaderNodeMix'); cm.data_type = 'RGBA'; link(nt, at('red'), cm.inputs[0])
    cm.inputs[6].default_value = (*srgb('#d6e4ff'), 1); cm.inputs[7].default_value = (*srgb('#ff5a1f'), 1)
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, cm.outputs[2], e.inputs['Color']); link(nt, math_node(nt, 'MULTIPLY', inten, 0.55), e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader'); link(nt, e.outputs[0], ad.inputs[0]); link(nt, tr.outputs[0], ad.inputs[1])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, ad.outputs[0], o.inputs['Surface'])
    gn = bpy.data.node_groups.new('GalGN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = gn.nodes; L = gn.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    grid = N.new('GeometryNodeMeshGrid'); grid.inputs['Size X'].default_value = 1; grid.inputs['Size Y'].default_value = 1
    sm = N.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = m
    na = N.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'size'
    rv = N.new('FunctionNodeRandomValue'); rv.data_type = 'FLOAT_VECTOR'; rv.inputs['Min'].default_value = (0, 0, 0); rv.inputs['Max'].default_value = (6.28, 6.28, 6.28)
    ins = N.new('GeometryNodeInstanceOnPoints')
    st = N.new('GeometryNodeStoreNamedAttribute'); st.data_type = 'FLOAT_VECTOR'; st.domain = 'CORNER'; st.inputs['Name'].default_value = 'guv'
    L.new(grid.outputs['Mesh'], st.inputs['Geometry']); L.new(grid.outputs['UV Map'], st.inputs['Value'])
    L.new(gi.outputs[0], ins.inputs['Points']); L.new(st.outputs['Geometry'], sm.inputs['Geometry']); L.new(sm.outputs['Geometry'], ins.inputs['Instance'])
    L.new(na.outputs['Attribute'], ins.inputs['Scale']); L.new(rv.outputs['Value'], ins.inputs['Rotation'])
    L.new(ins.outputs['Instances'], go.inputs[0])
    ob.modifiers.new('GN', 'NODES').node_group = gn
    cam_set((0, 0, 0), (0, 100, 0), 32, fstop=1.2, focus=160)

def cmb():
    rng = np.random.default_rng(7)
    world = bpy.data.worlds.new('Black'); scene.world = world; world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0, 0.0, 0.0, 1)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=100, segments=256, ring_count=128); s = bpy.context.active_object; bpy.ops.object.shade_smooth()
    m, nt = node_mat('CMB')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    acc = None
    for sc, w in ((0.03, 0.45), (0.08, 0.35), (0.2, 0.2)):          # several angular scales, like the acoustic peaks
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = sc; nz.inputs['Detail'].default_value = 2
        link(nt, tc.outputs['Object'], nz.inputs['Vector'])
        term = math_node(nt, 'MULTIPLY', nz.outputs['Fac'], w)
        acc = term if acc is None else math_node(nt, 'ADD', acc, term)
    cr = nt.nodes.new('ShaderNodeValToRGB'); link(nt, acc, cr.inputs['Fac'])
    els = cr.color_ramp.elements
    els[0].position = 0.38; els[0].color = (*srgb('#0b1f8f'), 1); els[1].position = 0.62; els[1].color = (*srgb('#d1261b'), 1)
    for pos_, hx in ((0.45, '#3d9be8'), (0.5, '#f4f1e6'), (0.55, '#f2a23a')):
        el = els.new(pos_); el.color = (*srgb(hx), 1)
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, cr.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = 1.4
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface']); s.data.materials.append(m)
    # thin atmosphere-like rim glow
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.08
    cam_set((0, -290, 60), (0, 0, 0), 30)

def reuse(src):
    import shutil
    shutil.copy(src, os.path.join(ROOT, 'out', f'part_{PART:02d}.png'))
    print('REUSED', src); sys.exit(0)

PARTS = {
    1: lambda: night_ridge(False), 2: moon, 3: sun,
    4: lambda: reuse(os.path.join(REELS, 'voyager', 'out', 'shot_B', 'f_0061.png')),
    5: lambda: reuse(os.path.join(REELS, 'voyager', 'out', 'shot_E', 'f_0121.png')),
    6: proxima, 7: betelgeuse, 8: andromeda, 9: deep_field, 10: cmb, 11: lambda: night_ridge(True),
}
PARTS[PART]()
if PART in (3, 6, 7, 9):            # glowing stars / galaxies: keep saturated hues (AgX washes bright emission to white)
    scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'
    scene.view_settings.exposure = float(arg('--exposure', -0.3))
scene.render.filepath = os.path.join(ROOT, 'out', f'part_{PART:02d}.png')
bpy.ops.render.render(write_still=True)
print('RENDERED part', PART)
