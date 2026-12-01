#!/usr/bin/env python3
"""Mixes the voice lines onto the video timeline with an effect, optionally muxing onto the video.

  python3 voice/mix_voice.py <voice-dir> --fx dry|cinematic|radio [--out sample.wav] [--mux]

  dry        clean narration (EQ + compression)
  cinematic  wide, smooth space reverb (convolution with a synthesised stereo hall impulse) + warmth
  radio      mission-control transmission: band-limited, light saturation, NASA Quindar tones
             (2525 Hz intro / 2475 Hz outro, 250 ms) around each transmission
Loudness is normalised to -14 LUFS (Instagram).
"""
import argparse, os, subprocess, wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FF = os.path.join(ROOT, 'node_modules', 'ffmpeg-static', 'ffmpeg')
sys_path_dir = os.path.dirname(os.path.abspath(__file__))
import sys; sys.path.insert(0, sys_path_dir)
from lines import DURATION as DUR

ap = argparse.ArgumentParser()
ap.add_argument('voice')
ap.add_argument('--fx', default='cinematic', choices=['dry', 'cinematic', 'radio'])
ap.add_argument('--out')
ap.add_argument('--mux', action='store_true')
a = ap.parse_args()
out_wav = a.out or os.path.join(ROOT, 'out', 'voice_track.wav')

lines = []
with open(os.path.join(HERE, a.voice, 'timeline.txt')) as fh:
    for row in fh:
        start, path = row.split(maxsplit=1)
        path = path.strip()
        with wave.open(path) as w:
            lines.append((float(start), w.getnframes() / w.getframerate(), path))

def run(args):
    subprocess.run([FF, '-v', 'error', '-y', *args], check=True)

ir = os.path.join(HERE, 'space_ir.wav')
if a.fx == 'cinematic' and not os.path.exists(ir):
    # 3.2 s stereo hall: decorrelated noise, exponential decay, darker tail, 40 ms pre-delay
    run(['-f', 'lavfi', '-i', 'anoisesrc=d=3.2:c=white:r=48000:a=0.6:seed=11',
         '-f', 'lavfi', '-i', 'anoisesrc=d=3.2:c=white:r=48000:a=0.6:seed=23',
         '-filter_complex', "[0][1]join=inputs=2:channel_layout=stereo,volume='exp(-2.1*t)':eval=frame,"
                            "highpass=f=180,lowpass=f=5200,adelay=40|52", ir])

inputs, chains, labels = [], [], []
for i, (start, _, path) in enumerate(lines):
    inputs += ['-i', path]
    ms = int(round(start * 1000))
    chains.append(f'[{i}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}[v{i}]')
    labels.append(f'[v{i}]')
n = len(lines)
mix = f"{''.join(labels)}amix=inputs={n}:normalize=0,apad,atrim=0:{DUR}"
clean = 'highpass=f=80,lowpass=f=12000,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2'

if a.fx == 'dry':
    graph = f"{mix},{clean},pan=stereo|c0=c0|c1=c0[pre]"
elif a.fx == 'cinematic':
    inputs += ['-i', ir]
    graph = (f"{mix},{clean},bass=g=3:f=110,treble=g=1.5:f=7000,pan=stereo|c0=c0|c1=c0,asplit[dry][wet];"
             f"[wet][{n}:a]afir=dry=10:wet=10,volume=0.30[rev];"
             f"[dry][rev]amix=inputs=2:normalize=0,atrim=0:{DUR}[pre]")
else:  # radio
    beeps = []
    for i, (start, dur, _) in enumerate(lines):
        prev_end = lines[i - 1][0] + lines[i - 1][1] if i else -9
        nxt = lines[i + 1][0] if i + 1 < n else 99
        if start - prev_end >= 0.6:
            beeps.append((max(start - 0.33, 0.0), 2525))
        if nxt - (start + dur) >= 0.6:
            beeps.append((start + dur + 0.06, 2475))
    for j, (t, hz) in enumerate(beeps):
        inputs += ['-f', 'lavfi', '-i', f'sine=frequency={hz}:duration=0.25:sample_rate=48000']
        chains.append(f"[{n + j}:a]volume=0.22,afade=t=in:d=0.005,afade=t=out:st=0.24:d=0.01,adelay={int(t * 1000)}[b{j}]")
    blabels = ''.join(f'[b{j}]' for j in range(len(beeps)))
    graph = (f"{mix},{clean},highpass=f=320,lowpass=f=3300,acompressor=threshold=-24dB:ratio=6:makeup=4,"
             f"asoftclip=type=tanh,volume=0.9[vox];"
             f"[vox]{blabels}amix=inputs={len(beeps) + 1}:normalize=0,atrim=0:{DUR},pan=stereo|c0=c0|c1=c0[pre]")

graph = ';'.join(chains + [graph]) + f";[pre]loudnorm=I=-14:TP=-1.5:LRA=9,apad,atrim=0:{DUR}[out]"
run([*inputs, '-filter_complex', graph, '-map', '[out]', '-ar', '48000', out_wav])
print('wrote', out_wav)

video = os.path.join(ROOT, 'out', 'blackhole_reel.mp4')
if a.mux:
    final = os.path.join(ROOT, 'out', 'blackhole_reel_voice.mp4')
    run(['-i', video, '-i', out_wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
         '-shortest', '-movflags', '+faststart', final])
    print('wrote', final)
