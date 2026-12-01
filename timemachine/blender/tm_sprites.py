"""Deep-field galaxy sprites and the (simulated) CMB material, shared by the deepfield and cmb shots
so the wall at the end of one shot is the same pattern as the sphere at the start of the next."""
import bpy, math, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), '.claude', 'skills', 'celestial-bodies', 'scripts'))
import scene_kit as K

def galaxy_sprites(ob, strength=0.55):
    """Point mesh with float attrs size/red/kind -> camera-agnostic flat sprites (spiral or elliptical)."""
    m = K.new_material('GalSprite'); m.surface_render_method = 'BLENDED'; g = K.G(m)
    def at(nm):
        a = g.node('ShaderNodeAttribute'); a.attribute_type = 'INSTANCER'; a.attribute_name = nm; return a.outputs['Fac']
    uva = g.node('ShaderNodeAttribute'); uva.attribute_type = 'GEOMETRY'; uva.attribute_name = 'guv'
    sx, sy, _ = g.sep(uva.outputs['Vector'])
    x = g.math('SUBTRACT', sx, 0.5); y = g.math('SUBTRACT', sy, 0.5)
    rr = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', x, x), g.math('MULTIPLY', y, y)))
    ang = g.math('ARCTAN2', y, x)
    wind = g.math('MULTIPLY', g.math('LOGARITHM', g.math('MAXIMUM', rr, 0.01), math.e), 3.0)
    spiral = g.math('POWER', g.math('ADD', g.math('MULTIPLY', g.math('COSINE', g.math('MULTIPLY', g.math('SUBTRACT', ang, wind), 2.0)), 0.5), 0.5), 3.0)
    core = g.math('EXPONENT', g.math('MULTIPLY', g.math('MULTIPLY', rr, rr), -140.0))
    halo = g.math('EXPONENT', g.math('MULTIPLY', rr, -11.0))
    kind = at('kind')
    shape = g.math('ADD', g.math('MULTIPLY', kind, g.math('MULTIPLY', spiral, halo)),
                   g.math('MULTIPLY', g.math('SUBTRACT', 1.0, kind), g.math('EXPONENT', g.math('MULTIPLY', rr, -9.0))))
    edge = g.math('SUBTRACT', 1.0, g.math('POWER', g.math('MINIMUM', g.math('MULTIPLY', rr, 2.0), 1.0), 4.0))
    inten = g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', shape, 1.2), g.math('MULTIPLY', core, 2.5)), edge)
    cm = g.node('ShaderNodeMix'); cm.data_type = 'RGBA'; g.link(at('red'), cm.inputs[0])
    cm.inputs[6].default_value = (*K.srgb('#d6e4ff'), 1); cm.inputs[7].default_value = (*K.srgb('#ff5a1f'), 1)
    e = g.node('ShaderNodeEmission'); g.link(cm.outputs[2], e.inputs['Color']); g.link(g.math('MULTIPLY', inten, strength), e.inputs['Strength'])
    tr = g.node('ShaderNodeBsdfTransparent'); ad = g.node('ShaderNodeAddShader'); g.link(e.outputs[0], ad.inputs[0]); g.link(tr.outputs[0], ad.inputs[1])
    o = g.node('ShaderNodeOutputMaterial'); g.link(ad.outputs[0], o.inputs['Surface'])
    gn = bpy.data.node_groups.new('GalGN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = gn.nodes, gn.links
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
    return m

def cmb_material(scale, strength=1.4):
    """SIMULATED CMB-like anisotropy (labelled on screen): three noise scales, Planck-style blue-white-red ramp.
    `scale` multiplies Object coordinates: pick it so the pattern period matches across the deepfield->cmb cut."""
    m = K.new_material('CMB'); g = K.G(m)
    tc = g.node('ShaderNodeTexCoord'); acc = None
    for k, w in ((1.0, 0.45), (2.67, 0.35), (6.67, 0.2)):          # several angular scales, like the acoustic peaks
        nz = g.node('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale * k; nz.inputs['Detail'].default_value = 2
        g.link(tc.outputs['Object'], nz.inputs['Vector'])
        term = g.math('MULTIPLY', nz.outputs['Fac'], w)
        acc = term if acc is None else g.math('ADD', acc, term)
    cr = g.node('ShaderNodeValToRGB'); g.link(acc, cr.inputs['Fac'])
    els = cr.color_ramp.elements
    els[0].position = 0.38; els[0].color = (*K.srgb('#0b1f8f'), 1); els[1].position = 0.62; els[1].color = (*K.srgb('#d1261b'), 1)
    for p_, hx in ((0.45, '#3d9be8'), (0.5, '#f4f1e6'), (0.55, '#f2a23a')):
        el = els.new(p_); el.color = (*K.srgb(hx), 1)
    e = g.node('ShaderNodeEmission'); g.link(cr.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = strength
    o = g.node('ShaderNodeOutputMaterial'); g.link(e.outputs[0], o.inputs['Surface'])
    return m
