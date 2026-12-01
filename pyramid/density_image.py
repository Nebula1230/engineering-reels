"""Simulated muography from a detector in the Queen's Chamber (row 8, "too many muons").

The idea of the real method (Morishima et al., Nature 2017), simplified and LABELLED "simulated":
  1. for every viewing direction, measure the stone crossed between the detector and the sky
     (our validated geometry: envelope minus every known room, with or without the Big Void);
  2. muon rate ~ cos^2(zenith) * exp(-stone / LAMBDA)   (simplified attenuation, LAMBDA chosen for readability);
  3. "observed" = Poisson counts WITH the void; "expected" = the model with known rooms only;
  4. show observed / expected per angular bin: the void appears as an excess band.

  python3 density_image.py out/stills/density.png [--frac 1.0]   (--frac < 1: image still building up)
"""
import math
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geometry as G  # noqa: E402

LAMBDA = 55.0                     # m of stone (simplified)
EXPOSURE = 2500.0                 # mean counts per bin at zero stone (sets the Poisson noise)
BINS_X, BINS_Y = 54, 96           # angular bins (blocky, like a real detector's binning)
FOV_X, FOV_Y = 40.0, 70.0         # degrees across the image
CENTER_EL, CENTER_AZ = 58.0, 8.0  # looking up and north (toward the gallery / void region)

Q = G.QUEENS
DET = np.array([(Q["x0"] + Q["x1"]) / 2, (Q["y0"] + Q["y1"]) / 2, Q["z0"] + 1.0])


