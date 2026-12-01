"""Creature genome -> MuJoCo model, evaluation and pose recording.

A creature is an ellipsoid torso with 2-6 legs. Each leg is a chain of 1-3 capsule
segments; every joint is a hinge driven by a position servo that follows
    target = offset + amp * sin(2*pi*freq*t + phase)
Both the body (legs, segment sizes, joint axes) and the rhythm (amp, phase, offset,
freq) evolve. Nothing is scripted: the gait is whatever the physics rewards.
"""
from __future__ import annotations

import copy
import math
import random

import mujoco
import numpy as np

SIM_SECONDS = 8.0
TIMESTEP = 0.002
FREQ_RANGE = (0.6, 2.5)      # Hz: realistic animal-like rhythm, blocks vibration exploits
AMP_MAX = 1.1                # rad
KP = 6.0                     # servo stiffness (N*m/rad), with a torque cap below
TORQUE_MAX = 3.0


def _clip(v, lo, hi):
    return max(lo, min(hi, v))


def random_segment(first: bool) -> dict:
    return {
        "length": random.uniform(0.08, 0.22),
        "radius": random.uniform(0.018, 0.035),
        "bend": random.uniform(0.0, 0.9) if not first else random.uniform(0.1, 0.7),
        # joint axes: "swing" (around vertical: sweeps forward/back), "lift" (up/down)
        "axes": ["swing", "lift"] if first else [random.choice(["swing", "lift"])],
        "amp": [random.uniform(0.1, AMP_MAX) for _ in range(2 if first else 1)],
        "phase": [random.uniform(0, 2 * math.pi) for _ in range(2 if first else 1)],
        "offset": [random.uniform(-0.3, 0.3) for _ in range(2 if first else 1)],
    }


def random_leg() -> dict:
    n = random.randint(1, 3)
    return {"azimuth": random.uniform(0, 2 * math.pi),
            "segments": [random_segment(i == 0) for i in range(n)]}


def random_genome() -> dict:
    return {
        "torso": [random.uniform(0.08, 0.18), random.uniform(0.06, 0.12), random.uniform(0.04, 0.08)],
        "freq": random.uniform(*FREQ_RANGE),
        "legs": [random_leg() for _ in range(random.randint(2, 6))],
        "hue": random.random(),
    }


def mutate(g: dict, rate: float = 0.15) -> dict:
    g = copy.deepcopy(g)

    def jitter(v, sigma, lo, hi):
        return _clip(v + random.gauss(0, sigma), lo, hi) if random.random() < rate else v

    g["torso"] = [jitter(g["torso"][0], 0.02, 0.08, 0.18),
                  jitter(g["torso"][1], 0.015, 0.06, 0.12),
                  jitter(g["torso"][2], 0.01, 0.04, 0.08)]
    g["freq"] = jitter(g["freq"], 0.2, *FREQ_RANGE)
    g["hue"] = (g["hue"] + random.gauss(0, 0.05)) % 1.0 if random.random() < 0.5 else g["hue"]  # cosmetic drift
    for leg in g["legs"]:
        leg["azimuth"] = jitter(leg["azimuth"], 0.3, -10, 10)
        for s in leg["segments"]:
            s["length"] = jitter(s["length"], 0.02, 0.06, 0.25)
            s["radius"] = jitter(s["radius"], 0.004, 0.015, 0.04)
            s["bend"] = jitter(s["bend"], 0.1, 0.0, 1.0)
            s["amp"] = [jitter(a, 0.15, 0.0, AMP_MAX) for a in s["amp"]]
            s["phase"] = [jitter(p, 0.5, -10, 10) for p in s["phase"]]
            s["offset"] = [jitter(o, 0.1, -0.5, 0.5) for o in s["offset"]]
    # structural mutations (rare)
    if random.random() < rate * 0.3 and len(g["legs"]) < 6:
        g["legs"].append(random_leg())
    if random.random() < rate * 0.3 and len(g["legs"]) > 2:
        g["legs"].pop(random.randrange(len(g["legs"])))
    for leg in g["legs"]:
        if random.random() < rate * 0.2 and len(leg["segments"]) < 3:
            leg["segments"].append(random_segment(False))
        if random.random() < rate * 0.2 and len(leg["segments"]) > 1:
            leg["segments"].pop()
    return g


def crossover(a: dict, b: dict) -> dict:
    child = copy.deepcopy(a)
    child["freq"] = random.choice([a["freq"], b["freq"]])
    child["legs"] = [copy.deepcopy(random.choice([la, lb])) if lb is not None else copy.deepcopy(la)
                     for la, lb in zip(a["legs"], b["legs"] + [None] * len(a["legs"]))]
    return child


