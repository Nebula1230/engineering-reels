#!/usr/bin/env python3
"""Post-production for "The room no one has entered", driven by shots.json (space-reel-pipeline pattern,
adapted from timemachine/post.py).

  python3 post.py timeline                         -> out/timeline.json (shot starts, voice slots, per-frame text/labels/mini-map)
  ../tools/piper-venv/bin/python post.py voice     -> voice/<narrator>/line_*.wav + out/voice_lines.json + out/voice_track.wav (-14 LUFS)
  ../tools/piper-venv/bin/python music.py          -> out/music_pad.wav (original score, follows the timeline)
  node overlay.mjs                                 -> out/overlay/o_####.png (text layer, 1080x1920)
  python3 post.py final <film.mp4> <out.mp4>       -> film + text layer + voice + ducked music (any film size: the overlay is scaled)
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
REELS = os.path.dirname(ROOT)
OUT = os.path.join(ROOT, "out")
sys.path.insert(0, ROOT)
import geometry as G  # noqa: E402

FF = os.path.join(ROOT, "node_modules", "ffmpeg-static", "ffmpeg")
SPEC = json.load(open(os.path.join(ROOT, "shots.json")))
FPS, SHOTS = SPEC["fps"], SPEC["shots"]
NARR = SPEC.get("narrator", {"voice": "bm_george", "lang": "en-gb"})

LABEL = dict(ascending="Lighting stylised", gallery="Lighting stylised", kings="Lighting stylised",
             known_map="Known chambers · Petrie survey", muons="Muon paths stylised · real angular distribution",
             density="Simulated muon image · simplified physics", void="Position: Nature (2017) · shape approximate",
             nfc="Interior reconstructed", ending="Glow stylised")


def run(args):
    subprocess.run([FF, "-v", "error", "-y", *args], check=True)


# ---------------------------------------------------------------- mini-map (side view: y south->north = right->left, z up)
def mm(y, z):
    """Pyramid cross-section coordinates -> mini-map SVG coordinates (viewBox 0 0 230 150)."""
    return [round(115 - y, 2), round(148 - z, 2)]


def rect(b):
    return [*mm(b["y1"], b.get("apex", b["z1"])), round(b["y1"] - b["y0"], 2), round(b.get("apex", b["z1"]) - b["z0"], 2)]


def minimap_static():
    import math
    a = math.radians(G.ASC_ANGLE)
    gal_top = (G.GALLERY_END[1], G.GALLERY_END[2])
    return dict(
        outline=[mm(-G.HALF, 0), mm(0, G.HEIGHT), mm(G.HALF, 0)],
        passages=[[mm(G.ENTRANCE[1], G.ENTRANCE[2]), mm(G.ASC_JUNCTION[1], G.ASC_JUNCTION[2]),
                   mm(G.ASC_JUNCTION[1] - 60 * math.cos(math.radians(G.DESC_ANGLE)), G.ASC_JUNCTION[2] - 60 * math.sin(math.radians(G.DESC_ANGLE)))],
                  [mm(G.ASC_JUNCTION[1], G.ASC_JUNCTION[2]), mm(G.GALLERY_START[1], G.GALLERY_START[2])],
                  [mm(G.GALLERY_START[1], G.GALLERY_START[2]), mm(*gal_top)],
                  [mm(G.GALLERY_START[1], G.GALLERY_START[2]), mm(G.QUEENS["y1"], G.QUEENS["z0"])]],
        gallery_w=round(G.GALLERY_HEIGHT * math.cos(a), 2),
        rooms=[rect(b) for b in [G.KINGS, G.QUEENS] + G.RELIEVING],
        void=rect(G.BIG_VOID), nfc=rect(G.NFC))


def dot_path(shot, u):
    """Where the explorer is on the mini-map during a shot (u = 0..1), or None."""
    def lerp(p, q):
        return [p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u]
    E, J, GS, GE = (mm(p[1], p[2]) for p in (G.ENTRANCE, G.ASC_JUNCTION, G.GALLERY_START, G.GALLERY_END))
    kc = mm((G.KINGS["y0"] + G.KINGS["y1"]) / 2, G.KINGS["z0"] + 1)
    top = mm((G.KINGS["y0"] + G.KINGS["y1"]) / 2, G.RELIEVING[-1]["z1"])
    vc = mm((G.BIG_VOID["y0"] + G.BIG_VOID["y1"]) / 2, (G.BIG_VOID["z0"] + G.BIG_VOID["z1"]) / 2)
    nc = mm((G.NFC["y0"] + G.NFC["y1"]) / 2, G.NFC["z0"] + 1)
    q = mm((G.QUEENS["y0"] + G.QUEENS["y1"]) / 2, G.QUEENS["z0"] + 1)
    return {"entrance": lerp(mm(G.ENTRANCE[1] + 14, G.ENTRANCE[2]), E), "ascending": lerp(J, GS), "gallery": lerp(GS, GE),
            "kings": lerp(kc, top), "muons": q, "density": q, "void": vc, "nfc": nc}.get(shot)


# ---------------------------------------------------------------- timeline
def timeline():
    t, starts = 0.0, {}
    for s in SHOTS:
        starts[s["id"]] = round(t, 3)
        t += s["dur"]
    total = round(t, 3)
    voice = []
    for s in SHOTS:
        if s.get("voice"):
            voice.append([round(starts[s["id"]] + s["voice"][0], 3), s["voice"][1], s["id"]])
    voice.sort(key=lambda v: v[0])
    for i, v in enumerate(voice):
        nxt = voice[i + 1][0] - 0.15 if i + 1 < len(voice) else total
        v.insert(1, round(nxt, 3))                                   # [start, slot_end, text, shot]
    frames = []
    order = [s["id"] for s in SHOTS]
    revealed_at = starts["void"] + 0.8
    for f in range(int(round(total * FPS))):
        g = f / FPS
        cur = max((sid for sid in order if starts[sid] <= g + 1e-9), key=lambda k: starts[k])
        s = next(x for x in SHOTS if x["id"] == cur)
        lt = g - starts[cur]
        frames.append(dict(t=round(g, 4), shot=cur, lt=round(lt, 4), dur=s["dur"], text=s.get("text", ""),
                           label=LABEL.get(cur, ""), dot=dot_path(cur, min(1.0, lt / s["dur"])),
                           void=g >= revealed_at, nfc=g >= starts["nfc"] + 0.6))
    tl = dict(fps=FPS, total=total, starts=starts, voice=voice, frames=frames, minimap=minimap_static())
    os.makedirs(OUT, exist_ok=True)
    json.dump(tl, open(os.path.join(OUT, "timeline.json"), "w"))
    print(f"total {total:.2f}s, {len(frames)} frames")
    for k, v in starts.items():
        print(f"  {k:10s} {v:6.2f}")
    return tl


# ---------------------------------------------------------------- voice (Kokoro, local)
def voice():
    import soundfile as sf
    from kokoro_onnx import Kokoro
    tl = json.load(open(os.path.join(OUT, "timeline.json")))
    V = os.path.join(REELS, "tools", "voices")
    kok = Kokoro(os.path.join(V, "kokoro-v1.0.onnx"), os.path.join(V, "voices-v1.0.bin"))
    vd = os.path.join(ROOT, "voice", NARR["voice"])
    os.makedirs(vd, exist_ok=True)
    lines, bad = [], 0
    for i, (start, end, text, shot) in enumerate(tl["voice"], 1):
        speed = 0.95
        while True:
            audio, sr = kok.create(text, voice=NARR["voice"], speed=speed, lang=NARR["lang"])
            dur = len(audio) / sr
            if start + dur <= end or speed >= 1.15:
                break
            speed = round(speed + 0.04, 2)
        p = os.path.join(vd, f"line_{i:02d}.wav")
        sf.write(p, audio, sr)
        lines.append((start, dur, p))
        ok = start + dur <= end
        bad += not ok
        print(f"{i:2d} {shot:10s} {dur:4.2f}s slot {end - start:5.2f}s speed {speed} {'OK' if ok else 'TOO LONG'}")
    json.dump([[s, d, os.path.relpath(p, ROOT)] for s, d, p in lines], open(os.path.join(OUT, "voice_lines.json"), "w"))
    DUR = tl["total"]
    ir = os.path.join(REELS, "voyager", "voice", "space_ir.wav")
    inputs, chains, labels = [], [], []
    for i, (start, _, p) in enumerate(lines):
        inputs += ["-i", p]
        chains.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,adelay={int(round(start * 1000))}[v{i}]")
        labels.append(f"[v{i}]")
    n = len(lines)
    inputs += ["-i", ir]
    clean = "highpass=f=80,lowpass=f=12000,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2"
    graph = (f"{''.join(labels)}amix=inputs={n}:normalize=0,apad,atrim=0:{DUR},{clean},bass=g=3:f=110,treble=g=1.5:f=7000,"
             f"pan=stereo|c0=c0|c1=c0,asplit[dry][wet];[wet][{n}:a]afir=dry=10:wet=10,volume=0.22[rev];"
             f"[dry][rev]amix=inputs=2:normalize=0,atrim=0:{DUR}[pre]")
    graph = ";".join(chains + [graph]) + f";[pre]loudnorm=I=-14:TP=-1.5:LRA=9,apad,atrim=0:{DUR}[out]"
    run([*inputs, "-filter_complex", graph, "-map", "[out]", "-ar", "48000", os.path.join(OUT, "voice_track.wav")])
    print("wrote out/voice_track.wav", "| lines too long:", bad)


# ---------------------------------------------------------------- final mix + composite
def final(film, out):
    ov = os.path.join(OUT, "overlay", "o_%04d.png")
    probe = subprocess.run([FF, "-i", film], capture_output=True, text=True).stderr
    import re
    w, h = map(int, re.search(r", (\d{3,4})x(\d{3,4})", probe).groups())
    mix = ("[3:a]asplit[v][key];[2:a][key]sidechaincompress=threshold=0.05:ratio=3:attack=120:release=800:makeup=1[md];"
           "[v][md]amix=inputs=2:normalize=0,alimiter=limit=0.89[a]")
    run(["-i", film, "-framerate", str(FPS), "-i", ov, "-i", os.path.join(OUT, "music_pad.wav"), "-i", os.path.join(OUT, "voice_track.wav"),
         "-filter_complex", f"[1:v]scale={w}:{h}[ov];[0:v][ov]overlay=format=auto,format=yuv420p[vid];{mix}",
         "-map", "[vid]", "-map", "[a]", "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out])
    print("wrote", out)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "timeline":
        timeline()
    elif cmd == "voice":
        voice()
    elif cmd == "final":
        final(os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]))
