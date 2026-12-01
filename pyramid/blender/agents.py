"""Animated people for the GPU edition: every worker moves (real motion capture), nobody is a statue.

Thin wrapper over the engine: worldkit.agents (the library of bodies x roles x phases, cached in a .blend and
shown as collection instances; placement with the no-twins rule; pose placeholders -> agents) dressed by the
Old Kingdom costume plugin worldkit.kits.egypt_ok.costume (skin, heads, kilts with baked sway, hand tools).
This file holds only the pyramid's data: the roles table, the bodies, the pose map and the Mixamo clip path.

Bodies (v5): 13 MakeHuman (MPFB) men for the CMU motions (10 workers, 3 officials) and 6 for the rope crews,
varied in age (20-55), build, height, proportions and face, with eyes, eyebrows and lashes.

Kinds (CMU motion capture through worldkit.mocap, cmu_mb rig):
  walk walk2 heavy carry (jar on the head) carry_shoulder (sack on the right shoulder) talkA talkB point sweep
  pickup lift scoop dig mallet mallet2 cheer cheer2 cheer3 (both arms overhead) row push push2 pullheavy
  mason     kneeling on one knee, copper chisel (left hand) under a wooden mallet (right hand)
  pry       levering with a 2 m wooden pole whose tip rests ~1.4 m in front of the man ("lever" is an alias)
  scribe    painting with a reed brush (right) from a pot of red ochre (left), standing and bending; officials
  overseer  standing, gesturing and pointing, staff in the left hand; officials with wigs
Mixamo "Pulling A Rope" (retargeted by worldkit.agents, FBX from mixamo.LIB): rope haulers.

    import agents as A
    A.load_or_build()                                  # once per shot build
    A.person("walk", (x, y, 0), facing)                # walkers travel along `facing` for the whole shot
    A.person("mason", (x, y, 0), facing)               # faces the stone it works on
    A.hauler((x, y, 0), facing, parent=grp)            # one rope hauler
    A.install()                                        # P.person(...) poses -> animated agents
"""
import os

from worldkit import agents as AG

import mixamo as MX
import people as P

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "v5"                                           # cache file agents_v5.blend: bump when the data below changes
CACHE = os.environ.get("PYRAMID_AGENT_CACHE") or os.path.join(os.path.dirname(HERE), "gpu", "cache")
CMU_DIRS = [d for d in (os.environ.get("PYRAMID_CMU"), os.path.join(os.path.dirname(HERE), "assets", "cmu"),
                        os.path.expanduser("~/Documents/engineering-reels/assets/mocap/cmu"),
                        os.environ.get("WORLDKIT_CMU")) if d and os.path.isdir(d)]
FRAMES = 2300                                            # every agent loops over the whole 72 s reel (0-2160) and more
POOL = None                                              # max distinct agents per kind in a shot (None = all)
COSTUME = "worldkit.kits.egypt_ok.costume"               # imported only when the library is (re)built
MX_PULL = list(range(145, 230))                          # the Mixamo pull cycle (source frames)


def _w(clip, walker=False, bodies="workers", **kw):
    return dict(clip=clip, walker=walker, bodies=bodies, **kw)


# kind -> role (worldkit.agents roles table). Build order = this order (it fixes the random phases).
KINDS = {
    "walk": _w("07_01", True), "walk2": _w("08_01", True), "heavy": _w("17_08", True),
    "carry": _w("02_01", True, props=[dict(mesh="jar", mode="head")]),
    "carry_shoulder": _w(("aim", "07_01", "shoulder"), True, props=[dict(mesh="sack", mode="shoulder")]),
    "talkA": _w("18_08", bodies="all"), "talkB": _w("19_08", bodies="all"), "point": _w("13_27", bodies="all"),
    "sweep": _w("13_23"), "pickup": _w("80_08"), "lift": _w("26_10"), "scoop": _w("02_06"), "dig": _w("79_04"),
    "mallet": _w("79_01"), "mallet2": _w("80_71"), "cheer": _w("79_69"), "cheer2": _w("80_43"),
    "cheer3": _w(("trim", "13_27", 588, 685)), "row": _w("79_95"),
    "push": _w("81_06"), "push2": _w("81_05"), "pullheavy": _w("81_07"),
    # new story roles
    "mason": _w(("layer", "23_03", 90, ("trim", "62_10", 40, 480), ["LowerBack"]), grip=("Right", "Left"),
                props=[dict(mesh="chisel", mode="work", hand="Left"), dict(mesh="mallet", mode="strike", hand="Right")]),
    "pry": _w(("trim", "62_02", 50, 225), grip=("Right",), props=[dict(mesh="lever", mode="lever", hand="Right", key="pry")]),
    "scribe": _w(("trim", "80_69", 290, 680), bodies="scribes", grip=("Right", "Left"), grip_amount=0.8,
                 props=[dict(mesh="brush", mode="pen", hand="Right"), dict(mesh="pot", mode="upright", hand="Left")]),
    "overseer": _w(("trim", "80_14", 30, 400), bodies="overseers", grip=("Left",),
                   props=[dict(mesh="staff", mode="staff", hand="Left")]),
}
ROLES = dict(KINDS, haul=dict(fbx=os.path.join(MX.LIB, "Pulling A Rope.fbx"), frames=MX_PULL, phases=4, yaw=0.0,
                              speed=(0.95, 1.05), offsets=(17, 21, 5)))
