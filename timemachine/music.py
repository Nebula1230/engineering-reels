#!/usr/bin/env python3
"""Original ambient score, synthesised from sine partials (no samples, no AI), shaped to the reel's timeline.
  python music.py                                   -> synthesised score
  python music.py --track music/x.mp3 [--offset S]  -> that track instead (default offset: its fade-out lands on the reel end)
  python music.py --pulse                           -> original pulse score (G minor, 120 BPM): *_pulse outputs
  both write out/music_pad.wav + out/timemachine_reel_music.mp4 (voice + ducked music)
One chord per shot (changes on the hand-offs), a shimmer layer that builds from the deep field to the oldest light,
held through the rewind, resolving on the ending. Music sits ~15 dB under the voice and ducks further while it speaks.
"""
import json, os, subprocess, wave
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__)); REELS = os.path.dirname(ROOT); OUT = os.path.join(ROOT, 'out')
FF = os.path.join(ROOT, 'node_modules', 'ffmpeg-static', 'ffmpeg')
SR = 48000
tl = json.load(open(os.path.join(OUT, 'timeline.json'))); TOTAL = tl['total']; ST = tl['starts']

def hz(n): return 440.0 * 2 ** ((n - 69) / 12)          # MIDI note -> Hz
D9, BM9, G9, A_SUS, GL, EM9 = ([38, 45, 54, 61, 64], [35, 42, 50, 57, 61], [31, 38, 47, 54, 57],
                                [33, 40, 45, 52, 59], [31, 38, 47, 54, 61], [28, 35, 43, 50, 54])
CHORD = dict(ridge=D9, moon=BM9, sun=G9, jupiter=A_SUS, voyager=D9, proxima=EM9, neighbourhood=EM9, betelgeuse=BM9,
             galaxy=G9, andromeda=A_SUS, deepfield=BM9, cmb=GL, _rewind=GL, ending=D9)
import sys

def synth(pad):
    segs = sorted(ST.items(), key=lambda kv: kv[1])
    N = int(TOTAL * SR); t = np.arange(N) / SR
    L = np.zeros(N); R = np.zeros(N); rng = np.random.default_rng(7)
    XF = 3.0                                                  # chord crossfade (s)

    def env(a, b):                                            # sin^2 fade in from a-XF/2, out at b+XF/2
        e = np.clip((t - (a - XF / 2)) / XF, 0, 1) * np.clip(((b + XF / 2) - t) / XF, 0, 1)
        return np.sin(e * np.pi / 2) ** 2

    for i, (sid, a) in enumerate(segs):
        b = segs[i + 1][1] if i + 1 < len(segs) else TOTAL + XF
        lo, hi = max(0, int((a - XF) * SR)), min(N, int((b + XF) * SR))
        tt = t[lo:hi]; e = env(a, b)[lo:hi]
        for j, n in enumerate(CHORD[sid]):
            f0 = hz(n); amp = (0.55 if j == 0 else 0.32) / (1 + 0.15 * j)
            lfo = 1 + 0.25 * np.sin(2 * np.pi * (0.05 + 0.02 * j) * tt + rng.uniform(0, 6.28))   # slow breathing
            for det, pan in ((-4, 0.8), (0, 0.5), (4, 0.2)):   # three detuned voices, spread L/R
                f = f0 * 2 ** (det / 1200)
                for k in (1, 2, 3):
                    ph = rng.uniform(0, 6.28)
                    s = amp / k ** 2 * np.sin(2 * np.pi * f * k * tt + ph) * lfo * e
                    L[lo:hi] += s * np.sqrt(1 - pan); R[lo:hi] += s * np.sqrt(pan)

    # shimmer: two octaves up, builds from deepfield to the oldest light, holds through the rewind, gone for the ending
    sh = np.clip((t - ST['deepfield']) / (ST['cmb'] + 4 - ST['deepfield']), 0, 1) ** 1.5 * np.clip((ST['ending'] + 1.5 - t) / 2.5, 0, 1)
    for sid, a in segs:
        if sid not in ('deepfield', 'cmb', '_rewind'): continue
        for n in CHORD[sid][2:]:
            f = hz(n + 24); tw = 1 + 0.5 * np.sin(2 * np.pi * rng.uniform(0.15, 0.3) * t + rng.uniform(0, 6.28))
            s = 0.07 * np.sin(2 * np.pi * f * t) * tw * sh * env(a, ST['ending'] if sid != 'deepfield' else ST['cmb'])
            pan = rng.uniform(0.2, 0.8); L += s * np.sqrt(1 - pan); R += s * np.sqrt(pan)

    # overall arc: fade in, gentle lift towards the oldest light, quiet ending, fade out
    arc = (np.clip(t / 3.0, 0, 1) * (0.75 + 0.35 * np.clip((t - ST['deepfield']) / (ST['_rewind'] - ST['deepfield']), 0, 1))
           * np.where(t > ST['ending'], 0.8, 1.0) * np.clip((TOTAL - t) / 3.0, 0, 1))
    L *= arc; R *= arc
    x = np.stack([L, R], 1); x /= np.abs(x).max() / 0.8
    raw = os.path.join(OUT, '_music_dry.wav')
    with wave.open(raw, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())

    # warm it (lowpass), big space reverb, level the score on its own at -24 LUFS
    ir = os.path.join(REELS, 'voyager', 'voice', 'space_ir.wav')
    subprocess.run([FF, '-v', 'error', '-y', '-i', raw, '-i', ir, '-filter_complex',
                    f'[0:a]lowpass=f=3200,highpass=f=45,asplit[d][w];[w][1:a]afir=dry=10:wet=10,volume=0.6[r];'
                    f'[d][r]amix=inputs=2:normalize=0,loudnorm=I=-24:TP=-5:LRA=7,atrim=0:{TOTAL}[m]',
                    '-map', '[m]', '-ar', str(SR), pad], check=True)
    os.remove(raw)

