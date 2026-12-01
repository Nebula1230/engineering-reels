"""Animated people for the GPU edition: every worker moves (real motion capture), nobody is a statue.

A library of *agents* (distinct bodies x motions x time offsets) is built once, cached in a .blend, and shown
through collection instances: Cycles shares one deformed mesh per agent, so a crowd of hundreds costs about as
much as the library.

Bodies (v5): 13 MakeHuman (MPFB) men for the CMU motions (10 workers, 3 officials) and 6 for the rope crews,
varied in age (20-55), build, height, proportions and face (nose, chin, mouth, cheek, brow and head-shape
targets), with eyes, eyebrows and lashes.
  - Skin: MakeHuman's photographic dark-skin textures (young / middle-aged / old) recoloured into an Egyptian
    palette, with subsurface scattering, pores, sweat sheen (chest, back, shoulders, forehead) and dust on the legs
    and feet. Tone, sweat and dust also vary per *instance* (Object Info random), so two instances of one body
    never look identical.
  - Heads: shaved (stubble), cropped hair, a linen headcloth with a back flap, or a short round wig (officials);
    geometry fitted to each head and skinned to it.
  - Kilts: wrapped linen with an overlapping pleated front panel, a rolled belt and a knot with hanging ties. The
    kilt hangs from 16 skirt bones whose sway and leg collisions are simulated once per motion and keyed into the
    action (engine: worldkit.mocap.bake_skirt): the cloth moves at no render cost.

Kinds (CMU motion capture through worldkit.mocap, cmu_mb rig):
  walk walk2 heavy carry (jar on the head) carry_shoulder (sack on the right shoulder) talkA talkB point sweep
  pickup lift scoop dig mallet mallet2 cheer cheer2 cheer3 (both arms overhead) row push push2 pullheavy
  mason     kneeling on one knee, copper chisel (left hand) under a wooden mallet (right hand)
  pry       levering with a 2 m wooden pole whose tip rests ~1.4 m in front of the man ("lever" is an alias)
  scribe    painting with a reed brush (right) from a pot of red ochre (left), standing and bending; officials
  overseer  standing, gesturing and pointing, staff in the left hand; officials with wigs
Mixamo "Pulling A Rope" (mixamo.py retarget, mixamo rig): rope haulers.

    import agents as A
    A.load_or_build()                                  # once per shot build
    A.person("walk", (x, y, 0), facing)                # walkers travel along `facing` for the whole shot
    A.person("mason", (x, y, 0), facing)               # faces the stone it works on
    A.hauler((x, y, 0), facing, parent=grp)            # one rope hauler
    A.install()                                        # P.person(...) poses -> animated agents
"""
import math
import os
import random
import time

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector, kdtree

import mixamo as MX
import people as P

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "v5"
CACHE = os.environ.get("PYRAMID_AGENT_CACHE") or os.path.join(os.path.dirname(HERE), "gpu", "cache")
CMU_DIRS = [d for d in (os.environ.get("PYRAMID_CMU"), os.path.join(os.path.dirname(HERE), "assets", "cmu"),
                        os.path.expanduser("~/Documents/engineering-reels/assets/mocap/cmu"),
                        os.environ.get("WORLDKIT_CMU")) if d and os.path.isdir(d)]
FRAMES = 2300                                            # every agent loops over the whole 72 s reel (0-2160) and more
N_SKIRT = 16                                             # skirt bones around the kilt
POOL = None                                              # max distinct agents per kind in a shot (None = all)

# kind: (motion recipe, walker?, body group). Recipes: a CMU id, or ("trim", id, a, b), ("kneel+", ...), ...
KINDS = {
    "walk": ("07_01", True, "workers"), "walk2": ("08_01", True, "workers"), "heavy": ("17_08", True, "workers"),
    "carry": ("02_01", True, "workers"), "carry_shoulder": (("shoulder", "07_01"), True, "workers"),
    "talkA": ("18_08", False, "all"), "talkB": ("19_08", False, "all"), "point": ("13_27", False, "all"),
    "sweep": ("13_23", False, "workers"), "pickup": ("80_08", False, "workers"), "lift": ("26_10", False, "workers"),
    "scoop": ("02_06", False, "workers"), "dig": ("79_04", False, "workers"), "mallet": ("79_01", False, "workers"),
    "mallet2": ("80_71", False, "workers"), "cheer": ("79_69", False, "workers"), "cheer2": ("80_43", False, "workers"),
    "cheer3": (("trim", "13_27", 588, 685), False, "workers"), "row": ("79_95", False, "workers"),
    "push": ("81_06", False, "workers"), "push2": ("81_05", False, "workers"), "pullheavy": ("81_07", False, "workers"),
    # new story roles
    "mason": (("kneel", "23_03", 90, "62_10", 40, 480), False, "workers"),
    "pry": (("trim", "62_02", 50, 225), False, "workers"),
    "scribe": (("trim", "80_69", 290, 680), False, "scribes"),
    "overseer": (("trim", "80_14", 30, 400), False, "overseers"),
}
ALIASES = {"lever": "pry"}
PROPS = {"mason": ("mallet", "chisel"), "pry": ("lever",), "scribe": ("brush", "pot"), "overseer": ("staff",),
         "carry_shoulder": ("sack",), "carry": ("jar",)}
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
# Egyptian skin tones (linear RGB): light olive-brown to deep red-brown
TONES = [(0.36, 0.21, 0.12), (0.30, 0.17, 0.095), (0.42, 0.26, 0.15), (0.25, 0.14, 0.08), (0.33, 0.19, 0.11),
         (0.28, 0.155, 0.085), (0.39, 0.23, 0.13), (0.22, 0.12, 0.07), (0.35, 0.20, 0.10), (0.31, 0.18, 0.12)]
FACE = [("nose-scale-horiz-incr", "nose-scale-horiz-decr"), ("nose-hump-incr", "nose-hump-decr"),
        ("nose-point-width-incr", "nose-point-width-decr"), ("nose-flaring-incr", "nose-flaring-decr"),
        ("nose-scale-vert-incr", "nose-scale-vert-decr"), ("chin-prominent-incr", "chin-prominent-decr"),
        ("chin-width-incr", "chin-width-decr"), ("mouth-scale-horiz-incr", "mouth-scale-horiz-decr"),
        ("mouth-lowerlip-volume-incr", "mouth-lowerlip-volume-decr"), ("mouth-upperlip-volume-incr", "mouth-upperlip-volume-decr"),
        ("forehead-scale-vert-incr", "forehead-scale-vert-decr"), ("head-fat-incr", "head-fat-decr"),
        ("head-scale-horiz-incr", "head-scale-horiz-decr"), ("eyebrows-trans-down", "eyebrows-trans-up"),
        (("l-cheek-bones-incr", "r-cheek-bones-incr"), ("l-cheek-bones-decr", "r-cheek-bones-decr")),
        (("l-ear-scale-incr", "r-ear-scale-incr"), ("l-ear-scale-decr", "r-ear-scale-decr"))]
HEAD_SHAPES = ("head-oval", "head-round", "head-square", "head-rectangular", "head-triangular", "head-diamond")
SKIN_TEX = ((0.5, "young_darkskinned_male_diffuse.png"), (0.64, "middleage_darkskinned_male_diffuse.png"),
            (9.0, "old_darkskinned_male_diffuse.png"))
DUST = (0.40, 0.31, 0.21)

LIB = {}                                                 # kind -> [collection], "haul" -> [collection]
_RND = random.Random(2560)


def log(*a):
    print("AGENTS", *a, flush=True)


def _mpfb():
    from bl_ext.user_default.mpfb.services.assetservice import AssetService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService
    return AssetService, TargetService


# ---------------------------------------------------------------- node helpers
def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def _n(nt, kind, **props):
    nd = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(nd, k, v)
    return nd


def _sock(node, name, kind=None, out=False):
    socks = node.outputs if out else node.inputs
    for s in socks:
        if s.name == name and (kind is None or s.type == kind) and s.enabled:
            return s
    for s in socks:
        if s.name == name and (kind is None or s.type == kind):
            return s
    raise KeyError(name)


def _mix(nt, a, b, fac, blend="MIX"):
    """Colour mix node: inputs may be sockets or constants. Returns the result socket."""
    nd = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for sock, val in ((_sock(nd, "Factor", "VALUE"), fac), (_sock(nd, "A", "RGBA"), a), (_sock(nd, "B", "RGBA"), b)):
        if isinstance(val, bpy.types.NodeSocket):
            nt.links.new(val, sock)
        else:
            sock.default_value = val if not isinstance(val, tuple) or len(val) == 4 else (*val, 1.0)
    return _sock(nd, "Result", "RGBA", out=True)


def _math(nt, op, a, b=None, c=None, clamp=False):
    nd = _n(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, nd.inputs[i])
        else:
            nd.inputs[i].default_value = v
    return nd.outputs[0]


