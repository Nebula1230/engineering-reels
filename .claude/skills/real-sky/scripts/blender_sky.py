"""Shared helpers. Import from a Blender script:  sys.path.insert(0, <skill>/scripts); from blender_sky import *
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

EPS = math.radians(23.4393)                     # obliquity of the ecliptic
def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return m, nt

def link(nt, a, b): nt.links.new(a, b)

def sph(lon, lat): return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)

GC = sph(np.radians(266.84), np.radians(-5.54)); GNP = sph(np.radians(180.02), np.radians(29.81))   # galactic centre / north pole, ecliptic frame
HIPPARCOS = os.environ.get('HIPPARCOS_TSV', os.path.expanduser('~/Documents/engineering-reels/voyager/assets/hipparcos.tsv'))
REELS = os.path.dirname(os.path.dirname(os.path.dirname(HIPPARCOS)))

def build_sky(R=np.eye(3), radius=9e5, milky=0.4, size_k=1.0):
    rows = []
    for line in open(HIPPARCOS):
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
