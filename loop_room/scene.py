"""Surreal Loop Room (70 s, 24 fps, 1080x1920): a camera goes once round a ring corridor of 8 surreal zones and the
video loops seamlessly (frame 1680 == frame 0). A worldkit.shot project: one shot "A" builds the whole ring
(rooms.py), the camera hook puts the ring camera on it and marks the loop (worldkit.loops). PACKAGE.md: the design.
The 3D design goes through the asset modeling stage first (assets.py, plugins.py, job.py --assets).
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from worldkit import loops, shot
except ImportError:                                            # run by hand: point at the engine
    sys.path.insert(0, os.environ.get("WORLDKIT_REPO", "/home/hkerroum/Documents/blender-worldkit-gpu"))
    from worldkit import loops, shot
sys.path.insert(0, HERE)
import rooms  # noqa: E402

FPS = 24
SPANS = {"A": (0.0, 70.0)}
CONFIG = {"A": dict(lens_physics=False, evict_buried=False, horizon="centre")}   # a corridor: one-point perspective
BUILD_INPUTS = ["rooms.py", "plugins.py", "assets.py"]


def setup(ctx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx.scene.render.fps = FPS
    ctx.scene.render.resolution_x, ctx.scene.render.resolution_y = 1080, 1920


def build_ring():
    """The 8 rooms the asset stage built and checked, loaded as they are (worldkit.modeling.add_unit: the approved
    unit, or the newest with WORLDKIT_ASSET_VERSIONS=latest for a preview), not rebuilt here: a room with no unit
    is built live. The review's crane is left out (fly_crane flies the ring's own)."""
    from worldkit import modeling
    rooms.world()
    assets = modeling.load_assets(os.path.join(HERE, "assets.py"))
    for k in range(8):
        modeling.add_unit(f"zone{k}_{rooms.NAMES[k]}", project_dir=HERE, assets=assets, drop=("wk_paper_crane",))
    return None                                                 # no camera keys: the camera hook makes the ring rig


def camera(ctx):
    rig, _cam = loops.ring_camera(ctx.scene, radius=rooms.R, frames=rooms.N, start=rooms.START, height=1.6,
                                  lens=24.0, look_ahead_deg=12.0)
    rooms.fly_crane(rig, rooms.crane())                       # the thread: a paper crane just ahead of the lens
    loops.mark(ctx.scene, rooms.N, start=rooms.START)


SHOTS = {"A": build_ring}


def build(quality, args):                                     # worldkit/render.py contract
    return shot.run(sys.modules[__name__], quality, args)
