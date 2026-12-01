"""Generates the Fermi voiceover with Piper (local TTS) and checks every line fits its slot.

  ../tools/piper-venv/bin/python voice/make_voice.py [voice-name] [length-scale]
Writes voice/<voice>/line_<n>.wav and voice/<voice>/timeline.txt (start times for mixing).
"""
import os, sys, wave
from piper import PiperVoice, SynthesisConfig

HERE = os.path.dirname(os.path.abspath(__file__))
VOICES = os.path.join(HERE, '..', '..', 'tools', 'voices')
name = sys.argv[1] if len(sys.argv) > 1 else 'en_US-ryan-high'
scale = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0

sys.path.insert(0, HERE)
from lines import LINES

voice = PiperVoice.load(os.path.join(VOICES, name + '.onnx'))
out_dir = os.path.join(HERE, name)
os.makedirs(out_dir, exist_ok=True)
ok = True
with open(os.path.join(out_dir, 'timeline.txt'), 'w') as tl:
    for i, (start, end, text) in enumerate(LINES, 1):
        path = os.path.join(out_dir, f'line_{i}.wav')
        with wave.open(path, 'wb') as w:
            voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=scale))
        with wave.open(path) as w:
            dur = w.getnframes() / w.getframerate()
        fits = start + dur <= end
        ok &= fits
        tl.write(f'{start} {path}\n')
        print(f'{i}: {dur:4.2f}s  slot {end - start:4.2f}s  {"OK " if fits else "TOO LONG"}  {text}')
print('ALL FIT' if ok else 'SOME LINES TOO LONG')
