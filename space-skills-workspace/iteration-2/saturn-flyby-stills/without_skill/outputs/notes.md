# Saturn flyby: preview stills

Shot: 5 s, 30 fps (150 frames), 1080x1920 vertical, Blender 4.5 Eevee (Next).

- `still_start.png`: frame 8 of 150 (~0.25 s)
- `still_end.png`: frame 143 of 150 (~4.75 s)
- `saturn_flyby.py`: builds the whole shot and renders one frame or the full animation
- `make_stars.py`: builds `stars_8k.exr` from the real Hipparcos catalogue (run once, already done)
- `iter1/`, `iter2/`, `iter3/`: earlier test renders (kept for comparison)

## Re-render / full shot
```
B=~/Documents/engineering-reels/tools/blender-4.5.17-linux-x64/blender
$B -b --factory-startup -P saturn_flyby.py -- --frame 8 --out $PWD/still_start.png --samples 128
$B -b --factory-startup -P saturn_flyby.py -- --anim --out /some/dir/frame_#### --samples 64
```
Timing on the iGPU: about 50–60 s per full-res frame at 96–128 samples. The full 150 frames would take about 1.5 h at 64 samples or about 2.5 h at 128. The stills were rendered with 128 samples.

## Look / design
- **Camera:** the flight path is a straight line at constant speed (no easing, so it feels like a spacecraft). It runs from 11.5 Saturn radii (sunlit side, rings 24° open) to 3.9 radii (phase angle ~100°, dropping to 9° above the ring plane). The aim drifts so Saturn slides up and to the right and the camera banks −22° to −36°. Vertical FOV 52°.
- **Spacecraft:** the NASA Voyager GLB (helpers `_root`/`Cube` hidden) flies just ahead of the camera, lower left, as a chase subject. Its attitude stays fixed in inertial space with the high-gain dish pointed sunward (≈ Earthward from Saturn), as on the real 3-axis-stabilised probe. Because of that, the camera seems to swing around the probe as it turns to track Saturn. A weak warm "Saturnshine" fill lights only the probe, using light linking.
- **Saturn:** 8k Solar System Scope map, oblate to real proportions (polar/equatorial 0.902), slight saturation lift, and a faint warm limb glow on the day side.
- **Rings:** a real ring opacity/colour profile mapped radially to the true radii (74,500–139,100 km, so the Cassini division falls in the right place). They use sun-facing shading, because ring particles stay bright at low sun angles; a flat Lambert plane looked muddy. The planet casts a real shadow on the rings (Eevee shadow maps; see the notch at left in the start frame). The rings' shadow on the planet is computed analytically in the planet shader by tracing to the ring plane. That makes it clean and keeps the ring banding, unlike Eevee's grainy stochastic transparent shadows (visible in iter1–3).
- **Stars:** about 25k real Hipparcos stars (V<7.5) with B−V colours, rotated so Saturn's true north pole is up. They are kept dim, as the background.
- **Grade:** AgX Medium High Contrast, −0.2 EV, subtle bloom. Motion blur shutter 0.3. On the end frame the planet shows slight blur from the fast pass; this is intentional and will read as speed in motion.
- **Reels safe zones:** Saturn and the probe sit in the upper and middle part of the frame, leaving the bottom ~20% (caption/UI area) mostly empty.

## Known limitations / possible tweaks
- The Voyager dish is near-white under full sun (true to the real hardware, but bright). It could be toned down.
- The end frame is mostly night side plus rings. For a brighter, more "hero" end, lower the end phase angle (`P1 = sph(390, -104, 9)` → e.g. azimuth −80).
- No moons, no ring self-shadowing or unlit-side ring translucency (the camera stays on the sunlit side the whole time).
- No AI imagery: all textures are the provided Solar System Scope maps (CC BY 4.0, credit "Planet textures: Solar System Scope") plus the NASA model and the Hipparcos catalogue.
