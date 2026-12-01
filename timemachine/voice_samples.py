#!/usr/bin/env python3
"""Voice audition: the Andromeda shot (picture + captions from the final reel) re-voiced with several Kokoro voices.
  ../tools/piper-venv/bin/python voice_samples.py   -> out/voice_samples/<voice>.mp4 + out/voice_samples/ALL_VOICES.mp4
"""
import json, os, subprocess
import soundfile as sf
from kokoro_onnx import Kokoro

ROOT = os.path.dirname(os.path.abspath(__file__)); REELS = os.path.dirname(ROOT); OUT = os.path.join(ROOT, 'out')
FF = os.path.join(ROOT, 'node_modules', 'ffmpeg-static', 'ffmpeg')
SD = os.path.join(OUT, 'voice_samples'); os.makedirs(SD, exist_ok=True)
VOICES = [('bm_george', 'en-gb', 'current - British male'), ('bm_lewis', 'en-gb', 'British male, deeper'),
          ('bm_fable', 'en-gb', 'British male, storyteller'), ('bm_daniel', 'en-gb', 'British male, calm'),
          ('bf_emma', 'en-gb', 'British female'), ('bf_isabella', 'en-gb', 'British female, warm'),
          ('am_michael', 'en-us', 'American male'), ('am_fenrir', 'en-us', 'American male, strong'),
          ('am_onyx', 'en-us', 'American male, deep'), ('am_puck', 'en-us', 'American male, lively'),
          ('af_heart', 'en-us', 'American female (best quality)'), ('af_bella', 'en-us', 'American female, warm')]
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

tl = json.load(open(os.path.join(OUT, 'timeline.json')))
t0 = tl['starts']['andromeda']; t1 = tl['starts']['deepfield']; DUR = t1 - t0
lines = [(s - t0, text) for s, _, text, shot in tl['voice'] if shot == 'andromeda']
kok = Kokoro(os.path.join(REELS, 'tools', 'voices', 'kokoro-v1.0.onnx'), os.path.join(REELS, 'tools', 'voices', 'voices-v1.0.bin'))
ir = os.path.join(REELS, 'voyager', 'voice', 'space_ir.wav')
pic = os.path.join(SD, '_picture.mp4')
subprocess.run([FF, '-v', 'error', '-y', '-ss', str(t0), '-t', str(DUR), '-i', os.path.join(OUT, 'timemachine_reel_voice.mp4'),
                '-an', '-c:v', 'libx264', '-crf', '18', '-preset', 'fast', pic], check=True)
clips = []
for v, lang, desc in VOICES:
    wavs = []
    for i, (st, text) in enumerate(lines):
        a, sr = kok.create(text, voice=v, speed=0.92, lang=lang); p = os.path.join(SD, f'_{v}_{i}.wav'); sf.write(p, a, sr); wavs.append((st, p))
    ins, ch = [], []
    for i, (st, p) in enumerate(wavs):
        ins += ['-i', p]; ch.append(f'[{i + 1}:a]aresample=48000,aformat=channel_layouts=mono,adelay={int(st * 1000)}[v{i}]')
    n = len(wavs); ins += ['-i', ir]
    g = ';'.join(ch) + (f";{''.join(f'[v{i}]' for i in range(n))}amix=inputs={n}:normalize=0,apad,atrim=0:{DUR},"
         f"highpass=f=80,lowpass=f=12000,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,bass=g=3:f=110,treble=g=1.5:f=7000,"
         f"pan=stereo|c0=c0|c1=c0,asplit[dry][wet];[wet][{n + 1}:a]afir=dry=10:wet=10,volume=0.30[rev];[dry][rev]amix=inputs=2:normalize=0,"
         f"loudnorm=I=-14:TP=-1.5:LRA=9,apad,atrim=0:{DUR}[a]")
    out = os.path.join(SD, f'{v}.mp4')
    label = f"{v}  -  {desc}".replace(':', r'\:')
    subprocess.run([FF, '-v', 'error', '-y', '-i', pic, *ins, '-filter_complex',
                    g + f";[0:v]drawtext=fontfile={FONT}:text='{label}':fontsize=40:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=18:x=(w-tw)/2:y=110[v]",
                    '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '20', '-preset', 'fast', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', out], check=True)
    for _, p in wavs: os.remove(p)
    clips.append(out); print('wrote', out)
lst = os.path.join(SD, '_list.txt'); open(lst, 'w').write(''.join(f"file '{c}'\n" for c in clips))
subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', os.path.join(SD, 'ALL_VOICES.mp4')], check=True)
os.remove(pic); os.remove(lst); print('wrote', os.path.join(SD, 'ALL_VOICES.mp4'))
