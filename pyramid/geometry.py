"""Great Pyramid of Khufu: exterior and interior spaces from published survey values.

Frame: origin at the centre of the base, x = east, y = north, z = up, metres.
Values: Petrie (1883) via Britannica / standard cross-sections; the Big Void from Morishima et al.
(Nature 2017) and the North Face Corridor from Procureur et al. (Nat. Commun. 2023).
Positions of the voids are APPROXIMATE (published as regions, not exact boxes): labelled in the video.
Run `python3 geometry.py` to validate (every space inside the envelope, slopes and lengths as published).
"""
import math

BASE = 230.33                # side of the base (m)
HEIGHT = 146.6               # original height (m)
HEIGHT_TODAY = 138.5         # without the lost capstone/top courses
HALF = BASE / 2
SLOPE = math.atan(HEIGHT / HALF)          # face angle, ~51.84 deg
PASSAGE_X = 7.29             # the passages run ~7.3 m east of the N-S centre line (Petrie)


def half_width(z):
    """Half-width of the (casing) envelope at height z."""
    return HALF * (1 - z / HEIGHT)


def north_face_y(z):
    return half_width(z)


def along(p, deg_down_south, length):
    """Move from p along a N-S passage descending (deg>0) or ascending (deg<0) toward the south."""
    a = math.radians(deg_down_south)
    return (p[0], p[1] - length * math.cos(a), p[2] - length * math.sin(a))


# --- passages (floor centre-line points) ---
ENTRANCE_Z = 16.9
ENTRANCE = (PASSAGE_X, north_face_y(ENTRANCE_Z), ENTRANCE_Z)
DESC_ANGLE = 26.5
ASC_JUNCTION = along(ENTRANCE, DESC_ANGLE, 28.2)          # ascending passage leaves the descending one here
ASC_ANGLE = 26.0
ASC_LEN = 39.3
GALLERY_START = along(ASC_JUNCTION, -ASC_ANGLE, ASC_LEN)
GALLERY_LEN = 46.68
GALLERY_END = along(GALLERY_START, -ASC_ANGLE, GALLERY_LEN)
GALLERY_HEIGHT = 8.6         # vertical height of the walls (floor to roof, measured vertically)
GALLERY_W_FLOOR = 2.06       # between the walls at floor level
GALLERY_W_TOP = 1.04
GALLERY_RAMP_W, GALLERY_RAMP_H = 0.52, 0.61
GALLERY_WALL_H = 2.29        # vertical wall before the corbelling
GALLERY_CORBELS = 7

KINGS_FLOOR_Z = GALLERY_END[2] + 0.9       # a step up at the top of the gallery
KINGS = dict(x0=PASSAGE_X - 10.47 + 1.6, x1=PASSAGE_X + 1.6, y0=GALLERY_END[1] - 8.4 - 5.23, y1=GALLERY_END[1] - 8.4,
             z0=KINGS_FLOOR_Z, z1=KINGS_FLOOR_Z + 5.84)
RELIEVING = [dict(x0=KINGS["x0"], x1=KINGS["x1"], y0=KINGS["y0"], y1=KINGS["y1"],
                  z0=KINGS["z1"] + 0.6 + i * 2.25, z1=KINGS["z1"] + 0.6 + i * 2.25 + (0.9 if i < 4 else 2.4))
             for i in range(5)]          # five low chambers; the top one has a gabled roof (approximated)
QUEENS = dict(x0=-2.87, x1=2.88, y0=-2.6, y1=2.6, z0=GALLERY_START[2] - 0.5, z1=GALLERY_START[2] - 0.5 + 4.7,
              apex=GALLERY_START[2] - 0.5 + 6.23)
QUEENS_PASSAGE = dict(x0=PASSAGE_X - 0.53, x1=PASSAGE_X + 0.53, y0=QUEENS["y1"], y1=GALLERY_START[1],
                      z0=QUEENS["z0"], z1=QUEENS["z0"] + 1.17)

# --- the discoveries (APPROXIMATE boxes) ---
# Big Void: >= 30 m long, cross-section similar to the Grand Gallery, above it (Nature 2017).
GALLERY_MID = tuple((a + b) / 2 for a, b in zip(GALLERY_START, GALLERY_END))
BIG_VOID = dict(x0=PASSAGE_X - 1.0, x1=PASSAGE_X + 1.0, y0=GALLERY_MID[1] - 15, y1=GALLERY_MID[1] + 15,
                z0=GALLERY_MID[2] + 18, z1=GALLERY_MID[2] + 18 + 8.0)
# North Face Corridor: ~9 m long, ~2 x 2 m, behind the chevrons ~7 m above the entrance (Nat. Commun. 2023).
NFC_Z = ENTRANCE_Z + 6.7
NFC = dict(x0=PASSAGE_X - 1.0, x1=PASSAGE_X + 1.0, y0=north_face_y(NFC_Z) - 9.0 - 3.2, y1=north_face_y(NFC_Z) - 3.2,
           z0=NFC_Z, z1=NFC_Z + 2.0)

SPACES = {"kings": KINGS, "queens": QUEENS, "queens_passage": QUEENS_PASSAGE, "big_void": BIG_VOID, "nfc": NFC,
          **{f"relieving_{i + 1}": r for i, r in enumerate(RELIEVING)}}


def inside(x, y, z, margin=0.0):
    w = half_width(z)
    return z >= -40 and abs(x) <= w - margin and abs(y) <= w - margin


def box_corners(b):
    return [(x, y, z) for x in (b["x0"], b["x1"]) for y in (b["y0"], b["y1"]) for z in (b["z0"], b.get("apex", b["z1"]))]


def validate():
    ok = True
    def check(name, cond, info=""):
        nonlocal ok
        print(f"  {'OK ' if cond else 'BAD'} {name} {info}")
        ok &= cond
    print(f"face slope {math.degrees(SLOPE):.2f} deg (published 51.84)")
    check("slope", abs(math.degrees(SLOPE) - 51.84) < 0.05)
    check("entrance on the north face", abs(ENTRANCE[1] - north_face_y(ENTRANCE_Z)) < 1e-9, f"y={ENTRANCE[1]:.1f} z={ENTRANCE_Z}")
    check("gallery starts ~21-22 m up", 20.5 < GALLERY_START[2] < 23, f"z={GALLERY_START[2]:.1f}")
    check("gallery top ends near the pyramid's axis", abs(GALLERY_END[1]) < 4, f"y={GALLERY_END[1]:.1f}")
    check("King's Chamber floor ~43 m", 42 < KINGS_FLOOR_Z < 44.5, f"z={KINGS_FLOOR_Z:.1f}")
    for name, b in SPACES.items():
        m = min(half_width(z) - max(abs(x), abs(y)) for x, y, z in box_corners(b))
        check(f"{name} inside the envelope", m > (0.5 if name == "nfc" else 3), f"(min stone cover {m:.1f} m)")
    for p, name in ((ASC_JUNCTION, "junction"), (GALLERY_START, "gallery start"), (GALLERY_END, "gallery end")):
        check(f"{name} inside", inside(*p, margin=3), f"({p[1]:.1f}, {p[2]:.1f})")
    gap = BIG_VOID["z0"] - (GALLERY_MID[2] + GALLERY_HEIGHT)
    check("Big Void above the gallery roof", gap > 0, f"(gap {gap:.1f} m)")
    print("VALID" if ok else "INVALID")
    return ok


if __name__ == "__main__":
    validate()
