"""Animated people for the GPU edition: every worker moves (real motion capture), nobody is a statue.

Thin wrapper over the engine: worldkit.agents (the library of bodies x roles x phases, cached in a .blend and
shown as collection instances; placement with the no-twins rule; pose placeholders -> agents) dressed by the
Old Kingdom costume plugin worldkit.kits.egypt_ok.costume (skin, heads, kilts with baked sway, hand tools).
This file holds only the pyramid's data: the roles table, the bodies, the pose map and the Mixamo clip path.

Bodies (v5): 13 MakeHuman (MPFB) men for the CMU motions (10 workers, 3 officials) and 9 (v8) for the rope crews,
varied in age (20-55), build, height, proportions and face, with eyes, eyebrows and lashes.

Kinds (CMU motion capture through worldkit.mocap, cmu_mb rig):
  walk walk2 heavy carry (jar on the head) carry_shoulder (sack on the right shoulder) talkA talkB point sweep
  pickup lift scoop dig mallet mallet2 cheer cheer2 cheer3 (both arms overhead) row push push2 pullheavy
  mason     kneeling on one knee, copper chisel (left hand) under a wooden mallet (right hand)
  pry       levering with a 2 m wooden pole whose tip rests ~1.4 m in front of the man ("lever" is an alias)
  scribe    painting with a reed brush (right) from a pot of red ochre (left), standing and bending; officials
  overseer  standing, gesturing and pointing, staff in the left hand; officials with wigs
  haul_walk sledge haulers walking backward, rope held low in both hands (CMU 81_08 drag heavy object): the moving
            crews (mocap_crew, crew with a speed), matched to the sledge speed so their feet stay planted
  stroll    slow walk (CMU 132_45, 0.42 m/s): people walking beside a sledge
  carry_w bake child_walk child_carry elder_sit elder_walk   the workers' town: women (jar on the head, baking),
            children (walking, basket on the head), elders (sitting, walking with a staff)
Mixamo "Pulling A Rope" (retargeted by worldkit.agents, FBX from mixamo.LIB): rope haulers on still sledges.
Mixamo hero clips (v6): roles with `mixamo` search terms play the matching FBX from mixamo.LIB when the user has
downloaded it (else their CMU clip): scribe, mason, pry, cheer, carry_shoulder; "heavy rope pull" -> haul.
Cast (v6): CAST["gang_leader"], one fixed body with a headcloth, the same man in Q, A, D and G.
Look variants (v6): talkA talkB point overseer cheer cheer2 turn their heads (person(look_at=...)).
Captures (v6): roles play the user's recorded motions as soon as they are in the asset library (motion/haul_lead,
paint_mark, pry_lead, cheer_lead; aliases hero_haul, hero_paint, hero_pry, hero_cheer), and the gang leader's face
plays face/gang_leader_lines; until then CMU / Mixamo.
v8 (preview audit F1): kilts hang from the belt (costume HANG) in unbleached linen of three lengths, matte skin,
no look-alike neighbours (head silhouette + tone class), working roles play their clip's calm span (no waving),
crews spaced by AG.crew_spacing and standing on `ground`, thicker sagging ropes, 9 rope bodies.

    import agents as A
    A.load_or_build()                                  # once per shot build
    A.person("walk", (x, y, 0), facing)                # walkers travel along `facing` for the whole shot
    A.person("mason", (x, y, 0), facing)               # faces the stone it works on
    A.hauler((x, y, 0), facing, parent=grp)            # one rope hauler
    A.person("scribe", loc, facing, cast="gang_leader", look_at=(x, y, z))
    A.install()                                        # P.person(...) poses -> animated agents
    pts += A.rope_points(hauler, along=d); rope = kit.rope(...); A.hook_rope(rope)   # rope in both hands
"""
import os

from worldkit import agents as AG
from worldkit.kits.egypt_ok import costume_family as FAM

