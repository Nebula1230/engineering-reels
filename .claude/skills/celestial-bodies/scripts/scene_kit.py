"""Scene kit v2: cinematic render setup + physically-motivated planet / ring / Earth / nebula builders for Blender 4.5 Eevee.

Usage (inside a Blender script):
    import sys; sys.path.insert(0, '<skill>/celestial-bodies/scripts'); import scene_kit as K
    scene, cam, look = K.new_scene()
    K.render_setup(scene, kind='solid')                    # or 'glowing' for stars/nebulae/discs
    sun = K.Vector((-0.8, -0.5, 0.25)).normalized()        # direction TO the sun (world)
    sat = K.saturn(sun, radius=58.2, tilt_deg=26.7)         # units: 1000 km
    K.cam_set(cam, look, (..), (..), lens=35)
Design notes (why, not just what):
- Shadows between planet and rings, the day-side-only atmosphere and the night lights are computed IN THE MATERIALS
  from the sun direction (analytic ray tests). They are exact, noise-free and immune to stray shadow casters
  (the classic "probe shadow on the rings" bug). Lamps can then run with shadows OFF for planets/rings.
- Every planet material exposes a node named 'SunDir' (CombineXYZ). Call update_sun(obj) if the sun or the object
  rotation changes (per frame in a handler).
"""
import bpy, math, os
from mathutils import Vector, Matrix

ASSETS = os.environ.get('SPACE_ASSETS', os.path.expanduser('~/Documents/engineering-reels/assets'))

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

