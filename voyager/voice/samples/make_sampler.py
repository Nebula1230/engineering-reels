"""Voice sampler: two lines per Kokoro voice, numbered, concatenated into one wav."""
import os, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.join(HERE, '..', '..', '..', 'tools', 'voices')
k = Kokoro(os.path.join(V, 'kokoro-v1.0.onnx'), os.path.join(V, 'voices-v1.0.bin'))
TEXT = ("September fifth, nineteen seventy-seven. Ignition. "
        "Forty-nine years. Twenty-three watts. Still calling home.")
voices = sys.argv[1:]
parts, sr = [], 24000
for n, v in enumerate(voices, 1):
    lang = 'en-gb' if v.startswith('b') else 'en-us'
    label, sr = k.create(f'Voice {n}.', voice='af_heart', speed=1.0, lang='en-us')
    audio, sr = k.create(TEXT, voice=v, speed=0.95, lang=lang)
    sf.write(os.path.join(HERE, f'{n:02d}_{v}.wav'), audio, sr)
    parts += [label * 0.6, np.zeros(int(sr * 0.4)), audio, np.zeros(int(sr * 1.0))]
    print(n, v, f'{len(audio)/sr:.1f}s')
sf.write(os.path.join(HERE, 'sampler.wav'), np.concatenate(parts), sr)
print('wrote', os.path.join(HERE, 'sampler.wav'))