def _attr(nt, name):
    return _n(nt, "ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name).outputs["Fac"]


def _instance_random(nt):
    """Three independent per-instance random numbers (Object Info random is unique per collection instance)."""
    oi = _n(nt, "ShaderNodeObjectInfo")
    wn = _n(nt, "ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    nt.links.new(oi.outputs["Random"], wn.inputs["W"])
    sep = _n(nt, "ShaderNodeSeparateColor")
    nt.links.new(wn.outputs["Color"], sep.inputs["Color"])
    return sep.outputs["Red"], sep.outputs["Green"], sep.outputs["Blue"]


def _uv(nt, scale=(1, 1, 1)):
    tc = _n(nt, "ShaderNodeTexCoord")
    if scale == (1, 1, 1):
        return tc.outputs["UV"]
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _bump(nt, height, strength, distance, normal=None):
    bp = _n(nt, "ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = distance
    nt.links.new(height, bp.inputs["Height"])
    if normal is not None:
        nt.links.new(normal, bp.inputs["Normal"])
    return bp.outputs["Normal"]


# ---------------------------------------------------------------- materials
_TEX_V = {}


def _skin_texture(age):
    AS, _ = _mpfb()
    fn = next(f for a, f in SKIN_TEX if age <= a)
    path = AS.find_asset_absolute_path(fn, "skins")
    if not path:                                         # MakeHuman skins01 pack missing: procedural skin only
        log(f"skin texture {fn} not found (MPFB skins pack missing): flat tone")
        return None
    img = bpy.data.images.load(path, check_existing=True)
    if img.name not in _TEX_V:                           # mean HSV value of the skin area (linear), to calibrate tones
        import numpy as np
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)[::7]
        px = px[px[:, 3] > 0.5][:, :3]
        lin = np.where(px <= 0.04045, px / 12.92, ((px + 0.055) / 1.055) ** 2.4)
        _TEX_V[img.name] = float(lin.max(axis=1).mean())
    return img


def skin_material(key, age, tone, stubble):
    """Photographic MakeHuman skin recoloured to `tone`, with SSS, pores, sweat, dust and (shaved heads) stubble."""
    name = f"skin5_{key}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    img = _skin_texture(age)
    m, nt, b = _new_mat(name)
    uv = _uv(nt)
    r_tone, r_dust, r_sweat = _instance_random(nt)
    if img is not None:
        tex = _n(nt, "ShaderNodeTexImage", image=img)
        nt.links.new(uv, tex.inputs["Vector"])
        col = _mix(nt, tex.outputs["Color"], tuple(tone), 1.0, "COLOR")    # texture detail, our hue and saturation
        k = max(tone) / max(_TEX_V[img.name], 1e-3)
    else:
        col, k = _mix(nt, tuple(tone), tuple(tone), 0.0), 1.0
    vm = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(col, vm.inputs[0])
    nt.links.new(_math(nt, "MULTIPLY_ADD", r_tone, 0.26 * k, 0.87 * k), vm.inputs["Scale"])   # +-13 % per instance
    hs = _n(nt, "ShaderNodeHueSaturation")
    nt.links.new(vm.outputs[0], hs.inputs["Color"])
    nt.links.new(_math(nt, "MULTIPLY_ADD", r_sweat, 0.024, 0.488), hs.inputs["Hue"])
    nt.links.new(_math(nt, "MULTIPLY_ADD", r_dust, 0.18, 0.91), hs.inputs["Saturation"])
    base = hs.outputs["Color"]
    if stubble:                                                          # shaved scalp: dark stubble
        base = _mix(nt, base, (0.03, 0.024, 0.02), _math(nt, "MULTIPLY", _attr(nt, "ag_scalp"), 0.55))
    # dust: legs and feet (and hands), patchy, amount per instance
    nz = _n(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 18.0
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(uv, nz.inputs["Vector"])
    lvl = _math(nt, "MULTIPLY", _attr(nt, "ag_dust"), _math(nt, "MULTIPLY_ADD", r_dust, 0.8, 0.2))
    mr = _n(nt, "ShaderNodeMapRange", clamp=True)
    nt.links.new(_math(nt, "SUBTRACT", _math(nt, "MULTIPLY", lvl, 1.7), _math(nt, "MULTIPLY", nz.outputs["Fac"], 0.7)), mr.inputs["Value"])
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = -0.35, 0.6
    dust = mr.outputs["Result"]
    base = _mix(nt, base, DUST, _math(nt, "MULTIPLY", dust, 0.75))
    nt.links.new(base, b.inputs["Base Color"])
    # sweat: a clear coat with droplets on chest, back, shoulders, forehead
    sweat = _math(nt, "MULTIPLY", _attr(nt, "ag_sweat"), _math(nt, "MULTIPLY_ADD", r_sweat, 0.85, 0.15))
    rough = _math(nt, "ADD", _math(nt, "MULTIPLY", sweat, -0.16), _math(nt, "MULTIPLY_ADD", dust, 0.38, 0.47))
    nt.links.new(rough, b.inputs["Roughness"])
    nt.links.new(_math(nt, "MULTIPLY", sweat, 0.55), b.inputs["Coat Weight"])
    b.inputs["Coat Roughness"].default_value = 0.12
    b.inputs["Subsurface Weight"].default_value = 0.3
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.42, 0.24)
    b.inputs["Subsurface Scale"].default_value = 0.009
    b.inputs["Specular IOR Level"].default_value = 0.5
    # pores (pits) + fine grain, in UV space so the pattern stays on the skin when it deforms
    vo = _n(nt, "ShaderNodeTexVoronoi", feature="F1")
    vo.inputs["Scale"].default_value = 1400.0
    nt.links.new(uv, vo.inputs["Vector"])
    gr = _n(nt, "ShaderNodeTexNoise")
    gr.inputs["Scale"].default_value = 700.0
    nt.links.new(uv, gr.inputs["Vector"])
    h = _math(nt, "ADD", _math(nt, "POWER", vo.outputs["Distance"], 0.5), _math(nt, "MULTIPLY", gr.outputs["Fac"], 0.5))
    if stubble:
        h = _math(nt, "ADD", h, _math(nt, "MULTIPLY", _attr(nt, "ag_scalp"), _math(nt, "MULTIPLY", gr.outputs["Fac"], 1.5)))
    nrm = _bump(nt, h, 0.14, 0.0005)
    nt.links.new(nrm, b.inputs["Normal"])
    drop = _n(nt, "ShaderNodeTexVoronoi", feature="F1")
    drop.inputs["Scale"].default_value = 260.0
    nt.links.new(uv, drop.inputs["Vector"])
    dh = _math(nt, "LESS_THAN", drop.outputs["Distance"], 0.18)
    nt.links.new(_bump(nt, dh, 0.35, 0.0008, nrm), b.inputs["Coat Normal"])
    return m


def linen_material(i, belt=False):
    """Linen: weave in UV space, vertical creases, dirt toward the hem ("hem" attribute), tint per instance."""
    name = f"linen5_{i}{'_belt' if belt else ''}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    rgb = P.LINEN[i % len(P.LINEN)]
    if belt:
        rgb = tuple(c * 0.86 for c in rgb)
    m, nt, b = _new_mat(name)
    r_tint, r_dirt, _ = _instance_random(nt)
    uv = _uv(nt)
    base = _mix(nt, tuple(rgb), (rgb[0] * 0.93, rgb[1] * 0.9, rgb[2] * 0.84), r_tint)   # warm / cool, per instance
    hem = _attr(nt, "ag_hem")
    nz = _n(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    nz.inputs["Detail"].default_value = 5.0
    nt.links.new(uv, nz.inputs["Vector"])
    dirt = _math(nt, "MULTIPLY", _math(nt, "POWER", hem, 2.2), _math(nt, "MULTIPLY_ADD", r_dirt, 0.7, 0.2))
    dirt = _math(nt, "MULTIPLY", dirt, _math(nt, "MULTIPLY_ADD", nz.outputs["Fac"], 1.2, 0.4), clamp=True)
    base = _mix(nt, base, DUST, dirt)
    stain = _math(nt, "MULTIPLY", _math(nt, "POWER", _math(nt, "SUBTRACT", 1.0, hem, clamp=True), 8.0), 0.18)
    base = _mix(nt, base, (rgb[0] * 0.7, rgb[1] * 0.64, rgb[2] * 0.52), stain)
    nt.links.new(base, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.86
    b.inputs["Sheen Weight"].default_value = 0.5
    b.inputs["Subsurface Weight"].default_value = 0.12                  # thin linen lets some light through
    b.inputs["Subsurface Radius"].default_value = (1.0, 1.0, 0.9)
    b.inputs["Subsurface Scale"].default_value = 0.004
    # weave (UV in metres: ~1.4 mm threads) + creases running down the cloth
    wa = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    wb = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y")
    for w in (wa, wb):
        w.inputs["Scale"].default_value = 450.0 if not belt else 260.0
        nt.links.new(uv, w.inputs["Vector"])
    cr = _n(nt, "ShaderNodeTexNoise")
    cr.inputs["Scale"].default_value = 6.0
    cr.inputs["Detail"].default_value = 4.0
    nt.links.new(_uv(nt, (14.0, 1.6, 1.0)), cr.inputs["Vector"])
    h = _math(nt, "ADD", _math(nt, "MULTIPLY", wa.outputs["Fac"], wb.outputs["Fac"]), _math(nt, "MULTIPLY", cr.outputs["Fac"], 2.5))
    if belt:
        tw = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL")
        tw.inputs["Scale"].default_value = 40.0
        nt.links.new(uv, tw.inputs["Vector"])
        h = _math(nt, "ADD", h, _math(nt, "MULTIPLY", tw.outputs["Fac"], 2.0))
    nt.links.new(_bump(nt, h, 0.18, 0.0012), b.inputs["Normal"])
    return m


def hair_material(style):
    name = f"hair5_{style}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, b = _new_mat(name)
    wig = style == "wig"
    b.inputs["Base Color"].default_value = (0.010, 0.008, 0.007, 1) if wig else (0.018, 0.014, 0.011, 1)
    b.inputs["Roughness"].default_value = 0.42 if wig else 0.58
    b.inputs["Sheen Weight"].default_value = 0.5 if wig else 0.35
    b.inputs["Sheen Tint"].default_value = (0.35, 0.3, 0.27, 1)
    if wig:                                                              # tiers of small curls
        vo = _n(nt, "ShaderNodeTexVoronoi", feature="F1")
        vo.inputs["Scale"].default_value = 70.0
        nt.links.new(_uv(nt, (1.0, 1.0, 1.0)), vo.inputs["Vector"])
        h = _math(nt, "POWER", vo.outputs["Distance"], 0.6)
        nt.links.new(_bump(nt, h, 0.7, 0.004), b.inputs["Normal"])
    else:                                                                # short hair grain along the scalp
        nz = _n(nt, "ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 30.0
        nz.inputs["Detail"].default_value = 8.0
        nt.links.new(_uv(nt, (12.0, 90.0, 1.0)), nz.inputs["Vector"])
        nt.links.new(_bump(nt, nz.outputs["Fac"], 0.6, 0.002), b.inputs["Normal"])
    return m


def wood_material():
    m = bpy.data.materials.get("wood5")
    if m:
        return m
    m, nt, b = _new_mat("wood5")
    tc = _n(nt, "ShaderNodeTexCoord")
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 0.08)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = _n(nt, "ShaderNodeTexWave", wave_type="RINGS", rings_direction="Z")
    wv.inputs["Scale"].default_value = 60.0
    wv.inputs["Distortion"].default_value = 6.0
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    col = _mix(nt, (0.30, 0.18, 0.09), (0.46, 0.31, 0.17), wv.outputs["Fac"])
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62
    nt.links.new(_bump(nt, wv.outputs["Fac"], 0.25, 0.001), b.inputs["Normal"])
    return m


def copper_material():
    m = bpy.data.materials.get("copper5")
    if m:
        return m
    m, nt, b = _new_mat("copper5")
    nz = _n(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 60.0
    nz.inputs["Detail"].default_value = 6.0
    pat = _math(nt, "GREATER_THAN", nz.outputs["Fac"], 0.58)
    nt.links.new(_mix(nt, (0.93, 0.60, 0.48), (0.20, 0.22, 0.15), _math(nt, "MULTIPLY", pat, 0.7)), b.inputs["Base Color"])
    nt.links.new(_math(nt, "MULTIPLY_ADD", pat, 0.35, 0.32), b.inputs["Roughness"])
    nt.links.new(_math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", pat, 0.6)), b.inputs["Metallic"])
    nt.links.new(_bump(nt, nz.outputs["Fac"], 0.2, 0.0008), b.inputs["Normal"])
    return m


def clay_material():
    m = bpy.data.materials.get("jar_clay")
    if m is None:
        m = P._mat("jar_clay", (0.42, 0.20, 0.10), 0.7, bump=0.2)
    return m


def ochre_material():
    m = bpy.data.materials.get("ochre5")
    if m is None:
        m = P._mat("ochre5", (0.36, 0.06, 0.025), 0.45, bump=0.1)
    return m


# ---------------------------------------------------------------- bodies
def _face_targets(rnd):
    picks = [(rnd.choice(HEAD_SHAPES),), ]
    weights = [rnd.uniform(0.25, 0.6)]
    for pair in rnd.sample(FACE, 7):
        side = rnd.choice(pair)
        picks.append(side if isinstance(side, tuple) else (side,))
        weights.append(rnd.uniform(0.15, 0.6))
    return list(zip(picks, weights))


def _body(spec, rig_type, name, seed):
    """One MakeHuman man: macros + face targets, eyes/brows/lashes, `rig_type` rig; helper geometry removed and
    shape keys baked. Returns (body mesh, rig, face-parts object)."""
    AS, TS = _mpfb()
    age, muscle, weight, height, prop, af, head, tone, brow = spec
    rnd = random.Random(seed)
    macro = {"gender": 1.0, "age": age, "muscle": muscle, "weight": weight, "proportions": prop, "height": height,
             "cupsize": 0.5, "firmness": 0.5, "race": {"asian": 0.1, "caucasian": 0.9 - af, "african": af}}
    h = P._HS.create_human(scale=0.1, macro_detail_dict=macro)
    for names, w in _face_targets(rnd):
        for tn in names:
            path = TS.target_full_path(tn)
            if path:
                TS.load_target(h, path, weight=w)
    rig = P._HS.add_builtin_rig(h, rig_type)
    parts = []
    for typ, fn in (("Eyes", "high-poly.mhclo"), ("Eyebrows", f"eyebrow{brow:03d}.mhclo"), ("Eyelashes", "eyelashes01.mhclo")):
        path = AS.find_asset_absolute_path(fn, typ.lower())
        if path:
            parts.append(P._HS.add_mhclo_asset(path, h, asset_type=typ, subdiv_levels=0, material_type="MAKESKIN"))
    h.name, rig.name = f"agbody_{name}", f"agbody_{name}.rig"
    gi = h.vertex_groups["body"].index
    keep = {v.index for v in h.data.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)}
    bm = bmesh.new()
    bm.from_mesh(h.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context="VERTS")
    bm.to_mesh(h.data)
    bm.free()
    for m in list(h.modifiers):
        if m.type == "MASK":
            h.modifiers.remove(m)
    if h.data.shape_keys:
        h.shape_key_add(name="mix", from_mix=True)
        for kb in list(h.data.shape_keys.key_blocks):
            if kb.name != "mix":
                h.shape_key_remove(kb)
        h.shape_key_remove(h.data.shape_keys.key_blocks["mix"])
    for o in parts:
        if o.data.shape_keys:
            o.shape_key_clear()
    h.data.materials.clear()
    h.data.materials.append(skin_material(name, age, TONES[tone], head == "shaved"))
    for p in h.data.polygons:
        p.use_smooth = True
    return h, rig, parts                                      # no subdivision: hundreds of agents must fit in RAM


def _bone(rig, *names):
    for n in names:
        if n in rig.data.bones:
            return rig.data.bones[n]
    raise KeyError(names)


def _B(rig, name):
    """cmu_mb bone name -> this rig's name (mixamo rigs prefix 'mixamorig:')."""
    if name in rig.data.bones:
        return name
    return "mixamorig:" + name


def _dominant(body, rig):
    """Name of the bone that moves each vertex most (MakeHuman also has non-bone groups: body, helpers...)."""
    gname = {g.index: g.name for g in body.vertex_groups if g.name in rig.data.bones}
    out = []
    for v in body.data.vertices:
        gs = [(g.weight, gname[g.group]) for g in v.groups if g.group in gname]
        out.append(max(gs)[1] if gs else "")
    return out


def _head_info(body, rig, parts):
    """Head centre, eye height and the head vertices (rest pose, armature space = object space)."""
    dom = _dominant(body, rig)
    hv = [body.data.vertices[i].co.copy() for i, g in enumerate(dom) if g.endswith("Head")]
    eyes = next((o for o in parts if "high-poly" in o.name or "eye" in o.name.lower() and "brow" not in o.name.lower()
                 and "lash" not in o.name.lower()), None)
    if eyes is not None and len(eyes.data.vertices):
        ez = sum(v.co.z for v in eyes.data.vertices) / len(eyes.data.vertices)
    else:
        ez = min(v.z for v in hv) + 0.62 * (max(v.z for v in hv) - min(v.z for v in hv))
    cx = sum(v.x for v in hv) / len(hv)
    cy = 0.5 * (min(v.y for v in hv) + max(v.y for v in hv))
    return dom, hv, Vector((cx, cy, ez + 0.015)), ez


def _az(v, c):
    """Azimuth (deg, 0 = the face, MPFB faces -Y) of v around the vertical axis through c."""
    return math.degrees(math.atan2(v.x - c.x, -(v.y - c.y)))


def _profile(pts, a):
    a = abs(a)
    for (a0, z0), (a1, z1) in zip(pts[:-1], pts[1:]):
        if a <= a1:
            return z0 + (z1 - z0) * (a - a0) / max(a1 - a0, 1e-6)
    return pts[-1][1]


HAIRLINE = {"crop": [(0, 0.072), (40, 0.066), (70, 0.046), (95, 0.034), (130, 0.0), (180, -0.055)],
            "shaved": [(0, 0.072), (40, 0.066), (70, 0.046), (95, 0.034), (130, 0.0), (180, -0.055)],
            "cloth": [(0, 0.060), (40, 0.055), (75, 0.030), (95, 0.022), (130, -0.020), (180, -0.060)],
            "wig": [(0, 0.058), (35, 0.050), (60, 0.026), (75, -0.030), (95, -0.065), (140, -0.085), (180, -0.095)]}


def _skin_attributes(body, rig, dom, c, ez, head):
    """Per-vertex masks for the skin shader: dust (feet, shins, hands), sweat (chest, back, shoulders, forehead),
    scalp (stubble region)."""
    dust, sweat, scalp = [], [], []
    prof = HAIRLINE["crop"]
    for v, g in zip(body.data.vertices, dom):
        co = v.co
        d = max(0.0, min(1.0, (0.62 - co.z) / 0.5)) ** 1.3
        if "Hand" in g or "Finger" in g or "Thumb" in g:
            d = max(d, 0.45)
        dust.append(d)
        s = 0.12
        if g.endswith(("Spine1", "Spine2", "Spine", "Neck", "Neck1")) or "Shoulder" in g:
            s = 0.85
        elif g.endswith("Arm"):
            s = 0.45
        sc = 0.0
        if g.endswith("Head"):
            zh = ez + _profile(prof, _az(co, c))
            sc = max(0.0, min(1.0, (co.z - zh) / 0.012 + 0.5))
            if co.y < c.y - 0.03 and ez + 0.02 < co.z < ez + 0.085:
                s = 1.0                                                    # forehead
        sweat.append(s)
        scalp.append(sc)
    for name, vals in (("ag_dust", dust), ("ag_sweat", sweat), ("ag_scalp", scalp)):
        a = body.data.attributes.get(name) or body.data.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)


def _copy_weights(target_me, target_ob, body, rig, kd, gname, k=4, only=None):
    """Skin `target_ob` like the nearest body vertices (inverse-distance blend of their weights)."""
    groups = {}
    for v in target_me.vertices:
        w = {}
        for co, i, d in kd.find_n(v.co, k):
            for g in body.data.vertices[i].groups:
                n = gname.get(g.group, "")
                if n in rig.data.bones and (only is None or only(n)):
                    w[n] = w.get(n, 0.0) + g.weight / (d + 1e-3)
        tot = sum(w.values()) or 1.0
        for n, val in w.items():
            if n not in groups:
                groups[n] = target_ob.vertex_groups.get(n) or target_ob.vertex_groups.new(name=n)
            groups[n].add([v.index], val / tot, "REPLACE")


def _body_kd(body):
    kd = kdtree.KDTree(len(body.data.vertices))
    for v in body.data.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    return kd, {g.index: g.name for g in body.vertex_groups}


def head_shell(body, rig, style, c, ez, hv, kd, gname, name):
    """Cropped hair, a linen headcloth or a short round wig fitted to this head: a lat-long shell around the head
    centre whose radius follows the head (binned max radius, ears smoothed over for wigs), cut at a hairline that
    depends on the style; skinned like the nearest body vertices."""
    NA, NE = 96, 48
    bins = [[[] for _ in range(NE)] for _ in range(NA)]
    for v in hv:
        d = v - c
        r = d.length
        if r < 1e-4:
            continue
        a = math.radians(_az(v, c)) % (2 * math.pi)
        e = math.asin(max(-1.0, min(1.0, d.z / r)))
        i, j = int(a / (2 * math.pi) * NA) % NA, min(NE - 1, int((e + math.pi / 2) / math.pi * NE))
        bins[i][j].append(r)
    q = 1.0 if style == "wig" else 0.85                                  # hair may hug small bumps; a wig covers all
    rad = [[sorted(b)[min(len(b) - 1, int(len(b) * q))] if b else 0.0 for b in col] for col in bins]
    for _ in range(6):                                                    # fill empty bins
        for i in range(NA):
            for j in range(NE):
                if rad[i][j] == 0.0:
                    nb = [rad[(i + di) % NA][jj] for di in (-1, 0, 1) for jj in (j - 1, j, j + 1) if 0 <= jj < NE]
                    nb = [x for x in nb if x > 0]
                    if nb:
                        rad[i][j] = sum(nb) / len(nb)
    spread = 2 if style == "wig" else 0
    if spread:                                                            # wigs ride over the ears
        rad = [[max(rad[(i + di) % NA][jj] for di in range(-spread, spread + 1) for jj in range(max(0, j - 1), min(NE, j + 2)))
                for j in range(NE)] for i in range(NA)]
    rad = [[(rad[i][j] * 2 + rad[(i + 1) % NA][j] + rad[(i - 1) % NA][j]) / 4 for j in range(NE)] for i in range(NA)]

    def R(a, e):
        x = (a % (2 * math.pi)) / (2 * math.pi) * NA - 0.5
        y = (e + math.pi / 2) / math.pi * NE - 0.5
        i0, j0 = math.floor(x), max(0, min(NE - 2, math.floor(y)))
        fx, fy = x - i0, max(0.0, min(1.0, y - j0))
        i0 %= NA
        i1 = (i0 + 1) % NA
        return ((rad[i0][j0] * (1 - fx) + rad[i1][j0] * fx) * (1 - fy) + (rad[i0][j0 + 1] * (1 - fx) + rad[i1][j0 + 1] * fx) * fy)

    def U(a, e):
        return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))

    off = {"crop": 0.0026, "cloth": 0.0075, "wig": 0.019}[style]
    prof = HAIRLINE[style]
    NAZ, K = 64, 10
    rnd = random.Random(name)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    cols = []
    for ia in range(NAZ):
        a = 2 * math.pi * ia / NAZ
        zt = ez + _profile(prof, math.degrees(a if a <= math.pi else a - 2 * math.pi))
        e0 = math.radians(-80)
        while e0 < math.radians(80) and c.z + R(a, e0) * math.sin(e0) < zt:
            e0 += math.radians(1.0)
        col = []
        for k in range(K + 1):
            t = k / K
            e = e0 + (math.radians(86) - e0) * t
            o = off
            if style == "crop" and k == 0:
                o *= 0.4                                               # the hairline hugs the skin
            if style == "wig":
                o += 0.0035 * (0.5 + 0.5 * math.cos(2 * math.pi * (R(a, e) * math.sin(e)) / 0.024)) * (1 - t * 0.6)
            if style == "cloth":
                o += 0.002 * math.sin(5 * a + rnd.random()) * (1 - t)
                if k <= 1:
                    o += 0.0035                                        # rolled edge over the brow
            col.append(bm.verts.new(c + U(a, e) * (R(a, e) + o)))
        cols.append(col)
    pole = bm.verts.new(c + Vector((0, 0, R(0.0, math.radians(89)) + off)))
    faces = []
    for ia in range(NAZ):
        a, b = cols[ia], cols[(ia + 1) % NAZ]
        for k in range(K):
            faces.append((bm.faces.new((a[k], b[k], b[k + 1], a[k + 1])), ia, k))
        faces.append((bm.faces.new((a[K], b[K], pole)), ia, K))
    if style == "cloth":                                                  # flap hanging over the nape
        back = [ia for ia in range(NAZ) if abs(math.degrees(2 * math.pi * ia / NAZ) - 180) < 52]
        flap = {}
        for ia in back:
            a = 2 * math.pi * ia / NAZ
            p0 = cols[ia][0].co
            outw = Vector((math.sin(a), -math.cos(a), 0))
            flap[ia] = [cols[ia][0]] + [bm.verts.new(p0 + Vector((0, 0, -0.045 * s)) + outw * (0.006 * s))
                                        for s in (1, 2, 3)]
        for ia in back:
            if (ia + 1) % NAZ in flap:
                a, b = flap[ia], flap[(ia + 1) % NAZ]
                for s in range(3):
                    faces.append((bm.faces.new((a[s + 1], b[s + 1], b[s], a[s])), ia, -1 - s))
    if style == "wig":                                                    # thickness: inner layer + rim
        inner = [[bm.verts.new(c + (v.co - c) * ((v.co - c).length - 0.013) / (v.co - c).length) for v in col[:2]] for col in cols]
        for ia in range(NAZ):
            j = (ia + 1) % NAZ
            faces.append((bm.faces.new((cols[j][0], cols[ia][0], inner[ia][0], inner[j][0])), ia, -1))
            faces.append((bm.faces.new((inner[j][0], inner[ia][0], inner[ia][1], inner[j][1])), ia, -2))
    for f, ia, k in faces:
        for lp in f.loops:
            co = lp.vert.co - c
            lp[uvl].uv = ((math.atan2(co.x, -co.y) / (2 * math.pi)) * 2.2, co.z * 6.0 + 1.0)
        f.smooth = True
    me = bpy.data.meshes.new(f"head_{name}_{style}")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(me.name, me)
    for cl in body.users_collection:
        cl.objects.link(ob)
    me.materials.append(hair_material(style) if style != "cloth" else linen_material(int(name.split("_")[-1]) + 2 if name.split("_")[-1].isdigit() else 2))
    _copy_weights(me, ob, body, rig, kd, gname)
    return ob


def _join(target, others):
    objs = [target] + [o for o in others if o is not None]
    if len(objs) == 1:
        return target
    with bpy.context.temp_override(active_object=target, object=target, selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    return target


def _kilt_bone(name):
    n = name.lower()
    return any(k in n for k in ("hips", "spine", "upleg", "leg", "pelvis", "lowerback")) and \
        not any(k in n for k in ("arm", "hand", "shoulder", "finger", "thumb", "clavicle", "foot", "toe"))


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def dress(rig, body, i, kd, gname, pleated=True):
    """Wrapped linen kilt hanging from N_SKIRT skirt bones (added to the rig) + rolled belt, knot and ties.
    Returns (kilt object, skirt bone names, collider capsules)."""
    from worldkit import mocap
    hips_b = _bone(rig, "Hips", "mixamorig:Hips")
    hips = hips_b.head_local
    dom = _dominant(body, rig)
    lower = [v.co.copy() for v, g in zip(body.data.vertices, dom) if g and _kilt_bone(g)] or [v.co.copy() for v in body.data.vertices]
    # measure on the hips and legs only: in the A-pose rest the hands hang at hip height
    top, bottom = hips.z + 0.07, hips.z - 0.44
    RINGS, SEGS = 14, 96

    def ring(z, t):
        band = [co for co in lower if abs(co.z - z) < 0.035 and abs(co.x - hips.x) < 0.32]
        cx = sum(co.x for co in band) / len(band) if band else hips.x
        cy = sum(co.y for co in band) / len(band) if band else hips.y
        rx = max((abs(co.x - cx) for co in band), default=0.17) + 0.022 + 0.055 * t
        ry = max((abs(co.y - cy) for co in band), default=0.12) + 0.028 + 0.05 * t
        return cx, cy, rx, ry

    meas = [ring(top + (bottom - top) * r / (RINGS - 1), r / (RINGS - 1)) for r in range(RINGS)]
    # rings must not get narrower going down (the cloth falls straight past the buttocks)
    for r in range(1, RINGS):
        cx, cy, rx, ry = meas[r]
        meas[r] = (cx, cy, max(rx, meas[r - 1][2]), max(ry, meas[r - 1][3]))
    # skirt bones: from just under the belt to the hem
    z1 = top + (bottom - top) / (RINGS - 1)
    heads, tails = [], []
    for j in range(N_SKIRT):
        a = 2 * math.pi * j / N_SKIRT - math.pi / 2
        cx, cy, rx, ry = meas[1]
        heads.append((cx + rx * math.cos(a), cy + ry * math.sin(a), z1))
        cx, cy, rx, ry = meas[-1]
        tails.append((cx + rx * math.cos(a), cy + ry * math.sin(a), bottom))
    skirt = mocap.add_skirt_bones(rig, hips_b.name, heads, tails, prefix="skirt")
    rnd = random.Random(i * 31 + 7)
    wrap0 = -math.pi / 2 + rnd.uniform(0.25, 0.6) * rnd.choice((-1, 1))   # edge of the outer wrap, near the front
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    hem_l = bm.verts.layers.float.new("ag_hem")
    ang_l = bm.verts.layers.float.new("ag_ang")                           # ring angle: which skirt bones carry it
    grid = []
    for r in range(RINGS):
        t = r / (RINGS - 1)
        z = top + (bottom - top) * t
        cx, cy, rx, ry = meas[r]
        row = []
        for s in range(SEGS):
            a = 2 * math.pi * s / SEGS - math.pi
            front = math.cos(a + math.pi / 2)                      # 1 at the front (-Y)
            d = 0.0
            if pleated and front > 0.25:                          # sharp accordion pleats on the front panel
                tri = abs(((a * 30 / (2 * math.pi)) % 1.0) - 0.5) * 2
                d += (0.004 + 0.011 * t) * (tri - 0.5) * min(1.0, (front - 0.25) * 4)
            d += 0.006 * t * math.sin(5 * a + i) + 0.004 * t * math.sin(9 * a + 2 * i)   # soft drape folds
            rel = (a - (wrap0 + 0.25 * t) + math.pi) % (2 * math.pi) - math.pi
            if 0.0 <= rel <= 1.7:
                d += 0.0045                                       # the overlapping outer layer
            v = bm.verts.new((cx + (rx + d) * math.cos(a), cy + (ry + d) * math.sin(a), z))
            v[hem_l] = t
            v[ang_l] = a
            row.append(v)
        grid.append(row)
    faces = []
    for r in range(RINGS - 1):
        for s in range(SEGS):
            f = bm.faces.new((grid[r][s], grid[r][(s + 1) % SEGS], grid[r + 1][(s + 1) % SEGS], grid[r + 1][s]))
            faces.append((f, 0))
    # rolled belt
    cx, cy, rx, ry = meas[0]
    belt = []
    for dz, dr in ((0.012, 0.003), (0.004, 0.0085), (-0.016, 0.0095), (-0.03, 0.0085), (-0.038, 0.003)):
        row = []
        for s in range(SEGS):
            a = 2 * math.pi * s / SEGS - math.pi
            v = bm.verts.new((cx + (rx + dr) * math.cos(a), cy + (ry + dr) * math.sin(a), top + dz))
            v[hem_l] = -0.2
            row.append(v)
        belt.append(row)
    for r in range(len(belt) - 1):
        for s in range(SEGS):
            faces.append((bm.faces.new((belt[r][s], belt[r][(s + 1) % SEGS], belt[r + 1][(s + 1) % SEGS], belt[r + 1][s])), 1))
    # knot and two hanging ties at the front
    ka = wrap0
    kp = Vector((cx + (rx + 0.012) * math.cos(ka), cy + (ry + 0.012) * math.sin(ka), top - 0.012))
    kn = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.017)["verts"]
    for v in kn:
        v.co = kp + Vector((v.co.x * 1.2, v.co.y * 0.8, v.co.z))
        v[hem_l] = -0.2
    knot_faces = {f for v in kn for f in v.link_faces}
    faces += [(f, 1) for f in knot_faces]
    outw = Vector((math.cos(ka), math.sin(ka), 0))
    side = Vector((-math.sin(ka), math.cos(ka), 0))
    for k, sgn in enumerate((-1, 1)):
        ln = 0.13 + 0.03 * k
        col = []
        for st in range(5):
            u = st / 4
            p = kp + side * (sgn * 0.012 + sgn * 0.01 * u) + outw * (0.006 + 0.01 * u) + Vector((0, 0, -ln * u))
            row = [bm.verts.new(p - side * 0.011), bm.verts.new(p + side * 0.011)]
            for v in row:
                v[hem_l] = u * 0.3
                v[ang_l] = ka
            col.append(row)
        for st in range(4):
            faces.append((bm.faces.new((col[st][0], col[st][1], col[st + 1][1], col[st + 1][0])), 1))
    for f, mi in faces:
        f.material_index = mi
        f.smooth = True
        for lp in f.loops:
            co = lp.vert.co
            ang = math.atan2(co.y - hips.y, co.x - hips.x)
            lp[uvl].uv = (ang * 0.2, co.z)                       # metres around and down: the weave keeps its size
    me = bpy.data.meshes.new(f"kilt_{rig.name}")
    bm.to_mesh(me)
    bm.free()
    kilt = bpy.data.objects.new(f"kilt_{rig.name}", me)
    for cl in body.users_collection:
        cl.objects.link(kilt)
    me.materials.append(linen_material(i))
    me.materials.append(linen_material(i, belt=True))
    # weights: the belt line follows the body; going down, the cloth hangs from the skirt bones
    _copy_weights(me, kilt, body, rig, kd, gname, k=6, only=_kilt_bone)
    hem_a = me.attributes["ag_hem"].data
    ang_a = [x.value for x in me.attributes["ag_ang"].data]
    sk_groups = [kilt.vertex_groups.new(name=n) for n in skirt]
    for v in me.vertices:
        t = hem_a[v.index].value
        wp = _smooth((t - 0.04) / 0.22) if t >= 0 else 0.0
        if wp <= 0.0:
            continue
        for g in v.groups:
            g.weight *= (1.0 - wp)
        x = ((ang_a[v.index] + math.pi / 2) % (2 * math.pi)) / (2 * math.pi) * N_SKIRT
        j0 = int(x) % N_SKIRT
        f = x - int(x)
        sk_groups[j0].add([v.index], wp * (1 - f), "REPLACE")
        sk_groups[(j0 + 1) % N_SKIRT].add([v.index], wp * f, "REPLACE")
    me.attributes.remove(me.attributes["ag_ang"])
    kilt.parent = rig
    mod = kilt.modifiers.new("arm", "ARMATURE")
    mod.object = rig
    sol = kilt.modifiers.new("cloth", "SOLIDIFY")
    sol.thickness = 0.004
    sol.offset = 1.0
    sol.use_even_offset = True
    # leg capsules for the cloth: radius from the body around each bone
    colliders = []
    for side in ("Left", "Right"):
        for a, b, pad in (("UpLeg", "Leg", 0.012), ("Leg", "Foot", 0.01)):
            ba, bb = _B(rig, side + a), _B(rig, side + b)
            A, Bp = rig.data.bones[ba].head_local, rig.data.bones[bb].head_local
            ab = Bp - A
            ds = []
            for co, g in zip((v.co for v in body.data.vertices), dom):
                t = (co - A).dot(ab) / ab.length_squared
                if g == ba and 0.45 < t < 0.95:                  # the leg itself, not the buttock / hip flesh
                    ds.append((co - (A + ab * t)).length)
            ds.sort()
            r = ds[int(len(ds) * 0.7)] if ds else 0.06
            colliders.append((ba, bb, r + pad))
    return kilt, skirt, colliders


def build_body(spec, rig_type, name, seed, work):
    """A dressed body template: body + face parts/head shell + kilt with skirt bones."""
    h, rig, parts = _body(spec, rig_type, name, seed)
    for o in [h, rig] + parts:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        work.objects.link(o)
    h.parent = rig
    for o in parts:
        o.parent = rig
    dom, hv, c, ez = _head_info(h, rig, parts)
    _skin_attributes(h, rig, dom, c, ez, spec[6])
    kd, gname = _body_kd(h)
    shell = head_shell(h, rig, spec[6], c, ez, hv, kd, gname, name) if spec[6] != "shaved" else None
    head = _join(parts[0], parts[1:] + [shell]) if parts else shell
    if head is not None:
        head.name = f"head_{name}"
        for m in head.modifiers:
            if m.type == "ARMATURE":
                m.object = rig
    kilt, skirt, colliders = dress(rig, h, spec[7], kd, gname, pleated=(seed % 3 != 1))
    rig["ag_colliders"] = ";".join(f"{a},{b},{r:.4f}" for a, b, r in colliders)     # leg capsules (for checks)
    return dict(rig=rig, mesh=h, head=head, kilt=kilt, skirt=skirt, colliders=colliders, spec=spec, name=name,
                seed=seed, actions={})


# ---------------------------------------------------------------- props (geometry shared, attached per agent)
def _lathe(name, prof, segs=16, mat=None):
    me = bpy.data.meshes.get(name)
    if me:
        return me
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(2 * math.pi * s / segs), r * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)]
            for r, z in prof]
    for a, b in zip(rows[:-1], rows[1:]):
        for s in range(segs):
            f = bm.faces.new((a[s], a[(s + 1) % segs], b[(s + 1) % segs], b[s]))
            f.smooth = True
    bm.faces.new(rows[0][::-1]).smooth = True
    bm.faces.new(rows[-1]).smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    return me


