#!/usr/bin/env python3
"""Post-production for "How do you build THIS with copper tools?" (shots_build.json, out_build/).

  python3 post_build.py timeline                      -> out_build/timeline.json
  ../tools/piper-venv/bin/python post_build.py voice  -> out_build/voice_track.wav (+ voice_lines.json)
  ../tools/piper-venv/bin/python music_build.py       -> out_build/music_pad.wav
  node overlay_build.mjs                              -> out_build/overlay/o_####.png
  python3 post_build.py edit <frames_dir> <base.mp4>  -> the 9 segments joined (whip, cuts, flash, wipe) at exact times
  python3 post_build.py final <base.mp4> <out.mp4>    -> + text layer + voice + ducked music
  python3 post_build.py tracks <gpu_out_dir>          -> copy each shot's tracks.json (our block on screen) for the overlay
GPU edition: prefix every command with PYRAMID_SPEC=shots_gpu.json (out_gpu/, overlay_gpu.html, frames <seg>/frames/).
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
REELS = os.path.dirname(ROOT)
FF = os.path.join(REELS, "wankel", "node_modules", "ffmpeg-static", "ffmpeg")
# PYRAMID_SPEC=shots_gpu.json selects the GPU edition ("follow one block"): its own out dir and frame layout
SPEC = json.load(open(os.path.join(ROOT, os.environ.get("PYRAMID_SPEC", "shots_build.json"))))
OUT = os.path.join(ROOT, SPEC.get("out_dir", "out_build"))
FRAMES = SPEC.get("frames", "{seg}/f_*.png")
FPS, SHOTS, SEGS = SPEC["fps"], SPEC["shots"], SPEC["segments"]
NARR = SPEC["narrator"]


def run(args):
    subprocess.run([FF, "-v", "error", "-y", *args], check=True)


def timeline():
    t, starts = 0.0, {}
    for s in SHOTS:
        starts[s["id"]] = round(t, 3)
        t += s["dur"]
    total = round(t, 3)
    voice = sorted([[round(starts[s["id"]] + s["voice"][0], 3), s["voice"][1], s["id"]] for s in SHOTS if s.get("voice")])
    for i, v in enumerate(voice):
        v.insert(1, round(voice[i + 1][0] - 0.12 if i + 1 < len(voice) else total, 3))
    frames = []
    order = [s["id"] for s in SHOTS]
    for f in range(int(round(total * FPS))):
        g = f / FPS
        cur = max((sid for sid in order if starts[sid] <= g + 1e-9), key=lambda k: starts[k])
        s = next(x for x in SHOTS if x["id"] == cur)
        frames.append(dict(t=round(g, 4), shot=cur, lt=round(g - starts[cur], 4), dur=s["dur"], text=s.get("text", ""), label=s.get("label", "")))
    tl = dict(fps=FPS, total=total, starts=starts, voice=voice, frames=frames,
              segs=[[s["seg"], s["span"][0], s["span"][1]] for s in SEGS], ring=SPEC.get("ring", {}), route=SPEC.get("route", {}))
    os.makedirs(OUT, exist_ok=True)
    json.dump(tl, open(os.path.join(OUT, "timeline.json"), "w"))
    print(f"total {total}s, {len(frames)} frames")


def voice():
    import soundfile as sf
    from kokoro_onnx import Kokoro
    tl = json.load(open(os.path.join(OUT, "timeline.json")))
    V = os.path.join(REELS, "tools", "voices")
    kok = Kokoro(os.path.join(V, "kokoro-v1.0.onnx"), os.path.join(V, "voices-v1.0.bin"))
    vd = os.path.join(OUT, "voice")
    os.makedirs(vd, exist_ok=True)
    lines, bad = [], 0
    for i, (start, end, text, shot) in enumerate(tl["voice"], 1):
        speed = 1.0
        while True:
            audio, sr = kok.create(text, voice=NARR["voice"], speed=speed, lang=NARR["lang"])
            dur = len(audio) / sr
            if start + dur <= end or speed >= 1.2:
                break
            speed = round(speed + 0.04, 2)
        p = os.path.join(vd, f"line_{i:02d}.wav")
        sf.write(p, audio, sr)
        lines.append((start, dur, p))
        ok = start + dur <= end
        bad += not ok
        print(f"{i:2d} {shot:10s} {dur:4.2f}s slot {end - start:5.2f}s speed {speed} {'OK' if ok else 'TOO LONG'}")
    json.dump([[s, d, os.path.basename(p)] for s, d, p in lines], open(os.path.join(OUT, "voice_lines.json"), "w"))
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
             f"pan=stereo|c0=c0|c1=c0,asplit[dry][wet];[wet][{n}:a]afir=dry=10:wet=10,volume=0.2[rev];"
             f"[dry][rev]amix=inputs=2:normalize=0,atrim=0:{DUR}[pre]")
    graph = ";".join(chains + [graph]) + f";[pre]loudnorm=I=-14:TP=-1.5:LRA=9,apad,atrim=0:{DUR}[out]"
    run([*inputs, "-filter_complex", graph, "-map", "[out]", "-ar", "48000", os.path.join(OUT, "voice_track.wav")])
    print("wrote voice_track.wav | too long:", bad)


XF = {"whip": "hblur", "flash": "fadewhite", "wipe": "wipeleft", "dissolve": "fade"}


def edit(frames_dir, out):
    """Segments (PNG folders) -> one film, with exact xfade offsets so the total equals the timeline."""
    clips = []
    for s in SEGS:
        p = os.path.join(frames_dir, "clips", s["seg"] + ".mp4")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        run(["-framerate", str(FPS), "-pattern_type", "glob", "-i", os.path.join(frames_dir, FRAMES.format(seg=s["seg"])),
             "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-c:v", "libx264", "-crf", "14", "-preset", "medium", p])
        clips.append(p)
    inputs, g = [], []
    for i, c in enumerate(clips):
        inputs += ["-i", c]
        g.append(f"[{i}:v]fps={FPS},format=yuv420p,setpts=PTS-STARTPTS,settb=1/{FPS}[s{i}]")
    cur = "[s0]"
    length = SEGS[0]["span"][1] - SEGS[0]["span"][0]
    for i in range(1, len(SEGS)):
        prev = SEGS[i - 1]["out"]
        seg_len = SEGS[i]["span"][1] - SEGS[i]["span"][0]
        o = f"[x{i}]"
        if prev["type"] in XF:
            off = length - prev["dur"]
            g.append(f"{cur}[s{i}]xfade=transition={XF[prev['type']]}:duration={prev['dur']}:offset={off:.4f},settb=1/{FPS}{o}")
            length = off + seg_len
        else:
            g.append(f"{cur}[s{i}]concat=n=2:v=1:a=0,settb=1/{FPS}{o}")
            length += seg_len
        cur = o
    g.append(f"{cur}format=yuv420p[v]")
    run([*inputs, "-filter_complex", ";".join(g), "-map", "[v]", "-c:v", "libx264", "-crf", "15", "-preset", "slow",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", out])
    print(f"wrote {out} ({length:.2f}s)")


def final(film, out):
    import re
    probe = subprocess.run([FF, "-i", film], capture_output=True, text=True).stderr
    w, h = map(int, re.search(r", (\d{3,4})x(\d{3,4})", probe).groups())
    mix = ("[3:a]asplit[v][key];[2:a][key]sidechaincompress=threshold=0.05:ratio=3:attack=120:release=800:makeup=1[md];"
           "[v][md]amix=inputs=2:normalize=0,alimiter=limit=0.89[a]")
    run(["-i", film, "-framerate", str(FPS), "-i", os.path.join(OUT, "overlay", "o_%04d.png"), "-i", os.path.join(OUT, "music_pad.wav"),
         "-i", os.path.join(OUT, "voice_track.wav"),
         "-filter_complex", f"[1:v]scale={w}:{h}[ov];[0:v][ov]overlay=format=auto,format=yuv420p[vid];{mix}",
         "-map", "[vid]", "-map", "[a]", "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out])
    print("wrote", out)


def tracks(gpu_out):
    """OUT/tracks/<seg>.json from the GPU build outputs (<gpu_out>/<seg>/tracks.json)."""
    import shutil
    d = os.path.join(OUT, "tracks")
    os.makedirs(d, exist_ok=True)
    n = 0
    for s in SEGS:
        p = os.path.join(gpu_out, s["seg"], "tracks.json")
        if os.path.exists(p):
            shutil.copy(p, os.path.join(d, s["seg"] + ".json"))
            n += 1
    print(f"tracks: {n} shot(s) -> {d}")


if __name__ == "__main__":
    c = sys.argv[1]
    {"timeline": lambda: timeline(), "voice": lambda: voice(), "tracks": lambda: tracks(os.path.abspath(sys.argv[2])),
     "edit": lambda: edit(os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])),
     "final": lambda: final(os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]))}[c]()
