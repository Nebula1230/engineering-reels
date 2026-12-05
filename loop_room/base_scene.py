"""Surreal Loop Room: the base scene, standalone (Blender 4.2+, no add-on, no engine).

    blender -b --python base_scene.py -- [out.blend]

Builds: render settings (1080x1920, 24 fps, frames 0-1679, Cycles GPU), a ring camera rig that turns exactly once per
loop (frame 1680 == frame 0), 8 empty zone markers, and a dark world. The full production build (zones, assets, loop
checks) is scene.py on blender-worldkit.
"""
import math
import sys

import bpy

N = 1680                 # frames in the loop (70 s x 24 fps); frame N is frame 0 again, never rendered
FPS = 24
R = 15.3                 # ring radius (m): 2*pi*R = 96 m of corridor, 12 m per zone
CAM_H = 1.6              # eye height (m)
LENS = 24.0              # mm, vertical sensor 24 mm (sensor fit VERTICAL)
LOOK_AHEAD = 12.0        # degrees: the camera looks along the curve, not at the wall
ZONES = ["01 Floating Library", "02 Upward Rain", "03 Moon Pool", "04 Shatter Hall",
         "05 Pillar Tide", "06 Escher Stairs", "07 Neon Halo Tunnel", "08 Dust Cathedral"]

# --- 1. a clean scene ------------------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# --- 2. render settings: vertical 1080x1920, 24 fps, the loop range ---------------------------------------------
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.fps = FPS
sc.frame_start, sc.frame_end = 0, N - 1          # 0..1679 rendered; 1680 == 0
r.engine = "CYCLES"
sc.cycles.device = "GPU"
sc.cycles.samples = 128
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.02
sc.cycles.use_denoising = True
r.use_motion_blur = True
r.motion_blur_shutter = 0.5                      # 180 degrees
r.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"


def linear_cyclic(obj, path, index, keys):
    """Keys [(frame, value)] LINEAR, repeated forever with offset: a turn that never stops."""
    for f, v in keys:
        getattr(obj, path)[index] = v
        obj.keyframe_insert(path, index=index, frame=f)
    for fc in obj.animation_data.action.fcurves:
        if fc.data_path == path and fc.array_index == index:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            m = fc.modifiers.new("CYCLES")
            m.mode_before = m.mode_after = "REPEAT_OFFSET"


# --- 3. ring camera rig: an empty at the centre turns 360 degrees from frame 0 to frame N -----------------------
rig = bpy.data.objects.new("loop_rig", None)
sc.collection.objects.link(rig)
cam = bpy.data.objects.new("loop_cam", bpy.data.cameras.new("loop_cam"))
tgt = bpy.data.objects.new("loop_target", None)
for o in (cam, tgt):
    sc.collection.objects.link(o)
    o.parent = rig
cam.location = (R, 0.0, CAM_H)
a = math.radians(LOOK_AHEAD)
tgt.location = (R * math.cos(a), R * math.sin(a), CAM_H)
c = cam.constraints.new("TRACK_TO")
c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height = LENS, "VERTICAL", 24.0
cam.data.clip_start, cam.data.clip_end = 0.05, 500.0
linear_cyclic(rig, "rotation_euler", 2, [(0, 0.0), (N, 2 * math.pi)])
# the same motion as a driver (equivalent, if you prefer drivers): rotation_euler[2] = 2*pi*frame/1680
sc.camera = cam

# --- 4. eight zone markers: zone k is centred at angle k*45 deg, where the camera is at frame 210*k -------------
for k, name in enumerate(ZONES):
    th = 2 * math.pi * k / len(ZONES)
    m = bpy.data.objects.new(f"zone_{name}", None)
    m.empty_display_type, m.empty_display_size = "SINGLE_ARROW", 1.5
    m.location = (R * math.cos(th), R * math.sin(th), 0.0)
    m.rotation_euler = (0.0, 0.0, th + math.pi / 2)        # along the corridor
    m["frame_centre"] = round(N * k / len(ZONES))
    sc.collection.objects.link(m)

# --- 5. a dark world (the zones bring their own light) ------------------------------------------------------------
w = bpy.data.worlds.new("loop_world")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.012, 0.02, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.5
sc.world = w

# --- 6. check the loop: the camera at frame 0 and 1680 must be the same ------------------------------------------
sc.frame_set(0)
m0 = cam.matrix_world.copy()
sc.frame_set(N)
m1 = cam.matrix_world.copy()
assert max(abs(x - y) for r0, r1 in zip(m0, m1) for x, y in zip(r0, r1)) < 1e-4, "the camera does not loop"
sc.frame_set(0)
print(f"base scene ready: {len(ZONES)} zones, frames 0-{N - 1}, loop checked")

out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else None
if out:
    bpy.ops.wm.save_as_mainfile(filepath=out)
