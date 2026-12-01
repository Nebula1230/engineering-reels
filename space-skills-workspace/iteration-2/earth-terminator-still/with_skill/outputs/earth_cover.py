"""Earth on the terminator, seen from orbit: 1080x1920 Reel cover.

Run (headless):
  blender -b --factory-startup -P earth_cover.py -- [--out cover.png] [--samples 64] [--pct 100]

Truth layer
  REAL     sun direction for the chosen UTC instant (low-precision solar ephemeris + GMST), Earth textures
           (Solar System Scope 8k day / night lights / clouds, CC BY 4.0), Hipparcos stars rotated into the
           same Earth-fixed frame (so the star field is the sky really behind Earth at that instant).
  DERIVED  day/night shading from the sun direction; twilight reddening; limb brightening from path length.
  STYLISED atmosphere thickness (~3x real so it reads at phone size), green night airglow (real phenomenon,
           exaggerated), cloud map is a composite (not the clouds of that day), AgX Punchy grade.

Frame: Earth-fixed (ECEF-like), unit = 1000 km.  +X = (0N, 0E), +Y = (0N, 90E), +Z = north pole.
The Earth object is never rotated, so object space == world space and all analytic shading works in world space.
This module is importable without bpy (geometry only) so a numpy preview can share the exact camera maths.
"""
import math, os, sys, datetime
import numpy as np

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:
    bpy = None

R_EARTH = 6.371                     # 1000 km
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.expanduser('~/Documents/engineering-reels/.claude/skills')
ASSETS = os.path.expanduser('~/Documents/engineering-reels/assets')

# ---------------------------------------------------------------- shot parameters (the art direction lives here)
SHOT = dict(
    utc=datetime.datetime(2026, 11, 28, 22, 30),   # 28 Nov 2026, 22:30 UTC: sunset line runs down the US Midwest
    cam_lat=22.0, cam_lon=-83.0, alt=3.5,          # camera 3500 km above the Gulf of Mexico, right over the terminator
    heading=-15.0, pitch=67.0, roll=-20.0,         # looking NNW along the terminator: day (west) left, night (east coast) right
    lens=22.0,
)

# ---------------------------------------------------------------- real geometry
def sun_ecef(t):
    """Unit vector to the Sun in the Earth-fixed frame (Astronomical Almanac low-precision formulae, ~0.01 deg)."""
    jd = (t - datetime.datetime(2000, 1, 1, 12)).total_seconds() / 86400.0      # days since J2000.0
    L = math.radians((280.460 + 0.9856474 * jd) % 360)
    g = math.radians((357.528 + 0.9856003 * jd) % 360)
    lam = L + math.radians(1.915) * math.sin(g) + math.radians(0.020) * math.sin(2 * g)
    eps = math.radians(23.439 - 0.0000004 * jd)
    v_ecl = np.array([math.cos(lam), math.sin(lam), 0.0])
    return ecl_to_ecef(t, eps) @ v_ecl

def gmst(t):
    jd = (t - datetime.datetime(2000, 1, 1, 12)).total_seconds() / 86400.0
    return math.radians((280.46061837 + 360.98564736629 * jd) % 360)

def ecl_to_ecef(t, eps=math.radians(23.4393)):
    """Rotation ecliptic (J2000) -> equatorial -> Earth-fixed (GMST)."""
    c, s = math.cos(eps), math.sin(eps)
    rx = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    th = gmst(t); ct, st = math.cos(th), math.sin(th)
    rz = np.array([[ct, st, 0], [-st, ct, 0], [0, 0, 1]])
    return rz @ rx

def ll(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])

def camera_frame(s=SHOT):
    """Camera position + (right, up, forward) from sub-camera point, altitude, heading (from N, towards E), pitch down, roll."""
    U = ll(s['cam_lat'], s['cam_lon'])
    E = np.cross([0, 0, 1.0], U); E /= np.linalg.norm(E)
    Nn = np.cross(U, E)
    pos = U * (R_EARTH + s['alt'])
    az, pt, rl = map(math.radians, (s['heading'], s['pitch'], s['roll']))
    hor = math.cos(az) * Nn + math.sin(az) * E
    fwd = math.cos(pt) * hor - math.sin(pt) * U
    up = math.sin(pt) * hor + math.cos(pt) * U
    right = np.cross(fwd, up)
    # roll about the forward axis (positive = counter-clockwise on screen)
    r2 = math.cos(rl) * right + math.sin(rl) * up
    u2 = -math.sin(rl) * right + math.cos(rl) * up
    return pos, r2, u2, fwd

