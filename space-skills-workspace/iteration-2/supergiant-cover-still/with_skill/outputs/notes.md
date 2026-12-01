# Red supergiant cover (Betelgeuse-like), 1080x1920

- `cover.png`: the final still (identical to `v4.png`).
- `supergiant_cover.py`: the Blender 4.5 script that reproduces it:
  `blender -b --factory-startup -P supergiant_cover.py -- --out cover.png`
- `v1.png` to `v4.png` and `render_v*.log`: the four review iterations (no render errors in any log).

## Shot design (space-art-direction)
- **One hero, diagonal, 9:16.** The star's centre sits at pixel (980, 1500) with a disc radius of 1050 px. That puts it off the optical axis through lens shift (shift_x −0.229, shift_y 0.281), so the disc stays circular. The limb runs diagonally from the left edge (y≈1120) to the upper right (y≈450). Black space with real stars and a glowing gas plume fill the upper-left triangle. The hero band sits inside y 450 to 1450, and the top 200 px stay calm for a title.
- **Close camera.** The camera is 2.04 radii from the centre and the disc spans 29.4° of angular radius, so you see the near cap curving away. This is what keeps it from reading as a flat ball.
- **Self-luminous only.** There are no lamps. The star, the halos and the plume are all emission. The Standard view transform keeps the red from turning into cream, and the compositor adds bloom, light dispersion and a vignette (`scene_kit.render_setup(kind='glowing')`).
- **Preflight.** No shadow casters, since everything is emission with `visible_shadow` off. The clip range is 1 to 1e6. There is no orientation issue (a star has no rings or bands). Colour mode is Standard. Framing was computed: the disc radius in pixels comes from f_px·tan(asin(R/D)).

## Truth layer
| Element | Label | Notes |
|---|---|---|
| Background stars | **Real** | ESA Hipparcos (about 115k stars) with true RA/Dec, V magnitude and B−V blackbody colour, via `real-sky/blender_sky.py`. The sky is rotated so Betelgeuse's direction (RA 88.79°, Dec +7.41°) is straight ahead with celestial north up. Approximation: these are the directions seen from the Sun's side. Stars nearer than about 550 ly would sit elsewhere when seen from beside Betelgeuse. |
| Giant convection cells | **Derived** | Interferometry (VLTI/PIONIER, Montargès et al.) shows a handful of huge cells on Betelgeuse. The disc uses domain-warped Voronoi SMOOTH_F1 at about 3 cells per radius (scale per radius, not per unit), with sub-cells and fine noise. |
| Limb darkening and reddening | **Derived** | Emission and colour fall towards the rim. Because the camera is close, only the outer rim is darkened (Facing^2.5). Otherwise the whole visible cap would turn dim. |
| Lumpy, non-spherical limb | **Derived** | ALMA and VLTI show an irregular photosphere. A gentle 1.2%·R displacement creates it. |
| Gas plume rising from the limb | **Derived, then stylised** | VLT/NACO saw a plume reaching several radii (Kervella et al. 2009), and the Great Dimming of 2019–20 was a lumpy mass ejection. The extent, brightness and filament density here are art-directed. |
| Colours | **Stylised** | The celestial-bodies cinematic "red" ramp (#3a0500 → #a82400 → #ff5a0a → #ffa040) replaces the pale-peach true blackbody colour of about 3600 K. Caption it as **"colours enhanced"**. |
| Glow halos | **Stylised** | A thin hot glow hugs the limb, with a wide faint envelope haze. Both are drawn only on the far hemisphere, with exact exp() falloff from the limb. |

Suggested caption credit: *"Simulated view, colours enhanced. Stars: ESA Hipparcos."*

## Review loop (check_still.py --glowing --hue 8-32)
| Iter | Change | white % | fill % | hero sat | hero val | hue | Eye |
|---|---|---|---|---|---|---|---|
| v1 | first pass | 0.01 | 19.5 | 0.955 | 0.624 | 15.8 | Sky flooded orange by plume emission. The disc is smoky with absorption over its face. The lumps make it look like a rock. |
| v2 | plume emission ÷2, absorption ÷6, outer halo ÷2.5, lumps 3.5%→1.2% | 0.01 | 23.8 | 0.970 | 0.663 | 17.1 | Dark sky and a clean glowing limb. The disc is dim because Facing-based limb darkening dims the whole close cap. |
| v3 | rim-only limb darkening, crisper cells, plume split into thin face layer plus strong lobe | 0.01 | 25.0 | 0.965 | **0.731** | 18.0 | Passes the numbers. The plume's dust absorption muddies the upper-left disc, and the wisps read as smoke. |
| v4 (cover) | emission-only plume, smaller and crisper giant cells, strength 1.3 | 0.01 | 20.0 | **0.971** | 0.635 | **16.3** | Best structure: glowing filaments rising off the limb and visible cells. **Warning: hero value 0.64 < 0.70 (slightly dim).** |

v4 was chosen over v3 because its surface and plume read as a star rather than a cloudy planet. The cost is that the brightest pixels are slightly less bright.

## Known gap and next step
The render budget (4 iterations) ran out with the hero value at 0.64. The fix is one more render of about 3.5 min with no code change:
`blender -b --factory-startup -P supergiant_cover.py -- --out cover.png --strength 1.5`
(or `--exposure 0.25`). Re-check with `check_still.py --glowing --hue 8-32` and watch that the hue stays below about 32° (strength above about 1.3 starts clipping the reds towards gold). No post-render colour grade was applied to `cover.png`.

## Render facts
Blender 4.5.17 LTS, Eevee Next, 64 samples, volumetric tile 2 / 128 steps. Each render takes about 3.6 min on the Intel iGPU. Bloom is a Fog Glow at threshold 0.85, followed by lens dispersion 0.004 and a 0.4 vignette.