import mixamo as MX
import people as P

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "v10"                                           # cache file agents_v10.blend: bump when the data below changes
CACHE = os.environ.get("PYRAMID_AGENT_CACHE") or os.path.join(os.path.dirname(HERE), "gpu", "cache")
CMU_DIRS = [d for d in (os.environ.get("PYRAMID_CMU"), os.path.join(os.path.dirname(HERE), "assets", "cmu"),
                        os.path.expanduser("~/Documents/engineering-reels/assets/mocap/cmu"),
                        os.environ.get("WORLDKIT_CMU")) if d and os.path.isdir(d)]
FRAMES = 2300                                            # every agent loops over the whole 72 s reel (0-2160) and more
POOL = None                                              # max distinct agents per kind in a shot (None = all)
COSTUME = "worldkit.kits.egypt_ok.costume_family"        # men: the base costume; women, children, elders: theirs
PRY_MIXAMO = ("pry", "pulling lever", "lever")                                          # ("pry", "pulling lever", "lever"): see the v6 report
MX_PULL = list(range(145, 230))                          # the Mixamo pull cycle (source frames)
LOOK = (-50, -25, 25, 50)                                # head-turn variants (degrees, + = to his left)
ROPE_R = 0.022                                           # hauling rope radius (m): ~4.5 cm halfa / papyrus rope


def _w(clip, walker=False, bodies="workers", **kw):
    return dict(clip=clip, walker=walker, bodies=bodies, **kw)


# kind -> role (worldkit.agents roles table). Build order = this order (it fixes the random phases).
KINDS = {
    "walk": _w("07_01", True), "walk2": _w("08_01", True), "heavy": _w("17_08", True),
    "carry": _w("02_01", True, props=[dict(mesh="jar", mode="head")]),
    "carry_shoulder": _w(("aim", "07_01", "shoulder"), True, props=[dict(mesh="sack", mode="shoulder")],
                         mixamo=("carrying shoulder", "shoulder carry", "carry sack")),
    "talkA": _w("18_08", bodies="all", look=LOOK), "talkB": _w("19_08", bodies="all", look=LOOK),
    "point": _w("13_27", bodies="all", look=LOOK),           # v7: the engine plays its calm span (13_27 also waves)
    "sweep": _w("13_23"), "pickup": _w("80_08"), "lift": _w("26_10"), "scoop": _w("02_06"), "dig": _w("79_04"),
    "mallet": _w("79_01", overhead=True), "mallet2": _w("80_71", overhead=True),     # two-handed maul swings
    "cheer": _w("79_69", look=LOOK, gesture=True, mixamo=("cheering", "victory", "cheer"), capture=("cheer_lead",)), "cheer2": _w("80_43", look=LOOK, gesture=True),
    "cheer3": _w(("trim", "13_27", 588, 685), gesture=True),
    # v8: rowers kneel on the deck (legs of the kneeling mason, 23_03 @ 90) and pull with the torso and arms of
    # 79_95, all in stroke (one phase, no speed jitter); a downloaded Mixamo rowing clip replaces it
    "row": _w(("layer", "23_03", 90, "79_95", ["LowerBack"]), mixamo=("seated rowing", "rowing"), phases=1,
              offsets=(0, 0, 0), speed=(1.0, 1.0)),
    "push": _w("81_06"), "push2": _w("81_05"), "pullheavy": _w("81_07"),
    # new story roles
    "haul_walk": _w("81_08", True, phases=4, capture=("haul_lead",)), "stroll": _w("132_45", True),
    "mason": _w(("layer", "23_03", 90, ("trim", "62_10", 40, 480), ["LowerBack"]), grip=("Right", "Left"),
                mixamo=("hammering kneeling", "kneeling hammering", "hammering", "hammer"),
                props=[dict(mesh="chisel", mode="work", hand="Left"), dict(mesh="mallet", mode="strike", hand="Right")]),
    "pry": _w(("trim", "62_02", 50, 225), grip=("Right",), props=[dict(mesh="lever", mode="lever", hand="Right", key="pry")],
              mixamo=PRY_MIXAMO, capture=("pry_lead",)),
    "scribe": _w(("trim", "80_69", 290, 680), bodies="scribes", grip=("Right", "Left"), grip_amount=0.8,
                 mixamo=("painting wall", "writing wall", "painting", "writing"), capture=("paint_mark",),
                 props=[dict(mesh="brush", mode="pen", hand="Right"), dict(mesh="pot", mode="upright", hand="Left")]),
    "overseer": _w(("trim", "80_14", 30, 400), bodies="overseers", grip=("Left",), look=LOOK,
                   props=[dict(mesh="staff", mode="staff", hand="Left")]),
    # the workers' town (Heit el-Ghurab): women, children, elders (costume_family)
    "carry_w": _w("02_01", True, bodies="women", props=[dict(mesh="jar", mode="head")]),
    "bake": _w(("layer", "23_03", 90, "13_23", ["LowerBack"]), bodies="women"),
    "child_walk": _w("08_01", True, bodies="children"),
    "child_carry": _w("02_01", True, bodies="children", props=[dict(mesh="basket", mode="head")]),
    "elder_sit": _w("13_04", bodies="elders"),
    "elder_walk": _w("07_04", True, bodies="elders", speed=(0.85, 0.95), grip=("Left",),   # 16_15 slid 21 cm/step
                     props=[dict(mesh="staff", mode="staff", hand="Left")]),
}
# rope haulers on still sledges: a downloaded "heavy rope pull" clip, else Mixamo "Pulling A Rope" (its pull cycle)
_HEAVY = AG.find_fbx([MX.LIB], ("heavy rope pull", "rope pull heavy"))
ROLES = dict(KINDS, haul=dict(fbx=_HEAVY or os.path.join(MX.LIB, "Pulling A Rope.fbx"), frames=None if _HEAVY else MX_PULL,
                              phases=4, yaw=0.0, speed=(0.95, 1.05), offsets=(17, 21, 5)))
