"""Built world, GPU edition: boats and the workers' town with real construction detail (replaces the boxes).

    import world_hq as W
    W.install(R)           # R = build_reel_v2: R.boat and R.town now build the detailed versions

The builders live in the engine kit worldkit.kits.egypt_ok (boats, settlement, materials); this file wires
them to build_reel_v2 (its hull, deck, cargo and crew under the kit's boat; its smoke over the bakeries), to
the animated agents (rowers) and to build_still's texture materials, and keeps the old names as aliases.

Boats (Old Kingdom cargo boats, after the Khufu boat and the Wadi al-Jarf finds): planked hull and deck,
gunwale rails, two steering oars, side oars with rowers facing the stern, mast stays and sheets, a deck cabin
of wood and reed mats on the big boats. The original hull, mast, sail and cargo from build_reel_v2 are kept.

Town (after the excavated workers' town, Heit el-Ghurab): mud-brick or plastered houses with door openings
and wooden lintels, roofs of palm logs and mud with a parapet and protruding beams, window slits;
bakeries with domed ovens, stacks of bell-shaped bread moulds, storage jars and smoke.
Everything is procedural geometry with Poly Haven scans (CC0); nothing AI-generated.
"""
import bpy

import build_still as S
from worldkit.kits.egypt_ok import _base as EKB
from worldkit.kits.egypt_ok import boats as KB
from worldkit.kits.egypt_ok import materials as KM
from worldkit.kits.egypt_ok import settlement as KT

_ORIG = {}


def _agents():
    """The agents module when its library is loaded (reel_gpu), else None (Eevee builds, tests)."""
    try:
        import agents as A
    except ImportError:
        return None
    return A if A.LIB.get("row") else None


def _person(kind, loc, facing, seed):
    """A posed person (people.py) where no animated agent is available."""
    import people as P
    return P.person(None, kind, loc, facing, seed=seed)


EKB.configure(pbr=lambda *a, **k: S.pbr(*a, **k), agents=_agents, person=_person)

# materials (worldkit.kits.egypt_ok.materials)
_mat = KM._mat
planks, rough_wood, mudbrick, plaster, roof_mud = KM.planks, KM.rough_wood, KM.mudbrick, KM.plaster, KM.roof_mud
reed_mat, linen = KM.reed_mat, KM.linen
_cyl = KB.cyl

# ---------------------------------------------------------------- boats (worldkit.kits.egypt_ok.boats)
WATER_Z = KB.WATER_Z                              # build_reel_v2.water(): surface 0.4 m above the boat origin
NOMINAL_HANDS = KB.NOMINAL_HANDS
IDLE_KINDS = KB.IDLE_KINDS
LIFT = KB.LIFT
ROW_STATS = KB.ROW_STATS                          # same dict: water_hq reports W.ROW_STATS
_TRACKS = KB._TRACKS
_noise, _oar_mesh, _hands, _synthetic_hands = KB._noise, KB._oar_mesh, KB._hands, KB._synthetic_hands
_rower, _grips, _grip_mean, _rig, _oar_keys = KB._rower, KB._grips, KB._grip_mean, KB._rig, KB._oar_keys
bring_to_life = KB.bring_to_life


def boat(name, loc, heading, L=20.0, cargo=4, crew=5, sail=True, seed=0, white=True):
    """The kit's Old Kingdom boat on build_reel_v2's hull, deck, cargo and deck crew; nobody of the deck crew is left
    standing inside the cargo or the cabin (rowers stay at their oars)."""
    root = KB.boat(name, loc, heading, L=L, cargo=cargo, crew=crew, sail=sail, seed=seed, white=white, base=_ORIG["boat"])
    A = _agents()
    if A is not None:
        objs = list(root.children_recursive)
        crew_ = [o for o in objs if getattr(o, "instance_collection", None) is not None
                 and o.instance_collection.get("kind") != "row"]
        solid = [o for o in objs if o.type == "MESH" and (o.name.startswith(f"{name}_cargo") or o.name == f"{name}_cabin")]
        deck = bpy.data.objects.get(f"{name}_deck")
        A.AG.clear_people(crew_, solid, radius=0.3, within=deck)
    return root


# ---------------------------------------------------------------- town (worldkit.kits.egypt_ok.settlement)
_house = KT.house_shell                           # detail_hq.install swaps in its detailed house
_jar = KT.jar
_bakery = KT.bakery


def town(cx, cy, rows=6, cols=7, seed=0):
    KT.town(cx, cy, rows=rows, cols=cols, seed=seed, smoke=_ORIG["smoke"], house=lambda *a: _house(*a))


def install(R):
    """Route build_reel_v2's boat() and town() to the detailed versions."""
    if not _ORIG:
        _ORIG.update(boat=R.boat, town=R.town, smoke=R.smoke)
    R.boat = boat
    R.town = town