def prop_mesh(kind, length=None):
    if kind == "mallet":     # Old Kingdom mason's mallet: one piece of wood, club-shaped head
        return _lathe("prop_mallet", [(0.0, -0.075), (0.013, -0.075), (0.015, -0.06), (0.014, 0.02), (0.016, 0.085),
                                      (0.03, 0.1), (0.042, 0.15), (0.047, 0.2), (0.044, 0.235), (0.03, 0.25), (0.0, 0.252)],
                      18, wood_material())
    if kind == "chisel":     # copper bar, square-ish, flat edge at the bottom (-Z)
        me = _lathe("prop_chisel", [(0.0, 0.075), (0.007, 0.073), (0.008, 0.06), (0.0075, -0.08), (0.006, -0.13),
                                    (0.0025, -0.152), (0.0, -0.155)], 4, copper_material())
        return me
    if kind == "lever":      # wooden pole: grip at the origin, pushed end +Z, tip -Z
        L = length or 1.8
        return _lathe(f"prop_lever_{int(L * 100)}", [(0.0, 0.32), (0.03, 0.315), (0.034, 0.2), (0.036, -0.5),
                                                     (0.033, -L + 0.25), (0.024, -L + 0.03), (0.0, -L)], 10, wood_material())
    if kind == "staff":
        L = length or 1.0
        return _lathe(f"prop_staff_{int(L * 100)}", [(0.0, -L), (0.013, -L + 0.01), (0.016, -0.2), (0.017, 0.62),
                                                     (0.024, 0.68), (0.026, 0.72), (0.018, 0.75), (0.0, 0.755)], 10, wood_material())
    if kind == "brush":      # reed pen-brush: thin stem, frayed red tip at +Z
        me = bpy.data.meshes.get("prop_brush")
        if me:
            return me
        me = _lathe("prop_brush", [(0.0, -0.09), (0.0035, -0.088), (0.004, 0.09), (0.0045, 0.105), (0.003, 0.125), (0.0, 0.13)],
                    8, wood_material())
        me.materials.append(ochre_material())
        for p in me.polygons:
            if p.center.z > 0.095:
                p.material_index = 1
        return me
    if kind == "pot":        # small clay pot held by its rim, red ochre inside
        me = bpy.data.meshes.get("prop_pot")
        if me:
            return me
        me = _lathe("prop_pot", [(0.0, -0.085), (0.03, -0.085), (0.05, -0.06), (0.055, -0.03), (0.045, 0.0), (0.047, 0.006),
                                 (0.04, 0.006), (0.04, -0.012), (0.0, -0.012)], 18, clay_material())
        me.materials.append(ochre_material())
        for p in me.polygons:
            if p.center.z < -0.005 and abs(p.normal.z) > 0.9 and p.center.z > -0.02:
                p.material_index = 1
        return me
    if kind == "sack":       # linen sack of grain, lumpy
        me = bpy.data.meshes.get("prop_sack")
        if me:
            return me
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
        rnd = random.Random(5)
        ph = [rnd.uniform(0, 6) for _ in range(3)]
        for v in bm.verts:
            x, y, z = v.co
            v.co = Vector((x * 0.13, y * 0.25, z * 0.11 * (1 - 0.25 * max(0.0, -z))))
            v.co *= 1.0 + 0.06 * math.sin(7 * x + ph[0]) * math.sin(5 * y + ph[1]) + 0.04 * math.sin(9 * z + ph[2])
        for f in bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new("prop_sack")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(linen_material(3))
        return me
    if kind == "jar":
        prof = [(0.0, 0.0), (0.07, 0.0), (0.12, 0.08), (0.13, 0.16), (0.09, 0.26), (0.05, 0.3), (0.06, 0.33), (0.0, 0.33)]
        return _lathe("prop_jar", prof, 20, clay_material())
    raise KeyError(kind)