ALIASES = {"lever": "pry"}
PROPS = {k: tuple(p["mesh"] for p in r["props"]) for k, r in KINDS.items() if r.get("props")}
N_PHASES, N_HAULER_PHASES = 3, 4

# (age, muscle, weight, height, proportions, african share, head, tone, eyebrow)   MPFB age: 0.5 = 25 y, 0.7 = 51 y
WORKERS = [(0.46, 0.85, 0.40, 0.45, 0.70, 0.60, "crop", 0, 3), (0.55, 0.70, 0.55, 0.30, 0.55, 0.45, "shaved", 1, 5),
           (0.42, 0.90, 0.35, 0.60, 0.80, 0.55, "cloth", 2, 1), (0.62, 0.60, 0.60, 0.40, 0.50, 0.65, "crop", 3, 7),
           (0.50, 0.95, 0.45, 0.55, 0.75, 0.40, "shaved", 4, 9), (0.44, 0.65, 0.30, 0.70, 0.65, 0.50, "cloth", 5, 2),
           (0.68, 0.55, 0.50, 0.35, 0.45, 0.55, "crop", 6, 10), (0.48, 0.80, 0.50, 0.25, 0.60, 0.70, "shaved", 7, 4),
           (0.53, 0.75, 0.38, 0.50, 0.85, 0.45, "cloth", 8, 6), (0.40, 0.70, 0.42, 0.65, 0.70, 0.60, "crop", 9, 8)]
OFFICIALS = [(0.66, 0.45, 0.65, 0.45, 0.55, 0.50, "wig", 0, 11), (0.74, 0.40, 0.72, 0.35, 0.50, 0.55, "wig", 3, 12),
             (0.60, 0.50, 0.55, 0.60, 0.60, 0.45, "wig", 8, 6)]
HAULERS = [WORKERS[i] for i in (0, 1, 2, 4, 5, 7)]
GROUPS = {"workers": list(range(10)), "all": list(range(13)), "scribes": [10, 11, 12, 0, 3, 9],
          "overseers": [10, 11, 12, 6, 3]}

LIB = AG.LIB                                             # kind -> [collection], "haul" -> [collection]
STATS = AG.STATS


def log(*a):
    AG.log(*a)


def _spec(t):
    """Body tuple -> worldkit.agents body spec (+ the costume's head style and tone index)."""
    age, muscle, weight, height, prop, af, head, tone, brow = t
    return dict(age=age, muscle=muscle, weight=weight, height=height, proportions=prop,
                race={"asian": 0.1, "caucasian": 0.9 - af, "african": af}, head=head, tone=tone, brow=brow)


def load_or_build():
    """Append the cached agent library, or build it (first shot) and cache it for the next shots."""
    return AG.load_or_build(ROLES, [_spec(s) for s in WORKERS + OFFICIALS], costume=COSTUME, cache=CACHE,
                            version=VERSION, frames=FRAMES, aliases=ALIASES, groups=GROUPS,
                            rope_bodies=[_spec(s) for s in HAULERS], clips=CMU_DIRS,
                            mocap_cache=os.environ.get("WORLDKIT_MOCAP_CACHE", os.path.join(CACHE, "mocap")),
                            seed=2560, body_seed=900, rope_seed=330, fps=30)


def person(kind, loc, facing, seed=0, scale=1.0, parent=None, frames=(0, FRAMES)):
    """An animated person of `kind` (see KINDS), facing like people.person (0 = +Y). Walkers move forward."""
    return AG.person(kind, loc, facing, seed=seed, scale=scale, parent=parent, frames=frames, pool=POOL)


def hauler(loc, facing, seed=0, scale=1.0, parent=None):
    """A rope hauler (Mixamo pull cycle) facing the pulling direction."""
    return AG.person("haul", loc, facing, seed=seed, scale=scale, parent=parent, pool=POOL)


# people.person poses -> agent kinds ("pour" keeps the static template: its hand feeds the water stream)
POSE_KINDS = {"walk": ("walk", "walk2", "heavy"), "carry_head": ("carry",), "point": ("point",),
              "stand": ("talkA", "talkB", "point", "sweep", "pickup", "dig"),
              "lever": ("row", "row", "push"),        # only boat crews use "lever": they row
              "cheer": ("cheer", "cheer2", "cheer3"), "haul": ("haul",), "haul2": ("haul",),
              "mason": ("mason",), "pry": ("pry",), "scribe": ("scribe",), "overseer": ("overseer",),
              "carry_shoulder": ("carry_shoulder",)}
HAND = {"wristL": (0.12, 0.38, 0.95), "wristR": (-0.12, 0.38, 0.95)}    # a hauler's hands, agent space (+Y forward)


def install(frames=(0, FRAMES)):
    """Route people.person() through the agents for every pose they cover, and give agents approximate
    joints (people.joint) so rope crews can hang their ropes from the haulers' hands."""
    AG.install(P, POSE_KINDS, frames=frames, joints=HAND, pool=POOL)