# ---------------------------------------------------------------- Blender build
def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    arg = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
    out = os.path.abspath(arg('--out', os.path.join(HERE, 'cover.png')))
    samples, pct = arg('--samples', 64), arg('--pct', 100)

    sys.path.insert(0, os.path.join(SKILLS, 'celestial-bodies', 'scripts'))
    sys.path.insert(0, os.path.join(SKILLS, 'real-sky', 'scripts'))
    import scene_kit as K, blender_sky as bs

    scene, cam, look = K.new_scene()
    bs.set_scene(scene, cam)
    # lit solid hero -> AgX Punchy; gentle bloom so the city lights and the limb glow, vignette off (Earth fills corners)
    K.render_setup(scene, kind='solid', samples=samples, motion_blur=False, bloom=0.30, vignette=0.18, dispersion=0.004)
    scene.render.resolution_percentage = pct

    t = SHOT['utc']; sun = sun_ecef(t)
    print('SUN ECEF', sun, 'subsolar lat %.2f lon %.2f' % (math.degrees(math.asin(sun[2])), math.degrees(math.atan2(sun[1], sun[0]))))
    K.add_sun_lamp(Vector(sun), strength=5.6, color=(1.0, 0.97, 0.92))

    # ---------------- camera: explicit matrix from the shared maths (no Track-To: we need roll)
    cam.constraints.clear()
    pos, right, up, fwd = camera_frame()
    M = Matrix(((right[0], up[0], -fwd[0]), (right[1], up[1], -fwd[1]), (right[2], up[2], -fwd[2])))
    cam.matrix_world = Matrix.Translation(Vector(pos)) @ M.to_4x4()
    cam.data.lens = SHOT['lens']; cam.data.sensor_fit = 'AUTO'; cam.data.sensor_width = 36
    cam.data.clip_start = 0.05; cam.data.clip_end = 2.0e4       # 1000 km units: 50 km .. 20 million km (ratio 4e5)

    # ---------------- Earth surface (one opaque material: day map + clouds + night lights, analytic)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_EARTH, segments=512, ring_count=256)
    earth = bpy.context.active_object; earth.name = 'Earth'; bpy.ops.object.shade_smooth(); earth.visible_shadow = False
    m = K.new_material('Earth'); g = K.G(m)
    geo = g.node('ShaderNodeNewGeometry')
    P = geo.outputs['Position']
    Nrm = g.vmath('NORMALIZE', P)
    sund = g.node('ShaderNodeCombineXYZ'); sund.inputs[0].default_value, sund.inputs[1].default_value, sund.inputs[2].default_value = sun
    ndl = g.vmath('DOT_PRODUCT', Nrm, sund.outputs[0])
    x, y, z = g.sep(Nrm)
    u = g.math('ADD', g.math('DIVIDE', g.math('ARCTAN2', y, x), 2 * math.pi), 0.5)        # equirect: u=0.5 at lon 0
    v = g.math('ADD', g.math('DIVIDE', g.math('ARCSINE', z), math.pi), 0.5)
    uv = g.node('ShaderNodeCombineXYZ'); g.link(u, uv.inputs[0]); g.link(v, uv.inputs[1])
    day = g.image(os.path.join(ASSETS, '8k_earth_daymap.jpg'), uv.outputs[0])
    night = g.image(os.path.join(ASSETS, '8k_earth_nightmap.jpg'), uv.outputs[0])
    cl = g.image(os.path.join(ASSETS, '8k_earth_clouds.jpg'), uv.outputs[0], colorspace='Non-Color')
    for n_ in (day, night, cl): n_.interpolation = 'Cubic'
    cloud = g.math('POWER', g.math('MINIMUM', cl.outputs['Color'], 1.0), 1.15)              # 0 clear .. 1 overcast
    # ocean mask from the day map (blue-dominant, dark): glossier water so the low sun glints off it
    dr, dg, db = g.sep(day.outputs['Color'])
    ocean = g.smooth(0.0, 0.03, g.math('SUBTRACT', db, g.math('MAXIMUM', dr, dg)))
    ocean = g.math('MULTIPLY', ocean, g.math('SUBTRACT', 1.0, cloud))
    # twilight reddening of the sunlight near the terminator (long air path)
    warm = g.smooth(0.0, 0.32, ndl)
    tint = g.mix_rgb(warm, (1.0, 0.36, 0.12, 1), (1.0, 1.0, 1.0, 1))
    land = g.mix_rgb(cloud, day.outputs['Color'], (0.95, 0.96, 1.0, 1))
    base = g.mix_rgb(1.0, land, tint, blend='MULTIPLY')
    bsdf = g.node('ShaderNodeBsdfPrincipled')
    g.link(base, bsdf.inputs['Base Color'])
    g.link(g.math('SUBTRACT', 0.85, g.math('MULTIPLY', ocean, 0.55)), bsdf.inputs['Roughness'])
    g.link(g.math('ADD', 0.08, g.math('MULTIPLY', ocean, 0.32)), bsdf.inputs['Specular IOR Level'])
    shader = bsdf.outputs[0]
    # city lights: night side only, dimmed by clouds (they glow through thin cloud), sharpened so they read as lights
    nightside = g.math('SUBTRACT', 1.0, g.smooth(-0.10, 0.04, ndl))
    lights = g.mix_rgb(1.0, night.outputs['Color'], night.outputs['Color'], blend='MULTIPLY')    # gamma 2: kills the faint grey haze
    lights = g.mix_rgb(1.0, lights, (1.0, 0.78, 0.48, 1), blend='MULTIPLY')                     # sodium-lamp warmth
    lk = g.math('MULTIPLY', g.math('MULTIPLY', nightside, g.math('SUBTRACT', 1.0, g.math('MULTIPLY', cloud, 0.75))), 9.0)
    em = g.node('ShaderNodeEmission'); g.link(lights, em.inputs['Color']); g.link(lk, em.inputs['Strength'])
    ad = g.node('ShaderNodeAddShader'); g.link(shader, ad.inputs[0]); g.link(em.outputs[0], ad.inputs[1]); shader = ad.outputs[0]
    # faint moonless "earthshine" so night-side cloud/coast shapes don't crush to pure black (<= 2% of key, stylised)
    em3 = g.node('ShaderNodeEmission'); em3.inputs['Color'].default_value = (0.25, 0.32, 0.55, 1)
    g.link(g.math('MULTIPLY', g.math('MULTIPLY', nightside, cloud), 0.012), em3.inputs['Strength'])
    ad3 = g.node('ShaderNodeAddShader'); g.link(shader, ad3.inputs[0]); g.link(em3.outputs[0], ad3.inputs[1]); shader = ad3.outputs[0]
    o = g.node('ShaderNodeOutputMaterial'); g.link(shader, o.inputs['Surface'])
    earth.data.materials.append(m)

    # ---------------- atmosphere shell: additive emission from the analytic path through an exponential layer
    H = 0.024                       # visible scale height, 24 km (stylised ~3x so the blue line reads at phone size)
    RS = R_EARTH + 9 * H
    bpy.ops.mesh.primitive_uv_sphere_add(radius=RS, segments=512, ring_count=256)
    atm = bpy.context.active_object; atm.name = 'Atmosphere'; bpy.ops.object.shade_smooth(); atm.visible_shadow = False
    am = K.new_material('Atmosphere'); am.surface_render_method = 'BLENDED'; am.use_backface_culling = True
    g = K.G(am)
    geo = g.node('ShaderNodeNewGeometry'); P = geo.outputs['Position']; I = geo.outputs['Incoming']   # I: towards the camera
    sund = g.node('ShaderNodeCombineXYZ'); sund.inputs[0].default_value, sund.inputs[1].default_value, sund.inputs[2].default_value = sun
    In = g.vmath('NORMALIZE', I)
    pdi = g.vmath('DOT_PRODUCT', P, In)
    Q = g.vmath('SUBTRACT', P, g.vmath('SCALE', In, scale=pdi))          # closest point of the view ray to Earth's centre
    b = g.vmath('LENGTH', Q)                                               # impact parameter
    alt = g.math('DIVIDE', g.math('SUBTRACT', b, R_EARTH), H)              # tangent altitude in scale heights (<0: ray hits ground)
    # outside the disc: column ~ exp(-alt); over the disc: slant column ~ k / cos(view zenith), capped at the limb value
    Pn = g.vmath('NORMALIZE', P)
    mu = g.math('ABSOLUTE', g.vmath('DOT_PRODUCT', Pn, In))
    over = g.math('MINIMUM', g.math('DIVIDE', 0.03, g.math('MAXIMUM', mu, 0.01)), 1.0)
    above = g.math('EXPONENT', g.math('MULTIPLY', g.math('MAXIMUM', alt, 0.0), -1.0))
    is_above = g.math('GREATER_THAN', alt, 0.0)
    col = g.math('ADD', g.math('MULTIPLY', is_above, above), g.math('MULTIPLY', g.math('SUBTRACT', 1.0, is_above), over))
    # sun elevation at the tangent point (over the disc: at the surface point)
    mxv = g.node('ShaderNodeMix', data_type='VECTOR'); g.link(is_above, mxv.inputs[0]); g.link(Pn, mxv.inputs[4]); g.link(g.vmath('NORMALIZE', Q), mxv.inputs[5])
    sp = mxv.outputs[1]
    s = g.vmath('DOT_PRODUCT', sp, sund.outputs[0])
    blue_k = g.smooth(-0.06, 0.22, s)
    tw_k = g.math('MULTIPLY', g.smooth(-0.20, -0.02, s), g.math('SUBTRACT', 1.0, g.smooth(0.02, 0.22, s)))
    tw_k = g.math('MULTIPLY', tw_k, g.math('EXPONENT', g.math('MULTIPLY', g.math('MAXIMUM', alt, 0.0), -0.6)))   # sunset colours hug the ground
    tw_k = g.math('MULTIPLY', tw_k, g.math('ADD', 0.12, g.math('MULTIPLY', is_above, 0.88)))   # over the disc the twilight band is faint
    c_day = g.mix_rgb(blue_k, (0, 0, 0, 1), (0.10, 0.36, 1.0, 1))
    c_all = g.mix_rgb(tw_k, c_day, (1.0, 0.36, 0.08, 1), blend='ADD')
    strength = g.math('MULTIPLY', col, 3.2)
    em = g.node('ShaderNodeEmission'); g.link(c_all, em.inputs['Color']); g.link(strength, em.inputs['Strength'])
    # night airglow: thin green (557.7 nm oxygen) layer ~100 km up, visible edge-on on the night limb (exaggerated)
    ag_alt = g.math('SUBTRACT', alt, 0.100 / H * 0.55)
    ag = g.math('EXPONENT', g.math('MULTIPLY', g.math('MULTIPLY', ag_alt, ag_alt), -4.0))
    ag = g.math('MULTIPLY', g.math('MULTIPLY', ag, is_above), g.math('SUBTRACT', 1.0, g.smooth(-0.25, -0.05, s)))
    em2 = g.node('ShaderNodeEmission'); em2.inputs['Color'].default_value = (0.25, 1.0, 0.35, 1)
    g.link(g.math('MULTIPLY', ag, 0.12), em2.inputs['Strength'])
    tr = g.node('ShaderNodeBsdfTransparent')
    a1 = g.node('ShaderNodeAddShader'); g.link(tr.outputs[0], a1.inputs[0]); g.link(em.outputs[0], a1.inputs[1])
    a2 = g.node('ShaderNodeAddShader'); g.link(a1.outputs[0], a2.inputs[0]); g.link(em2.outputs[0], a2.inputs[1])
    o = g.node('ShaderNodeOutputMaterial'); g.link(a2.outputs[0], o.inputs['Surface'])
    atm.data.materials.append(am)

    # ---------------- real stars, rotated into the same Earth-fixed frame at the same instant
    sky = bs.build_sky(R=ecl_to_ecef(t), radius=1.5e4, milky=0.12, size_k=0.9)

    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print('WROTE', out)

if bpy is not None and __name__ == '__main__':
    main()
