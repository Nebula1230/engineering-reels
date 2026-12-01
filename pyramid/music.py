#!/usr/bin/env python3
"""Original score for "The room no one has entered" (synthesised from sine partials: no samples, no AI).
Same construction as timemachine/music.py --pulse, its own key (D minor -> D major ending), tempo (108 BPM),
progression (Dm9 - Bbmaj7 - Gm9 - A7sus4) and arc, which follows out/timeline.json:
  drone (hook) -> pulse enters (entrance) -> tension up the tunnel -> swell (gallery burst) -> calmer (King's Chamber)
  -> thin (known map, "until 2015") -> detector ticks (muons) -> SILENCE before the reveal -> deep hit (void)
  -> low pulse (corridor) -> resolution to D major, fade (ending).
  ../tools/piper-venv/bin/python music.py   -> out/music_pad.wav (-24 LUFS; ducked under the voice in post.py final)
"""
import json
import os
import subprocess
import wave

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
REELS = os.path.dirname(ROOT)
OUT = os.path.join(ROOT, "out")
FF = os.path.join(ROOT, "node_modules", "ffmpeg-static", "ffmpeg")
SR = 48000
tl = json.load(open(os.path.join(OUT, "timeline.json")))
TOTAL, ST = tl["total"], tl["starts"]


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


N = int(TOTAL * SR)
t = np.arange(N) / SR
L = np.zeros(N)
R = np.zeros(N)
rng = np.random.default_rng(29)
BEAT = 60 / 108
T0 = 0.0
BAR = 4 * BEAT
CH = 2 * BAR
PROG = [(26, [50, 53, 57, 64], [62, 65, 69, 72]),     # Dm9 (D F A E)
        (34, [50, 53, 57, 58], [62, 65, 70, 74]),     # Bbmaj7
        (31, [50, 53, 55, 58], [62, 65, 67, 70]),     # Gm9
        (33, [52, 55, 57, 62], [61, 64, 69, 73])]     # A7sus4 -> leading tone C#
END = (26, [50, 54, 57, 64], [62, 66, 69, 74])        # D major add9 (Picardy): the open, hopeful question
PATTERN = [0, 2, 1, 2, 3, 2, 1, 2]
SIL0, SIL1 = ST["density"] + 2.35, ST["void"]          # silence beat right before the reveal


def curve(*kp):
    x, y = zip(*kp)
    return np.interp(t, x, y)


E = ST["ending"]
g_pad = curve((0, 0), (1.5, .7), (ST["gallery"] - .5, .75), (ST["gallery"] + .3, 1.0), (ST["kings"], .8), (ST["known_map"], .45),
              (ST["muons"], .6), (SIL0 - .05, .6), (SIL0, 0), (SIL1, 0), (SIL1 + .05, .9), (ST["nfc"], .7), (E, .8), (TOTAL - 2.5, .7), (TOTAL, 0))
g_arp = curve((0, 0), (ST["entrance"], 0), (ST["entrance"] + 1, .4), (ST["ascending"], .55), (ST["gallery"] - .2, .85), (ST["gallery"] + .5, 1.0),
              (ST["kings"], .55), (ST["known_map"], .15), (ST["muons"], .15), (ST["muons"] + 2, .6), (SIL0 - .05, .8), (SIL0, 0), (SIL1, 0),
              (SIL1 + .05, .7), (ST["nfc"], .45), (E - .3, .45), (E, 0), (TOTAL, 0))
g_bass = curve((0, .35), (ST["ascending"], .55), (ST["gallery"], .9), (ST["kings"], .5), (ST["known_map"], .2), (ST["muons"], .6),
               (SIL0 - .05, .7), (SIL0, 0), (SIL1, 0), (SIL1 + .05, .8), (E, .6), (TOTAL - 2.5, .4), (TOTAL, 0))


