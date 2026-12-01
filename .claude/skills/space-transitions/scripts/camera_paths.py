"""Camera-path maths for smooth transitions across scales (pure Python, usable inside or outside Blender).

Key ideas:
- Fly scales in LOG distance: d(u) = exp(lerp(ln d0, ln d1, ease(u))). Linear distance makes the start crawl
  and the end teleport; log distance feels like constant speed from 1,000 km to a billion light-years.
- Join segments with continuous velocity: Catmull-Rom through keyframes (in log space for distance),
  never ease-in/ease-out at every key (that "stop-and-go" reads as cuts).
- Hand-offs between separately built scenes: end shot A with the next subject as a point at screen position p
  and angular size s; start shot B with the camera placed so the same subject sits at p with size s.
"""
import math

def ease_in_out(u, power=2.0):
    u = min(max(u, 0.0), 1.0)
    return 0.5 * (2 * u) ** power if u < 0.5 else 1 - 0.5 * (2 * (1 - u)) ** power

def log_lerp(d0, d1, u):
    """Distance at fraction u of a scale flight (constant perceived speed)."""
    return math.exp(math.log(d0) + (math.log(d1) - math.log(d0)) * u)

def catmull_rom(p0, p1, p2, p3, s):
    s2, s3 = s * s, s * s * s
    return 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s2 + (-p0 + 3 * p1 - 3 * p2 + p3) * s3)

def keyed(keys, t, log_index=None):
    """keys: [(t, v0, v1, ...)], sorted by t. Returns the interpolated tuple at time t with velocity-continuous
    Catmull-Rom; values at index `log_index` (e.g. distance) are interpolated in log space."""
    i = 0
    while i < len(keys) - 2 and t > keys[i + 1][0]:
        i += 1
    k = [keys[max(i - 1, 0)], keys[i], keys[i + 1], keys[min(i + 2, len(keys) - 1)]]
    s = min(max((t - k[1][0]) / (k[2][0] - k[1][0]), 0.0), 1.0)
    out = []
    for j in range(1, len(keys[0])):
        if log_index is not None and j == log_index:
            out.append(math.exp(catmull_rom(*[math.log(x[j]) for x in k], s)))
        else:
            out.append(catmull_rom(*[x[j] for x in k], s))
    return tuple(out)

def angular_size(radius, distance):
    return 2 * math.atan2(radius, distance)

def distance_for_angular_size(radius, ang):
    """Distance at which a sphere of `radius` subtends `ang` radians: used to match apparent size at a hand-off."""
    return radius / math.tan(ang / 2)

def handoff_distance(radius_a, dist_a, radius_b):
    """Shot A ends with subject A (radius_a) at dist_a. To start shot B with subject B the SAME apparent size, put the
    camera at this distance from B. Also keep the same screen position and lens (see SKILL.md)."""
    return distance_for_angular_size(radius_b, angular_size(radius_a, dist_a))

def counter_log(t, t0, t1, v0, v1):
    """A counter that climbs smoothly through orders of magnitude (e.g. 1.3 s -> 13.8 Gyr) during a transition."""
    u = ease_in_out((t - t0) / (t1 - t0), 1.6)
    return log_lerp(v0, v1, u)

def format_lookback(seconds):
    """Human label for a light-travel time: '1.3 s', '8 min 20 s', '4.2 years', '2.5 million years', '13.8 billion years'."""
    y = seconds / 31557600.0
    if seconds < 60: return f'{seconds:.1f} s'
    if seconds < 3600: m, s = divmod(int(round(seconds)), 60); return f'{m} min {s:02d} s'
    if seconds < 86400 * 2: return f'{seconds / 3600:.1f} h'
    if y < 1: return f'{seconds / 86400:.0f} days'
    if y < 1e3: return f'{y:.1f} years' if y < 10 else f'{y:.0f} years'
    if y < 1e6: return f'{y / 1e3:.0f} thousand years'
    if y < 1e9: return f'{y / 1e6:.1f} million years'
    return f'{y / 1e9:.1f} billion years'

if __name__ == '__main__':
    # self-test: log flight is geometric, hand-off preserves apparent size, keyed() hits its keys
    assert abs(log_lerp(1, 100, 0.5) - 10) < 1e-9
    a = angular_size(1737, 20000); d = handoff_distance(1737, 20000, 696000)
    assert abs(angular_size(696000, d) - a) < 1e-12
    keys = [(0, 1.0, 10.0), (1, 2.0, 1000.0), (2, 3.0, 1e6)]
    assert all(abs(keyed(keys, k[0], log_index=2)[1] - k[2]) / k[2] < 1e-9 for k in keys)
    print('camera_paths self-test OK:', format_lookback(1.28), '|', format_lookback(499), '|', format_lookback(4.24 * 31557600), '|', format_lookback(13.8e9 * 31557600))
