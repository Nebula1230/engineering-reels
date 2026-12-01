"""Build a still-scene JSON (creature poses straight from MuJoCo) for blender/build_still.py.

Usage: .venv/bin/python sim/make_scene.py out/run_seed7.json lineup|crowd|champion out/scene_<kind>.json
"""
from __future__ import annotations

import json
import sys

import numpy as np

from creature import evaluate, record


def place(rec: dict, frame: int, x: float, y: float, keep_x: bool = False) -> dict:
    """Pose at `frame`, moved so the torso sits at (x, y) (or keeps its real x)."""
    f = np.array(rec["frames"][frame])
    tx, ty = f[0, 0], f[0, 1]
    f[:, 0] += (0 if keep_x else x - tx)
    f[:, 1] += y - ty
    return {"geoms": rec["geoms"], "pose": f.tolist(), "hue": rec["hue"]}


def standing_frame(rec: dict, lo: float = 0.4) -> int:
    """A late frame where the torso is highest (mid-stride, upright)."""
    zs = [fr[0][2] for fr in rec["frames"]]
    n = len(zs)
    start = int(n * lo)
    return start + int(np.argmax(zs[start:]))


def main():
    run, kind, out = sys.argv[1], sys.argv[2], sys.argv[3]
    hist = json.load(open(run))
    gens = hist["generations"]
    scene = {"kind": kind, "creatures": [], "markers": True}

    if kind == "lineup":
        # March-of-progress line-up: the best creature of gens 1, ~10%, ~33%, last.
        picks = [1, max(2, len(gens) // 10), len(gens) // 3, len(gens)]
        xs = [0.25, 1.15, 2.05, 3.0]          # receding down the track: gen 1 far, champion near
        ys = [0.45, -0.35, 0.3, -0.1]
        for k, gnum in enumerate(picks):
            g = gens[gnum - 1]["genome"]
            rec = record(g, seconds=6)
            fr = standing_frame(rec) if k else int(len(rec["frames"]) * 0.8)
            c = place(rec, fr, x=xs[k], y=ys[k])
            c["label"] = f"GEN {gnum}"
            c["fitness"] = gens[gnum - 1]["best"]
            scene["creatures"].append(c)
        scene["track_width"] = 1.6
        scene["camera"] = {"target": [1.75, 0.0, 0.18], "focus": [3.0, -0.05, 0.25], "azimuth": -18,
                           "elevation": 11, "dist": 2.9, "lens": 32, "fstop": 2.4}
    elif kind == "crowd":
        # Generation 1: 12 random creatures, truly random, mid-flop.
        pop = gens[0]["all"]
        for i, g in enumerate(pop[:12]):
            rec = record(g, seconds=3)
            fr = int(len(rec["frames"]) * 0.8)
            c = place(rec, fr, x=(i // 3) * 0.75, y=(i % 3) * 0.72 - 0.72)
            c["label"] = ""
            scene["creatures"].append(c)
        scene["track_width"] = 2.3
        scene["camera"] = {"target": [1.05, 0.0, 0.05], "azimuth": -8, "elevation": 50,
                           "dist": 3.5, "lens": 40, "fstop": 3.2}
    elif kind == "champion":
        g = gens[-1]["genome"]
        rec = record(g, seconds=8)
        fr = standing_frame(rec, lo=0.7)
        c = place(rec, fr, x=0, y=0, keep_x=True)
        c["label"] = ""
        scene["creatures"].append(c)
        tx = c["pose"][0][0]
        scene["camera"] = {"target": [tx, 0.0, 0.10], "azimuth": -60, "elevation": 7,
                           "dist": 1.05, "lens": 35, "fstop": 1.6}
        scene["fitness"] = gens[-1]["best"]
        scene["recheck_fitness"] = evaluate(g)
    else:
        raise SystemExit(f"unknown kind {kind}")
    json.dump(scene, open(out, "w"))
    print(out, len(scene["creatures"]), "creatures")


if __name__ == "__main__":
    main()
