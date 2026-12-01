"""Close-up test of MakeHuman people: hauler, pourer, overseer, at sunrise.
  blender -b -P blender/test_people2.py -- out/stills_build/people2.png [samples]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_still as S  # noqa: E402
import people as P  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0])
SAMPLES = int(argv[1]) if len(argv) > 1 else 32
sc = S.sc
P.enable(sc)
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.view_settings.exposure = 0.1
sand = S.pbr("plateau", "sandy_gravel", 1.6, tint=(1.0, 0.82, 0.58), tint_mix=0.55, bright=1.15)
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
bpy.context.object.data.materials.append(sand)

bodies = P.body_variants(3, seed=1)
P.person(bodies[0], "haul", (0, 0, 0), facing=math.radians(-60), seed=1)
P.person(bodies[1], "pour", (1.4, 0.8, 0), facing=math.radians(-100), seed=2)
P.person(bodies[2], "point", (-1.4, 0.9, 0), facing=math.radians(-20), seed=3)
P.person(bodies[0], "walk", (-0.4, 2.6, 0), facing=math.radians(-150), seed=4)
P.person(bodies[1], "carry_head", (1.0, 3.2, 0), facing=math.radians(160), seed=5)

SUN_AZ, SUN_EL = 115.0, 14.0
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 6.0
sun.angle = math.radians(0.6)
sun.color = (1.0, 0.7, 0.45)
so = bpy.data.objects.new("Sun", sun)
d = Vector((math.sin(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)),
            math.cos(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)), math.sin(math.radians(SUN_EL))))
so.rotation_mode = "QUATERNION"
so.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
sc.collection.objects.link(so)
S.camera((0.6, -4.6, 1.25), (0.0, 0.5, 1.0), 35, fstop=2.8, focus=(0, 0, 1.2), clip=(0.05, 2000))
S.nishita_world(SUN_AZ, SUN_EL, strength=0.18)
sc.eevee.taa_render_samples = SAMPLES
sc.render.filepath = OUT
bpy.ops.wm.save_as_mainfile(filepath=OUT.rsplit(".", 1)[0] + ".blend")
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
