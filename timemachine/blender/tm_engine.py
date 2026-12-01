"""Time-machine engine: renders any shot of shots.json with the space skills.

  blender -b --factory-startup -P blender/tm_engine.py -- --shot moon --stills 0.05,5,10.95 [--pct 50] [--samples 16]
  blender -b --factory-startup -P blender/tm_engine.py -- --shot moon --render [--resume]
Frames: out/shots/<id>/f_####.png ; stills: out/stills/<id>_<t>.png

Design (see SCENARIO_v3.md, skills space-transitions / celestial-bodies / real-sky):
- ONE sky orientation R for every shot (built from the ridge horizon) and REAL directions for Proxima, Betelgeuse
  and Andromeda -> the star field is identical on both sides of every cut.
- Dot-to-dot hand-offs: shot k ends with the next subject centred at a known pixel size; shot k+1 starts with its
  subject centred at the same size (camera_paths.handoff_distance), same lens (30 mm), same look direction.
- Per-frame dynamic clip range + sky scaling so one shot can fly through 3-6 orders of magnitude.
"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REELS = os.path.dirname(ROOT)
SK = os.path.join(REELS, '.claude', 'skills')
for sub in ('celestial-bodies/scripts', 'real-sky/scripts', 'space-transitions/scripts'):
    sys.path.insert(0, os.path.join(SK, sub))
import scene_kit as K, bodies as BD, blender_sky as BS, camera_paths as CP

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
arg = lambda n, d=None: argv[argv.index(n) + 1] if n in argv else d
SHOT = arg('--shot', 'ridge'); FPS = 30
SPEC = {s['id']: s for s in json.load(open(os.path.join(ROOT, 'shots.json')))['shots']}[SHOT]
DUR = SPEC['dur']
ASSETS = os.path.join(REELS, 'assets'); VA = os.path.join(REELS, 'voyager', 'assets'); TA = os.path.join(ROOT, 'assets')
LENS = 30.0
VFOV = 2 * math.atan(18 / LENS)                      # portrait: 36 mm sensor along the vertical
def px_to_rad(px): return px * VFOV / 1920.0
def dist_for_px(radius, px): return radius / math.tan(px_to_rad(px) / 2)

scene, cam, look = K.new_scene()
BS.set_scene(scene, cam); BD.set_scene(scene, cam)
cam.data.lens = LENS; cam.data.sensor_fit = 'AUTO'

# ---------------------------------------------------------------- one sky frame for the whole film
def sph(lon, lat): return np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])
EPS = math.radians(23.4393)
def eq_to_ecl(v): return np.array([v[0], math.cos(EPS) * v[1] + math.sin(EPS) * v[2], -math.sin(EPS) * v[1] + math.cos(EPS) * v[2]])
def sky_R():
    g = BS.GC / np.linalg.norm(BS.GC); n = BS.GNP - np.dot(BS.GNP, g) * g; n /= np.linalg.norm(n)
    el = math.radians(28)
    Z = math.sin(el) * g + math.cos(el) * n * 0.82 + math.cos(el) * np.cross(g, n) * 0.57; Z /= np.linalg.norm(Z)
    X = np.cross(Z, g); X /= np.linalg.norm(X); Y = np.cross(Z, X)
    return np.stack([X, Y, Z])
R = sky_R()
def radec_world(ra, dec):
    return Vector(R @ eq_to_ecl(sph(math.radians(ra), math.radians(dec))))
GC_W = Vector(R @ BS.GC).normalized(); GNP_W = Vector(R @ BS.GNP).normalized()
HEAD = math.atan2(GC_W.y, GC_W.x)
def rot_dir(v, d_az, d_el):
    az = math.atan2(v.y, v.x) + math.radians(d_az); el = math.asin(max(-1, min(1, v.z))) + math.radians(d_el)
    return Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
B_MOON = rot_dir(Vector((math.cos(HEAD), math.sin(HEAD), 0)), 32, 24)        # ridge -> Moon
B_JUP = rot_dir(B_MOON, 48, -14)                                             # Sun pull-back ends on Jupiter
B_PROBE = rot_dir(B_JUP, -38, 8)                                             # Jupiter -> along Voyager's path
B_PROX = radec_world(217.4290, -62.6795)                                     # real direction of Proxima Centauri
B_BETEL = radec_world(88.7929, 7.4071)                                       # real direction of Betelgeuse
B_AND = radec_world(10.6847, 41.2690)                                        # real direction of Andromeda (M31)
HAND_PX = {'moon': 32, 'jupiter': 15, 'probe': 12, 'prox': 14, 'betel': 14, 'andromeda': 40}

sky = None
def add_sky(milky=0.3, size_k=1.0):
    global sky
    sky = BS.build_sky(R, radius=1.0, milky=milky, size_k=size_k)

def set_cam(pos, target):
    cam.location = Vector(pos); look.location = Vector(target)

def frame_clip(d, far=0.0):
    ce = max(d * 3000.0, far * 1.5); cs = max(ce / 1e6, 1e-6)
    cs = min(cs, d * 0.2)
    cam.data.clip_start, cam.data.clip_end = cs, ce
    if sky: sky.scale = (ce * 0.4,) * 3

def ease(u, p=2.0): return CP.ease_in_out(u, p)
def seg(t, t0, t1): return min(max((t - t0) / (t1 - t0), 0.0), 1.0)
def emissive_sphere(name, loc, radius, color, strength, segs=48):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=segs, ring_count=segs // 2, location=loc)
    o = bpy.context.active_object; o.name = name; o.visible_shadow = False
    m = K.new_material(name); g = K.G(m)
    e = g.node('ShaderNodeEmission'); e.inputs['Color'].default_value = (*K.srgb(color), 1); e.inputs['Strength'].default_value = strength
    out = g.node('ShaderNodeOutputMaterial'); g.link(e.outputs[0], out.inputs['Surface'])
    o.data.materials.append(m); return o

def golden_line(points, radius, strength=6.0, name='Ray'):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); sp.points.add(len(points) - 1)
    for p_, q in zip(sp.points, points): p_.co = (*q, 1)
    o = bpy.data.objects.new(name, cu); scene.collection.objects.link(o)
    m = K.new_material(name); m.surface_render_method = 'BLENDED'; g = K.G(m)
    e = g.node('ShaderNodeEmission'); e.inputs['Color'].default_value = (*K.srgb('#ffcf5a'), 1); e.inputs['Strength'].default_value = strength
    tr = g.node('ShaderNodeBsdfTransparent'); mx = g.node('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.85
    g.link(tr.outputs[0], mx.inputs[1]); g.link(e.outputs[0], mx.inputs[2])
    out = g.node('ShaderNodeOutputMaterial'); g.link(mx.outputs[0], out.inputs['Surface'])
    o.data.materials.append(m); o.visible_shadow = False
    return o, m

# ================================================================= shot builders
def build_ridge(ending=False):
    add_sky(milky=3.2, size_k=1.3)
    gh = Vector((math.cos(HEAD), math.sin(HEAD), 0))
    rock = bpy.data.materials.new('Rock'); rock.use_nodes = True
    rb = rock.node_tree.nodes['Principled BSDF']; rb.inputs['Base Color'].default_value = (*K.srgb('#11141b'), 1); rb.inputs['Roughness'].default_value = 1
    for dist, height, seed in ((60, 9, 1), (900, 110, 2), (2600, 340, 3)):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=400, y_subdivisions=60, size=1)
        t_ = bpy.context.active_object; t_.scale = (dist * 6 + 400, dist * 0.8 + 60, 1)
        t_.location = (gh.x * dist, gh.y * dist, -2); t_.rotation_euler = (0, 0, HEAD + math.pi / 2)
        tex = bpy.data.textures.new(f'Ridge{seed}', 'CLOUDS'); tex.noise_scale = dist * 0.35; tex.noise_depth = 4
        dm = t_.modifiers.new('D', 'DISPLACE'); dm.texture = tex; dm.strength = height; dm.texture_coords = 'GLOBAL'
        t_.data.materials.append(rock)
    F = gh * 40 + Vector((0, 0, 5.0))                                          # figure position (on the summit rock)
    bpy.ops.mesh.primitive_ico_sphere_add(radius=6.0, subdivisions=4, location=(F.x, F.y, F.z - 6.0 * 0.45))
    summit = bpy.context.active_object; summit.scale = (1.6, 1.3, 0.45)
    sd = summit.modifiers.new('D', 'DISPLACE'); stx = bpy.data.textures.new('SummitTex', 'CLOUDS'); stx.noise_scale = 1.2; sd.texture = stx; sd.strength = 0.9
    summit.data.materials.append(rock)
    dark = bpy.data.materials.new('Figure'); dark.use_nodes = True
    dark.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.003, 0.003, 0.004, 1)
    side = Vector((-gh.y, gh.x, 0))
    def limb(p0, p1, r):
        p0, p1 = Vector(p0), Vector(p1); d_ = p1 - p0
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=d_.length, location=(p0 + p1) / 2)
        o = bpy.context.active_object; o.rotation_euler = d_.to_track_quat('Z', 'Y').to_euler(); o.data.materials.append(dark)
    hip = F + Vector((0, 0, 0.95)); neck = F + Vector((0, 0, 1.55))
    for s_ in (-1, 1):
        limb(F + side * 0.12 * s_, hip + side * 0.09 * s_, 0.075)               # legs
        limb(neck + side * 0.2 * s_ - Vector((0, 0, 0.05)), hip + side * 0.27 * s_ + gh * 0.05, 0.055)   # arms
    limb(hip, neck, 0.17)                                                        # torso
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=neck + Vector((0, 0, 0.2)) + gh * 0.03); bpy.context.active_object.data.materials.append(dark)
    head = neck + Vector((0, 0, 0.2))
    rl = bpy.data.lights.new('FigureRim', 'AREA'); rl.energy = 260; rl.size = 2.0; rl.color = (0.62, 0.85, 0.78)
    rlo = bpy.data.objects.new('FigureRim', rl); scene.collection.objects.link(rlo); rlo.location = head + gh * 3.0 + Vector((0, 0, 1.2))
    rlo.constraints.new('TRACK_TO').target = bpy.data.objects.new('RimT', None); rlo.constraints[0].target.location = F + Vector((0, 0, 1.1))
    scene.collection.objects.link(rlo.constraints[0].target)
    for i in range(7):                                                           # foreground boulders
        s_ = 1 if i % 2 else -1; p = F + gh * (-1.5 + i * 0.9) + side * s_ * (3.2 + 0.5 * i)   # on the summit, beside the figure
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.4 + 0.25 * (i % 3), subdivisions=3, location=(p.x, p.y, F.z - 0.9 - 0.15 * i))
        b = bpy.context.active_object; b.scale = (1.3, 1.0, 0.6); b.data.materials.append(rock)
    # airglow
    bpy.ops.mesh.primitive_cylinder_add(radius=8000, depth=900, location=(0, 0, 250), end_fill_type='NOTHING')
    ag = bpy.context.active_object; m = K.new_material('Airglow'); m.surface_render_method = 'BLENDED'; g = K.G(m)
    tc = g.node('ShaderNodeTexCoord'); _, _, gz = g.sep(tc.outputs['Generated'])
    e = g.node('ShaderNodeEmission'); e.inputs['Color'].default_value = (*K.srgb('#5f9e86'), 1)
    g.link(g.math('MULTIPLY', g.math('POWER', g.math('SUBTRACT', 1.0, gz), 6.0), 0.35), e.inputs['Strength'])
    tr = g.node('ShaderNodeBsdfTransparent'); ad = g.node('ShaderNodeAddShader'); g.link(e.outputs[0], ad.inputs[0]); g.link(tr.outputs[0], ad.inputs[1])
    o = g.node('ShaderNodeOutputMaterial'); g.link(ad.outputs[0], o.inputs['Surface']); ag.data.materials.append(m)
    # the Moon in the sky + the golden ray towards it
    MOON_D = 20000.0; MP = head + B_MOON * MOON_D
    moon = K.planet('MoonDisc', os.path.join(ASSETS, '8k_moon.jpg'), 60, tuple(MP), tuple(rot_dir(B_MOON, 80, 10)), atmo_k=0)
    for slot in moon.material_slots:                                             # make it read at night: self-lit
        g2 = K.G(slot.material); em = g2.node('ShaderNodeEmission'); em.inputs['Strength'].default_value = 0.9
        img = [n for n in slot.material.node_tree.nodes if n.type == 'TEX_IMAGE'][0]
        g2.link(img.outputs['Color'], em.inputs['Color'])
        outn = [n for n in slot.material.node_tree.nodes if n.type == 'OUTPUT_MATERIAL'][0]
        prev = outn.inputs['Surface'].links[0].from_socket
        ad2 = g2.node('ShaderNodeAddShader'); g2.link(prev, ad2.inputs[0]); g2.link(em.outputs[0], ad2.inputs[1]); g2.link(ad2.outputs[0], outn.inputs['Surface'])
    ray, ray_m = golden_line([tuple(head + B_MOON * 1.0), tuple(MP)], 0.04, 8.0)
    D_END = dist_for_px(60, HAND_PX['moon'])
    back = -gh
    def update(t):
        ray.hide_render = (t < 5.5) and not ending
        if ending:
            u = ease(seg(t, 0, 6.5))
            c0 = head + back * 3.0 + Vector((0, 0, 7)); c1 = head + back * 5.5 + side * 0.35 + Vector((0, 0, -1.1))
            set_cam(c0.lerp(c1, u), (head + B_MOON * 60).lerp(head + gh * 40 + Vector((0, 0, 7)), u))
            ray.hide_render = True
            return 6.0, MOON_D
        if t < 7.0:
            u = ease(seg(t, 0, 6.5))
            c0 = head + back * 5.5 + side * 0.35 + Vector((0, 0, -1.1)); c1 = head + back * 3.5 + side * 0.3 + Vector((0, 0, 2.2))
            tgt0 = head + gh * 40 + Vector((0, 0, 7)); tgt1 = head + B_MOON * 60
            set_cam(c0.lerp(c1, u), tgt0.lerp(tgt1, ease(seg(t, 4.0, 7.0))))
            return 5.0, MOON_D
        u = seg(t, 7.0, DUR)                                                     # ride the ray: log approach to the Moon
        c_start = head + back * 3.5 + side * 0.3 + Vector((0, 0, 2.2))
        d = CP.log_lerp((MP - c_start).length, D_END, ease(u, 1.6))
        pos = MP - B_MOON * d if u > 0.02 else c_start.lerp(MP - B_MOON * (MP - c_start).length, u / 0.02)
        set_cam(pos, MP)
        return d, MOON_D
    return dict(kind='solid', update=update, exposure=1.0)

def build_moon():
    add_sky(milky=0.25)
    D0 = CP.handoff_distance(60, dist_for_px(60, HAND_PX['moon']), 1737.4)
    M = B_MOON * D0
    side = B_MOON.cross(Vector((0, 0, 1))).normalized(); up = side.cross(B_MOON).normalized()
    S = (side * 0.95 + up * 0.25 - B_MOON * 0.15).normalized()                  # sun from the side: gibbous Moon
    K.planet('Moon', os.path.join(ASSETS, '8k_moon.jpg'), 1737.4, tuple(M), tuple(S), atmo_k=0, roughness=0.95)
    E = M + B_MOON * 60000 + up * 9000 + side * 4000                             # stylised: Earth closer, for the Earthrise
    K.earth(tuple(S), radius=6371, loc=tuple(E))
    SUN = S * 4.0e6
    sun = emissive_sphere('SunGlare', tuple(SUN), 30000, '#fff1d6', 60)
    K.add_sun_lamp(S, 4.0)
    def update(t):
        if t < 4.0:
            d = CP.log_lerp(D0, 4200, ease(seg(t, 0, 4.0), 1.7)); set_cam(M - B_MOON * d, M); scene.view_settings.exposure = 0; return d, 4.1e6
        ax = side
        ang = math.radians(-34) * ease(seg(t, 4.0, 7.5))
        rel = Matrix.Rotation(ang, 3, ax) @ (-B_MOON * 4200)
        pos = M + rel
        tgt = M.lerp(E, ease(seg(t, 4.0, 7.5)))
        tgt = tgt.lerp(SUN, ease(seg(t, 7.5, 10.4), 2.4))
        set_cam(pos, tgt)
        scene.view_settings.exposure = 6.0 * seg(t, 10.2, 11.0) ** 2             # glare blooms to white (flash-through)
        return (pos - M).length, 4.1e6
    return dict(kind='solid', update=update)

def build_sun():
    add_sky(milky=0.08)
    BD.star_surface('Sun', 696, (0, 0, 0), 5800, 90, 1.6, 0.9, palette='cinematic', limb=0.5)
    V = (-B_MOON).normalized()                                                   # the face we arrive at
    for k in range(3):
        BD.prominence((0, 0, 0), 693, 70 + 30 * k, math.radians(40 + 50 * k), K.srgb('#ff5a1f'), 30, 7)
    earth = K.planet('EarthDot', os.path.join(ASSETS, '8k_earth_daymap.jpg'), 6.371, (0, 0, 0), tuple(V), atmo_k=0.8)
    for r_au, name in ((1.0, 'EarthOrbit'), (1.524, 'MarsOrbit'), (5.203, 'JupiterOrbit')):
        bpy.ops.mesh.primitive_torus_add(major_radius=r_au * 149598, minor_radius=r_au * 260, major_segments=256, minor_segments=8)
        o = bpy.context.active_object; o.name = name; o.visible_shadow = False
        m = K.new_material(name); m.surface_render_method = 'BLENDED'; g = K.G(m)
        e = g.node('ShaderNodeEmission'); e.inputs['Color'].default_value = (*K.srgb('#8fb4ff'), 1); e.inputs['Strength'].default_value = 1.2
        tr = g.node('ShaderNodeBsdfTransparent'); mx = g.node('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.55
        g.link(tr.outputs[0], mx.inputs[1]); g.link(e.outputs[0], mx.inputs[2])
        out = g.node('ShaderNodeOutputMaterial'); g.link(mx.outputs[0], out.inputs['Surface']); o.data.materials.append(m)
    c_end = V * 1.2e6
    J = c_end + B_JUP * dist_for_px(69.9, HAND_PX['jupiter'])
    K.planet('JupiterDot', os.path.join(ASSETS, '8k_jupiter.jpg'), 69.9, tuple(J), tuple(-J.normalized()), atmo_k=0)
    def update(t):
        if t < 9.0:
            d = 1150 - 120 * ease(seg(t, 0, 9.0))
            pos = V * d + V.cross(Vector((0, 0, 1))).normalized() * 160 * ease(seg(t, 0, 9))
            set_cam(pos, V * 600)
            ep = V * (d - 250) + V.cross(Vector((0, 0, 1))).normalized() * (-60 + 120 * seg(t, 1.5, 8.5))
            earth.location = ep
            return d - 696, 2e6
        u = seg(t, 9.0, DUR)
        d = CP.log_lerp(1030, 1.2e6, ease(u, 1.5))
        pos = V * d
        set_cam(pos, (V * 0).lerp(J, ease(seg(t, 11.0, DUR), 2.2)))
        return d, 2e6
    return dict(kind='glowing', update=update)

def build_jupiter():
    add_sky(milky=0.12)
    D0 = dist_for_px(69.9, HAND_PX['jupiter']); J = B_JUP * D0
    S = rot_dir(B_JUP, -70, 15)
    K.planet('Jupiter', os.path.join(ASSETS, '8k_jupiter.jpg'), 69.9, tuple(J), tuple(S), atmo_k=0.2, atmo='#ffe3c0')
    side = B_JUP.cross(Vector((0, 0, 1))).normalized(); up = side.cross(B_JUP).normalized()
    IO = J - B_JUP * 120 + side * 75 + up * 30
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.82, segments=96, ring_count=48, location=IO); io = bpy.context.active_object
    bpy.ops.object.shade_smooth(); io.data.materials.append(BD.io_material())
    K.add_sun_lamp(S, 4.5)
    rng = np.random.default_rng(9); n = 5000
    t0s = rng.uniform(0, 30, n); th = rng.uniform(0, 2 * math.pi, n); el = np.radians(rng.uniform(55, 88, n)); v0 = rng.normal(0.95, 0.08, n)
    vent_n = (IO - J).normalized() * 0 + up
    pm = emissive_sphere('PlumeMat', (0, 0, 0), 0.01, '#b4cbff', 2.0).active_material
    pts, setp = BD.handler_points('Plume', n, pm, radius=0.012)
    c_hold = J - B_JUP * 330
    P_END_dir = B_PROBE
    c_end = c_hold + B_PROBE * 9000
    P_END = c_end + B_PROBE * dist_for_px(1.0, HAND_PX['probe'])
    probe_dot = emissive_sphere('ProbeDot', tuple(P_END), 1.0, '#dfe8ff', 6)
    line, _ = golden_line([tuple(J + B_PROBE * 200), tuple(c_hold.lerp(P_END, 0.5) + up * 600), tuple(P_END)], 0.6, 4.0, 'Trajectory')
    sat_sys, sat, rg = K.saturn(tuple(S), loc=tuple(c_hold.lerp(P_END, 0.6) + side * 2500 + up * 300), tilt_deg=25)
    def update(t):
        age = (t * 1.6 + t0s) % 3.2
        vd = np.c_[np.cos(el) * np.cos(th), np.cos(el) * np.sin(th), np.sin(el)]
        h = vd * v0[:, None] * age[:, None] - np.c_[0 * age, 0 * age, 0.5 * 0.6 * age ** 2]
        Rv = Vector((0, 0, 1)).rotation_difference(up).to_matrix()
        P = np.array(IO + up * 1.82)[None, :] + (np.array(Rv) @ h.T).T * 0.3
        setp(P)
        line.hide_render = t < 6.5
        if t < 4.5:
            d = CP.log_lerp(D0, 330, ease(seg(t, 0, 4.5), 1.6)); set_cam(J - B_JUP * d, J); return d, 4e4
        if t < 7.0:
            set_cam(c_hold + side * 20 * seg(t, 4.5, 7), J.lerp(IO, 0.35)); return 330, 4e4
        u = seg(t, 7.0, DUR)
        pos = c_hold + (c_end - c_hold) * ease(u, 1.8)
        set_cam(pos, J.lerp(P_END, ease(seg(t, 7.0, 8.6))))
        return max((P_END - pos).length, 10), 4e4
    return dict(kind='solid', update=update)

def build_voyager():
    add_sky(milky=0.25)
    from mathutils import Matrix as Mx
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(VA, 'Voyager_NASA.glb'))
    parts = [o for o in bpy.data.objects if o not in before]
    D0 = dist_for_px(8.0, HAND_PX['probe']); P = B_PROBE * D0
    rig = bpy.data.objects.new('Voyager', None); scene.collection.objects.link(rig); rig.location = P
    for o in parts:
        if o.name.split('.')[0] in ('Cube', '_root') and o.type == 'MESH': o.hide_render = True
        if o.parent is None: o.parent = rig
    S = rot_dir(-B_PROBE, 6, 4)
    sunstar = emissive_sphere('SunStar', tuple(P + S * 1.0e6), 1500, '#fff4e0', 80)
    K.add_sun_lamp(S, 6.0)
    rim = bpy.data.lights.new('Rim', 'AREA'); rim.energy = 3000; rim.size = 10; rim.color = (0.6, 0.75, 1.0)
    ro = bpy.data.objects.new('Rim', rim); scene.collection.objects.link(ro); ro.location = P + S.cross(Vector((0, 0, 1))) * 20 + Vector((0, 0, 8))
    ro.constraints.new('TRACK_TO').target = rig
    rng = np.random.default_rng(5); n = 2500
    dust = rng.normal(0, 1, (n, 3)) * 40
    dm = emissive_sphere('DustMat', (0, 0, 0), 0.01, '#cfe6ff', 3.0).active_material
    pts, setp = BD.handler_points('Dust', n, dm, radius=0.03)
    c_hold = P - B_PROBE * 22
    c_end = c_hold + B_PROX * 4000
    PX = c_end + B_PROX * dist_for_px(1.0, HAND_PX['prox'])
    emissive_sphere('ProximaDot', tuple(PX), 1.0, '#ff5a2a', 12)
    def update(t):
        if t < 4.0:
            d = CP.log_lerp(D0, 22, ease(seg(t, 0, 4.0), 1.6)); set_cam(P - B_PROBE * d, P + Vector((0, 0, 1.5)))
            pts.hide_render = True; scene.render.motion_blur_shutter = 0.5; return d, 1.2e6
        if t < 7.0:
            ang = math.radians(25) * ease(seg(t, 4.0, 7.0))
            pos = P + Matrix.Rotation(ang, 3, 'Z') @ (-B_PROBE * 22)
            set_cam(pos, P + Vector((0, 0, 1.5))); pts.hide_render = True; return 22, 1.2e6
        u = seg(t, 7.0, DUR)
        p0 = P + Matrix.Rotation(math.radians(25), 3, 'Z') @ (-B_PROBE * 22)
        pos = p0.lerp(c_end, ease(u, 2.6))
        set_cam(pos, (P + Vector((0, 0, 1.5))).lerp(PX, ease(seg(t, 7.0, 8.5))))
        setp(np.array(pos)[None, :] + dust + np.array(B_PROX)[None, :] * 60)
        pts.hide_render = False
        scene.render.motion_blur_shutter = 0.5 + 1.0 * seg(t, 8.0, 10.0)
        return max((PX - pos).length, 1), 1.2e6
    return dict(kind='solid', update=update)

def build_proxima():
    add_sky(milky=0.2)
    D0 = CP.handoff_distance(1.0, dist_for_px(1.0, HAND_PX['prox']), 107)
    C = B_PROX * D0
    BD.star_surface('Proxima', 107, tuple(C), 3000, 40, 1.8, 1.0, palette='cinematic')
    BD.prominence(tuple(C), 106, 38, math.radians(35), K.srgb('#ff7a3a'), 14, 1.1)
    side = B_PROX.cross(Vector((0, 0, 1))).normalized(); up = side.cross(B_PROX).normalized()
    emissive_sphere('Flare', tuple(C + up * 95 + side * 50), 9, '#fff0d8', 30)
    pb = K.planet('ProximaB', os.path.join(ASSETS, '8k_moon.jpg'), 7.0, tuple(C - B_PROX * 300 - up * 22 + side * 10), tuple(B_PROX), atmo_k=0)
    K.add_sun_lamp(B_PROX, 5.0, color=(1.0, 0.45, 0.25))
    for k, off in enumerate((side * 2.0e5 + up * 1.0e5, side * 2.05e5 + up * 0.98e5)):
        emissive_sphere(f'AlphaCen{k}', tuple(C + off), 900, '#fff2d0' if k == 0 else '#ffd9a8', 40)
    D_PB = dist_for_px(107, HAND_PX['prox'])
    def update(t):
        if t < 4.0:
            d = CP.log_lerp(D0, 420, ease(seg(t, 0, 4.0), 1.6)); set_cam(C - B_PROX * d, C); return d, 3e5
        if t < 8.0:
            set_cam(C - B_PROX * 420 + side * 25 * seg(t, 4, 8), C - up * 18); return 420, 3e5
        d = CP.log_lerp(420, D_PB, ease(seg(t, 8.0, DUR), 1.6)); set_cam(C - B_PROX * d, C); return d, 3e5
    return dict(kind='glowing', update=update)

def build_neighbourhood():
    add_sky(milky=0.1, size_k=0.6)
    rows = []
    for line in open(os.path.join(TA, 'hipparcos_plx.tsv')):
        p = line.rstrip('\n').split('\t')
        if len(p) < 6 or not p[0].strip().isdigit(): continue
        try: rows.append((float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5]) if p[5].strip() else 0.6))
        except ValueError: pass
    d = np.array(rows); d = d[d[:, 2] > 1.5]
    dist_ly = 3261.56 / d[:, 2]
    keep = dist_ly < 900; d = d[keep]; dist_ly = dist_ly[keep]
    dirs = np.array([np.array(radec_world(ra, de)) for ra, de in zip(d[:, 0], d[:, 1])])
    P = dirs * dist_ly[:, None]
    BV = np.clip(d[:, 4], -0.4, 2.0); T = 4600 * (1 / (0.92 * BV + 1.7) + 1 / (0.92 * BV + 0.62))
    absmag = d[:, 3] - 5 * np.log10(dist_ly / 32.6156)
    size = np.clip(0.0016 * 10 ** (-0.08 * (absmag - 1)), 0.0008, 0.004)          # radians-ish: scaled by camera distance in GN
    col = np.array([[*K.srgb('#ffffff')]] * len(P))
    me = bpy.data.meshes.new('Local'); me.vertices.add(len(P)); me.vertices.foreach_set('co', P.astype(np.float32).ravel())
    for nm, data in (('size', size), ('temp', T), ('bright', np.clip(10 ** (-0.25 * (absmag - 2)), 1.5, 60))):
        a = me.attributes.new(nm, 'FLOAT', 'POINT'); a.data.foreach_set('value', data.astype(np.float32))
    loc = bpy.data.objects.new('Local', me); scene.collection.objects.link(loc)
    gn = bpy.data.node_groups.new('LocalGN', 'GeometryNodeTree')
    gn.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    gn.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N_, L_ = gn.nodes, gn.links; gi, go = N_.new('NodeGroupInput'), N_.new('NodeGroupOutput')
    ico = N_.new('GeometryNodeMeshIcoSphere'); ico.inputs['Subdivisions'].default_value = 2
    sm = N_.new('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = bpy.data.materials['Star']
    oi = N_.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = cam
    pos = N_.new('GeometryNodeInputPosition'); dist = N_.new('ShaderNodeVectorMath'); dist.operation = 'DISTANCE'
    L_.new(pos.outputs[0], dist.inputs[0]); L_.new(oi.outputs['Location'], dist.inputs[1])
    na = N_.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'size'
    mul = N_.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L_.new(dist.outputs['Value'], mul.inputs[0]); L_.new(na.outputs['Attribute'], mul.inputs[1])
    ins = N_.new('GeometryNodeInstanceOnPoints')
    L_.new(gi.outputs[0], ins.inputs['Points']); L_.new(ico.outputs['Mesh'], sm.inputs['Geometry']); L_.new(sm.outputs['Geometry'], ins.inputs['Instance'])
    L_.new(mul.outputs[0], ins.inputs['Scale']); L_.new(ins.outputs['Instances'], go.inputs[0])
    loc.modifiers.new('GN', 'NODES').node_group = gn
    PROX = B_PROX * 4.2465; BET = B_BETEL * 548.0
    D_PB = dist_for_px(0.0015, HAND_PX['prox'])
    emissive_sphere('ProximaPt', tuple(PROX), 0.0015, '#ff5a2a', 12)
    D_BE = dist_for_px(0.02, HAND_PX['betel'])
    emissive_sphere('BetelPt', tuple(BET), 0.02, '#ff6a2a', 14)
    def update(t):
        u = ease(seg(t, 0, DUR), 1.4)
        start = PROX - B_PROX * D_PB
        end = BET - (BET - PROX).normalized() * D_BE
        dir0 = (PROX - start).normalized()
        pos = start.lerp(end, u)
        tgt = PROX.lerp(BET, ease(seg(t, 0.6, 2.4)))
        set_cam(pos, tgt)
        scene.render.motion_blur_shutter = 0.5 + 0.8 * math.sin(math.pi * u)
        return max(min((PROX - pos).length, (BET - pos).length), 1e-3), 1200
    return dict(kind='glowing', update=update)

def build_betelgeuse():
    add_sky(milky=0.15)
    D0 = CP.handoff_distance(0.02, dist_for_px(0.02, HAND_PX['betel']), 1000)
    C = B_BETEL * D0
    BD.star_surface('Betelgeuse', 1000, tuple(C), 3200, 7, 2.2, 1.0, wobble=0.03, palette='cinematic', limb=0.45)
    side = B_BETEL.cross(Vector((0, 0, 1))).normalized(); up = side.cross(B_BETEL).normalized()
    for k in range(3):
        BD.prominence(tuple(C), 990, 220 + 90 * k, math.radians(30 + 55 * k), K.srgb('#ff5a1f'), 10, 11)
    D_END = dist_for_px(1000, HAND_PX['betel'])
    def update(t):
        if t < 4.5:
            d = CP.log_lerp(D0, 2600, ease(seg(t, 0, 4.5), 1.6)); set_cam(C - B_BETEL * d, C); return d, 3e6
        if t < 9.0:
            set_cam(C - B_BETEL * 2600 + side * 300 * seg(t, 4.5, 9), C + up * 250); return 2600, 3e6
        d = CP.log_lerp(2600, D_END, ease(seg(t, 9.0, DUR), 1.6)); set_cam(C - B_BETEL * d, C); return d, 3e6
    return dict(kind='glowing', update=update)

def build_galaxy():
    add_sky(milky=0.0, size_k=0.4)
    sun_pos = Vector((0, 0, 0)); GCw = GC_W * 26000.0
    gal = bpy.data.objects.new('MilkyWay', None); scene.collection.objects.link(gal); gal.location = GCw
    gal.rotation_euler = Vector((0, 0, 1)).rotation_difference(GNP_W).to_euler()
    rng = np.random.default_rng(42); R_ = 50000.0
    P = BD.galaxy_points(70000, R_, 4, 13, rng, spread=2.6)
    bul = rng.normal(0, 1, (6000, 3)) * [4500, 3000, 1800]; P = np.r_[P, bul]
    rr = np.hypot(P[:, 0], P[:, 1])
    col = np.where((rr < 6000)[:, None], np.array(K.srgb('#ffe2b0'))[None, :], np.array(K.srgb('#c4d4ff'))[None, :]) * rng.uniform(0.6, 1.2, (len(P), 1))
    pts = BD.instanced_points('MWStars', P, rng.uniform(25, 70, len(P)), col, 1.6); pts.parent = gal
    # cap each star's size by its distance to the camera (no giant low-poly blobs when the camera starts inside the disc)
    gn_ = pts.modifiers['GN'].node_group; N_, L_ = gn_.nodes, gn_.links
    ins_ = [n for n in N_ if n.bl_idname == 'GeometryNodeInstanceOnPoints'][0]; na_ = [n for n in N_ if n.bl_idname == 'GeometryNodeInputNamedAttribute'][0]
    oi_ = N_.new('GeometryNodeObjectInfo'); oi_.transform_space = 'RELATIVE'; oi_.inputs['Object'].default_value = cam
    ps_ = N_.new('GeometryNodeInputPosition'); ds_ = N_.new('ShaderNodeVectorMath'); ds_.operation = 'DISTANCE'
    L_.new(ps_.outputs[0], ds_.inputs[0]); L_.new(oi_.outputs['Location'], ds_.inputs[1])
    cap_ = N_.new('ShaderNodeMath'); cap_.operation = 'MULTIPLY'; cap_.inputs[1].default_value = 0.0025; L_.new(ds_.outputs['Value'], cap_.inputs[0])
    mn_ = N_.new('ShaderNodeMath'); mn_.operation = 'MINIMUM'; L_.new(na_.outputs['Attribute'], mn_.inputs[0]); L_.new(cap_.outputs[0], mn_.inputs[1])
    L_.new(mn_.outputs[0], ins_.inputs['Scale'])
    gl = BD.glow_disc('MWGlow', R_, 4, 13, K.srgb('#ffd9a0'), K.srgb('#7f9fe0'), 0.5); gl.parent = gal
    BET = B_BETEL * 548.0
    D_BE = dist_for_px(0.02, HAND_PX['betel'])
    emissive_sphere('BetelGal', tuple(BET), 0.02, '#ff6a2a', 14)
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.04); you = bpy.context.active_object
    you.data.materials.append(emissive_sphere('YouMat', (0, 0, 0), 0.001, '#ffd166', 6).active_material)
    you.rotation_euler = Vector((0, 0, 1)).rotation_difference(GNP_W).to_euler()
    AND = B_AND * 2.5e6
    and_blob = BD.glow_disc('AndromedaBlob', 110000, 2, 12, K.srgb('#ffe0b8'), K.srgb('#a9bfff'), 1.4)
    and_blob.location = AND; and_blob.rotation_euler = B_AND.to_track_quat('Z', 'Y').to_euler(); and_blob.rotation_euler.x += math.radians(77)
    up = GNP_W
    def update(t):
        u = seg(t, 0, 3.2)
        start = BET - B_BETEL * D_BE
        d_up = CP.log_lerp(D_BE, 160000, ease(u, 1.5))
        pos = start.lerp(GCw * 0.35, ease(u, 2.0)) + up * d_up
        tgt = BET.lerp(GCw * 0.5, ease(u, 2.0))
        tgt = tgt.lerp(AND, ease(seg(t, 3.0, DUR), 2.2))
        set_cam(pos, tgt)
        you.location = sun_pos; you.scale = (max(d_up * 0.03, 0.05),) * 3
        return max(d_up, 1e-3), 3.0e6
    return dict(kind='glowing', update=update)

def build_andromeda():
    add_sky(milky=0.05, size_k=0.5)
    R_ = 110.0                                                                   # kly
    D0 = CP.handoff_distance(110000, 2.5e6, R_) * 0.9
    C = B_AND * D0
    gal = bpy.data.objects.new('M31', None); scene.collection.objects.link(gal); gal.location = C
    rng = np.random.default_rng(31)
    P = BD.galaxy_points(60000, R_, 2, 12, rng, spread=3.0)
    bul = rng.normal(0, 1, (14000, 3)) * [R_ * 0.09, R_ * 0.07, R_ * 0.05]; P = np.r_[P, bul]
    rr = np.hypot(P[:, 0], P[:, 1])
    col = np.where((rr < R_ * 0.18)[:, None], np.array(K.srgb('#ffe2b0'))[None, :], np.array(K.srgb('#bcd0ff'))[None, :]) * rng.uniform(0.6, 1.2, (len(P), 1))
    pts = BD.instanced_points('M31Stars', P, rng.uniform(0.06, 0.16, len(P)), col, 3.0); pts.parent = gal
    gl = BD.glow_disc('M31Glow', R_, 2, 12, K.srgb('#ffd9a0'), K.srgb('#7f9fe0'), 0.9); gl.parent = gal
    gal.rotation_euler = (B_AND.to_track_quat('Z', 'Y') @ Matrix.Rotation(math.radians(77), 4, 'X').to_quaternion()).to_euler()
    side = B_AND.cross(Vector((0, 0, 1))).normalized()
    def update(t):
        d = CP.log_lerp(D0, 330, ease(seg(t, 0, 9.0), 1.5))
        set_cam(C - B_AND * d + side * 40 * seg(t, 6, DUR), C)
        return d, 2e4
    return dict(kind='glowing', update=update)

def build_deepfield():
    rng = np.random.default_rng(13)
    world = scene.world; world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0004, 0.0004, 0.0008, 1)
    n = 3000
    P = np.c_[rng.uniform(-1, 1, n), rng.uniform(0, 1, n), rng.uniform(-1, 1, n)]
    depth = 30 + P[:, 1] ** 1.5 * 3000
    P = np.c_[P[:, 0] * depth * 0.35, depth, P[:, 2] * depth * 0.6]
    red = np.clip(depth / 3000, 0, 1)
    # reuse the deep-field sprite system from the concept builder (same look, approved)
    sys.path.insert(0, HERE)
    me = bpy.data.meshes.new('Gal'); me.vertices.add(n); me.vertices.foreach_set('co', P.astype(np.float32).ravel())
    for nm, data in (('size', rng.lognormal(math.log(4), 0.5, n)), ('red', red), ('kind', (rng.random(n) < 0.55).astype(float))):
        a = me.attributes.new(nm, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(data, np.float32))
    ob = bpy.data.objects.new('Galaxies', me); scene.collection.objects.link(ob)
    from tm_sprites import galaxy_sprites
    galaxy_sprites(ob)
    WALL_Y = 3600.0
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, WALL_Y, 0), rotation=(math.radians(90), 0, 0))
    wall = bpy.context.active_object; wall.scale = (9000, 9000, 1)
    from tm_sprites import cmb_material
    wm_ = cmb_material(scale=10.1); wall.data.materials.append(wm_)   # = sphere 0.003/unit seen from d=150 (period match)
    wall_em = [n for n in wm_.node_tree.nodes if n.type == 'EMISSION'][0]
    def update(t):
        y = CP.log_lerp(1, 3200, ease(seg(t, 0, DUR), 1.3)) - 1
        wall_em.inputs['Strength'].default_value = 1.4 * ease(seg(t, 6.5, 10.5))
        set_cam((0, y, 0), (0, y + 100, 0))
        return max(WALL_Y - y, 30), WALL_Y + 4000
    return dict(kind='glowing', update=update)

def build_cmb():
    world = scene.world; world.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1000, segments=256, ring_count=128); s = bpy.context.active_object; bpy.ops.object.shade_smooth()
    sys.path.insert(0, HERE); from tm_sprites import cmb_material
    s.data.materials.append(cmb_material(scale=0.003))
    D_ = Vector((0, -1, 0.2)).normalized()
    def update(t):
        d = CP.log_lerp(150, 3600, ease(seg(t, 0, DUR), 1.6))          # starts where the deepfield wall ended (same pattern size)
        set_cam(D_ * (1000 + d), (0, 0, 0))
        return d, 6000
    return dict(kind='glowing', update=update)

BUILDERS = dict(ridge=build_ridge, moon=build_moon, sun=build_sun, jupiter=build_jupiter, voyager=build_voyager,
                proxima=build_proxima, neighbourhood=build_neighbourhood, betelgeuse=build_betelgeuse, galaxy=build_galaxy,
                andromeda=build_andromeda, deepfield=build_deepfield, cmb=build_cmb, ending=lambda: build_ridge(ending=True))
B = BUILDERS[SHOT]()
K.render_setup(scene, kind=B['kind'], samples=int(arg('--samples', 32)))
scene.view_settings.exposure = B.get('exposure', 0.0) if B['kind'] == 'solid' else -0.2
scene.render.resolution_percentage = int(arg('--pct', 100))
scene.frame_start, scene.frame_end = 1, int(DUR * FPS)

def handler(scn, *_):
    t = (scn.frame_current + scn.frame_subframe - 1) / FPS
    d, far = B['update'](t)
    frame_clip(d, far)
bpy.app.handlers.frame_change_pre.clear(); bpy.app.handlers.frame_change_pre.append(handler)

import time
if '--stills' in argv:
    os.makedirs(os.path.join(ROOT, 'out', 'stills'), exist_ok=True)
    for ts in arg('--stills').split(','):
        fr = int(round(float(ts) * FPS)) + 1
        scene.frame_set(min(fr, int(DUR * FPS)))
        scene.render.filepath = os.path.join(ROOT, 'out', 'stills', f'{SHOT}_{float(ts):05.2f}.png')
        t0 = time.time(); bpy.ops.render.render(write_still=True); print(f'STILL {SHOT} t={ts} {time.time() - t0:.1f}s', flush=True)
elif '--render' in argv:
    out = os.path.join(ROOT, 'out', 'shots', SHOT); os.makedirs(out, exist_ok=True)
    for fr in range(1, int(DUR * FPS) + 1):
        pth = os.path.join(out, f'f_{fr:04d}.png')
        if '--resume' in argv and os.path.exists(pth): continue
        t0 = time.time(); scene.frame_set(fr); scene.render.filepath = pth; bpy.ops.render.render(write_still=True)
        print(f'FRAME {SHOT}:{fr} {time.time() - t0:.1f}s', flush=True)
