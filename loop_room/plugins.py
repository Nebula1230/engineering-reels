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


@register("loop_room.books", doc="The 12 book variants on a line (one view each on the review sheet).",
          licence=LIC, stage="shot")
def books(ctx):
    R = _rooms()
    out = []
    for i in range(12):
        b = R.book(i)
        b.location = (i * 0.45, 0.0, 0.0)
        out.append(b)
    return out


@register("loop_room.bookshelf", doc="Open shelving, 10 m, 4 boards.", licence=LIC)
def bookshelf(ctx):
    return _rooms().bookshelf()


@register("loop_room.stair_flight", doc="A free-standing stone flight of 10 steps.", licence=LIC)
def stair_flight(ctx):
    return _rooms().stair_flight()


@register("loop_room.pillar", doc="A granite pillar unit, 1 m tall (scaled by the tide).", licence=LIC)
def pillar(ctx):
    return _rooms().pillar()


@register("loop_room.neon_ring", doc="A neon halo ring, 1.9 m radius.", licence=LIC)
def neon_ring(ctx):
    return _rooms().neon_ring(0)


@register("loop_room.door_frame", doc="A lone door frame with its open leaf.", licence=LIC)
def door_frame(ctx):
    return _rooms().door_frame()


@register("loop_room.bust", doc="The shatter hall's sculpture before it breaks (marble).", licence=LIC)
def bust(ctx):
    return _rooms().bust()


@register("loop_room.zone", doc="One zone of the ring corridor at its place (shell, lights, content, portal, review "
          "cameras inside).", params={"k": P("int", 0, range=(0, 7))}, licence=LIC, cost="cpu-heavy")
def zone(ctx, k):
    R = _rooms()
    R.world()
    return R.zone(k)