# ------------------------------------------------------------------ small node-graph helpers
class G:
    """Tiny builder for material node graphs: g = G(mat); g.math('MULTIPLY', a, 2.0)."""
    def __init__(self, mat):
        self.nt = mat.node_tree; self.N = self.nt.nodes; self.L = self.nt.links
    def node(self, t, **kw):
        n = self.N.new(t)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def link(self, a, b): self.L.new(a, b)
    def _in(self, sock, v):
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, tuple): sock.default_value = v
        else: self.L.new(v, sock)
    def math(self, op, a, b=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        self._in(n.inputs[0], a)
        if b is not None: self._in(n.inputs[1], b)
        return n.outputs[0]
    def vmath(self, op, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        self._in(n.inputs[0], a)
        if b is not None: self._in(n.inputs[1], b)
        if scale is not None: self._in(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs['Vector']
    def sep(self, v):
        n = self.node('ShaderNodeSeparateXYZ'); self.link(v, n.inputs[0]); return n.outputs['X'], n.outputs['Y'], n.outputs['Z']
    def smooth(self, e0, e1, x):
        n = self.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); n.clamp = True
        n.inputs['From Min'].default_value = e0; n.inputs['From Max'].default_value = e1
        self._in(n.inputs['Value'], x); return n.outputs['Result']
    def mix_rgb(self, fac, a, b, blend='MIX'):
        n = self.node('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        self._in(n.inputs[0], fac); self._in(n.inputs[6], a); self._in(n.inputs[7], b); return n.outputs[2]
    def image(self, path, vector=None, extension='REPEAT', colorspace='sRGB'):
        n = self.node('ShaderNodeTexImage'); n.image = bpy.data.images.load(path, check_existing=True)
        n.image.colorspace_settings.name = colorspace; n.extension = extension
        if vector is not None: self.link(vector, n.inputs['Vector'])
        return n

def new_material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes.clear(); return m

# ------------------------------------------------------------------ scene, camera, render
def new_scene(reset=True):
    if reset: bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cd = bpy.data.cameras.new('Cam'); cd.clip_start = 0.5; cd.clip_end = 1e6
    cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
    look = bpy.data.objects.new('Look', None); scene.collection.objects.link(look)
    t = cam.constraints.new('TRACK_TO'); t.target = look; t.track_axis = 'TRACK_NEGATIVE_Z'; t.up_axis = 'UP_Y'
    w = bpy.data.worlds.new('Space'); scene.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
    return scene, cam, look

def cam_set(cam, look, pos, target, lens=35, fstop=None, focus=None):
    cam.location = pos; look.location = target; cam.data.lens = lens
    cam.data.dof.use_dof = fstop is not None
    if fstop:
        cam.data.dof.aperture_fstop = fstop
        cam.data.dof.focus_distance = focus or (Vector(pos) - Vector(target)).length

def render_setup(scene, kind='solid', samples=48, size=(1080, 1920), motion_blur=True,
                 bloom=0.35, vignette=0.35, dispersion=0.006, exposure=0.0):
    """kind='solid'  -> AgX Punchy (lit rock/metal/planets);  kind='glowing' -> Standard (stars, discs, nebulae keep their hue)."""
    r = scene.render; r.engine = 'BLENDER_EEVEE_NEXT'
    r.resolution_x, r.resolution_y = size; r.resolution_percentage = 100
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
    r.use_motion_blur = motion_blur; r.motion_blur_shutter = 0.5
    ee = scene.eevee; ee.taa_render_samples = samples; ee.use_raytracing = True
    try: ee.volumetric_tile_size = '4'
    except TypeError: pass
    if kind == 'glowing':
        scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'
    else:
        scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Punchy'
    scene.view_settings.exposure = exposure
    # compositor: bloom -> subtle lens dispersion -> vignette
    scene.use_nodes = True; ct = scene.node_tree; ct.nodes.clear(); N = ct.nodes; L = ct.links
    rl = N.new('CompositorNodeRLayers'); out = N.new('CompositorNodeComposite')
    cur = rl.outputs['Image']
    if bloom:
        gl = N.new('CompositorNodeGlare'); gl.glare_type = 'FOG_GLOW'
        for k, v in (('threshold', 0.85), ('size', 9), ('quality', 'HIGH'), ('mix', bloom - 1.0)):
            try: setattr(gl, k, v)
            except (AttributeError, TypeError): pass
        L.new(cur, gl.inputs['Image']); cur = gl.outputs['Image']
    if dispersion:
        ld = N.new('CompositorNodeLensdist')
        try: ld.inputs['Dispersion'].default_value = dispersion
        except (KeyError, AttributeError): pass
        L.new(cur, ld.inputs['Image']); cur = ld.outputs['Image']
    if vignette:
        em = N.new('CompositorNodeEllipseMask'); em.width = 0.95; em.height = 0.78
        bl = N.new('CompositorNodeBlur'); bl.size_x = bl.size_y = 260; bl.filter_type = 'GAUSS'
        L.new(em.outputs['Mask'], bl.inputs['Image'])
        mr = N.new('CompositorNodeMapRange')
        mr.inputs['From Min'].default_value = 0; mr.inputs['From Max'].default_value = 1
        mr.inputs['To Min'].default_value = 1 - vignette; mr.inputs['To Max'].default_value = 1
        L.new(bl.outputs['Image'], mr.inputs['Value'])
        mx = N.new('CompositorNodeMixRGB'); mx.blend_type = 'MULTIPLY'; mx.inputs['Fac'].default_value = 1
        L.new(cur, mx.inputs[1]); L.new(mr.outputs['Value'], mx.inputs[2]); cur = mx.outputs['Image']
    L.new(cur, out.inputs['Image'])

def add_sun_lamp(direction, strength=4.0, color=(1, 1, 1), shadows=False):
    """Key light. Shadows default OFF: planet/ring shadows are analytic in the materials (see module docstring)."""
    ld = bpy.data.lights.new('Sun', 'SUN'); ld.energy = strength; ld.color = color; ld.angle = math.radians(0.5)
    ld.use_shadow = shadows
    o = bpy.data.objects.new('Sun', ld); bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler()
    return o

# ------------------------------------------------------------------ sun direction plumbing
def _sun_node(g, name='SunDir'):
    n = g.node('ShaderNodeCombineXYZ'); n.name = name; n.label = name; return n

def update_sun(obj, world_sun_dir):
    """Write the sun direction into the object's local frame (what the analytic shading uses)."""
    inv = obj.matrix_world.to_3x3().normalized().inverted()
    d = (inv @ Vector(world_sun_dir)).normalized()
    for slot in obj.material_slots:
        if slot.material and slot.material.node_tree:
            n = slot.material.node_tree.nodes.get('SunDir')
            if n: n.inputs[0].default_value, n.inputs[1].default_value, n.inputs[2].default_value = d

# ------------------------------------------------------------------ planets
def planet(name, day_tex, radius, loc=(0, 0, 0), sun_dir=(1, 0, 0), atmo='#6fb6ff', atmo_k=0.0,
           night_tex=None, night_k=2.5, rings=None, roughness=0.9, specular=0.05, segments=256, parent=None):
    """Textured planet. Poles along local Z (never rotate it 90 deg on X: you'd see the pole).
    atmo_k > 0: day-side-only atmospheric glow (fades across the terminator, no glow on the night side).
    night_tex: city lights on the night side only.  rings=(r_in, r_out, ring_tex): ring shadow cast on the globe."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=segments, ring_count=segments // 2, location=loc)
    p = bpy.context.active_object; p.name = name; bpy.ops.object.shade_smooth()
    if parent: p.parent = parent
    m = new_material(name); g = G(m)
    tc = g.node('ShaderNodeTexCoord')
    sun = _sun_node(g)
    N = g.vmath('NORMALIZE', tc.outputs['Object'])
    ndl = g.vmath('DOT_PRODUCT', N, sun.outputs[0])
    day = g.image(day_tex)
    base = day.outputs['Color']
    if rings:   # analytic ring shadow: march from the surface point towards the sun, hit the ring plane z=0
        r_in, r_out, rtex = rings
        P = tc.outputs['Object']; Px, Py, Pz = g.sep(P); Lx, Ly, Lz = g.sep(sun.outputs[0])
        t = g.math('DIVIDE', g.math('MULTIPLY', Pz, -1.0), Lz)
        hit = g.vmath('ADD', P, g.vmath('SCALE', sun.outputs[0], scale=t))
        hx, hy, _ = g.sep(hit)
        rr = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', hx, hx), g.math('MULTIPLY', hy, hy)))
        u = g.math('DIVIDE', g.math('SUBTRACT', rr, r_in), r_out - r_in)
        uv = g.node('ShaderNodeCombineXYZ'); g.link(u, uv.inputs[0]); uv.inputs[1].default_value = 0.5
        ring_img = g.image(rtex, uv.outputs[0], extension='CLIP')
        inside = g.math('MULTIPLY', g.math('MULTIPLY', g.math('GREATER_THAN', t, 0.0), g.math('GREATER_THAN', rr, r_in)), g.math('LESS_THAN', rr, r_out))
        shade = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', g.math('MULTIPLY', inside, ring_img.outputs['Alpha']), 0.88))
        base = g.mix_rgb(1.0, base, g.math('MAXIMUM', shade, 0.0), blend='MULTIPLY')
    bs = g.node('ShaderNodeBsdfPrincipled'); bs.inputs['Roughness'].default_value = roughness
    g.link(base, bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value = specular   # planets are not glossy: default specular mirrors the star field as faint specks
    shader = bs.outputs[0]
    if atmo_k:
        lw = g.node('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.12
        dayside = g.smooth(-0.18, 0.35, ndl)
        em = g.node('ShaderNodeEmission'); em.inputs['Color'].default_value = (*srgb(atmo), 1)
        g.link(g.math('MULTIPLY', g.math('MULTIPLY', lw.outputs['Fresnel'], dayside), atmo_k), em.inputs['Strength'])
        ad = g.node('ShaderNodeAddShader'); g.link(shader, ad.inputs[0]); g.link(em.outputs[0], ad.inputs[1]); shader = ad.outputs[0]
    if night_tex:
        nimg = g.image(night_tex)
        nightside = g.math('SUBTRACT', 1.0, g.smooth(-0.12, 0.12, ndl))
        em2 = g.node('ShaderNodeEmission'); g.link(nimg.outputs['Color'], em2.inputs['Color'])
        g.link(g.math('MULTIPLY', nightside, night_k), em2.inputs['Strength'])
        ad2 = g.node('ShaderNodeAddShader'); g.link(shader, ad2.inputs[0]); g.link(em2.outputs[0], ad2.inputs[1]); shader = ad2.outputs[0]
    o = g.node('ShaderNodeOutputMaterial'); g.link(shader, o.inputs['Surface'])
    p.data.materials.append(m); p.visible_shadow = False
    update_sun(p, sun_dir)
    return p

def clouds(planet_obj, tex, radius_k=1.006, density=1.0, sun_dir=(1, 0, 0)):
    """Separate cloud shell: depth over the surface, lit by the sun, transparent where clear."""
    r = planet_obj.dimensions.x / 2 * radius_k
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=192, ring_count=96, location=planet_obj.location)
    c = bpy.context.active_object; c.name = planet_obj.name + 'Clouds'; bpy.ops.object.shade_smooth()
    c.parent = planet_obj.parent; c.rotation_euler = planet_obj.rotation_euler
    m = new_material(c.name); m.surface_render_method = 'BLENDED'; g = G(m)
    img = g.image(tex)
    bs = g.node('ShaderNodeBsdfPrincipled'); bs.inputs['Base Color'].default_value = (1, 1, 1, 1); bs.inputs['Roughness'].default_value = 1.0
    g.link(g.math('MULTIPLY', img.outputs['Color'], density), bs.inputs['Alpha'])
    o = g.node('ShaderNodeOutputMaterial'); g.link(bs.outputs[0], o.inputs['Surface'])
    c.data.materials.append(m); c.visible_shadow = False
    return c

def rings(r_in, r_out, tex, planet_radius, sun_dir=(1, 0, 0), brightness=2.2, segs=720, parent=None):
    """Ring annulus with radial UVs (u: inner->outer) + analytic planet shadow (ray from ring point towards the sun vs the sphere)."""
    import bmesh
    me = bpy.data.meshes.new('Rings'); bm = bmesh.new(); uvl = bm.loops.layers.uv.new()
    vi = [bm.verts.new((r_in * math.cos(2 * math.pi * j / segs), r_in * math.sin(2 * math.pi * j / segs), 0)) for j in range(segs)]
    vo = [bm.verts.new((r_out * math.cos(2 * math.pi * j / segs), r_out * math.sin(2 * math.pi * j / segs), 0)) for j in range(segs)]
    for j in range(segs):
        k = (j + 1) % segs; f = bm.faces.new((vi[j], vi[k], vo[k], vo[j]))
        for l, uv in zip(f.loops, ((0, 0), (0, 1), (1, 1), (1, 0))): l[uvl].uv = uv
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('Rings', me); bpy.context.scene.collection.objects.link(ob)
    if parent: ob.parent = parent
    m = new_material('Rings'); m.surface_render_method = 'BLENDED'; g = G(m)
    tc = g.node('ShaderNodeTexCoord'); sun = _sun_node(g)
    img = g.image(tex, tc.outputs['UV'], extension='CLIP')
    Q = tc.outputs['Object']
    b = g.vmath('DOT_PRODUCT', Q, sun.outputs[0])
    cc = g.math('SUBTRACT', g.vmath('DOT_PRODUCT', Q, Q), planet_radius * planet_radius)
    disc = g.math('SUBTRACT', g.math('MULTIPLY', b, b), cc)
    tnear = g.math('SUBTRACT', g.math('MULTIPLY', b, -1.0), g.math('SQRT', g.math('MAXIMUM', disc, 0.0)))
    in_shadow = g.math('MULTIPLY', g.math('GREATER_THAN', disc, 0.0), g.math('GREATER_THAN', tnear, 0.0))
    lit = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', in_shadow, 0.93))
    _, _, Lz = g.sep(sun.outputs[0])
    sunlit = g.math('ADD', 0.25, g.math('MULTIPLY', g.math('POWER', g.math('ABSOLUTE', Lz), 0.5), 0.75))   # low sun -> dimmer rings
    col = g.mix_rgb(1.0, img.outputs['Color'], g.math('MULTIPLY', g.math('MULTIPLY', lit, sunlit), brightness), blend='MULTIPLY')
    bs = g.node('ShaderNodeBsdfPrincipled'); bs.inputs['Roughness'].default_value = 0.85
    g.link(col, bs.inputs['Base Color']); g.link(img.outputs['Alpha'], bs.inputs['Alpha'])
    em = g.node('ShaderNodeEmission'); g.link(col, em.inputs['Color']); g.link(g.math('MULTIPLY', img.outputs['Alpha'], 0.12), em.inputs['Strength'])
    ad = g.node('ShaderNodeAddShader'); g.link(bs.outputs[0], ad.inputs[0]); g.link(em.outputs[0], ad.inputs[1])
    o = g.node('ShaderNodeOutputMaterial'); g.link(ad.outputs[0], o.inputs['Surface'])
    ob.data.materials.append(m); ob.visible_shadow = False
    update_sun(ob, sun_dir)
    return ob

def saturn(sun_dir, radius=58.2, tilt_deg=26.7, loc=(0, 0, 0), spin_deg=0.0):
    """Saturn with rings and mutual analytic shadows. Units: 1000 km (radius 58.2; rings 74.5-140.2)."""
    sys_ = bpy.data.objects.new('SaturnSystem', None); bpy.context.scene.collection.objects.link(sys_)
    sys_.location = loc; sys_.rotation_euler = (math.radians(tilt_deg), 0, math.radians(spin_deg))
    bpy.context.view_layer.update()
    r_in, r_out = 74.5, 140.2
    rtex = os.path.join(ASSETS, '8k_saturn_ring_alpha.png')
    p = planet('Saturn', os.path.join(ASSETS, '8k_saturn.jpg'), radius, (0, 0, 0), sun_dir, atmo='#ffe2b0', atmo_k=0.25,
               rings=(r_in, r_out, rtex), parent=sys_)
    p.scale = (1, 1, 0.902)                       # real oblateness (polar/equatorial = 0.902)
    rg = rings(r_in, r_out, rtex, radius, sun_dir, parent=sys_)
    bpy.context.view_layer.update(); update_sun(p, sun_dir); update_sun(rg, sun_dir)
    return sys_, p, rg

def earth(sun_dir, radius=6.371, loc=(0, 0, 0), tilt_deg=23.44, spin_deg=0.0):
    """Earth with day map, day-side atmosphere, separate clouds and night-side city lights. Units: 1000 km."""
    e = planet('Earth', os.path.join(ASSETS, '8k_earth_daymap.jpg'), radius, loc, sun_dir, atmo='#5aa8ff', atmo_k=1.4,
               night_tex=os.path.join(ASSETS, '8k_earth_nightmap.jpg'), night_k=3.0, roughness=0.65, specular=0.35)   # oceans glint a little
    e.rotation_euler = (math.radians(tilt_deg), 0, math.radians(spin_deg))
    bpy.context.view_layer.update(); update_sun(e, sun_dir)
    c = clouds(e, os.path.join(ASSETS, '8k_earth_clouds.jpg'), sun_dir=sun_dir)
    return e, c

# ------------------------------------------------------------------ nebula (volumetric)
def nebula(center, size, colors=('#1f5fff', '#e0306a', '#ff9a3c'), density=0.012, emission=0.22, scale=1.5, seed=0.0):
    """Volumetric emission nebula: layered noise density with colour zones (render kind='glowing').
    Keep scene.eevee volumetric range covering it (set_volume_range)."""
    bpy.ops.mesh.primitive_ico_sphere_add(radius=size, subdivisions=3, location=center)
    v = bpy.context.active_object; v.name = 'Nebula'
    m = new_material('Nebula'); g = G(m)
    tc = g.node('ShaderNodeTexCoord')
    pos = g.vmath('SCALE', tc.outputs['Object'], scale=scale / size)
    n1 = g.node('ShaderNodeTexNoise', noise_dimensions='4D'); n1.inputs['Scale'].default_value = 1.2; n1.inputs['Detail'].default_value = 10; n1.inputs['Distortion'].default_value = 0.6
    n1.inputs['W'].default_value = seed; g.link(pos, n1.inputs['Vector'])
    n2 = g.node('ShaderNodeTexNoise', noise_dimensions='4D'); n2.inputs['Scale'].default_value = 0.5; n2.inputs['W'].default_value = seed + 7
    g.link(pos, n2.inputs['Vector'])
    rad = g.vmath('LENGTH', tc.outputs['Object'])
    fall = g.math('SUBTRACT', 1.0, g.smooth(size * 0.35, size, rad))
    warp = g.vmath('ADD', pos, g.vmath('SCALE', n2.outputs['Color'], scale=1.4))          # domain warp -> filaments
    n3 = g.node('ShaderNodeTexNoise', noise_dimensions='4D'); n3.inputs['Scale'].default_value = 2.2; n3.inputs['Detail'].default_value = 12; n3.inputs['W'].default_value = seed + 3
    g.link(warp, n3.inputs['Vector'])
    dens = g.math('MULTIPLY', g.math('MULTIPLY', g.math('POWER', g.smooth(0.52, 0.72, n3.outputs['Fac']), 2.0), fall), density)
    cr = g.node('ShaderNodeValToRGB'); g.link(n2.outputs['Fac'], cr.inputs['Fac'])
    cr.color_ramp.elements[0].position = 0.3; cr.color_ramp.elements[0].color = (*srgb(colors[0]), 1)
    cr.color_ramp.elements[1].position = 0.7; cr.color_ramp.elements[1].color = (*srgb(colors[2]), 1)
    mid = cr.color_ramp.elements.new(0.5); mid.color = (*srgb(colors[1]), 1)
    vol = g.node('ShaderNodeVolumePrincipled')
    g.link(cr.outputs['Color'], vol.inputs['Color']); g.link(dens, vol.inputs['Density'])
    g.link(cr.outputs['Color'], vol.inputs['Emission Color'])
    g.link(g.math('MULTIPLY', g.math('DIVIDE', dens, max(density, 1e-6)), emission), vol.inputs['Emission Strength'])
    o = g.node('ShaderNodeOutputMaterial'); g.link(vol.outputs[0], o.inputs['Volume'])
    v.data.materials.append(m); v.visible_shadow = False
    return v

def set_volume_range(scene, start, end):
    ee = scene.eevee
    for k, v in (('volumetric_start', start), ('volumetric_end', end)):
        try: setattr(ee, k, v)
        except AttributeError: pass
