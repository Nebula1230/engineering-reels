"""Demo of scene_kit v2. Run:  blender -b --factory-startup -P demo_scene_kit.py -- saturn|earth|nebula|diag   (writes <shot>.png in the current folder)
- saturn: Cassini-style lighting (rings lit, planet shadow on the rings)
- earth:  terminator with day-side atmosphere, separate clouds and city lights
- nebula: volumetric filament nebula (render kind=glowing)
- diag:   top-down check that the planet shadow on the rings points away from the sun
"""
import bpy, sys, math
HERE = __import__('os').path.dirname(__import__('os').path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, __import__('os').path.join(HERE, '..', '..', 'real-sky', 'scripts'))
import scene_kit as K, blender_sky as bs
shot = sys.argv[sys.argv.index('--') + 1]
scene, cam, look = K.new_scene()
bs.set_scene(scene, cam)
if shot == 'saturn':
    K.render_setup(scene, kind='solid', samples=32)
    sun = K.Vector((0.35, -0.75, 0.56)).normalized()          # sun above the rings, behind the camera (Cassini look)
    K.saturn(sun, tilt_deg=0, spin_deg=0)
    K.add_sun_lamp(sun, strength=4.5)
    if '--nosky' not in sys.argv: bs.build_sky(milky=0.1, size_k=0.8)
    K.cam_set(cam, look, (-60, -300, 75), (-4, 0, -8), lens=42)
elif shot == 'earth':
    K.render_setup(scene, kind='solid', samples=32)
    sun = K.Vector((0.75, -0.35, 0.25)).normalized()
    K.earth(sun, spin_deg=-160)
    K.add_sun_lamp(sun, strength=4.0)
    bs.build_sky(milky=0.2, size_k=0.8)
    K.cam_set(cam, look, (-2.0, -16.5, 4.5), (1.6, 0, 1.2), lens=30)
elif shot == 'diag':
    K.render_setup(scene, kind='solid', samples=16, bloom=0, vignette=0, dispersion=0)
    sun = K.Vector((-1.0, 0.0, 0.35)).normalized()           # sun to the left, 19 deg above the ring plane
    K.saturn(sun, tilt_deg=0)
    K.add_sun_lamp(sun, strength=4.5)
    K.cam_set(cam, look, (0.01, -60, 420), (0, 0, 0), lens=24)  # nearly top-down: shadow must point right
elif shot == 'nebula':
    K.render_setup(scene, kind='glowing', samples=32, bloom=0.4)
    K.nebula((0, 0, 0), 140, seed=3.0)
    K.set_volume_range(scene, 50, 800)
    bs.build_sky(milky=0.05, size_k=0.9)
    K.cam_set(cam, look, (0, -330, 30), (0, 0, 0), lens=30)
scene.render.filepath = __import__('os').path.abspath(shot + '.png')
bpy.ops.render.render(write_still=True); print('DONE', shot)
