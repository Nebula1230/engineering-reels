"""Cinema atmosphere for every shot of the pyramid reel (worldkit.atmosphere), one call per shot:

    import atmos_hq
    atmos_hq.install(seg, quality)            # in reel_gpu.build(), right after finish.render_preset(...)

Replaces the EXTRAS "haze" boxes of reel_gpu.py (big ray-marched boxes: 270 m volume steps, noisy and slow) with:
  - aerial perspective in the compositor (mist + position passes): grows with distance, thicker in the Nile valley,
    its colour taken from the sky in frame, so the far plateau melts into the horizon;
  - homogeneous soft-ellipsoid volumes (no ray marching): sun shafts where the sun is broken by something (the
    quarry rim at dawn, crowds and the ramp at golden hour, palm groves), low mist over the river and fields in
    the morning, a thin dust layer over the work zones;
  - heat shimmer on the distant ground at noon (C, D, E, H).
Coordinates below are the story_gpu.py layouts (site(h) work zones, the harbour, the Q quarry, the B river);
floodplain objects sit at VALLEY = -30 m in the terrain shots (lower_valley), the Q floodplain at -25 m.
"""
import bpy

from worldkit import atmosphere

VALLEY = -30.0                       # reel_gpu.VALLEY (floodplain of the terrain shots)
Q_PLAIN, Q_RIVER = -25.0, (-430.0, -255.0)


def _site_zone(h):
    """The ramp-foot work zone of build_reel_v2.site(h): (x0, x1, y0, y1)."""
    import geometry as G
    w_top = G.HALF * (1 - h / G.HEIGHT)
    yb = w_top + 2.2 * h + 40
    return (-60.0, 70.0, yb - 20.0, yb + 60.0), w_top, yb