def _frame(origin, z, y_hint):
    z = z.normalized()
    x = y_hint.cross(z)
    if x.length < 1e-5:
        x = Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = origin
    return M


def _hand(rig, side):
    """Rest-pose grip frame of a cmu_mb hand: palm centre, finger direction, thumb direction, palm normal."""
    B = rig.data.bones
    hand, fb, th = B[f"{side}Hand"], B[f"{side}FingerBase"], B[("L" if side == "Left" else "R") + "Thumb"]
    fdir = (fb.tail_local - hand.head_local).normalized()
    tv = th.tail_local - hand.head_local
    g = (tv - fdir * tv.dot(fdir)).normalized()
    n = fdir.cross(g)
    if n.x * hand.head_local.x > 0:                           # the palm faces the thigh in the rest A-pose
        n = -n
    palm = fb.head_local + (fb.tail_local - fb.head_local) * 0.25
    return palm, fdir, g, n, hand.name


def _attach(ob, rig, bone, M_arm):
    """Bone-parent `ob` so that it sits at armature-space M_arm in the rest pose (pure math, no depsgraph)."""
    b = rig.data.bones[bone]
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted() @ M_arm


def _palm_track(rig, act, frames, side):
    """Armature-space palm positions over the action frames."""
    from worldkit import mocap
    palm, _, _, _, hb = _hand(rig, side)
    rel = rig.data.bones[hb].matrix_local.inverted() @ palm
    return [T[hb] @ rel for T in mocap.pose_track(rig, act, frames, [hb])]


