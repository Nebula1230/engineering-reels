"""Python port of geometry.js (exact Wankel kinematics). Keep the two in sync;
check_port.mjs compares them numerically."""
import math

R = 7.0
E = 1.0
FLANK_SAG = 0.95
TAU = math.pi * 2
PHASES = ['intake', 'compression', 'power', 'exhaust']


def housing_point(t):
    return (E * math.cos(3 * t) + R * math.cos(t), E * math.sin(3 * t) + R * math.sin(t))


def housing_normal(t):
    dx = -3 * E * math.sin(3 * t) - R * math.sin(t)
    dy = 3 * E * math.cos(3 * t) + R * math.cos(t)
    n = math.hypot(dx, dy)
    return (dy / n, -dx / n)


def rotor_centre(a):
    return (E * math.cos(a), E * math.sin(a))


def apex_angle(a, k):
    return a / 3 + k * TAU / 3


def flank_local(k, n=48):
    p0 = (R * math.cos(k * TAU / 3), R * math.sin(k * TAU / 3))
    p1 = (R * math.cos((k + 1) * TAU / 3), R * math.sin((k + 1) * TAU / 3))
    half = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 2
    s = FLANK_SAG
    rad = (half * half + s * s) / (2 * s)
    mid = (k + 0.5) * TAU / 3
    c_dist = R / 2 + s - rad
    cx, cy = c_dist * math.cos(mid), c_dist * math.sin(mid)
    a0 = math.atan2(p0[1] - cy, p0[0] - cx)
    a1 = math.atan2(p1[1] - cy, p1[0] - cx)
    while a1 < a0:
        a1 += TAU
    return [(cx + rad * math.cos(a0 + (a1 - a0) * i / n), cy + rad * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def rotor_outline_local(n=48):
    pts = []
    for k in range(3):
        pts += flank_local(k, n)[:-1]
    return pts


def to_world(local, a):
    cx, cy = rotor_centre(a)
    r = a / 3
    c, s = math.cos(r), math.sin(r)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in local]


def chamber_polygon(a, k, n=64):
    """Housing arc apex k -> apex k+1 (n+1 pts), then flank back (n-1 pts). Always 2n points."""
    t0 = apex_angle(a, k)
    wall = [housing_point(t0 + (TAU / 3) * i / n) for i in range(n + 1)]
    flank = list(reversed(to_world(flank_local(k, n), a)))
    return wall + flank[1:-1]


def area_centroid(pts):
    A = cx = cy = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        f = x0 * y1 - x1 * y0
        A += f
        cx += (x0 + x1) * f
        cy += (y0 + y1) * f
    A /= 2
    return abs(A), cx / (6 * A), cy / (6 * A)


def chamber_phase(a, k):
    _, cx, cy = area_centroid(chamber_polygon(a, k, 32))
    ang = (math.atan2(cy, cx) + math.pi / 2) % TAU
    q = int(ang // (math.pi / 2))
    return PHASES[q], (ang % (math.pi / 2)) / (math.pi / 2), ang


def gear_profile(n, pitch, m, internal):
    pts = []
    N = n * 16
    for i in range(N):
        phi = i / N * TAU
        w = max(-1.0, min(1.0, 1.7 * math.cos(n * phi)))
        out, inn = (1.25 * m, m) if internal else (m, 1.25 * m)
        r = pitch + out * w if w > 0 else pitch + inn * w
        pts.append((r * math.cos(phi), r * math.sin(phi)))
    return pts
