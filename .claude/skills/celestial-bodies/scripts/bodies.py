"""Shared helpers. Import from a Blender script:  sys.path.insert(0, <skill>/scripts); from bodies import *
Requires a `scene` and (for the sky) a camera named by the caller; see SKILL.md.
"""
import bpy, math, os
import numpy as np
from mathutils import Vector

scene = bpy.context.scene      # re-bind with set_scene() after read_factory_settings()
cam = None
def set_scene(sc, camera=None):
    global scene, cam
    scene = sc; cam = camera

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return m, nt

def link(nt, a, b): nt.links.new(a, b)

def math_node(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op
    for i, v in ((0, a), (1, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = v
        else: link(nt, v, n.inputs[i])
    return n.outputs[0]

def emission_mat(name, color, strength):
    m, nt = node_mat(name)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); link(nt, e.outputs[0], o.inputs['Surface']); return m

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

def star_surface(name, radius, loc, T, cell_scale, cell_contrast, strength, wobble=0.0, palette='cinematic', limb=0.75):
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
    # limb darkening: 0.75 is right for a star seen whole from afar; for close-ups (camera within ~3 radii) most of the
    # visible surface is near the limb and the star reads dim/brown -> use limb ~0.4
    limb_f = math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', lw.outputs['Facing'], limb))
    stren = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', gran, limb_f), strength)
    bb = nt.nodes.new('ShaderNodeBlackbody'); bb.inputs['Temperature'].default_value = T
    hot = nt.nodes.new('ShaderNodeBlackbody'); hot.inputs['Temperature'].default_value = T * 1.25
    cm = nt.nodes.new('ShaderNodeMix'); cm.data_type = 'RGBA'; link(nt, cells, cm.inputs[0]); link(nt, bb.outputs[0], cm.inputs[6]); link(nt, hot.outputs[0], cm.inputs[7])
    if palette == 'cinematic':
        # Stylised (say so in captions): physical blackbody hues at 2500-6000 K are pale cream/peach on screen,
        # and boosting them just clips towards yellow. Use an explicit, non-clipping ramp per star class instead:
        # dark lanes -> cell body -> hot centre. Calibrated with check_still.py --glowing (hue/sat/value targets).
        RAMPS = {'red':  ['#3a0500', '#a82400', '#ff5a0a', '#ffa040'],     # red dwarfs & supergiants (< 4000 K)
                 'sun':  ['#4a1600', '#c84a00', '#ff8c1a', '#ffd27a'],     # Sun-like, "filtered" look (4000-7500 K)
                 'blue': ['#0a1a4a', '#2f5fd0', '#8ab4ff', '#e6f0ff']}     # hot stars (> 7500 K)
        cls = 'red' if T < 4000 else ('sun' if T < 7500 else 'blue')
        cr = nt.nodes.new('ShaderNodeValToRGB'); link(nt, cells, cr.inputs['Fac'])
        els = cr.color_ramp.elements
        els[0].position, els[0].color = 0.0, (*srgb(RAMPS[cls][0]), 1)
        els[1].position, els[1].color = 1.0, (*srgb(RAMPS[cls][3]), 1)
        for pos_, hx in ((0.35, RAMPS[cls][1]), (0.75, RAMPS[cls][2])):
            el = els.new(pos_); el.color = (*srgb(hx), 1)
        out_col = cr.outputs['Color']
    else:
        out_col = cm.outputs[2]
    e = nt.nodes.new('ShaderNodeEmission'); link(nt, out_col, e.inputs['Color']); link(nt, stren, e.inputs['Strength'])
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

def ring_mesh(r_in, r_out, ring_texture, segs=512):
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
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(ring_texture)
    pb = nt.nodes.new('ShaderNodeBsdfPrincipled'); pb.inputs['Roughness'].default_value = 0.8
    nt.links.new(img.outputs['Color'], pb.inputs['Base Color']); nt.links.new(img.outputs['Alpha'], pb.inputs['Alpha'])
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(pb.outputs[0], o.inputs['Surface'])
    ob.data.materials.append(m_)
    return ob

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

def load_polyhaven(kind, names, library_path):
    with bpy.data.libraries.load(library_path, link=False) as (src, dst):
        setattr(dst, kind, [n for n in getattr(src, kind) if n in names])
    return {x.name: x for x in getattr(bpy.data, kind) if x.name in names}