def from_track(pad, track, offset):
    """Cut the track so its own ending lines up with the reel's end; short fade-in, level it at -24 LUFS."""
    if offset is None:                                    # find where the track falls silent, end the reel ~4 s before
        out = subprocess.run([FF, '-i', track, '-af', 'silencedetect=n=-45dB:d=1', '-f', 'null', '-'], capture_output=True, text=True).stderr
        ends = [float(l.split('silence_start: ')[1]) for l in out.splitlines() if 'silence_start' in l]
        tail = ends[-1] if ends else float(out.split('Duration: ')[1].split(',')[0].split(':')[2]) + 60 * int(out.split('Duration: ')[1].split(':')[1])
        offset = max(0.0, tail - 4.0 - TOTAL)
    print(f'track offset {offset:.1f}s')
    subprocess.run([FF, '-v', 'error', '-y', '-ss', f'{offset:.3f}', '-i', track, '-filter_complex',
                    f'[0:a]aresample={SR},atrim=0:{TOTAL},asetpts=PTS-STARTPTS,afade=t=in:d=2.5,afade=t=out:st={TOTAL - 2.5}:d=2.5,'
                    f'loudnorm=I=-24:TP=-5:LRA=7,apad,atrim=0:{TOTAL}[m]', '-map', '[m]', '-ar', str(SR), pad], check=True)

