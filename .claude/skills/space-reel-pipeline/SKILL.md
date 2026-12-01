---
name: space-reel-pipeline
description: Produce a finished vertical science or space video (Instagram Reel, TikTok, YouTube Short) from a scenario: shot list and edit, resumable Blender or GPU renders, an HTML typography layer with labels pinned to 3D objects, a local Kokoro voiceover with cinematic or radio effects, compositing with bloom, Instagram/TikTok loudness and safe zones, automatic overnight finishing, and frame-by-frame verification. Use it whenever the user wants to turn a space/science idea, script or storyboard into an actual MP4, add a voiceover or on-screen text to a render, check or fix a rendered video, or post a video, even if they only say "make the video".
---

# Space reel pipeline

From an approved scenario to a postable MP4. Everything here ran end to end on a laptop with an Intel iGPU. Most steps are resumable, because long renders get interrupted.

## 0. Scenario first
A table with time, visual, voiceover, on-screen text and the real fact used. About 2.3–2.5 spoken words per second, so 60 s ≈ 130–150 words. Give each section its own small "reveal" for retention. Check every number before production and keep a fact sheet (with real-vs-stylised notes) in the project's `SCRIPT.md`.

## 1. Stills before frames
For each shot, render one or two stills at the key moment, then make a contact sheet:
```bash
ffmpeg -i a.png -i b.png -i c.png -filter_complex "[0]scale=360:-1[a];[1]scale=360:-1[b];[2]scale=360:-1[c];[a][b][c]hstack=3" sheet.png
```
Review it against `space-art-direction` and iterate. **Show the user the stills before any multi-hour render.**

## 2. Shot list and edit
`edit.json`: `{"fps": 30, "shots": [["L", 4.0], ["S", 5.0], …]}`. Each shot is built by its own function with local time; render only the seconds the edit uses (`--until`), always with `--resume` (skip existing frames). Shots render to `out/shot_<X>/f_####.png`; the compositor maps global frames to shot frames.

## 3. Text layer (HTML, transparent)
`assets/overlay_template.html`: Inter font, kicker plus title header (top band about y 215), caption (about y 1440, with a dark radial backing so it reads over bright frames), credits line, and tags pinned to 3D points. Render it with puppeteer (`omitBackground: true`). For labels that follow objects, export per-frame projected positions from Blender (`world_to_camera_view`) to JSON and read them in the page. Keep text inside y 200–1600 and away from the right edge (platform buttons).

## 4. Voice (local, no cloud)
- `scripts/make_voice_kokoro.py <voice>`: the Kokoro TTS (Apache-2.0). It reads `lines.py` (start time, text), checks every line fits its slot, and speeds up by at most 1.1× only when needed. `bm_george` (deep British) was the preferred voice.
- `scripts/mix_voice.py <voice-dir> --fx dry|cinematic|radio [--mux]`:
  - **cinematic** convolves the voice with a synthesised 3.2 s stereo hall impulse (decorrelated noise × exponential decay), mixed at 30%, plus warmth.
  - **radio** gives band-limited mission-control audio with NASA Quindar tones (2525 Hz in, 2475 Hz out, 250 ms).
  - Both are levelled with `loudnorm` to **−14 LUFS**, true peak −1.5 dBTP.
  Avoid discrete echo repeats (`aecho`); they sound cheap.
- Music: suggest it be added in the platform's editor at 10–15% (about −17 to −20 dB under the voice), or mix it in yourself with ducking when the user provides a licensed file.

## 5. Composite
`scripts/composite.mjs` symlinks the frames in edit order, renders the overlay, and overlays them with ffmpeg (`libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart`). For GPU black-hole renders, add the RGB bloom chain from `relativistic-raytracing`. Then mux the voice (`-c:v copy -c:a aac -b:a 192k`).

## 6. Automatic finishing (overnight)
Chain render → composite → voice so it runs with no one around:
```bash
until grep -q "ALL SHOTS DONE" out/render.log; do sleep 60; done; node composite.mjs && python3 voice/mix_voice.py <voice> --fx cinematic --mux
```
The laptop must stay plugged in with suspend disabled: a sleep caused a 38-minute stall on a single frame. No internet is needed for rendering.

## 7. Verify before saying "done"
- `ffmpeg -i final.mp4` should show 1080×1920, 30 fps, H.264 High yuv420p, AAC, and the expected duration.
- Sample one frame per shot into a contact sheet and actually look at it.
- Run `space-art-direction/scripts/check_still.py` on those frames (use `--glowing` for star or disc shots) and fix any warnings before posting.
- Run `grep -E "Error|Traceback" render.log | sort | uniq -c`; separate harmless warnings (Eevee "Shadow buffer full") from real failures.
- Check the voice sync with `silencedetect` (speech starts versus scheduled times).

## 8. Posting notes
- Use **Reel** in Instagram's + menu, not Remix (Remix asks you to "add a clip").
- Upload the same clean file to each platform; never re-upload a downloaded Reel.
- TikTok can't change the sound after posting: use Drafts or post as private first.
- Credits go in the caption (Solar System Scope CC BY 4.0, NASA models, ESA Hipparcos, Poly Haven).
