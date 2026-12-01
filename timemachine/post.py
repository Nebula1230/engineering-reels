#!/usr/bin/env python3
"""Post-production for the time-machine reel, all driven by shots.json.

  python3 post.py timeline         -> out/timeline.json (global shot starts, voice slots, per-frame counter/labels)
  tools/piper-venv/bin/python post.py voice   -> voice/<narrator>/line_*.wav + out/voice_lines.json + out/voice_track.wav (cinematic, -14 LUFS)
  python3 post.py edit             -> out/clips/<shot>.mp4 + out/tm_base.mp4 (cuts, flash, dip, rewind in one graph)
  node overlay.mjs                 -> out/overlay/o_####.png (text layer)
  python3 post.py final            -> out/timemachine_reel_voice.mp4
"""
import json, math, os, subprocess, sys, wave

ROOT = os.path.dirname(os.path.abspath(__file__)); REELS = os.path.dirname(ROOT); OUT = os.path.join(ROOT, 'out')
sys.path.insert(0, os.path.join(REELS, '.claude', 'skills', 'space-transitions', 'scripts'))
import camera_paths as CP
FF = os.path.join(ROOT, 'node_modules', 'ffmpeg-static', 'ffmpeg')
SPEC = json.load(open(os.path.join(ROOT, 'shots.json'))); FPS = SPEC['fps']; SHOTS = SPEC['shots']
NARR = SPEC.get('narrator', {'voice': 'bm_george', 'lang': 'en-gb'})      # Kokoro voice + language
REWIND = next(s['out']['dur'] for s in SHOTS if s['out']['type'] == 'rewind')
# when each shot's counter starts climbing (its transition-out); before that it holds counter[0]
CLIMB = dict(ridge=7.0, sun=9.0, jupiter=7.0, voyager=7.0, neighbourhood=0.0, galaxy=0.0, andromeda=9.0, deepfield=8.0)
LABEL = dict(sun='Star colours enhanced', proxima='Star colours enhanced · flare stylised', betelgeuse='Star colours enhanced',
             neighbourhood='Real star positions · Hipparcos parallaxes', voyager='Voyager 1 · NASA 3D model',
             jupiter='Real trajectory, distances compressed', galaxy='Milky Way · artist model', andromeda='Andromeda at its real 77° tilt · artist model',
             deepfield='Galaxies simulated', cmb='Simulated pattern')

def run(args): subprocess.run([FF, '-v', 'error', '-y', *args], check=True)

def timeline():
    t, starts = 0.0, {}
    for i, s in enumerate(SHOTS):
        starts[s['id']] = t
        o = s['out']; t += s['dur']
        if o['type'] in ('flash', 'dip'): t -= o['dur']
        if o['type'] == 'rewind': starts['_rewind'] = t; t += o['dur']
    total = t
    voice = []
    for s in SHOTS:                                                    # main line + optional extra lines ("more")
        for t0, text in ([s['voice']] if s['voice'] else []) + s.get('more', []):
            voice.append([round(starts[s['id']] + t0, 3), text, s['id']])
    voice.sort(key=lambda v: v[0])
    for i, v in enumerate(voice):
        nxt = voice[i + 1][0] - 0.2 if i + 1 < len(voice) else total
        v.insert(1, round(nxt, 3))                                     # [start, slot_end, text, shot]
    frames = []
    order = [s['id'] for s in SHOTS]
    for f in range(int(round(total * FPS))):
        g = f / FPS
        cur = max((sid for sid in order if starts[sid] <= g + 1e-9), key=lambda k: starts[k])
        s = next(x for x in SHOTS if x['id'] == cur); lt = g - starts[cur]
        c0, c1 = s['counter']; counter = None
        if '_rewind' in starts and starts['_rewind'] <= g < starts['_rewind'] + REWIND:
            counter = CP.log_lerp(4.35e17, 1.28, CP.ease_in_out((g - starts['_rewind']) / REWIND, 1.6)); cur = '_rewind'
        elif c0 is not None:
            if cur == 'ridge':
                counter = None if lt < CLIMB['ridge'] else CP.counter_log(lt, CLIMB['ridge'], s['dur'], 1e-3, c1)
            elif cur in CLIMB and c1 != c0:
                counter = c0 if lt < CLIMB[cur] else CP.counter_log(lt, CLIMB[cur], s['dur'], c0, c1)
            else:
                counter = c0
        frames.append(dict(t=round(g, 4), shot=cur, lt=round(lt, 4),
                           counter=None if counter is None else CP.format_lookback(counter),
                           label=LABEL.get(cur, '')))
    tl = dict(fps=FPS, total=total, starts=starts, voice=voice, frames=frames)
    json.dump(tl, open(os.path.join(OUT, 'timeline.json'), 'w'))
    print(f'total {total:.2f}s, {len(frames)} frames'); [print(f'  {k:14s} {v:7.2f}') for k, v in starts.items()]
    return tl