def to_mjcf(g: dict) -> str:
    rx, ry, rz = g["torso"]
    start_z = rz + 0.25
    body = []
    acts = []
    j = 0
    for li, leg in enumerate(g["legs"]):
        az = leg["azimuth"]
        dx, dy = math.cos(az), math.sin(az)
        # attach on the torso's ellipse rim
        ax, ay = rx * dx * 0.9, ry * dy * 0.9
        out, close = [], []
        pos = f"{ax:.4f} {ay:.4f} 0"
        drop = 0.0
        for si, s in enumerate(leg["segments"]):
            drop = _clip(drop + s["bend"] * 0.8, 0, 1.45)   # leg tilts down progressively
            ex = s["length"] * math.cos(drop) * dx
            ey = s["length"] * math.cos(drop) * dy
            ez = -s["length"] * math.sin(drop)
            joints = []
            for k, axis in enumerate(s["axes"]):
                vec = "0 0 1" if axis == "swing" else f"{-dy:.4f} {dx:.4f} 0"
                name = f"j{j}"
                joints.append(f'<joint name="{name}" type="hinge" axis="{vec}" range="-1.4 1.4" damping="0.05"/>')
                acts.append((name, s["amp"][k], s["phase"][k], s["offset"][k]))
                j += 1
            out.append(f'<body name="l{li}s{si}" pos="{pos}">' + "".join(joints) +
                       f'<geom name="g_l{li}s{si}" type="capsule" fromto="0 0 0 {ex:.4f} {ey:.4f} {ez:.4f}" size="{s["radius"]:.4f}"/>')
            close.append("</body>")
            pos = f"{ex:.4f} {ey:.4f} {ez:.4f}"
        body.append("".join(out) + "".join(reversed(close)))
    actuators = "".join(
        f'<position name="a_{n}" joint="{n}" kp="{KP}" forcelimited="true" forcerange="-{TORQUE_MAX} {TORQUE_MAX}"/>'
        for n, *_ in acts)
    return f"""
<mujoco>
  <option timestep="{TIMESTEP}" integrator="implicitfast"/>
  <default><geom density="400" friction="1.0 0.02 0.01" condim="3"/></default>
  <worldbody>
    <geom name="floor" type="plane" size="200 200 0.1"/>
    <body name="torso" pos="0 0 {start_z:.3f}">
      <freejoint/>
      <geom name="g_torso" type="ellipsoid" size="{rx:.4f} {ry:.4f} {rz:.4f}" density="600"/>
      {''.join(body)}
    </body>
  </worldbody>
  <actuator>{actuators}</actuator>
</mujoco>""", acts


def build(g: dict):
    xml, acts = to_mjcf(g)
    model = mujoco.MjModel.from_xml_string(xml)
    return model, mujoco.MjData(model), acts


def _control(data, acts, freq, t):
    w = 2 * math.pi * freq
    ramp = min(1.0, t / 0.5)          # ease in so creatures don't jolt at t=0
    for i, (_, amp, phase, off) in enumerate(acts):
        data.ctrl[i] = ramp * (off + amp * math.sin(w * t + phase))


def robust_fitness(g: dict) -> float:
    """Worst of two integrator step sizes: gaits that exploit the solver lose."""
    global TIMESTEP
    keep = TIMESTEP
    try:
        f1 = evaluate(g)
        TIMESTEP = keep / 2
        f2 = evaluate(g)
    finally:
        TIMESTEP = keep
    return min(f1, f2)


def evaluate(g: dict, seconds: float = SIM_SECONDS) -> float:
    """Fitness = straight-line forward distance (+x) of the torso, in metres."""
    try:
        model, data, acts = build(g)
    except Exception:
        return -1.0
    mujoco.mj_forward(model, data)
    settle = int(0.5 / TIMESTEP)
    for _ in range(settle):                     # let it drop to the floor first
        mujoco.mj_step(model, data)
    x0 = data.qpos[0]
    steps = int(seconds / TIMESTEP)
    for s in range(steps):
        _control(data, acts, g["freq"], s * TIMESTEP)
        mujoco.mj_step(model, data)
        if not np.isfinite(data.qpos).all():
            return -1.0
    return float(data.qpos[0] - x0)


def record(g: dict, seconds: float = SIM_SECONDS, fps: int = 30) -> dict:
    """Per-frame world transforms of every geom, for the Blender renderer."""
    model, data, acts = build(g)
    mujoco.mj_forward(model, data)
    for _ in range(int(0.5 / TIMESTEP)):
        mujoco.mj_step(model, data)
    geoms = []
    for gi in range(1, model.ngeom):                     # 0 is the floor
        geoms.append({"name": mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, gi),
                      "type": {int(mujoco.mjtGeom.mjGEOM_CAPSULE): "capsule",
                               int(mujoco.mjtGeom.mjGEOM_ELLIPSOID): "ellipsoid"}[int(model.geom_type[gi])],
                      "size": model.geom_size[gi].tolist()})
    frames = []
    every = int(round(1 / (fps * TIMESTEP)))
    steps = int(seconds / TIMESTEP)
    for s in range(steps + 1):
        if s % every == 0:
            frames.append([[*data.geom_xpos[gi].tolist(), *data.geom_xmat[gi].tolist()]
                           for gi in range(1, model.ngeom)])
        if s < steps:
            _control(data, acts, g["freq"], s * TIMESTEP)
            mujoco.mj_step(model, data)
    return {"fps": fps, "geoms": geoms, "frames": frames, "hue": g["hue"]}