def chord_at(x):
    if x >= E:
        return END
    return PROG[int(max(0, x - T0) // CH) % len(PROG)]


def add(sig, start, pan):
    i = int(start * SR)
    j = min(N, i + len(sig))
    if j <= i:
        return
    L[i:j] += sig[:j - i] * np.sqrt(1 - pan)
    R[i:j] += sig[:j - i] * np.sqrt(pan)


# pads (detuned saw-like voices, 1 s crossfades)
edges = [T0 + k * CH for k in range(int(TOTAL // CH) + 2) if T0 + k * CH < E] + [E]
segs = list(zip(edges[:-1], edges[1:])) + [(E, TOTAL)]
for a, b in segs:
    _, voicing, _ = chord_at((a + b) / 2)
    lo, hi = max(0, int((a - .5) * SR)), min(N, int((b + .5) * SR))
    tt = t[lo:hi]
    e = np.clip((tt - (a - .5)) / 1.0, 0, 1) * np.clip(((b + .5) - tt) / 1.0, 0, 1)
    e = np.sin(e * np.pi / 2) ** 2
    for j, n in enumerate(voicing):
        f0 = hz(n)
        lfo = 1 + .2 * np.sin(2 * np.pi * (.07 + .03 * j) * tt + rng.uniform(0, 6.28))
        for det, pan in ((-6, .85), (0, .5), (6, .15)):
            f = f0 * 2 ** (det / 1200)
            ph = rng.uniform(0, 6.28)
            s = sum(np.sin(2 * np.pi * f * k * tt + ph * k) / k ** 1.3 for k in range(1, 7)) * .045 * lfo * e
            L[lo:hi] += s * np.sqrt(1 - pan) * g_pad[lo:hi]
            R[lo:hi] += s * np.sqrt(pan) * g_pad[lo:hi]

# low drone under everything except the silence (mystery bed)
dr = (np.sin(2 * np.pi * hz(26) * t) + .4 * np.sin(2 * np.pi * hz(38) * t + 1)) * .05 * np.clip(g_pad * 1.3, 0, 1)
L += dr
R += dr

# arpeggio (soft plucks, ping-pong, dotted-8th echoes)
pl = np.arange(int(1.1 * SR)) / SR


def pluck(f, tau=.24):
    env = np.minimum(pl / .012, 1) * np.exp(-pl / tau)
    return sum((.68 ** (k - 1)) * np.sin(2 * np.pi * f * k * pl * (1 + .0007 * k)) for k in range(1, 5)) * env


k = 0
x = T0
while x < E:
    i = min(int(x * SR), N - 1)
    ga = g_arp[i]
    if ga > .01:
        n = chord_at(x)[2][PATTERN[k % 8]]
        acc = 1.0 if k % 8 == 0 else (.8 if k % 2 == 0 else .62)
        v = pluck(hz(n)) * .24 * ga * acc
        pan = .3 if k % 2 else .7
        for d, fb in ((0, 1), (.75, .38), (1.5, .16), (2.25, .07)):
            if not (SIL0 <= x + d * BEAT < SIL1):
                add(v * fb, x + d * BEAT, pan if d in (0, 1.5) else 1 - pan)
    k += 1
    x = T0 + k * BEAT / 2

# heartbeat bass on downbeats
bl = np.arange(int(1.6 * SR)) / SR
for b in range(int(TOTAL / BAR) + 1):
    for off, lvl in ((0, 1.0), (2 * BEAT, .35)):
        x = T0 + b * BAR + off
        if x >= TOTAL or SIL0 <= x < SIL1:
            continue
        g = g_bass[min(int(x * SR), N - 1)]
        if g < .01:
            continue
        f = hz(chord_at(x)[0])
        env = np.minimum(bl / .12, 1) * np.exp(-bl / .9)
        add((np.sin(2 * np.pi * f * bl) + .35 * np.sin(4 * np.pi * f * bl)) * env * .13 * g * lvl, x, .5)

# detector ticks during the muon shot: random clicks that accelerate (counting statistics feel)
cl = np.arange(int(.03 * SR)) / SR
click = np.sin(2 * np.pi * 3100 * cl) * np.exp(-cl / .004) * .06
x = ST["muons"] + .5
while x < SIL0 - .1:
    rate = 2 + 14 * (x - ST["muons"]) / (SIL0 - ST["muons"])
    add(click * rng.uniform(.5, 1), x, rng.uniform(.25, .75))
    x += rng.exponential(1 / rate)

# deep hit + shimmer on the reveal
hl = np.arange(int(3.5 * SR)) / SR
hit = (np.sin(2 * np.pi * hz(26) * hl) + .5 * np.sin(2 * np.pi * hz(38) * hl) + .25 * np.sin(2 * np.pi * hz(45) * hl)) * np.exp(-hl / 1.2) * .5
add(hit, SIL1, .5)
sh = np.clip((t - SIL1) / 1.5, 0, 1) * np.clip((ST["nfc"] + 1 - t) / 2, 0, 1)
for n in (74, 77, 81, 86):
    f = hz(n + 12)
    tw = 1 + .5 * np.sin(2 * np.pi * rng.uniform(.15, .3) * t + rng.uniform(0, 6.28))
    s = .028 * np.sin(2 * np.pi * f * t) * tw * sh
    p = rng.uniform(.2, .8)
    L += s * np.sqrt(1 - p)
    R += s * np.sqrt(p)

# riser into the gallery burst (filtered noise)
i, j = int((ST["gallery"] - 3) * SR), int(ST["gallery"] * SR)
nz = rng.standard_normal(j - i)
out = np.zeros_like(nz)
y = 0.0
ramp = np.linspace(0, 1, j - i)
for q in range(len(nz)):
    c = .004 + .12 * ramp[q] ** 2
    y += c * (nz[q] - y)
    out[q] = y
out *= ramp ** 2.2 * .10 / (np.abs(out).max() + 1e-9)
L[i:j] += out
R[i:j] += out[::-1] * .9

# hard silence window (the beat before the reveal), then normalise, warm, reverb, level
win = np.ones(N)
a_, b_ = int(SIL0 * SR), int(SIL1 * SR)
win[a_:b_] = 0
fade = int(.05 * SR)
win[a_ - fade:a_] = np.linspace(1, 0, fade)
L *= win
R *= win
x = np.stack([L, R], 1)
x /= np.abs(x).max() / .8
raw = os.path.join(OUT, "_music_dry.wav")
with wave.open(raw, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((x * 32767).astype("<i2").tobytes())
ir = os.path.join(REELS, "voyager", "voice", "space_ir.wav")
pad = os.path.join(OUT, "music_pad.wav")
subprocess.run([FF, "-v", "error", "-y", "-i", raw, "-i", ir, "-filter_complex",
                f"[0:a]lowpass=f=4200,highpass=f=40,asplit[d][w];[w][1:a]afir=dry=10:wet=10,volume=0.45[r];"
                f"[d][r]amix=inputs=2:normalize=0,afade=t=out:st={TOTAL - 2.5}:d=2.5,loudnorm=I=-24:TP=-5:LRA=9,atrim=0:{TOTAL}[m]",
                "-map", "[m]", "-ar", str(SR), pad], check=True)
os.remove(raw)
print("wrote", pad)
