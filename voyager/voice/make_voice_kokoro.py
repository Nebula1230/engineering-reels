"""Kokoro voiceover (local, Apache-2.0). Speeds a line up slightly (max 1.1x) only if it would overrun its slot.

  ../tools/piper-venv/bin/python voice/make_voice_kokoro.py af_heart [am_michael ...]
Writes voice/kokoro_<voice>/line_<n>.wav + timeline.txt
  VO_SCRIPT=lines_firstperson ... -> reads that module, writes voice/kokoro_<voice>_firstperson/
  VO_SPEED=1.1 VO_MAXSPEED=1.25 -> base speed and the cap used when a line overruns its slot
"""
import os, sys
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib
SCRIPT = os.environ.get('VO_SCRIPT', 'lines')
LINES = importlib.import_module(SCRIPT).LINES
BASE = float(os.environ.get('VO_SPEED', 0.95))
MAXS = float(os.environ.get('VO_MAXSPEED', 1.1))
SUFFIX = '' if SCRIPT == 'lines' else '_' + SCRIPT.removeprefix('lines_')

V = os.path.join(HERE, '..', '..', 'tools', 'voices')
kokoro = Kokoro(os.path.join(V, 'kokoro-v1.0.onnx'), os.path.join(V, 'voices-v1.0.bin'))
for voice in sys.argv[1:] or ['af_heart']:
    lang = 'en-gb' if voice.startswith('b') else 'en-us'
    out = os.path.join(HERE, f'kokoro_{voice}{SUFFIX}')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'timeline.txt'), 'w') as tl:
        for i, (start, end, text) in enumerate(LINES, 1):
            speed = BASE
            while True:
                audio, sr = kokoro.create(text, voice=voice, speed=speed, lang=lang)
                dur = len(audio) / sr
                if start + dur <= end or speed >= MAXS:
                    break
                speed = round(speed + 0.05, 2)
            path = os.path.join(out, f'line_{i}.wav')
            sf.write(path, audio, sr)
            tl.write(f'{start} {path}\n')
            print(f'{voice} {i}: {dur:4.2f}s slot {end - start:4.2f}s speed {speed} {"OK" if start + dur <= end else "TOO LONG"}')