def shots(bounds=None):
    """Per-shot settings. bounds: Q's pit box (x0, x1, y0, y1, z_floor, z_top). camera_far is only set where the
    ground ends close to the camera (Q: the quarry terrain stops ~2.6 km out); elsewhere the 20 km ground plane
    is far enough for the presets' visibility to fade it into the sky."""
    zA, wA, yA = _site_zone(62)
    zE, wE, yE = _site_zone(95)
    zF, wF, yF = _site_zone(138)
    zG, wG, yG = _site_zone(136)
    q = bounds or (-35.0, 35.0, -25.0, 25.0, -9.0, 6.0)
    return {
        # A hook, golden hour, sun ESE behind the camera: dust round the crew, shafts through the ramp-foot crowds
        # and over the ramp, the half-built pyramid hazed 300 m away
        "A": dict(preset="morning", regions=[
            dict(kind="dust", bounds=(40, 85, 300, 330, 0, 4), density=0.002),        # off the hero road (camera)
            dict(kind="shafts", bounds=(*zA, 0, 14), density=0.003),
            dict(kind="shafts", bounds=(-22, 22, wA + 15, yA, 0, 45), density=0.006)]),
        # Q Tura quarry, dawn: sun over the east rim into the dusty pit (ray-marched dust: the pit is small),
        # dust on the floor, low mist on the river and the fields below the hills (the crane-up ends there)
        "Q": dict(preset="morning", camera_far=2600, regions=[
            dict(kind="shafts", bounds=q, density=0.0025),
            dict(kind="dust", bounds=(q[0] + 4, q[1] - 4, q[2] + 4, q[3] - 4, q[4], q[4] + 2.5), density=0.0015),
            dict(kind="mist", bounds=(Q_RIVER[0] - 10, Q_RIVER[1] + 10, -900, 900, Q_PLAIN - 0.8), height=4.0),
            dict(kind="mist", bounds=(-1400, Q_RIVER[0] - 20, -900, 900, Q_PLAIN), height=3.0, density=0.005),
            dict(kind="mist", bounds=(-250, -130, -900, 900, Q_PLAIN), height=2.5, density=0.004)]),
        # B the Nile, morning: mist lying on the water and the north fields, light under the north-bank palms
        "B": dict(preset="morning", regions=[
            dict(kind="mist", bounds=(-700, 900, -70, 90, 0.4), height=2.0, density=0.002),
            dict(kind="mist", bounds=(-700, 900, 128, 220, 0.0), height=2.5, density=0.004),
            dict(kind="shafts", bounds=(-200, 300, 95, 135, 0, 22), density=0.006, anisotropy=0.6)]),
        # C harbour drone, noon: dust over the quay crowd, shimmer over the floodplain and the plateau
        "C": dict(preset="morning", regions=[
            dict(kind="dust", bounds=(285, 340, 155, 305, VALLEY, VALLEY + 4))]),
        # D wet sand, noon close-up: a thin dust layer at the crew, shimmer at the stepped pyramid's base (240 m)
        "D": dict(preset="morning", regions=[
            dict(kind="dust", bounds=(-22, 8, -9, 10, 0, 2.5), density=0.002)]),   # 0.006: a white bank over the sledge
        # E pull back over hundreds of sledges, noon: dust over the teams and the ramp foot
        "E": dict(preset="morning", regions=[
            dict(kind="dust", bounds=(-170, 270, 190, 470, 0, 6), density=0.0015),
            dict(kind="dust", bounds=(*zE, 0, 10), density=0.0025)]),     # preview: 0.006 read as white blobs
        # F timelapse (animated Nishita sky): haze colour follows the sky in frame; a light dust layer, no shimmer
        "F": dict(preset="morning", shimmer=0.0, regions=[
            dict(kind="dust", bounds=(-60, 250, yF - 30, yF + 130, 0, 6), density=0.003)]),
        # G summit cheer, golden hour looking east: the valley haze (height falloff) over harbour, fields and Nile;
        # dust over the north work zone below
        "G": dict(preset="golden_hour", regions=[
            dict(kind="dust", bounds=(-60, 250, yG - 30, yG + 130, 0, 6), density=0.004),
            dict(kind="dust", bounds=(285, 340, 155, 305, VALLEY, VALLEY + 4), density=0.003)]),
        # H white pyramid, noon aerial: light through the palm groves on the valley edge, dust at the causeway work,
        # shimmer on the distant desert
        "H": dict(preset="noon", regions=[
            dict(kind="shafts", bounds=(280, 440, -420, -45, VALLEY, VALLEY + 22), density=0.005),
            dict(kind="dust", bounds=(120, 245, -65, 65, 0, 4), density=0.003)]),
        # I today, sunrise: low dawn mist on the floodplain and a thin ground haze on the plateau
        "I": dict(preset="dawn", regions=[
            dict(kind="mist", bounds=(330, 2400, -1500, 1500, VALLEY), height=6.0, density=0.006),
            dict(kind="mist", bounds=(-1500, 280, -1500, 1500, 0.0), height=5.0, density=0.0018, patches=8)]),
        # J a Cairo street, morning: light aerial perspective, a little street dust in the low sun
        "J": dict(preset="morning", camera_far=300, regions=[
            dict(kind="dust", bounds=(-12, 12, -10, 2, 0, 3), density=0.002)]),
    }


def install(seg, quality="gpu_final", bounds=None, scene=None):
    """Build the atmosphere of shot `seg` (call after the sky, the camera, the terrain and render_preset).
    Q: bounds = the pit box (x0, x1, y0, y1, z_floor, z_top); default: story_gpu.HERO['atmos_bounds']."""
    scene = scene or bpy.context.scene
    if seg == "Q" and bounds is None:
        try:
            import story_gpu
            bounds = story_gpu.HERO.get("atmos_bounds")
        except ImportError:
            bounds = None
    cfg = dict(shots(bounds)[seg])
    preset = cfg.pop("preset")
    return atmosphere.apply(scene, preset=preset, quality=quality, z_ref=0.0, **cfg)
