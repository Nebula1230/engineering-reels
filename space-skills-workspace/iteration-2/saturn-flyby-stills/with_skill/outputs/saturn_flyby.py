"""Saturn flyby, 5 s vertical Reel shot (1080x1920, 30 fps, 150 frames). Blender 4.5 Eevee.

  blender -b --factory-startup -P saturn_flyby.py -- --plan                       # framing numbers only, no render
  blender -b --factory-startup -P saturn_flyby.py -- --still 12 still_start.png   # one preview still
  blender -b --factory-startup -P saturn_flyby.py -- --anim out/frame_            # full shot (not run yet)
  options: --pct 50 (resolution %), --samples 48, --noprobe

Units: 1000 km (Saturn R = 58.2, rings 74.5-140.2). clip 0.5 .. 1e6.
Truth layer (see notes.md):
  REAL     Saturn texture/proportions/oblateness, ring radial profile, Hipparcos stars, Saturn's true pole
           direction among the stars (IAU: RA 40.589 deg, Dec 83.537 deg), sun in Saturn's orbital plane
           (ecliptic) at a season with the sun 20 deg above the ring plane (possible: obliquity 26.7 deg),
           NASA Voyager model with its dish pointed at the Sun/Earth (Earth is < 6 deg from the Sun seen from Saturn).
  DERIVED  planet<->ring shadows (analytic, in the materials), lighting phase (gibbous -> crescent).
  STYLISED probe size/distance (chase-cam foreground element), flyby speed (time compressed ~ x3500).
"""
import bpy, sys, math, os
import numpy as np
from mathutils import Vector, Matrix, Quaternion

SK = os.path.expanduser('~/Documents/engineering-reels/.claude/skills')
sys.path.insert(0, os.path.join(SK, 'celestial-bodies/scripts')); sys.path.insert(0, os.path.join(SK, 'real-sky/scripts'))
import scene_kit as K, blender_sky as bs

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def opt(name, default=None, n=1):
    if name not in argv: return default
    i = argv.index(name); return argv[i + 1] if n == 1 else argv[i + 1:i + 1 + n]
PCT = int(opt('--pct', 100)); SAMPLES = int(opt('--samples', 48))
FPS, NF = 30, 150
EXPOSURE = float(opt('--exposure', 1.0))

# ------------------------------------------------------------------ real orientation: sky frame -> Saturn frame
EPS = math.radians(23.4393)
def eq2ecl(v): return np.array([v[0], math.cos(EPS) * v[1] + math.sin(EPS) * v[2], -math.sin(EPS) * v[1] + math.cos(EPS) * v[2]])
ra, de = math.radians(40.589), math.radians(83.537)
pole = eq2ecl(np.array([math.cos(de) * math.cos(ra), math.cos(de) * math.sin(ra), math.sin(de)]))
def rot_to_z(a):                                   # minimal rotation taking unit vector a onto +Z
    z = np.array([0, 0, 1.0]); v = np.cross(a, z); c = float(a @ z); s = np.linalg.norm(v)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * ((1 - c) / s ** 2)
R0 = rot_to_z(pole)
# Sun direction (from Saturn) lies in the ecliptic; pick the ecliptic longitude giving +20 deg above the ring plane
lams = np.radians(np.arange(0, 360, 0.05))
elev = np.degrees(np.arcsin([(R0 @ np.array([math.cos(l), math.sin(l), 0]))[2] for l in lams]))
cand = lams[(np.abs(elev - 20.0) < 0.05)]
lam = cand[0]
sun0 = R0 @ np.array([math.cos(lam), math.sin(lam), 0])
# free spin about Saturn's pole (season fixed, only our camera azimuth convention): put the sun at azimuth 168 deg
phi = math.radians(168.0) - math.atan2(sun0[1], sun0[0])
Rz = np.array([[math.cos(phi), -math.sin(phi), 0], [math.sin(phi), math.cos(phi), 0], [0, 0, 1]])
RSKY = Rz @ R0                                     # ecliptic -> world (Saturn pole = +Z)
SUN = Vector(tuple(RSKY @ np.array([math.cos(lam), math.sin(lam), 0]))).normalized()

# ------------------------------------------------------------------ camera path (world units = 1000 km)
C0, C1 = np.array([-185.0, -160.0, 72.0]), np.array([130.0, -195.0, 62.0])
T0, T1 = np.array([30.0, 10.0, -45.0]), np.array([-30.0, 20.0, -40.0])      # look targets near Saturn
ROLL0, ROLL1 = math.radians(-28), math.radians(-34)
LENS = 26
def ease(t): return t                              # spacecraft: constant velocity
def cam_pose(f):
    t = ease(f / (NF - 1))
    p = C0 + (C1 - C0) * t
    p = p + np.array([0, -40.0, 10.0]) * math.sin(math.pi * t)    # gentle bow: slight orbit around the planet
    tgt = T0 + (T1 - T0) * t
    roll = ROLL0 + (ROLL1 - ROLL0) * t
    fwd = Vector(tuple(tgt - p)).normalized()
    q = fwd.to_track_quat('-Z', 'Y')
    q = q @ Quaternion((0, 0, 1), roll)
    return Vector(tuple(p)), q

