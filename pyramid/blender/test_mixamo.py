"""Test Mixamo retargeting on MakeHuman: blender -b -P blender/test_mixamo.py -- out_dir"""
import math, os, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_still as S, people as P, mixamo as MX
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); os.makedirs(OUT, exist_ok=True)
sc = S.sc; P.enable(sc); MX.enable(sc)
sc.render.fps = 30
bodies = MX.mixamo_bodies(2, seed=3)
MX.animated_person(bodies[0], "Pulling A Rope", (0, 0, 0), math.radians(90), seed=1)
MX.animated_person(bodies[1], "Pulling A Rope", (0, 1.2, 0), math.radians(90), offset=20, seed=2)
MX.animated_person(bodies[0], "Walking", (2.5, -1.0, 0), math.radians(-90), seed=3)
MX.animated_person(bodies[1], "Pushing", (-2.5, 1.0, 0), math.radians(90), seed=4)
bpy.ops.mesh.primitive_plane_add(size=60)
sun = bpy.data.lights.new("s", "SUN"); sun.energy = 4; so = bpy.data.objects.new("s", sun); so.rotation_euler = (math.radians(45), 0, math.radians(30)); sc.collection.objects.link(so)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.5, 0.55, 1)
S.camera((4.5, -6.0, 1.4), (0, 0.4, 1.0), 26, clip=(0.05, 200))
sc.render.resolution_percentage = 40; sc.eevee.taa_render_samples = 8
for f in (5, 25, 45):
    sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f"mx_{f:03d}.png"); bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mx.blend")); print("DONE")