def voice():
    import soundfile as sf
    from kokoro_onnx import Kokoro
    tl = json.load(open(os.path.join(OUT, 'timeline.json')))
    V = os.path.join(REELS, 'tools', 'voices'); kok = Kokoro(os.path.join(V, 'kokoro-v1.0.onnx'), os.path.join(V, 'voices-v1.0.bin'))
    vd = os.path.join(ROOT, 'voice', NARR['voice']); os.makedirs(vd, exist_ok=True)
    lines = []
    for i, (start, end, text, shot) in enumerate(tl['voice'], 1):
        speed = 0.92
        while True:
            audio, sr = kok.create(text, voice=NARR['voice'], speed=speed, lang=NARR['lang']); dur = len(audio) / sr
            if start + dur <= end or speed >= 1.1: break
            speed = round(speed + 0.04, 2)
        p = os.path.join(vd, f'line_{i:02d}.wav'); sf.write(p, audio, sr); lines.append((start, dur, p))
        print(f'{i:2d} {shot:12s} {dur:4.2f}s slot {end - start:5.2f}s speed {speed} {"OK" if start + dur <= end else "TOO LONG"}')
    json.dump([[s, d, os.path.basename(p)] for s, d, p in lines], open(os.path.join(vd, 'lines.json'), 'w'))
    json.dump([[s, d, os.path.relpath(p, ROOT)] for s, d, p in lines], open(os.path.join(OUT, 'voice_lines.json'), 'w'))   # read by overlay.html
    # cinematic mix (same chain as space-reel-pipeline/mix_voice.py --fx cinematic)
    DUR = tl['total']; ir = os.path.join(REELS, 'voyager', 'voice', 'space_ir.wav')
    inputs, chains, labels = [], [], []
    for i, (start, _, p) in enumerate(lines):
        inputs += ['-i', p]; chains.append(f'[{i}:a]aresample=48000,aformat=channel_layouts=mono,adelay={int(round(start * 1000))}[v{i}]'); labels.append(f'[v{i}]')
    n = len(lines); inputs += ['-i', ir]
    clean = 'highpass=f=80,lowpass=f=12000,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2'
    graph = (f"{''.join(labels)}amix=inputs={n}:normalize=0,apad,atrim=0:{DUR},{clean},bass=g=3:f=110,treble=g=1.5:f=7000,"
             f"pan=stereo|c0=c0|c1=c0,asplit[dry][wet];[wet][{n}:a]afir=dry=10:wet=10,volume=0.30[rev];"
             f"[dry][rev]amix=inputs=2:normalize=0,atrim=0:{DUR}[pre]")
    graph = ';'.join(chains + [graph]) + f";[pre]loudnorm=I=-14:TP=-1.5:LRA=9,apad,atrim=0:{DUR}[out]"
    run([*inputs, '-filter_complex', graph, '-map', '[out]', '-ar', '48000', os.path.join(OUT, 'voice_track.wav')])
    print('wrote out/voice_track.wav')

ENC = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p']
def clip(sid):
    d = os.path.join(OUT, 'clips'); os.makedirs(d, exist_ok=True); p = os.path.join(d, f'{sid}.mp4')
    src = os.path.join(OUT, 'shots', sid)
    n = int(round(next(s['dur'] for s in SHOTS if s['id'] == sid) * FPS))
    if not os.path.exists(os.path.join(src, f'f_{n:04d}.png')): sys.exit(f'shot {sid} incomplete')
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(os.path.join(src, f'f_{n:04d}.png')):
        run(['-framerate', str(FPS), '-i', os.path.join(src, 'f_%04d.png'), *ENC, p])
    return p