def pulse(pad):
    """Original pulse score (--pulse): dark warm pads, a soft 8th-note arpeggio at 120 BPM, a heartbeat bass,
    in G minor resolving to B-flat major. Same *character* as a cinematic ambient-pulse track (no drums,
    nothing above ~4 kHz, a brightening climax), but its own key, tempo, chords and pattern.
    The arc follows the reel: pads for the hook, pulse enters on the ray, grows shot by shot, drops out for the
    dip through darkness, returns doubled for the deep field, peaks on the oldest light, reverse swell into the
    rewind, warm resolution on the ending."""
    N = int(TOTAL * SR); t = np.arange(N) / SR
    L = np.zeros(N); R = np.zeros(N); rng = np.random.default_rng(11)
    BEAT = 0.5; T0 = 0.4                     # 120 BPM; grid origin puts a downbeat on the CMB reveal (110.4 s)
    BAR = 4 * BEAT; CH = 2 * BAR             # a chord every 2 bars (4 s)
    #          bass  pad voicing          arpeggio tones
    PROG = [(31, [55, 58, 62, 69], [62, 67, 70, 74]),    # Gm9
            (39, [51, 55, 58, 62], [63, 67, 70, 74]),    # Ebmaj7
            (34, [53, 58, 60, 62], [62, 65, 70, 72]),    # Bbadd9
            (29, [53, 58, 60, 65], [60, 65, 70, 72])]    # Fsus4
    END = (34, [50, 53, 58, 60, 65], [62, 65, 70, 74])  # Bb(add9) resolution
    PATTERN = [0, 2, 1, 2, 3, 2, 1, 2]

    def curve(*kp):
        x, y = zip(*kp); return np.interp(t, x, y)
    E = ST['ending']; D0, D1 = ST['deepfield'] - 2.0, ST['deepfield']          # the dip through darkness
    g_pad = curve((0, 0), (2.5, .75), (D0, .85), (D0 + .5, .45), (D1, .45), (D1 + 2, .9), (ST['cmb'], 1), (E, 1), (E + 1, .8), (TOTAL - 3, .7), (TOTAL, 0))
    g_arp = curve((0, 0), (ST['moon'] - 3.5, 0), (ST['moon'], .45), (ST['voyager'], .6), (ST['proxima'], .7), (ST['andromeda'], .8),
                  (D0, .8), (D0 + .3, 0), (D1, 0), (D1 + .05, .85), (ST['cmb'], 1), (E - .3, 1), (E, 0), (TOTAL, 0))
    g_oct = curve((0, 0), (D1, 0), (D1 + .05, .25), (ST['cmb'], .55), (E - .3, .55), (E, 0), (TOTAL, 0))
    g_bass = curve((0, 0), (2.5, .35), (ST['moon'], .55), (ST['andromeda'], .75), (D0, .75), (D0 + .3, .15), (D1, .15), (D1 + .05, .9),
                   (E, .9), (E + 1, .45), (TOTAL - 3, .4), (TOTAL, 0))

    def chord_at(time):
        if time >= E: return END
        return PROG[int(max(0, time - T0) // CH) % len(PROG)]

    def add(sig, start, pan):
        i = int(start * SR); j = min(N, i + len(sig))
        if j <= i: return
        L[i:j] += sig[:j - i] * np.sqrt(1 - pan); R[i:j] += sig[:j - i] * np.sqrt(pan)

    # pads: detuned saw-like voices, 1 s crossfades on chord changes
    edges = [T0 + k * CH for k in range(int(TOTAL // CH) + 2) if T0 + k * CH < E] + [E]
    segs = [(0.0, edges[0])] + list(zip(edges[:-1], edges[1:])) + [(E, TOTAL)]
    for a, b in segs:
        _, voicing, _ = chord_at((a + b) / 2)
        lo, hi = max(0, int((a - .5) * SR)), min(N, int((b + .5) * SR)); tt = t[lo:hi]
        e = np.clip((tt - (a - .5)) / 1.0, 0, 1) * np.clip(((b + .5) - tt) / 1.0, 0, 1)
        e = np.sin(e * np.pi / 2) ** 2
        for j, n in enumerate(voicing):
            f0 = hz(n); lfo = 1 + .2 * np.sin(2 * np.pi * (.07 + .03 * j) * tt + rng.uniform(0, 6.28))
            for det, pan in ((-6, .85), (0, .5), (6, .15)):
                f = f0 * 2 ** (det / 1200); ph = rng.uniform(0, 6.28)
                s = sum(np.sin(2 * np.pi * f * k * tt + ph * k) / k ** 1.3 for k in range(1, 7)) * .045 * lfo * e
                L[lo:hi] += s * np.sqrt(1 - pan) * g_pad[lo:hi]; R[lo:hi] += s * np.sqrt(pan) * g_pad[lo:hi]

    # arpeggio: soft plucks, ping-pong, dotted-8th echoes
    pl = np.arange(int(1.1 * SR)) / SR
    def pluck(f, tau=.24):
        env = np.minimum(pl / .012, 1) * np.exp(-pl / tau)
        return sum((.68 ** (k - 1)) * np.sin(2 * np.pi * f * k * pl * (1 + .0007 * k)) for k in range(1, 5)) * env
    k = 0; time = T0
    while time < E:
        i = int(time * SR); ga, go = g_arp[min(i, N - 1)], g_oct[min(i, N - 1)]
        if ga > .01:
            tones = chord_at(time)[2]; n = tones[PATTERN[k % 8]]
            accent = 1.0 if k % 8 == 0 else (.8 if k % 2 == 0 else .62)
            v = pluck(hz(n)) * .24 * ga * accent; pan = .3 if k % 2 else .7
            for d, fb in ((0, 1), (.75, .38), (1.5, .16), (2.25, .07)):        # echoes on the dotted 8th (x2)
                add(v * fb, time + d * BEAT, pan if d in (0, 1.5) else 1 - pan)
            if go > .01:
                add(pluck(hz(n + 12), .18) * .12 * go * accent, time + .01, 1 - pan)
        k += 1; time = T0 + k * BEAT / 2

    # heartbeat bass on every downbeat (+ a softer one on beat 3)
    bl = np.arange(int(1.6 * SR)) / SR
    for b in range(int(TOTAL / BAR) + 1):
        for off, lvl in ((0, 1.0), (2 * BEAT, .35)):
            time = T0 + b * BAR + off
            if time >= TOTAL: break
            i = min(int(time * SR), N - 1); g = g_bass[i]
            if g < .01: continue
            f = hz(chord_at(time)[0])
            env = np.minimum(bl / .12, 1) * np.exp(-bl / .9)
            s = (np.sin(2 * np.pi * f * bl) + .35 * np.sin(4 * np.pi * f * bl)) * env * .13 * g * lvl
            add(s, time, .5)

    # shimmer: high partials from the deep field to the oldest light (warmer, quieter than the arpeggio)
    sh = np.clip((t - D1) / (ST['cmb'] + 3 - D1), 0, 1) ** 1.5 * np.clip((E + 1 - t) / 2, 0, 1)
    for n in (74, 77, 81, 86):
        f = hz(n + 12); tw = 1 + .5 * np.sin(2 * np.pi * rng.uniform(.15, .3) * t + rng.uniform(0, 6.28))
        s = .03 * np.sin(2 * np.pi * f * t) * tw * sh; pan = rng.uniform(.2, .8)
        L += s * np.sqrt(1 - pan); R += s * np.sqrt(pan)

    # risers: filtered noise into the CMB reveal and a reverse swell into the ending (the rewind)
    def riser(a, b, peak):
        i, j = int(a * SR), int(b * SR); n = rng.standard_normal(j - i); out = np.zeros_like(n); y = 0.0
        ramp = np.linspace(0, 1, j - i)
        for q in range(len(n)):                                   # one-pole lowpass with a rising cutoff
            c = .004 + .12 * ramp[q] ** 2; y += c * (n[q] - y); out[q] = y
        out *= ramp ** 2.2 * peak / (np.abs(out).max() + 1e-9)
        L[i:j] += out; R[i:j] += out[::-1] * .9                    # a little width
    riser(ST['cmb'] - 4, ST['cmb'], .10)
    riser(ST['_rewind'], E, .14)

    x = np.stack([L, R], 1); x /= np.abs(x).max() / .8
    raw = os.path.join(OUT, '_music_dry.wav')
    with wave.open(raw, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
    ir = os.path.join(REELS, 'voyager', 'voice', 'space_ir.wav')
    subprocess.run([FF, '-v', 'error', '-y', '-i', raw, '-i', ir, '-filter_complex',
                    f'[0:a]lowpass=f=4200,highpass=f=60,asplit[d][w];[w][1:a]afir=dry=10:wet=10,volume=0.45[r];'
                    f'[d][r]amix=inputs=2:normalize=0,afade=t=out:st={TOTAL - 2.5}:d=2.5,loudnorm=I=-24:TP=-5:LRA=7,atrim=0:{TOTAL}[m]',
                    '-map', '[m]', '-ar', str(SR), pad], check=True)
    os.remove(raw)

A = sys.argv; TAG = '_pulse' if '--pulse' in A else ''
pad = os.path.join(OUT, f'music_pad{TAG}.wav')
if '--track' in A: from_track(pad, A[A.index('--track') + 1], float(A[A.index('--offset') + 1]) if '--offset' in A else None)
elif '--pulse' in A: pulse(pad)
else: synth(pad)

# mix: music ducked by the voice (sidechain), voice untouched, limiter on top
voice = os.path.join(OUT, 'voice_track.wav'); vid = os.path.join(OUT, 'timemachine_reel_voice.mp4')
out = os.path.join(OUT, f'timemachine_reel_music{TAG}.mp4')
MIX = ('[2:a]asplit[v][key];[1:a][key]sidechaincompress=threshold=0.06:ratio=2.5:attack=150:release=900:makeup=1[md];'
       '[v][md]amix=inputs=2:normalize=0,alimiter=limit=0.89[a]')
subprocess.run([FF, '-v', 'error', '-y', '-i', vid, '-i', pad, '-i', voice, '-filter_complex', MIX,
                '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out], check=True)
# the same mix as an audio-only file (voice + music), for editing or uploading separately
audio = os.path.join(OUT, f'timemachine_voice_music{TAG}.wav')
subprocess.run([FF, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc', '-i', pad, '-i', voice, '-filter_complex', MIX,
                '-map', '[a]', '-ar', str(SR), audio], check=True)
print('wrote', pad, '\nwrote', out, '\nwrote', audio)
