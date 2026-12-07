"""Surreal Loop Room plug-ins: its hero units and its 8 zones, registered so the asset modeling stage
(worldkit.modeling, job.py --assets) can build, deepen, check and review each one on its own before any render."""
import os
import sys

from worldkit.registry import P, register

HERE = os.path.dirname(os.path.abspath(__file__))
LIC = "procedural + Poly Haven textures (CC0)"


def _rooms():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import rooms
    return rooms


@register("loop_room.books", doc="The library's 32 book variants on a line (worldkit.interiors.book_variants).",
          licence=LIC, stage="shot")
def books(ctx):
    import bpy
    from worldkit import interiors
    out, x = [], 0.0
    for i, me in enumerate(interiors.book_variants(32, seed=11)):
        ob = bpy.data.objects.new(f"book{i}", me)
        bpy.context.collection.objects.link(ob)
        t = me["wk_book"][0]
        ob.location = (x + t / 2, 0.0, 0.0)
        x += t + 0.03
        out.append(ob)
    return out


@register("loop_room.crane", doc="The paper crane that flies through the eight rooms (worldkit.paper.crane).",
          licence=LIC)
def crane(ctx):
    return _rooms().crane()


@register("loop_room.portal", doc="The arched doorway between two zones (worldkit.prims.arch_portal).", licence=LIC)
def portal(ctx):
    R = _rooms()
    ob = R.prims.arch_portal("portal", 2.7, 4.3, R.W, R.H, 0.6, mat=R.mat_ph("portal_stone", "large_sandstone_blocks",
                             1.5, bright=0.85), trim=R.mat_marble())
    return ob


@register("loop_room.escher_flight", doc="An Escher room set piece: a flight with its landing, balustrade, an open "
          "door and a plant (worldkit.interiors.stair, doorway).", licence=LIC)
def escher_flight(ctx):
    return _rooms().escher_flight()


@register("loop_room.tide_column", doc="The pillar tide's unit: a fluted column with a Doric capital, 3 m, no base "
          "(it slides out of a slot; worldkit.prims.column).", licence=LIC)
def tide_column(ctx):
    return _rooms().tide_column()


@register("loop_room.neon_ring", doc="A neon halo ring, 1.9 m radius, in its channel with wall mounts.", licence=LIC)
def neon_ring(ctx):
    return _rooms().neon_ring(0)


@register("loop_room.door_frame", doc="A lone door frame with its open leaf.", licence=LIC)
def door_frame(ctx):
    return _rooms().door_frame()


@register("loop_room.bust", doc="The shatter hall's sculpture before it breaks (marble).", licence=LIC)
def bust(ctx):
    return _rooms().bust()


@register("loop_room.vessel", doc="One of the shatter hall's painted vessels (rooms.VESSELS, worldkit.vessels).",
          params={"name": P("str", "amphora_dipylon")}, licence="procedural (worldkit)")
def vessel(ctx, name):
    return _rooms().make_vessel(name, name)


@register("loop_room.zone", doc="One zone of the ring corridor at its place (shell, lights, content, portal, review "
          "cameras inside).", params={"k": P("int", 0, range=(0, 7))}, licence=LIC, cost="cpu-heavy")
def zone(ctx, k):
    R = _rooms()
    R.world()
    return R.zone(k)