# probe offset in camera space (x right, y up, -z forward), drifting slowly for parallax
PO0, PO1 = Vector((-1.25, -2.45, -7.2)), Vector((-0.85, -2.3, -6.6))
PROBE_SCALE = 0.11                                 # 22 m probe -> 2.4 units: stylised chase-cam scale

# ------------------------------------------------------------------ scene
scene, cam, look = K.new_scene()
cam.constraints.clear(); cam.rotation_mode = 'QUATERNION'; cam.data.lens = LENS; cam.data.shift_x = -0.06
bs.set_scene(scene, cam)
K.render_setup(scene, kind='solid', samples=SAMPLES, bloom=0.3, vignette=0.3, exposure=EXPOSURE)
scene.render.resolution_percentage = PCT
scene.render.fps = FPS; scene.frame_start, scene.frame_end = 0, NF - 1
sysobj, sat, rings = K.saturn(SUN, tilt_deg=0, spin_deg=0)
K.add_sun_lamp(SUN, strength=4.5)                  # shadows OFF: planet/ring shadows are analytic
# Ringshine (real effect, strength stylised): the sunlit north face of the rings faintly lights Saturn's night side.
# Approximated by a weak (~11% of key) shadowless lamp from above the ring plane on the anti-sun side.
RINGSHINE = Vector((-SUN.x, -SUN.y, 1.6)).normalized()
K.add_sun_lamp(RINGSHINE, strength=0.5, color=K.srgb('#e8d8bc'))
bs.build_sky(R=RSKY, milky=0.08, size_k=0.8)       # real Hipparcos sky, rotated consistently with Saturn's pole

probe = None
if '--noprobe' not in argv:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.expanduser('~/Documents/engineering-reels/voyager/assets/Voyager_NASA.glb'))
    parts = [o for o in bpy.data.objects if o not in before]
    probe = bpy.data.objects.new('Voyager', None); scene.collection.objects.link(probe)
    for o in parts:
        if o.name.split('.')[0] in ('Cube', '_root'):
            o.hide_render = True; o.hide_viewport = True
        if o.type == 'MESH':
            o.visible_shadow = False               # preflight 1: no probe shadow on planet/rings
        if o.parent is None: o.parent = probe
    probe.scale = (PROBE_SCALE,) * 3
    probe.rotation_mode = 'QUATERNION'

# keyframes for every frame (camera + probe), so motion blur and the final render use the same path
for f in range(NF):
    p, q = cam_pose(f)
    cam.location = p; cam.rotation_quaternion = q
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_quaternion', frame=f)
    if probe:
        t = f / (NF - 1)
        off = PO0.lerp(PO1, t)
        probe.location = p + q @ off
        # dish (+Z of the model) points at the Sun (= Earth within 6 deg); roll chosen so the magnetometer boom points away from the hero
        qd = SUN.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), math.radians(185))   # 3-axis stabilised: fixed attitude
        probe.rotation_quaternion = qd
        probe.keyframe_insert('location', frame=f); probe.keyframe_insert('rotation_quaternion', frame=f)

# ------------------------------------------------------------------ plan: framing numbers (no render)
def plan(f):
    from bpy_extras.object_utils import world_to_camera_view
    scene.frame_set(f)
    W, H = 1080, 1920
    def px(v):
        c = world_to_camera_view(scene, cam, Vector(v)); return (round(c.x * W), round((1 - c.y) * H), round(c.z, 1))
    d = (cam.matrix_world.translation).length
    ang = math.degrees(math.asin(58.2 / d))
    vfov = 2 * math.degrees(math.atan(18 / LENS))
    camfwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    phase = math.degrees(math.acos(max(-1, min(1, (-cam.matrix_world.translation.normalized()).dot(-SUN)))))
    sun_off = math.degrees(math.acos(camfwd.dot(SUN)))
    ring_pts = [px((140.2 * math.cos(a), 140.2 * math.sin(a), 0)) for a in np.radians(np.arange(0, 360, 45))]
    print(f'PLAN f={f} dist={d:.0f} saturn_px={px((0, 0, 0))} planet_diam={2 * ang / vfov * H:.0f}px phase={phase:.0f}deg '
          f'sun_from_axis={sun_off:.0f}deg (vfov/2={vfov / 2:.0f}) ring_outer={ring_pts}'
          + (f' probe_px={px(probe.matrix_world.translation)}' if probe else ''))

if '--plan' in argv:
    print('PLAN sun(world)=', tuple(round(x, 3) for x in SUN), 'elev', round(math.degrees(math.asin(SUN.z)), 1))
    for f in (0, 12, 75, 138, 149): plan(f)
elif '--still' in argv:
    f, out = opt('--still', n=2); f = int(f)
    scene.frame_set(f); plan(f)
    scene.render.filepath = os.path.abspath(out)
    bpy.ops.render.render(write_still=True); print('DONE', out)
elif '--anim' in argv:
    scene.render.filepath = os.path.abspath(opt('--anim'))
    bpy.ops.render.render(animation=True)
