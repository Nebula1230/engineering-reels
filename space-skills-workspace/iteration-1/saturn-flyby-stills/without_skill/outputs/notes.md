# Saturn flyby: preview stills

Shot: 5 s, 30 fps, 150 frames, 1080x1920. Chase-cam flyby: the camera coasts in a straight line past Saturn with the Voyager probe in the foreground. It starts at 443,000 km with the planet fully lit and the rings open about 16°. It ends near closest approach (233,000 km, 3.8 Saturn radii, 32° above the ring plane), looking down on the north-pole hexagon, with the terminator and the planet's shadow falling across the rings.

- `still_start.png`: frame 15 (0.5 s)
- `still_end.png`: frame 135 (4.5 s)
- `saturn_flyby.py`: builds the whole scene. Every frame of the camera and probe is keyframed, so `-- --anim` renders the full shot into `anim/`.

Re-render the stills:
`blender -b --factory-startup -P saturn_flyby.py -- --frames 15,135 --names still_start,still_end --samples 64`
(Each still takes about 30-40 s on the iGPU. The first run also builds a 21 MB star cache, `starmap_hipparcos_8k.npz`, next to the script.)

## How it's built (all from code and data, no generated imagery)
- **Saturn**: `8k_saturn.jpg` on an oblate sphere (60,268 / 54,364 km). Scale is 1 BU = 1000 km. The shader adds a little limb darkening.
- **Rings**: `8k_saturn_ring_alpha.png` on an annulus from 70,800 to 138,600 km. I chose that span so the Cassini division in the texture lands at its real radius (about 117,600 km).
- **Shadows**: the ring shadow on the planet and the planet's shadow on the rings are computed in the shaders by intersecting rays with the ring plane and the planet. Eevee's shadow maps produced two problems: grainy ring shadows on the planet (stochastic transparency) and a straight-edged lit wedge on the far rings.
- **Stars**: the real Hipparcos catalogue (115k stars) is drawn into an 8k equirectangular HDR. Brightness comes from V magnitude, with a gentle colour tint from B-V. The sky is oriented so world +Z is Saturn's actual north pole (RA 40.59°, Dec 83.54°), so the star field is the real one behind Saturn.
- **Light**: one Sun lamp, 18° above the ring plane. A faint warm fill (light from Saturn) is light-linked to the probe only.
- **Probe**: `Voyager_NASA.glb` with its `Cube`/`_root` helpers hidden. It is parented to the camera and scaled to sit near the lens, and it drifts and turns slightly over the shot for parallax.
- **Look**: AgX, Medium High Contrast. Eevee Next with 64 samples.

## What I checked (4 render iterations)
1. v1: the composition worked, but Saturn was small in both frames and the flyby had little drama. The stars were too dense, and the ring shadow on the planet was grainy (I confirmed this on a crop).
2. v2: I made the path approach and finish near closest approach, used a 28 mm lens and dimmed the stars. Turning on shadow jitter did not remove the grain.
3. v3: I switched to the analytic ring shadow, which a crop showed to be smooth. I also brightened the rings, because a flat Lambert surface under-lights them at low sun angles. A straight-edged lit "sliver" appeared on the far rings, and a crop identified it as a shadow-map artifact.
4. v4: I switched to the analytic planet shadow on the rings and raised the end of the path so the far ring arc shows above the planet. The shadow now curves cleanly across the rings.

Both PNGs are 1080x1920 RGB, as confirmed with ffmpeg.

## Known limitations and ideas for the full render
- There is no motion blur in the stills. Consider light camera motion blur for the full animation.
- The start frame leaves a lot of black sky. It works as an establishing frame, but the path could begin about 15% closer if you want more planet early.
- Saturn does not rotate. Its bands are almost featureless at this scale, so the rotation would not be visible over 5 s.
- The probe is a scale cheat: it sits near the lens, and Saturn's shadow can't fall on it.
- Credits: "Planet textures: Solar System Scope (CC BY 4.0)", "Voyager model: NASA", "ESA Hipparcos".