def _curl(rig, act, side, palm_n, amount=1.25):
    """Close the fingers around a handle: rotate the finger bones (all keys) toward the palm."""
    for bn, ang in ((f"{side}FingerBase", amount * 0.55), (f"{side}HandFinger1", amount), (("L" if side == "Left" else "R") + "Thumb", 0.45)):
        b = rig.data.bones.get(bn)
        if b is None:
            continue
        R = b.matrix_local.to_3x3()
        best = max((1, -1), key=lambda s: (R @ Quaternion((1, 0, 0), s * ang).to_matrix() @ Vector((0, 1, 0))).dot(palm_n))
        qc = Quaternion((1, 0, 0), best * ang)
        fcs = [act.fcurves.find(f'pose.bones["{bn}"].rotation_quaternion', index=k) for k in range(4)]
        if all(fcs):
            n = len(fcs[0].keyframe_points)
            vals = []
            for fc in fcs:
                co = [0.0] * (2 * n)
                fc.keyframe_points.foreach_get("co", co)
                vals.append(co)
            for kk in range(n):
                q = Quaternion([vals[c][2 * kk + 1] for c in range(4)]) @ qc
                for c in range(4):
                    vals[c][2 * kk + 1] = q[c]
            for c, fc in enumerate(fcs):
                fc.keyframe_points.foreach_set("co", vals[c])
                fc.update()
        else:
            pb = rig.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = pb.rotation_quaternion @ qc


