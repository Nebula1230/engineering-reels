# Transition catalogue: timing, recipes, failure modes

| Transition | Typical length | Recipe | Failure mode, and fix |
|---|---|---|---|
| Scale flight | 3–6 s | `keyed()` with distance in log space; FOV held or narrowing slightly | Feels slow then sudden: you interpolated linear distance. Switch to log. |
| Dot-to-dot hand-off | the cut itself is 1 frame | End shot A with the subject under 20 px; start shot B at the same px position and size, same motion vector | A visible "pop": the size or position differs by more than 2–3 px, or the motion direction flips. Export the positions and recompute. |
| Flash-through | 0.5–0.8 s | `transitions.py flash`, or in-scene: ramp the glare and exposure to white over 6–10 frames | Looks like a cheap fade: there's no bloom. Peak with gblur on the white frames (built in), and add a sound "whoosh". |
| Ride the line | 3–5 s | Emissive bevel curve; camera look-at runs ahead along the curve; the line fades on arrival | The line looks like a UI overlay: it needs perspective and depth of field. Keep it in 3D, thin, and fading with distance. |
| Whip pan | 0.25–0.4 s | `transitions.py whip`, or rotate the camera 30–60° in 6–8 frames with motion blur | Motion sickness: too long, or used twice in a row. |
| Star streak and warp | 1.5–3 s | Near-field dust plus a longer shutter during the leap only | Everything blurs, including the target: keep the target sharp (it's slow in screen space). |
| Match cut | 1 frame | Same shape at the same screen position and size (disc → disc, ring → ring) | Different sizes: set the camera distance with `handoff_distance`. |
| Dissolve | 0.8–1.5 s | `transitions.py dissolve` | Mushy double exposure: only for slow, awe moments, max 1–2 per film. |
| Dip to black | 0.6–1 s | `transitions.py dip` | Kills momentum: use only for chapter breaks or before the final reveal. |
| Rewind montage | 2–3 s | `transitions.py rewind` over the main scenes, most recent first | Unreadable: limit it to 5–7 clips, each about 0.4 s, and keep the frame blending. |

## Choreography checklist for a multi-scene film
1. In the scenario table, every row has a **transition-out** column (what carries us to the next scene).
2. For every boundary, write down the end and start camera state: position, look direction, velocity and lens.
3. Build the scenes so that the boundary frames *are designed*, not accidental.
4. Preview every boundary (1 s on each side) before the long render.
5. The voice pauses during transitions; the music swells there.
