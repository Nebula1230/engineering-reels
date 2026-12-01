#!/usr/bin/env python3
"""Objective checks for a rendered still: what we otherwise judge by eye.

  python check_still.py image.png [image2.png ...] [--glowing] [--json]
  --hue 10-35: intended hero hue range in degrees (red-orange 10-35, yellow 40-60, blue 200-240)
  --glowing: the hero is self-luminous (star, nebula, disc) -> also check its colour saturation and brightness

Needs numpy (e.g. ~/Documents/engineering-reels/tools/piper-venv/bin/python) and ffmpeg
(FFMPEG env var, default: the project's ffmpeg-static). Reports per image:
  size            must be 1080x1920 for Reels
  clipped_white   % of pixels with all channels >= 250    (blown highlights; > 3% usually looks burnt)
  crushed_black   % of pixels with all channels <= 6      (pure black; > 70% often means an empty frame)
  fill            % of pixels noticeably above the sky level (how much of the frame the subject occupies)
  hero_sat        mean saturation (HSV) of the brightest 30% of the SUBJECT's pixels (pixels clearly above the sky level)
  hero_hue        mean hue (deg) of those pixels: ~0-40 red/orange, 40-65 yellow, 180-250 blue
  safe_zone_text  % of bright detail in the top 200 px and bottom 320 px (where Reels UI sits)
  hero_val        mean brightness (HSV value) of those pixels
and WARN lines for: wrong size, burnt highlights, empty frame; with --glowing also washed-out (sat < 0.65) or dim/brown (val < 0.7) heroes.
"""
import json, os, subprocess, sys
import numpy as np

FF = os.environ.get('FFMPEG', os.path.expanduser('~/Documents/engineering-reels/wankel/node_modules/ffmpeg-static/ffmpeg'))

def load(path):
    probe = subprocess.run([FF, '-i', path], capture_output=True, text=True).stderr
    import re
    m = re.search(r'(\d{2,5})x(\d{2,5})', probe.split('Stream')[1] if 'Stream' in probe else probe)
    w, h = int(m.group(1)), int(m.group(2))
    raw = subprocess.run([FF, '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3), w, h

def hsv(rgb):
    x = rgb.astype(np.float32) / 255.0
    mx, mn = x.max(-1), x.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, s, mx

def check(path, glowing=False, hue=None):
    img, w, h = load(path)
    flat = img.reshape(-1, 3)
    white = (flat >= 250).all(1).mean() * 100
    black = (flat <= 6).all(1).mean() * 100
    lum = flat.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    sky = np.percentile(lum, 35)
    fill = (lum > sky + 25).mean() * 100
    H, S, V = hsv(flat)
    ok = (flat < 250).any(1)
    subject = ok & (lum > sky + 25)                    # the subject, not the sky (a small star must not be diluted by black)
    pool = subject if subject.sum() > 500 else ok
    thr = np.percentile(V[pool], 70) if pool.any() else 1
    hero = pool & (V >= thr) & (V > 0.15)              # brightest 30% of the subject
    hero_sat = float(S[hero].mean()) if hero.any() else 0.0
    hero_val = float(V[hero].mean()) if hero.any() else 0.0
    ang = np.radians(H[hero]); hero_hue = float(np.degrees(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) % 360) if hero.any() else 0.0
    rows = img.astype(np.float32).mean(-1)
    edge = lambda a: (np.abs(np.diff(a, axis=1)) > 40).mean() * 100
    safe = edge(rows[:200]) + edge(rows[-320:])
    res = dict(file=os.path.basename(path), size=f'{w}x{h}', clipped_white=round(white, 2), crushed_black=round(black, 1),
               fill=round(fill, 1), hero_sat=round(hero_sat, 3), hero_val=round(hero_val, 3), hero_hue=round(hero_hue, 1), safe_zone_text=round(safe, 2))
    warns = []
    if (w, h) != (1080, 1920): warns.append('size is not 1080x1920')
    if white > 3: warns.append(f'burnt highlights ({white:.1f}% pure white): lower emission/exposure')
    if black > 70 or fill < 12: warns.append('frame mostly empty: move closer / bigger hero / foreground element')
    if glowing and hero_sat < 0.65: warns.append(f'glowing hero washed out (saturation {hero_sat:.2f}): Standard view transform, lower emission, or more saturated colour')
    if glowing and hero_val < 0.7: warns.append(f'glowing hero too dim (value {hero_val:.2f}): reads brown/muddy; raise emission or exposure')
    if hue:
        lo, hi = hue
        d = lambda x: x if lo <= x <= hi else None
        if not (lo <= hero_hue <= hi): warns.append(f'hero hue {hero_hue:.0f} deg outside the intended {lo}-{hi} deg')
    res['warnings'] = warns
    return res

if __name__ == '__main__':
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    hue = tuple(map(float, sys.argv[sys.argv.index('--hue') + 1].split('-'))) if '--hue' in sys.argv else None
    files = [f for f in files if not (hue and f == sys.argv[sys.argv.index('--hue') + 1])]
    out = [check(f, glowing='--glowing' in sys.argv, hue=hue) for f in files]
    if '--json' in sys.argv:
        print(json.dumps(out, indent=1))
    else:
        for r in out:
            print(f"{r['file']}: {r['size']}  white {r['clipped_white']}%  black {r['crushed_black']}%  fill {r['fill']}%  "
                  f"hero sat {r['hero_sat']} val {r['hero_val']} hue {r['hero_hue']}  safe-zone detail {r['safe_zone_text']}")
            for w_ in r['warnings']:
                print('   WARN:', w_)
