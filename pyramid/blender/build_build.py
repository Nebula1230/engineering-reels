"""Stills for "How do you build THIS with copper tools?" (SCENARIO_build.md), built from the kit:
MakeHuman people (people.py), sledges/ropes (kit.py), Poly Haven scans (jars, baskets, stone, sand), the course generator.

  blender -b -P blender/build_build.py -- <shot> out/stills_build/<shot>.png [samples]
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_still as S  # noqa: E402  (scene reset, pbr(), skies, camera(), mist)
import kit  # noqa: E402
import people as P  # noqa: E402

G = S.G
argv = sys.argv[sys.argv.index("--") + 1:]
SHOT, OUT = argv[0], os.path.abspath(argv[1])
SAMPLES = int(argv[2]) if len(argv) > 2 else 32
sc = S.sc
kit.SC = sc
P.enable(sc)
random.seed(7)
PH = S.PH


def gltf(asset, loc, rot=(0, 0, 0), scale=1.0):
    path = os.path.join(PH, asset, f"{asset}_1k.gltf")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(asset, None)
    sc.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root.location, root.rotation_euler, root.scale = loc, rot, (scale,) * 3
    return root


def sun_key(az, el, energy, colour):
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = energy
    sun.angle = math.radians(1.8)                             # slightly softer shadows on skin
    sun.color = colour
    so = bpy.data.objects.new("Sun", sun)
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el)),
                math.sin(math.radians(el))))
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    sc.collection.objects.link(so)
    return so


def ground(tint=(1.0, 0.82, 0.58), relief=2.0):
    sand = S.pbr("plateau", "sandy_gravel", 1.6, tint=tint, tint_mix=0.55, bright=1.15)
    sand.node_tree.nodes["Normal Map"].inputs["Strength"].default_value = relief
    bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, 0))
    bpy.context.object.data.materials.append(sand)
    return sand


def wet_patch(center, size, rot):
    """Darker, glossier wet sand in front of the sledge (the water just poured)."""
    m = S.pbr("wet_sand", "sandy_gravel", 1.6, tint=(0.62, 0.48, 0.32), tint_mix=0.8, bright=0.75, rough_add=-0.45)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(center[0], center[1], 0.004))
    o = bpy.context.object
    o.scale = (size[0], size[1], 1)
    o.rotation_euler = (0, 0, rot)
    o.data.materials.append(m)
    return o


def half_pyramid(height, cy=0.0, cx=0.0, ramp=True):
    stone = S.pbr("core_stone", "large_sandstone_blocks", 10.0, tint=(1.0, 0.80, 0.55), tint_mix=0.6, bright=1.3)
    pyr = S.stepped_pyramid(stone, height=height, cx=cx, cy=cy)
    if ramp:                                                  # a straight mudbrick-and-rubble ramp up the north face
        rm = S.pbr("ramp", "sandy_gravel", 3.0, tint=(0.85, 0.66, 0.45), tint_mix=0.6, bright=1.0)
        w_top = G.HALF * (1 - height / G.HEIGHT)
        y0, y1 = cy + w_top + 130, cy + w_top
        bm = bmesh.new()
        S.add_box(bm, cx - 9, cx + 9, y1, y0, 0, 1)
        o = S.mesh_obj("ramp", bm, rm)
        for v in o.data.vertices:                             # slope: height grows toward the pyramid
            if v.co.z > 0.5:
                v.co.z = height * (y0 - v.co.y) / (y0 - y1)
    return pyr


def crew(name, sledge_loc, direction, n=7, bodies=None, seed=0, spacing=1.0):
    """A hauling team: two lines of people on two ropes running from the sledge front through their hands."""
    rnd = random.Random(seed)
    d = Vector((direction[0], direction[1], 0)).normalized()
    side = Vector((-d.y, d.x, 0))
    facing = math.atan2(-d.x, d.y)
    sl = kit.sledge(name + "_sledge", sledge_loc, facing=facing, block_mat=BLOCK)
    front = sl.matrix_world @ Vector(sl["front"])
    for s in (-1, 1):
        pts = [front + side * 0.3 * s]
        for i in range(n):
            base = front + d * (1.5 + i * spacing) + side * (0.6 * s + rnd.uniform(-0.07, 0.07))
            p = P.person(rnd.choice(bodies), rnd.choice(("haul", "haul2")), (base.x, base.y, 0), facing + rnd.uniform(-0.1, 0.1),
                         seed=rnd.randrange(10 ** 6), scale=rnd.uniform(0.95, 1.04))
            hands = (P.joint(p, "wristL") + P.joint(p, "wristR")) / 2
            pts.append(hands)
        tail = pts[-1] + d * 1.2
        pts += [tail + Vector((0, 0, -0.6)), Vector((tail.x, tail.y, 0.03)) + d * 0.8, Vector((tail.x, tail.y, 0.03)) + d * 1.8 + side * 0.4 * s]
        sag = [pts[0]]
        for a_, b_ in zip(pts[:-1], pts[1:]):                 # a little catenary sag between hands
            mid = (a_ + b_) / 2 - Vector((0, 0, 0.06 * min(1.0, (b_ - a_).length)))
            sag += [mid, b_]
        kit.rope(f"{name}_rope{s}", [tuple(p) for p in sag], radius=0.016)
    return sl, front, d, side, facing


def scatter_people(bodies, region, n, poses, seed=0):
    rnd = random.Random(seed)
    for i in range(n):
        x = rnd.uniform(region[0], region[1])
        y = rnd.uniform(region[2], region[3])
        P.person(rnd.choice(bodies), rnd.choice(poses), (x, y, 0), rnd.uniform(0, 6.28), seed=rnd.randrange(10 ** 6))


# ------------------------------------------------------------------ shots
def shot_hook():
    """Shot 1: ground level beside a crew hauling a 2.5 t block; a man pours water; the half-built pyramid behind."""
    global BLOCK
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.15
    ground()
    BLOCK = S.pbr("block_stone", "large_sandstone_blocks", 3.0, tint=(1.0, 0.86, 0.64), tint_mix=0.6, bright=1.4)
    half_pyramid(62.0, cy=-30, cx=-260)                     # behind the crew in the view
    bodies = P.body_variants(5, seed=11)
    direction = (1.0, 0.45)                                    # the crew pulls to the right, toward the camera side
    sl, front, d, side, facing = crew("A", (0, 0, 0), direction, n=7, bodies=bodies, seed=3)
    # the pourer: beside the sledge front, jar tilted, water falling on the sand
    pp = front + d * 0.9 + side * 1.1
    pr = P.person(bodies[2], "pour", (pp.x, pp.y, 0), math.atan2(side.x, -side.y), seed=21)
    hand = (P.joint(pr, "wristL") + P.joint(pr, "wristR")) / 2
    jar = gltf("ceramic_vase_02", tuple(hand + Vector((0, 0, -0.05))), rot=(math.radians(-70), 0, math.atan2(-side.y, -side.x)), scale=1.3)
    lip = hand + (-side) * 0.28 + Vector((0, 0, -0.05))
    water = bpy.data.materials.new("water_stream")
    water.use_nodes = True
    wb = water.node_tree.nodes["Principled BSDF"]
    wb.inputs["Base Color"].default_value = (0.75, 0.85, 0.9, 1)
    wb.inputs["Roughness"].default_value = 0.05
    wb.inputs["Transmission Weight"].default_value = 0.9
    pts = [lip + Vector((0, 0, -0.0)), lip + (-side) * 0.1 + Vector((0, 0, -0.35)), lip + (-side) * 0.14 + Vector((0, 0, -0.9)),
           Vector((lip.x - side.x * 0.15, lip.y - side.y * 0.15, 0.0))]
    st = kit.rope("water", [tuple(p) for p in pts], radius=0.025)
    st.data.materials.clear()
    st.data.materials.append(water)
    wet_patch(front + d * 1.4, (1.4, 2.4), facing)
    # overseer with a staff, and more crews and porters in the distance
    P.person(bodies[4], "point", (front.x - 3.0, front.y + 2.5, 0), facing - 0.9, seed=31)
    crew("B", (-18, 45, 0), (0.1, 1.0), n=6, bodies=bodies, seed=7)
    crew("C", (14, 70, 0), (-0.05, 1.0), n=6, bodies=bodies, seed=9)
    scatter_people(bodies, (-30, 30, 15, 120), 40, ("walk", "carry_head", "stand", "walk"), seed=4)
    for i in range(10):                                        # spare blocks waiting
        x, y = random.uniform(-25, 25), random.uniform(25, 110)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.42))
        o = bpy.context.object
        o.scale = (1.3, 1.0, 0.85)
        o.rotation_euler = (0, 0, random.uniform(0, 3.14))
        o.data.materials.append(BLOCK)
    sun_key(115, 12, 7.0, (1.0, 0.68, 0.42))
    lead = front + d * 8.0
    cam = lead + d * 3.2 + Vector((0, 0, 1.25)) - side * 1.6
    tgt = front + d * 1.0 + Vector((0, 0, 1.4)) + side * 2.5
    S.camera(tuple(cam), tuple(tgt), 22, fstop=5.6, focus=tuple(front + d * 5 + Vector((0, 0, 1.2))), clip=(0.05, 3000))
    S.nishita_world(115, 12, strength=0.15)
    S.mist_haze(start=25, depth=500, amount=0.45, colour=(0.95, 0.80, 0.66))


BLOCK = None
{"hook": shot_hook}[SHOT]()
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.shadow_pool_size = "1024"
sc.render.filepath = OUT
bpy.ops.wm.save_as_mainfile(filepath=OUT.rsplit(".", 1)[0] + ".blend")
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