def _new_obj(name, me, col):
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _target(name, rig, col, loc):
    e = bpy.data.objects.new(name, None)
    col.objects.link(e)
    e.parent = rig
    e.location = loc
    e.empty_display_size = 0.05
    return e


def _strike(rig, act, frames, geo):
    """Mallet placement in the right hand: at the frame where the hand comes closest to the chisel's head, the
    mallet points from the palm to the chisel head and its striking face lands on it. Returns the bone-relative
    matrix_basis (constant: the mallet then follows the wrist like a held tool)."""
    from worldkit import mocap
    pr, _, _, _, hr = _hand(rig, "Right")
    pl, _, _, nl, hl = _hand(rig, "Left")
    br, bl = rig.data.bones[hr], rig.data.bones[hl]
    rr, rl = br.matrix_local.inverted() @ pr, bl.matrix_local.inverted() @ (pl + nl * 0.02)
    track = mocap.pose_track(rig, act, frames, [hr, hl])
    best = None
    for T in track:
        P, G = T[hr] @ rr, T[hl] @ rl
        top = G - (geo["chisel_at"] - G).normalized() * 0.075               # the struck end of the chisel
        d = (top - P).length
        if best is None or d < best[0]:
            best = (d, T, P, top)
    d, T, P, top = best
    axis = (top - P).normalized()
    off = max(-0.07, min(0.075, d - 0.25))                                   # grip along the handle: the end face hits
    M = _frame(P + axis * off, axis, T[hr].to_3x3() @ Vector((0, 1, 0)))
    geo["strike_gap"] = max(0.0, d - 0.25 - off)
    return (T[hr] @ Matrix.Translation((0, br.length, 0))).inverted() @ M


