"""Close-up test of the procedural people: a hauling crew with a sledge and block at sunrise (shot 1 look).
  blender -b -P blender/test_people.py -- out/stills_build/people_test.png [samples]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_still as S  # noqa: E402  (scene reset, materials, sky helpers)
import kit  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0])
SAMPLES = int(argv[1]) if len(argv) > 1 else 32
sc = S.sc
kit.SC = sc
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.view_settings.exposure = 0.1

sand = S.pbr("plateau", "sandy_gravel", 1.6, tint=(1.0, 0.82, 0.58), tint_mix=0.55, bright=1.15)
sand.node_tree.nodes["Normal Map"].inputs["Strength"].default_value = 2.0
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
bpy.context.object.data.materials.append(sand)
stone = S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.78, 0.52), tint_mix=0.6, bright=1.3)
blockm = S.pbr("block_stone", "large_sandstone_blocks", 3.0, tint=(1.0, 0.84, 0.6), tint_mix=0.6, bright=1.35)

# the half-built pyramid in the background (stepped core cut at ~60 m), 140 m away
pyr = S.stepped_pyramid(stone, height=60.0, cx=0, cy=150)

direction = Vector((0.15, -1, 0)).normalized()                 # hauling toward the camera-left
sl = kit.sledge("sledge", (0, 0, 0), facing=math.atan2(-direction.x, direction.y), block_mat=blockm)
front = sl.matrix_world @ Vector(sl["front"])
people, ropes = kit.hauling_team("crew", front, direction, n_pairs=7, seed=3)
pourer = kit.person("pourer", "pour", loc=tuple(front + direction * 0.9 + Vector((0.9, 0, 0))), facing=math.atan2(direction.x, -direction.y) + 0.6, seed=11)
over = kit.person("overseer", "point", loc=(-3.2, -2.0, 0), facing=math.radians(20), seed=5, height=1.75)

# sunrise key from the ESE + physical sky (same light as the hook)
SUN_AZ, SUN_EL = 115.0, 12.0
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 7.0
sun.angle = math.radians(0.6)
sun.color = (1.0, 0.68, 0.4)
so = bpy.data.objects.new("Sun", sun)
d = Vector((math.sin(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)),
            math.cos(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)), math.sin(math.radians(SUN_EL))))
so.rotation_mode = "QUATERNION"
so.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
sc.collection.objects.link(so)
cam = S.camera((5.5, -9.5, 1.1), (-0.5, -1.0, 1.3), 28, fstop=4.0, focus=(0, -3, 1.0), clip=(0.05, 3000))
S.nishita_world(SUN_AZ, SUN_EL, strength=0.15)
S.mist_haze(start=20, depth=400, amount=0.4, colour=(0.95, 0.80, 0.68))
sc.eevee.taa_render_samples = SAMPLES
sc.render.filepath = OUT
bpy.ops.wm.save_as_mainfile(filepath=OUT.rsplit(".", 1)[0] + ".blend")
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