def edit():
    tl = json.load(open(os.path.join(OUT, 'timeline.json')))
    clips = [clip(s['id']) for s in SHOTS]
    rw = os.path.join(OUT, 'clips', '_rewind.mp4')
    ids = [s['id'] for s in SHOTS]; ci = ids.index('cmb')
    # rewind recap: every shot from cmb back to ridge, reversed, accelerated, frame-blended (space-transitions)
    per = REWIND / ci; parts = []
    for k, sid in enumerate(reversed(ids[:ci + 1])):
        d = next(s['dur'] for s in SHOTS if s['id'] == sid); seg_d = min(d, 3.0); sp = seg_d / per
        p = os.path.join(OUT, 'clips', f'_rw{k:02d}.mp4')
        run(['-sseof', f'-{seg_d}', '-i', clips[ids.index(sid)], '-filter_complex',
             f"[0:v]reverse,setpts=PTS/{sp:.4f},tmix=frames=5:weights='1 1 2 1 1',fps={FPS},trim=duration={per:.4f}[v]", '-map', '[v]', *ENC, p])
        parts.append(p)
    lst = os.path.join(OUT, 'clips', '_rw.txt'); open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    run(['-f', 'concat', '-safe', '0', '-i', lst, '-vf', f'fps={FPS}', '-t', str(REWIND), *ENC, rw])
    seq = []
    for s, c in zip(SHOTS, clips):
        seq.append((c, s['out']))
        if s['out']['type'] == 'rewind': seq.append((rw, {'type': 'cut'}))
    inputs, g = [], []
    for i, (c, _) in enumerate(seq): inputs += ['-i', c]; g.append(f'[{i}:v]fps={FPS},format=yuv420p,setpts=PTS-STARTPTS,settb=1/{FPS}[s{i}]')
    cur, length = '[s0]', _dur(seq[0][0])
    for i in range(1, len(seq)):
        kind = seq[i - 1][1]; out = f'[x{i}]'
        if kind['type'] in ('flash', 'dip'):
            dur = kind['dur']; off = length - dur
            tr = 'fadewhite' if kind['type'] == 'flash' else 'fadeblack'
            g.append(f'{cur}[s{i}]xfade=transition={tr}:duration={dur}:offset={off:.4f},settb=1/{FPS}{out}')
            length = off + _dur(seq[i][0])
        else:
            g.append(f'{cur}[s{i}]concat=n=2:v=1:a=0,settb=1/{FPS}{out}'); length += _dur(seq[i][0])
        cur = out
    g.append(f'{cur}format=yuv420p[v]')
    run([*inputs, '-filter_complex', ';'.join(g), '-map', '[v]', *ENC, '-movflags', '+faststart', os.path.join(OUT, 'tm_base.mp4')])
    print(f'wrote out/tm_base.mp4 ({length:.2f}s, timeline {tl["total"]:.2f}s)')

def _dur(p):
    out = subprocess.run([FF, '-i', p], capture_output=True, text=True).stderr
    h, m, s = out.split('Duration: ')[1].split(',')[0].split(':'); return int(h) * 3600 + int(m) * 60 + float(s)

def final():
    ov = os.path.join(OUT, 'overlay', 'o_%04d.png')
    out = os.path.join(OUT, 'timemachine_reel_voice.mp4')
    run(['-i', os.path.join(OUT, 'tm_base.mp4'), '-framerate', str(FPS), '-i', ov, '-i', os.path.join(OUT, 'voice_track.wav'),
         '-filter_complex', '[0:v][1:v]overlay=format=auto,format=yuv420p[v]', '-map', '[v]', '-map', '2:a',
         '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '17', '-c:a', 'aac', '-b:a', '192k',
         '-shortest', '-movflags', '+faststart', out])
    print('wrote', out)

if __name__ == '__main__':
    {'timeline': timeline, 'voice': voice, 'edit': edit, 'final': final}[sys.argv[1]]()
