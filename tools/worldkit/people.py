"""Random, dressed, rigged MPFB humans from a script (headless-safe).

    from worldkit import people
    rig = people.make_person(seed=7, location=(0, 0, 0), yaw_deg=90)

Uses MPFB's own randomizer (phenotype, skin, eyes, hair, clothes) with the `cmu_mb` rig so
CMU BVH mocap can be baked with worldkit.mocap. Asset packs live in
~/.config/blender/4.5/extensions/.user/user_default/mpfb/data (system assets + skins01).
"""
import math
import random

import addon_utils
import bpy

_MOD = "bl_ext.user_default.mpfb"
_state = {}


def _mpfb():
    if not _state:
        addon_utils.enable(_MOD, default_set=True)
        from bl_ext.user_default.mpfb.ui.new_human.randomize.randomizeproperties import scene_to_spec
        from bl_ext.user_default.mpfb.ui.new_human.randomize import characterbuilder
        from bl_ext.user_default.mpfb.services.randomizationservice import RandomizationService
        _state.update(scene_to_spec=scene_to_spec, cb=characterbuilder, RS=RandomizationService)
    return _state


def default_spec(subdiv=True, outfits="casual,work,sport", head_chance=0):
    """MPFB randomizer spec: cmu_mb rig, always dressed.

    The MakeHuman system clothes are whole outfits named *_casualsuitNN, *_worksuit01,
    *_elegantsuit01, *_sportsuit01, so they only match MPFB's full-body slot (default chance
    25%: most people would come out in shoes only). Here the full-body slot always fires and
    `outfits` picks which outfit families are allowed (keywords of the asset names).
    """
    m = _mpfb()
    RS = m["RS"]
    spec = m["scene_to_spec"](bpy.context.scene)
    spec["creation"]["rig"] = "cmu_mb"
    spec["creation"]["add_subdiv_modifier"] = subdiv
    clothes = {slot: RS.get_default_clothes_asset_spec(slot) for slot in RS.get_clothes_slots()}
    fb = clothes["full_body"]
    fb.update(enabled=True, chance=100, include_female="",
              include_any=",".join(f"{o.strip()}suit" for o in outfits.split(",") if o.strip()))
    clothes["feet"].update(enabled=True, chance=100)
    clothes["head"].update(enabled=head_chance > 0, chance=head_chance)
    spec["assets"]["clothes"] = clothes
    return spec


def _report(level, msg):
    if "ERROR" in str(level):
        print("[people]", level, msg)


def make_person(seed, location=(0, 0, 0), yaw_deg=0.0, spec=None, collection=None, subdiv=True):
    """Build one random person; returns the armature object (parent of body + clothes)."""
    m = _mpfb()
    spec = spec or default_spec(subdiv)
    if "discovery" not in m:
        m["discovery"] = m["cb"].build_discovery_context()
    rng = random.Random(seed)
    existing = set(bpy.data.objects)
    macro = m["RS"].randomize_macro_info_dict(spec, rng)
    body = m["cb"].build_character(spec, macro, rng, _report, m["discovery"])
    rig = body.parent or body
    rig.name = f"person_{seed}"
    rig.location = location
    rig.rotation_euler = (0, 0, math.radians(yaw_deg))
    if collection is not None:
        for ob in set(bpy.data.objects) - existing:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            collection.objects.link(ob)
    return rig