def add_props(kind, rig, col, act, frames, geo):
    """Hand props of `kind` on agent `rig` (collection `col`). `geo`: per (kind, body) measurements cache."""
    want = PROPS.get(kind, ())
    out = []
    if "chisel" in want:
        palm, fdir, g, n, hb = _hand(rig, "Left")
        ob = _new_obj(f"{rig.name}_chisel", prop_mesh("chisel"), col)
        _attach(ob, rig, hb, _frame(palm + n * 0.02, -g, fdir))
        if "chisel_at" not in geo:
            pts = _palm_track(rig, act, frames, "Left")
            m = sum(pts, Vector()) / len(pts)
            geo["chisel_at"] = m + Vector((0.0, -0.07, -0.32))            # the stone under the hand (rig faces -Y)
            geo["chisel_tip"] = m + (geo["chisel_at"] - m).normalized() * 0.155
        col["chisel_tip"] = tuple(geo["chisel_tip"])
        tc = ob.constraints.new("DAMPED_TRACK")
        tc.target = _target(f"{rig.name}_work", rig, col, geo["chisel_at"])
        tc.track_axis = "TRACK_NEGATIVE_Z"
        out.append(ob)
    if "mallet" in want:
        palm, fdir, g, n, hb = _hand(rig, "Right")
        ob = _new_obj(f"{rig.name}_mallet", prop_mesh("mallet"), col)
        if "mallet_basis" not in geo:
            geo["mallet_basis"] = _strike(rig, act, frames, geo)
        ob.parent = rig
        ob.parent_type = "BONE"
        ob.parent_bone = hb
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = geo["mallet_basis"]
        col["strike_gap"] = geo["strike_gap"]
        out.append(ob)
    if "lever" in want:
        palm, fdir, g, n, hb = _hand(rig, "Right")
        if "fulcrum" not in geo:
            pts = _palm_track(rig, act, frames, "Right")
            m = sum(pts, Vector()) / len(pts)
            F = Vector((m.x * 0.5, m.y - 1.05, 0.25))                     # fulcrum 1.05 m ahead, 25 cm up
            d = F - m
            reach = (m.z - 0.03) / max(0.05, m.z - F.z) * d.length         # the tip ends 3 cm off the ground
            geo.update(fulcrum=F, lever_len=reach, tip=m + d.normalized() * reach)
        ob = _new_obj(f"{rig.name}_lever", prop_mesh("lever", geo["lever_len"]), col)
        _attach(ob, rig, hb, _frame(palm + n * 0.022, g, fdir))
        tc = ob.constraints.new("DAMPED_TRACK")
        tc.target = _target(f"{rig.name}_fulcrum", rig, col, geo["fulcrum"])
        tc.track_axis = "TRACK_NEGATIVE_Z"
        col["pry_tip"] = tuple(geo["tip"])
        out.append(ob)
    if "brush" in want:
        palm, fdir, g, n, hb = _hand(rig, "Right")
        ob = _new_obj(f"{rig.name}_brush", prop_mesh("brush"), col)
        _attach(ob, rig, hb, _frame(palm + n * 0.016 + g * 0.012, (fdir + n * 0.45).normalized(), g))
        out.append(ob)
    if "pot" in want or "staff" in want:
        palm, fdir, g, n, hb = _hand(rig, "Left")
        if "staff" in want:
            if "staff_len" not in geo:
                pts = _palm_track(rig, act, frames, "Left")
                geo["staff_len"] = max(0.6, sum(p.z for p in pts) / len(pts) - 0.01)
            ob = _new_obj(f"{rig.name}_staff", prop_mesh("staff", geo["staff_len"]), col)
            _attach(ob, rig, hb, Matrix.Translation(palm + n * 0.022))
        else:
            ob = _new_obj(f"{rig.name}_pot", prop_mesh("pot"), col)
            _attach(ob, rig, hb, Matrix.Translation(palm + n * 0.03 + Vector((0, 0, -0.01))))
        cr = ob.constraints.new("COPY_ROTATION")                            # stays upright whatever the wrist does
        cr.target = rig
        out.append(ob)
    if "sack" in want:
        sp = _B(rig, "Spine1")
        sh = rig.data.bones[_B(rig, "RightArm")].head_local
        ob = _new_obj(f"{rig.name}_sack", prop_mesh("sack"), col)
        _attach(ob, rig, sp, Matrix.Translation(Vector((sh.x * 0.72, sh.y + 0.01, sh.z + 0.12))) @
                Matrix.Rotation(0.25, 4, "Y"))
        out.append(ob)
    if "jar" in want:
        hd = rig.data.bones[_B(rig, "Head")]
        ob = _new_obj(f"{rig.name}_jar", prop_mesh("jar"), col)
        _attach(ob, rig, hd.name, Matrix.Translation(hd.head_local + (hd.tail_local - hd.head_local) * 1.05 + Vector((0, 0, 0.05))))
        out.append(ob)
    return out


# ---------------------------------------------------------------- motions
def _bvh(cid):
    for d in CMU_DIRS:
        p = os.path.join(d, f"{cid}.bvh")
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"CMU clip {cid} not found in {CMU_DIRS}")


def _shoulder_dirs(clip):
    """Right arm holding a load on top of the right shoulder: upper arm forward-out, forearm back up to the load."""
    lens = clip["lengths"]
    k = sum(lens[n] for n in ("LeftUpLeg", "LeftLeg", "LeftFoot")) / 0.93            # source units per metre
    up = Vector((0.55, -0.55, 0.12)).normalized()                                     # (forward, left, up)
    E = up * lens["RightArm"]
    T = Vector((0.03, 0.06, 0.2)) * k
    fore = (T - E).normalized()
    return {"RightArm": tuple(up), "RightForeArm": tuple(fore), "RightHand": tuple(fore)}


def motion(recipe, cache):
    from worldkit import mocap
    if isinstance(recipe, str):
        return mocap.load_clip(_bvh(recipe), cache_dir=cache)
    op = recipe[0]
    if op == "trim":
        return mocap.trim(mocap.load_clip(_bvh(recipe[1]), cache_dir=cache), recipe[2], recipe[3])
    if op == "kneel":        # (kneel clip, frame, work clip, a, b): kneeling legs, the work clip's torso and arms
        base = mocap.load_clip(_bvh(recipe[1]), cache_dir=cache)
        over = mocap.trim(mocap.load_clip(_bvh(recipe[3]), cache_dir=cache), recipe[4], recipe[5])
        return mocap.layer(base, over, ["LowerBack"], base_frame=recipe[2], mode="world",
                           name=f"{recipe[1]}@{recipe[2]}+{over['name']}")
    if op == "shoulder":
        clip = mocap.load_clip(_bvh(recipe[1]), cache_dir=cache)
        return mocap.aim(clip, _shoulder_dirs(clip), ref="Spine1", name=f"{recipe[1]}+shoulder")
    raise ValueError(recipe)


def _nla(rig, action, L, phase, scale=1.0, f0=1):
    """Loop frames [f0, f0+L) of `action` over the whole reel, shifted by `phase` frames, played at 1/scale."""
    rig.animation_data_create()
    rig.animation_data.action = None
    trk = rig.animation_data.nla_tracks.new()
    span = L * scale
    st = trk.strips.new(action.name, int(-span - phase), action)
    st.action_frame_start, st.action_frame_end = f0, f0 + L
    st.scale = scale
    st.repeat = (FRAMES + 2 * span + phase) / span
    if hasattr(st, "action_slot") and action.slots and st.action_slot is None:
        st.action_slot = action.slots[0]


def _unhide(rig):
    for o in [rig] + list(rig.children):
        o.hide_render = o.hide_viewport = False


STATS = {}


def _bake(body, rig, act, frames, walker):
    from worldkit import mocap
    wind = (0.0, 1.3, 0.0) if walker else (0.0, 0.0, 0.0)               # walking forward (-Y): air drag to +Y
    return mocap.bake_skirt(rig, act, body["skirt"], _B(rig, "Hips"), body["colliders"], frames, wind=wind,
                            stiffness=80.0, damping=5.5)


