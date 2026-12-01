---
name: space-transitions
description: Design and build smooth transitions between scenes in science and space videos, so a multi-scene Reel or documentary feels like one continuous journey instead of a slideshow. Covers in-camera transitions (logarithmic scale flights, invisible dot-to-dot hand-offs between separately rendered scenes, riding a light ray or trajectory, light-speed streaks) and post transitions (flash-through, whip pan, dissolve, dip, zoom punch, rewind montage), plus counters that climb smoothly through orders of magnitude. Use it whenever a video has more than one scene, the user asks for "smooth transitions", "no hard cuts", "one continuous shot", "zoom out through the universe", a "powers-of-ten"-style scale journey, a recap or rewind, or says the cuts feel abrupt, even if they don't say "transition".
---

# Space transitions

Viewers forgive a simple scene; they don't forgive a jarring cut. In a science video the transition *is* the explanation: going from the Moon to the Sun shows distance, and going from galaxy to galaxies shows scale. Plan transitions in the scenario, at the same time as the scenes, not afterwards in the edit.

## 1. Pick the transition from the story beat
| Story beat | Transition | Why it works |
|---|---|---|
| Going **further** or **bigger** (Moon → Sun → star → galaxy) | **Scale flight** (log distance) or **dot-to-dot hand-off** | The motion *is* the information: viewers feel the distance |
| Entering **a bright object** (the Sun, an explosion, a flare) | **Flash-through** | The white frame hides the scene swap and reads as glare |
| Following **a path** (a probe's trajectory, a light ray, an orbit) | **Ride the line**: the camera tracks a visible line | It gives a thread to follow, so the cut disappears |
| **Speed or energy** (launch, slingshot, light-speed) | **Whip pan**, **speed ramp** or **star streaks** | Energy carries the eye across the cut |
| **Same shape**, different object (Moon disc → Sun disc → CMB sphere) | **Match cut** on shape and screen position | The eye stays put, so the brain accepts the new object |
| **Chapter change** or a mood reset | **Dip to black** or a slow **dissolve** | Gives a breath; use sparingly (max 1–2 per film) |
| **The ending** that recalls the journey | **Rewind montage** | The payoff: the whole journey in 2–3 s |
Rules of thumb:
- Never two identical transitions in a row.
- Keep the voice **silent during in-camera transitions**; narrate in the holds.
- Keep any **counter running through** the transition so time never stops.

## 2. In-camera techniques (Blender or shader), with `scripts/camera_paths.py`
- **Log-distance flights:** `log_lerp(d0, d1, u)` or `keyed(keys, t, log_index=…)`. A linear distance crawls at the start and teleports at the end; log distance feels constant from 1,000 km to a billion light-years. `keyed` uses velocity-continuous Catmull-Rom splines. Don't ease in and out at every key, because a stop-and-go camera reads as a cut.
- **Dot-to-dot hand-off between separately built scenes** (e.g. our galaxy scene → the Andromeda scene):
  1. End shot A with the next subject as a **point or small disc** at a known screen position (export it with `world_to_camera_view`).
  2. Start shot B with the camera placed so the same subject is at **the same screen position and apparent size** (`handoff_distance(r_a, d_a, r_b)`), with the same lens, the same direction of motion and the same speed in log terms.
  3. Cut on a frame where the subject is still tiny. The swap is invisible.
- **Ride a line:** draw the line as a bevelled curve with emission (a trajectory from JPL Horizons, or a stylised light ray) and parent the camera's look-at to a point moving along it slightly ahead of the camera. Fade the line out once the destination is reached.
- **Star streaks:** at warp speed, put near-field dust or stars close to the camera and lengthen the motion-blur shutter (0.5 → 1.5) during the leap. Keep the main sky (which follows the camera) sharp.
- **Matching motion:** the camera's direction and speed at the end of shot A must equal those at the start of shot B. Store `(position, velocity)` per shot boundary in the shot list.

## 3. Post transitions on rendered clips, with `scripts/transitions.py`
```bash
python transitions.py flash A.mp4 B.mp4 out.mp4          # white flash with bloom peak (0.6 s)
python transitions.py whip  A.mp4 B.mp4 out.mp4          # horizontal motion-blur slide (0.35 s)
python transitions.py dissolve|dip|zoom A.mp4 B.mp4 out.mp4
python transitions.py rewind recap.mp4 S1.mp4 S2.mp4 S3.mp4 --dur 3   # reversed, accelerated, streaked recap
python transitions.py chain  edit.mp4 A.mp4 flash B.mp4 whip C.mp4 cut D.mp4   # whole edit in one go
```
All of these are tested on real renders. The clips must share size and fps. Mix the voice afterwards (`space-reel-pipeline`).

## 4. Counters that climb through orders of magnitude
Use `counter_log(t, t0, t1, v0, v1)` to interpolate in log space with easing, and `format_lookback(seconds)` to get labels like "1.3 s", "8 min 19 s", "4.2 years" or "13.8 billion years". In the HTML text layer, update the number every frame during transitions, then **hold the exact value** during each scene. The real Sun–Earth light time is 499 s (8 min 19 s); "about 8 min 20 s" is the usual rounding.

## 5. Verify the smoothness
- Render **the transition region** of each boundary (the last 1 s of A and the first 1 s of B) at low resolution before the full render, and play it at speed.
- Check: does the subject's screen position jump? Does the camera speed jump? Does the brightness pop? Run `space-art-direction/scripts/check_still.py` on the two boundary frames: the `fill` and `hero_*` values should be close.
- See `references/transition-catalogue.md` for per-transition timing, recipes and failure modes.
