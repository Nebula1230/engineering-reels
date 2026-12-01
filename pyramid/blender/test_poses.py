"""Pose lineup (profile view) to debug MakeHuman posing.  blender -b -P blender/test_poses.py -- out.png"""
import math, os, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_still as S, people as P, kit
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
sc = S.sc; P.enable(sc)
sc.render.resolution_x, sc.render.resolution_y = 1920, 640
bodies = P.body_variants(1, seed=2)
names = list(kit.POSES.keys())
for i, n in enumerate(names):
    P.person(bodies[0], n, (i * 1.3, 0, 0), facing=math.radians(-90), seed=i)    # facing -X: profile seen from -Y... 
    t = bpy.data.curves.new(n, "FONT"); t.body = n; t.size = 0.18; o = bpy.data.objects.new(n, t); o.location = (i * 1.3 - 0.4, 0, 2.05); o.rotation_euler = (math.radians(90), 0, 0); sc.collection.objects.link(o)
bpy.ops.mesh.primitive_plane_add(size=60); 
sun = bpy.data.lights.new("s", "SUN"); sun.energy = 4; so = bpy.data.objects.new("s", sun); so.rotation_euler = (math.radians(40), 0, math.radians(20)); sc.collection.objects.link(so)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.6, 1)
cd = bpy.data.cameras.new("c"); cd.type = "ORTHO"; cd.ortho_scale = len(names) * 1.3 + 0.6
cam = bpy.data.objects.new("c", cd); cam.location = ((len(names) - 1) * 1.3 / 2, -12, 1.0); cam.rotation_euler = (math.radians(90), 0, 0); sc.collection.objects.link(cam); sc.camera = cam
sc.eevee.taa_render_samples = 8; sc.render.filepath = OUT
bpy.ops.render.render(write_still=True); print("wrote", OUT)