def _build():
    from worldkit import mocap
    from worldkit.crowd import _copy_character
    t0 = time.time()
    sc = bpy.context.scene
    sc.render.fps = 30
    work = bpy.data.collections.new("agent_templates")
    sc.collection.children.link(work)
    lib = {}
    specs = WORKERS + OFFICIALS
    bodies = [build_body(s, "cmu_mb", f"b{i}", 900 + i, work) for i, s in enumerate(specs)]
    log(f"{len(bodies)} cmu bodies in {time.time() - t0:.0f} s")
    cache = os.path.join(os.environ.get("WORLDKIT_MOCAP_CACHE", os.path.join(CACHE, "mocap")))
    for kind, (recipe, walker, group) in KINDS.items():
        tk = time.time()
        clip = motion(recipe, cache)
        c0, c1 = mocap.find_cycle(clip)
        L = max(2, c1 - c0)
        lib[kind] = []
        swing, depth = [], []
        for b in GROUPS[group]:
            body = bodies[b]
            col0 = bpy.data.collections.new(f"AG_{kind}_{b}_0")
            rig0 = _copy_character(body["rig"], col0, f"AG_{kind}_{b}_0")
            act = mocap.apply_clip(rig0, clip, frame_start=1, speed=1.0, loop_to=1 + L, root_motion=False)
            act.name = f"ag_{kind}_{b}"
            frames = list(range(1, 1 + L))
            for side in (("Right", "Left") if kind in ("mason", "scribe") else ("Right",) if kind == "pry" else
                         ("Left",) if kind == "overseer" else ()):
                _curl(rig0, act, side, _hand(rig0, side)[3], 1.25 if kind != "scribe" else 0.8)
            v = 0.0
            if walker:
                C = mocap._calibrate(rig0, clip)
                h0 = (C["F"] @ clip["frames"][c0]["Hips"]).translation
                h1 = (C["F"] @ clip["frames"][c1]["Hips"]).translation
                v = Vector((h1.x - h0.x, h1.y - h0.y)).length * C["scale"] / L        # m per frame
            st = _bake(body, rig0, act, frames, walker)
            swing.append(st["max_swing"])
            depth.append(st["max_depth"])
            mocap.prune_constant(rig0, act)
            rig0.animation_data.action = None
            rigs = [(rig0, col0)]
            for ph in range(1, N_PHASES):
                col = bpy.data.collections.new(f"AG_{kind}_{b}_{ph}")
                rigs.append((_copy_character(rig0, col, f"AG_{kind}_{b}_{ph}"), col))
            geo = {}
            for ph, (rig, col) in enumerate(rigs):
                scale = _RND.uniform(0.93, 1.07)
                _nla(rig, act, L, int((ph + _RND.random() * 0.8) * L / N_PHASES), scale)
                add_props(kind, rig, col, act, frames, geo)
                col["kind"], col["body"] = kind, f"b{b}"
                if walker:
                    col["walk_speed"] = v / scale
                lib[kind].append(col)
        STATS[kind] = dict(clip=clip["name"], cycle=L, agents=len(lib[kind]), swing=max(swing), depth=max(depth),
                           secs=time.time() - tk)
        log(f"{kind}: {len(lib[kind])} agents ({clip['name']}, cycle {L} frames, kilt swing max {max(swing) * 100:.1f} cm, "
            f"leg penetration max {max(depth) * 100:.1f} cm, {time.time() - tk:.0f} s)")
    # --- Mixamo rope haulers (the clip the hero crews use)
    lib["haul"] = []
    swing, depth = [], []
    for b, spec in enumerate(HAULERS):
        body = build_body(spec, "mixamo", f"h{b}", 330 + b, work)
        bd = dict(mesh=body["mesh"], rig=body["rig"], seed=b, actions={})
        act = MX._retarget(bd, "Pulling A Rope", MX_PULL)
        act.name = f"ag_haul_{b}"
        L = len(MX_PULL)
        frames = list(range(0, L))
        rig0 = body["rig"]
        st = _bake(body, rig0, act, frames, False)
        swing.append(st["max_swing"])
        depth.append(st["max_depth"])
        mocap.prune_constant(rig0, act)
        for ph in range(N_HAULER_PHASES):
            col = bpy.data.collections.new(f"AG_haul_{b}_{ph}")
            rig = _copy_character(rig0, col, f"AG_haul_{b}_{ph}")
            _unhide(rig)
            _nla(rig, act, L, 17 + ph * 21 + b * 5, _RND.uniform(0.95, 1.05), f0=0)
            col["kind"], col["body"] = "haul", f"h{b}"
            lib["haul"].append(col)
    STATS["haul"] = dict(clip="Pulling A Rope", cycle=len(MX_PULL), agents=len(lib["haul"]), swing=max(swing), depth=max(depth))
    log(f"haul: {len(lib['haul'])} agents (Mixamo Pulling A Rope, kilt swing max {max(swing) * 100:.1f} cm)")
    sc.collection.children.unlink(work)
    log(f"library built in {time.time() - t0:.0f} s")
    return lib


MX_PULL = list(range(145, 230))


def load_or_build():
    """Append the cached agent library, or build it (first shot) and cache it for the next shots."""
    global LIB
    if LIB:
        return LIB
    path = os.path.join(CACHE, f"agents_{VERSION}.blend")
    if os.path.exists(path):
        t0 = time.time()
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.collections = [c for c in src.collections if c.startswith("AG_")]
        LIB = {}
        for col in dst.collections:
            LIB.setdefault(col.get("kind", col.name.split("_")[1]), []).append(col)
        log(f"loaded {sum(len(v) for v in LIB.values())} agents from {path} in {time.time() - t0:.1f} s")
        return LIB
    LIB = _build()
    os.makedirs(CACHE, exist_ok=True)
    cols = {c for v in LIB.values() for c in v}
    for img in bpy.data.images:                       # skin, eye and brow textures travel inside the cache
        if img.source == "FILE" and not img.packed_file and img.filepath:
            img.pack()
    bpy.data.libraries.write(path, cols, fake_user=True, compress=True)
    log(f"built {len(cols)} agents, cached in {path} ({os.path.getsize(path) / 1e6:.0f} MB)")
    return LIB


# ---------------------------------------------------------------- placing people
_n_inst = [0]
_recent = []


def _instance(col, loc, rot, scale=1.0, parent=None):
    _n_inst[0] += 1
    e = bpy.data.objects.new(f"ag_{_n_inst[0]}", None)
    e.instance_type = "COLLECTION"
    e.instance_collection = col
    e.location = loc
    e.rotation_euler = (0, 0, rot)
    e.scale = (scale,) * 3
    e.empty_display_size = 0.3
    bpy.context.scene.collection.objects.link(e)
    if parent is not None:
        e.parent = parent
    return e


_near = {}                                               # (parent, 2 m cell) -> [(x, y, body)]


def _pick(kind, seed, loc=None, parent=None):
    """An agent of `kind` whose body is not used by anyone placed within 2 m (same parent) nor by the last
    few people placed: neighbours are never twins."""
    pool = LIB[kind]
    if POOL:
        by = {}
        for c in pool:
            by.setdefault(c.get("body", c.name), []).append(c)
        inter = [c for i in range(max(len(v) for v in by.values())) for v in by.values() if i < len(v)]
        pool = inter[:POOL]
    order = list(pool)
    random.Random(seed).shuffle(order)
    bodies = {c.get("body") for c in pool}
    K = min(5, max(0, len(bodies) - 1))
    recent = set(_recent[-K:]) if K else set()
    near = set()
    key = parent.name if parent is not None else ""
    if loc is not None:
        cx, cy = math.floor(loc[0] / 2.0), math.floor(loc[1] / 2.0)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for x, y, b in _near.get((key, cx + dx, cy + dy), ()):
                    if (x - loc[0]) ** 2 + (y - loc[1]) ** 2 < 4.0:
                        near.add(b)
    col = (next((c for c in order if c.get("body") not in near | recent), None)
           or next((c for c in order if c.get("body") not in near), None)
           or next((c for c in order if c.get("body") not in recent), order[0]))
    _recent.append(col.get("body"))
    del _recent[:-16]
    if loc is not None:
        _near.setdefault((key, math.floor(loc[0] / 2.0), math.floor(loc[1] / 2.0)), []).append((loc[0], loc[1], col.get("body")))
    return col


def person(kind, loc, facing, seed=0, scale=1.0, parent=None, frames=(0, FRAMES)):
    """An animated person of `kind` (see KINDS), facing like people.person (0 = +Y). Walkers move forward."""
    kind = ALIASES.get(kind, kind)
    col = _pick(kind, seed, loc, parent)
    e = _instance(col, loc, facing + math.pi, scale, parent)
    v = col.get("walk_speed")
    if v:
        fwd = Vector((-math.sin(facing), math.cos(facing), 0.0)) * v * scale
        f0, f1 = frames
        e.location = Vector(loc)
        e.keyframe_insert("location", frame=f0)
        e.location = Vector(loc) + fwd * (f1 - f0)
        e.keyframe_insert("location", frame=f1)
        for fc in (e.animation_data.action.fcurves if e.animation_data and e.animation_data.action else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    return e


def hauler(loc, facing, seed=0, scale=1.0, parent=None):
    """A rope hauler (Mixamo pull cycle) facing the pulling direction."""
    col = _pick("haul", seed, loc, parent)
    return _instance(col, loc, facing, scale, parent)


# people.person poses -> agent kinds ("pour" keeps the static template: its hand feeds the water stream)
POSE_KINDS = {"walk": ("walk", "walk2", "heavy"), "carry_head": ("carry",), "point": ("point",),
              "stand": ("talkA", "talkB", "point", "sweep", "pickup", "dig"),
              "lever": ("row", "row", "push"),        # only boat crews use "lever": they row
              "cheer": ("cheer", "cheer2", "cheer3"), "haul": ("haul",), "haul2": ("haul",),
              "mason": ("mason",), "pry": ("pry",), "scribe": ("scribe",), "overseer": ("overseer",),
              "carry_shoulder": ("carry_shoulder",)}
_STATIC = {}
HAND = {"wristL": (0.12, 0.38, 0.95), "wristR": (-0.12, 0.38, 0.95)}    # a hauler's hands, agent space (+Y forward)


def install(frames=(0, FRAMES)):
    """Route people.person() through the agents for every pose they cover, and give agents approximate
    joints (people.joint) so rope crews can hang their ropes from the haulers' hands."""
    if not _STATIC:
        _STATIC.update(person=P.person, joint=P.joint)

    def animated(body, pose, loc, facing, seed=0, scale=1.0, parent=None):
        kinds = POSE_KINDS.get(pose)
        if kinds is None:
            return _STATIC["person"](body, pose, loc, facing, seed=seed, scale=scale, parent=parent)
        if kinds == ("haul",):
            return hauler(loc, facing, seed=seed, scale=scale, parent=parent)
        return person(random.Random(seed).choice(kinds), loc, facing, seed=seed, scale=scale, parent=parent, frames=frames)

    def joint(p, name):
        if p.name.startswith("ag_"):
            m = Matrix.LocRotScale(p.location, p.rotation_euler.to_quaternion(), p.scale)
            return m @ Vector(HAND.get(name, (0.0, 0.0, 1.0)))
        return _STATIC["joint"](p, name)

    P.person = animated
    P.joint = joint