def boxes(with_void):
    """Known cavities as oriented boxes (centre, 3 unit axes, half sizes)."""
    out = []
    def aabb(b):
        c = np.array([(b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2, (b["z0"] + b.get("apex", b["z1"])) / 2])
        h = np.array([(b["x1"] - b["x0"]) / 2, (b["y1"] - b["y0"]) / 2, (b.get("apex", b["z1"]) - b["z0"]) / 2])
        out.append((c, np.eye(3), h))
    def sloped(p0, length, ang, w, h):
        a = math.radians(ang)
        d = np.array([0, -math.cos(a), math.sin(a)])
        up = np.array([0, math.sin(a), math.cos(a)])
        c = np.array(p0) + d * length / 2 + np.array([0, 0, h / 2])
        out.append((c, np.stack([np.array([1.0, 0, 0]), d, up]), np.array([w / 2, length / 2, h * math.cos(a) / 2])))
    for b in [G.KINGS, G.QUEENS, G.QUEENS_PASSAGE] + G.RELIEVING:
        aabb(b)
    sloped(G.GALLERY_START, G.GALLERY_LEN, G.ASC_ANGLE, G.GALLERY_W_FLOOR, G.GALLERY_HEIGHT)
    sloped(G.ASC_JUNCTION, G.ASC_LEN, G.ASC_ANGLE, 1.05, 1.2)
    if with_void:
        aabb(G.BIG_VOID)
    return out


def stone_crossed(dirs, cavities, step=0.4, tmax=260.0):
    """Length of stone along each ray from the detector until it leaves the pyramid."""
    n = dirs.shape[0]
    stone = np.zeros(n)
    alive = np.ones(n, bool)
    for t in np.arange(step / 2, tmax, step):
        p = DET + dirs * t
        w = G.HALF * (1 - p[:, 2] / G.HEIGHT)
        inside = (np.abs(p[:, 0]) <= w) & (np.abs(p[:, 1]) <= w) & (p[:, 2] >= 0)
        alive &= inside
        if not alive.any():
            break
        hollow = np.zeros(n, bool)
        for c, ax, h in cavities:
            local = (p - c) @ ax.T
            hollow |= np.all(np.abs(local) <= h, axis=1)
        stone += step * (alive & ~hollow)
    return stone


def main():
    out = sys.argv[1]
    if "--sequence" in sys.argv:          # out = folder; frames f_####.png from t0..t1 (s), build-up until t_full
        t0, t1, t_full = (float(x) for x in sys.argv[sys.argv.index("--sequence") + 1].split(","))
        os.makedirs(out, exist_ok=True)
        render_sequence(out, t0, t1, t_full)
        return
    frac = float(sys.argv[sys.argv.index("--frac") + 1]) if "--frac" in sys.argv else 1.0
    render(out, frac)


def render_sequence(folder, t0, t1, t_full, fps=30):
    for f in range(round(t0 * fps), round(t1 * fps)):
        u = min(1.0, max(0.0, (f / fps - t0) / (t_full - t0)))
        render(os.path.join(folder, f"f_{f:04d}.png"), u ** 0.8, quiet=True)
    print("wrote sequence", folder)


_CACHE = {}


def render(out, frac, quiet=False):
    # bin centres -> directions (az measured clockwise from north, el above horizon)
    gx = np.radians(CENTER_AZ + (np.arange(BINS_X) + 0.5 - BINS_X / 2) * FOV_X / BINS_X)
    gy = np.radians(CENTER_EL + (BINS_Y / 2 - np.arange(BINS_Y) - 0.5) * FOV_Y / BINS_Y)
    AZ, EL = np.meshgrid(gx, gy)
    dirs = np.stack([np.sin(AZ) * np.cos(EL), np.cos(AZ) * np.cos(EL), np.sin(EL)], -1).reshape(-1, 3)
    if "stone" not in _CACHE:
        _CACHE["stone"] = (stone_crossed(dirs, boxes(False)), stone_crossed(dirs, boxes(True)))
    known, actual = _CACHE["stone"]
    cos2 = np.clip(dirs[:, 2], 0, 1) ** 2
    expected = EXPOSURE * cos2 * np.exp(-known / LAMBDA)
    rng = np.random.default_rng(2017)
    observed = rng.poisson(EXPOSURE * cos2 * np.exp(-actual / LAMBDA))
    ratio = (observed / np.maximum(expected, 1e-9)).reshape(BINS_Y, BINS_X)
    sig = ((observed - expected) / np.sqrt(np.maximum(expected, 1))).reshape(BINS_Y, BINS_X)
    if not quiet:
        print(f"stone crossed: {known.min():.0f}-{known.max():.0f} m; void bins: {(actual < known - 0.5).sum()} "
              f"; max excess {np.nanmax(ratio):.2f}x, max significance {np.nanmax(sig):.1f} sigma")
    # smooth significance a little (3x3) so the band reads at phone size
    s = np.pad(sig, 1, mode="edge")
    sig = sum(s[i:i + BINS_Y, j:j + BINS_X] for i in range(3) for j in range(3)) / 9
    # colour: deep navy (deficit/noise) -> cyan -> white (excess)
    v = np.clip((sig + 1.0) / 6.0, 0, 1)
    stops = np.array([[0.01, 0.02, 0.06], [0.03, 0.12, 0.30], [0.10, 0.55, 0.85], [0.75, 0.95, 1.0], [1.0, 1.0, 1.0]])
    x = v * (len(stops) - 1)
    i0 = np.clip(x.astype(int), 0, len(stops) - 2)
    f = (x - i0)[..., None]
    rgb = stops[i0] * (1 - f) + stops[i0 + 1] * f
    # "building up": only the first frac of bins (raster order, like an exposure accumulating) are shown
    order = np.random.default_rng(7).permutation(BINS_X * BINS_Y)
    hidden = np.ones(BINS_X * BINS_Y, bool)
    hidden[order[: int(frac * BINS_X * BINS_Y)]] = False
    rgb.reshape(-1, 3)[hidden] = stops[0]
    # upscale (blocky bins) with a thin grid, to 1080x1920
    img = np.kron(rgb, np.ones((20, 20, 1)))
    img[::20, :, :] *= 0.55
    img[:, ::20, :] *= 0.55
    img = (np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)
    ff = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wankel", "node_modules", "ffmpeg-static", "ffmpeg")
    subprocess.run([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{img.shape[1]}x{img.shape[0]}",
                    "-i", "-", out], input=img.tobytes(), check=True)
    if not quiet:
        print("wrote", out)


if __name__ == "__main__":
    main()