ALIASES = {"lever": "pry", "hero_haul": "haul_walk", "hero_paint": "scribe", "hero_pry": "pry", "hero_cheer": "cheer"}
# the same man across shots: a fixed body (a worker with a linen headcloth) and every role he plays
CAST = {"gang_leader": dict(body=2, head="cloth", face="gang_leader_lines",     # face: played once it is recorded
                           roles=("scribe", "stroll", "walk", "overseer", "point", "cheer", "talkA"))}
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
HAULERS = [WORKERS[i] for i in (0, 1, 3, 4, 5, 6, 7, 8, 9)]    # v8: 9 rope bodies (a 12-man crew needs them); not the gang leader's
# bodies 13-22: women, children, elders of the workers' town (dict specs from costume_family)
FAMILY = (FAM.bodies("woman", 4, seed=1) + FAM.bodies("child", 3, seed=2) + FAM.bodies("elder_man", 2, seed=3)
          + FAM.bodies("elder_woman", 1, seed=4))
GROUPS = {"workers": list(range(10)), "all": list(range(13)), "scribes": [10, 11, 12, 0, 3, 9],
          "overseers": [10, 11, 12, 6, 3], "women": [13, 14, 15, 16, 22], "children": [17, 18, 19],
          "elders": [20, 21, 22]}

LIB = AG.LIB                                             # kind -> [collection], "haul" -> [collection]
LOOKS = AG.LOOKS                                         # kind -> head-turn variants
STATS = AG.STATS
hook_rope, grips, slide_stats, free = AG.hook_rope, AG.grips, AG.slide_stats, AG.free
footprints, free_spot = AG.footprints, AG.free_spot
crowd_field, rope_team = AG.crowd_field, AG.rope_team


def rope_points(p, along=None):
    """Where person `p` holds a rope: both hands of an agent (hooked by hook_rope), or the middle of a static
    pose's wrists (Eevee builds without agents)."""
    if getattr(p, "instance_collection", None) is not None:
        return AG.rope_points(p, along=along)
    return [(P.joint(p, "wristL") + P.joint(p, "wristR")) / 2]


def log(*a):
    AG.log(*a)


