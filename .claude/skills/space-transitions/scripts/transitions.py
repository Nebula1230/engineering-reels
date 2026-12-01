#!/usr/bin/env python3
"""Shot-to-shot transitions on rendered clips or frame folders, with ffmpeg (no re-render needed).

  python transitions.py flash   A.mp4 B.mp4 out.mp4 [--dur 0.6]     # flash-through to white (hides a scene swap in a bright frame)
  python transitions.py whip    A.mp4 B.mp4 out.mp4 [--dur 0.35]    # whip pan: horizontal motion-blur slide
  python transitions.py dissolve A.mp4 B.mp4 out.mp4 [--dur 1.0]    # soft cross-dissolve (for slow, awe moments only)
  python transitions.py dip     A.mp4 B.mp4 out.mp4 [--dur 0.8]     # dip to black (chapter break)
  python transitions.py zoom    A.mp4 B.mp4 out.mp4 [--dur 0.5]     # zoom-in punch (energy)
  python transitions.py rewind  out.mp4 C1.mp4 C2.mp4 ... [--dur 3]  # reversed, accelerated, streaked recap of several clips
  python transitions.py chain   out.mp4 A.mp4 flash B.mp4 whip C.mp4 ...   # assemble a whole edit in one go

Clips must share size and fps (1080x1920, 30 fps in our pipeline). Uses FFMPEG env var or the project's ffmpeg-static.
Audio is ignored here (mix the voice afterwards with space-reel-pipeline's mix_voice.py).
"""
import os, subprocess, sys, tempfile, json

FF = os.environ.get('FFMPEG', os.path.expanduser('~/Documents/engineering-reels/wankel/node_modules/ffmpeg-static/ffmpeg'))
XFADE = {'flash': 'fadewhite', 'whip': 'hblur', 'dissolve': 'fade', 'dip': 'fadeblack', 'zoom': 'zoomin'}

def duration(path):
    out = subprocess.run([FF, '-i', path], capture_output=True, text=True).stderr
    h, m, s = out.split('Duration: ')[1].split(',')[0].split(':')
    return int(h) * 3600 + int(m) * 60 + float(s)

def run(args):
    subprocess.run([FF, '-v', 'error', '-y', *args], check=True)

ENC = ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an']

def pair(kind, a, b, out, dur):
    off = max(duration(a) - dur, 0)
    if kind == 'flash':
        # bloom up into white, swap, bloom down: brighter and more "cinematic" than a plain fadewhite
        flt = (f"[0:v]format=yuv420p[a];[1:v]format=yuv420p[b];"
               f"[a][b]xfade=transition=fadewhite:duration={dur}:offset={off},"
               f"gblur=sigma=16:enable='between(t,{off + dur * 0.2},{off + dur * 0.8})'[v]")   # bloom only around the white peak
    else:
        flt = f"[0:v]format=yuv420p[a];[1:v]format=yuv420p[b];[a][b]xfade=transition={XFADE[kind]}:duration={dur}:offset={off}[v]"
    try:
        run(['-i', a, '-i', b, '-filter_complex', flt, '-map', '[v]', *ENC, out])
    except subprocess.CalledProcessError:   # older ffmpeg without expression blur: plain xfade
        run(['-i', a, '-i', b, '-filter_complex', f"[0:v][1:v]xfade=transition={XFADE[kind]}:duration={dur}:offset={off}[v]", '-map', '[v]', *ENC, out])

def rewind(out, clips, dur):
    """Each clip reversed and sped up so the whole recap lasts `dur` s; frame blending gives speed streaks."""
    per = dur / len(clips)
    parts = []
    with tempfile.TemporaryDirectory() as td:
        for i, c in enumerate(reversed(clips)):
            p = os.path.join(td, f'r{i}.mp4')
            speed = duration(c) / per
            run(['-i', c, '-filter_complex', f"[0:v]reverse,setpts=PTS/{speed:.4f},tmix=frames=5:weights='1 1 2 1 1',fps=30[v]",
                 '-map', '[v]', *ENC, p])
            parts.append(p)
        lst = os.path.join(td, 'l.txt'); open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
        run(['-f', 'concat', '-safe', '0', '-i', lst, *ENC, out])

def chain(out, items, dur_default):
    """items = [clip, kind, clip, kind, clip, ...] (kind in XFADE or 'cut')."""
    cur = items[0]
    with tempfile.TemporaryDirectory() as td:
        for k in range(1, len(items), 2):
            kind, nxt = items[k], items[k + 1]
            tmp = os.path.join(td, f'c{k}.mp4')
            if kind == 'cut':
                lst = os.path.join(td, f'l{k}.txt'); open(lst, 'w').write(f"file '{os.path.abspath(cur)}'\nfile '{os.path.abspath(nxt)}'\n")
                run(['-f', 'concat', '-safe', '0', '-i', lst, *ENC, tmp])
            else:
                pair(kind, cur, nxt, tmp, dur_default.get(kind, 0.6))
            cur = tmp
        run(['-i', cur, '-c', 'copy', out])

DEFAULT = {'flash': 0.6, 'whip': 0.35, 'dissolve': 1.0, 'dip': 0.8, 'zoom': 0.5}

if __name__ == '__main__':
    a = sys.argv[1:]
    d = float(a[a.index('--dur') + 1]) if '--dur' in a else None
    a = [x for i, x in enumerate(a) if x != '--dur' and (i == 0 or a[i - 1] != '--dur')]
    kind = a[0]
    if kind in XFADE:
        pair(kind, a[1], a[2], a[3], d or DEFAULT[kind])
    elif kind == 'rewind':
        rewind(a[1], a[2:], d or 3.0)
    elif kind == 'chain':
        chain(a[1], a[2:], DEFAULT if d is None else {k: d for k in DEFAULT})
    else:
        sys.exit(__doc__)
    print('wrote', a[3] if kind in XFADE else a[1])