def _spec(t):
    """Body tuple -> worldkit.agents body spec (+ the costume's head style and tone index)."""
    age, muscle, weight, height, prop, af, head, tone, brow = t
    return dict(age=age, muscle=muscle, weight=weight, height=height, proportions=prop,
                race={"asian": 0.1, "caucasian": 0.9 - af, "african": af}, head=head, tone=tone, brow=brow)


def load_or_build():
    """Append the cached agent library, or build it (first shot) and cache it for the next shots."""
    return AG.load_or_build(ROLES, [_spec(s) for s in WORKERS + OFFICIALS] + FAMILY, costume=COSTUME, cache=CACHE,
                            version=VERSION, frames=FRAMES, aliases=ALIASES, groups=GROUPS,
                            rope_bodies=[_spec(s) for s in HAULERS], clips=CMU_DIRS, cast=CAST, mixamo=[MX.LIB],
                            mocap_cache=os.environ.get("WORLDKIT_MOCAP_CACHE", os.path.join(CACHE, "mocap")),
                            seed=2560, body_seed=900, rope_seed=330, fps=30)


def person(kind, loc, facing, seed=0, scale=1.0, parent=None, frames=(0, FRAMES), **kw):
    """An animated person of `kind` (see KINDS), facing like people.person (0 = +Y). Walkers move forward.
    kw: cast=, body=, head=, look_at=, speed=, travel= (worldkit.agents.person)."""
    return AG.person(kind, loc, facing, seed=seed, scale=scale, parent=parent, frames=frames, pool=POOL, **kw)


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
HAND = {}                                                # v6: wrists are each agent's measured grips (agents.grips)


def install(frames=(0, FRAMES)):
    """Route people.person() through the agents for every pose they cover, and give agents approximate
    joints (people.joint) so rope crews can hang their ropes from the haulers' hands."""
    AG.install(P, POSE_KINDS, frames=frames, joints=HAND, pool=POOL)


def mocap_crew(name, grp, sl, front, d, side, facing, n, rnd, spacing, sledge_loc, t0, t1, speed, ground=None):
    """Drop-in for build_reel_v2._mocap_crew (same arguments and return): the hero crews as library agents
    (v5+ bodies, kilts) walking backward with the sledge at its speed (feet planted), each rope running through
    both hands of every hauler and hooked to them. v7: spaced by AG.crew_spacing, standing on `ground` (callable or
    objects) when given, ropes sagging between haulers (AG.sag), ROPE_R thick."""
    import kit
    from mathutils import Vector
    from build_reel_v2 import obj_key
    spacing = max(spacing, AG.crew_spacing("haul_walk"))      # v7: never closer than their leaning bodies allow
    for s in (-1, 1):
        pts = [front + side * 0.3 * s]
        for i in range(n):
            base = front + d * (1.5 + i * spacing) + side * (0.6 * s + rnd.uniform(-0.07, 0.07))
            # braced on the rope ("pullheavy", same body) while the sledge stands still, not walking in place
            h = person("haul_walk", (base.x, base.y, AG.crew_z(ground, sledge_loc, base)), facing + rnd.uniform(-0.03, 0.03),
                       seed=rnd.randrange(10 ** 6),
                       scale=rnd.uniform(0.96, 1.04), parent=grp, speed=speed or None, travel=False,
                       **(dict(frames=(int(round(t0 * AG.CONFIG.get("fps", 30))), int(round(t1 * AG.CONFIG.get("fps", 30)))),
                               idle="pullheavy") if speed else {}))
            pts += rope_points(h, along=d)
        tail = pts[-1] + d * 1.2
        pts += [tail + Vector((0, 0, -0.6)), Vector((tail.x, tail.y, 0.03)) + d * 0.8]
        rope = kit.rope(f"{name}_rope{s}", [tuple(p) for p in AG.sag(pts)], radius=ROPE_R)
        rope.parent = grp
        hook_rope(rope)
    grp.location = sledge_loc
    if speed:
        obj_key(grp, "location", Vector(sledge_loc), t0)
        obj_key(grp, "location", Vector(sledge_loc) + d * speed * (t1 - t0), t1)
    return grp, front, d, side, facing
