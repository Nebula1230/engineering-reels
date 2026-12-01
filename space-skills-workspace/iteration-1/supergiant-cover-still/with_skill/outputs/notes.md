# Red supergiant cover: notes

**Deliverable:** `cover.png` (1080x1920 PNG, RGB). Raw render: `cover_raw_render.png`. Scene: `supergiant_cover.py`. Grade: `grade.sh`. Review: `contact_sheet.png` (iter1, iter2, iter3, raw iter4, graded final).

Rebuild:
```
blender -b --factory-startup -P supergiant_cover.py     # writes cover_raw_render.png (~75 s on the iGPU)
./grade.sh                                             # writes cover.png
```

## Shot design (space-art-direction)
- One hero: the star fills the 9:16 frame, slightly cropped left and right ("too big for the frame"). Its centre sits at y≈1080, inside the hero band. The upper third is dark sky with stars plus the companion, which leaves room for a title.
- Light: everything is self-luminous (emission-only), with no scene lamps. View transform is **Standard** at exposure −0.3, because AgX washed the star to cream. Bloom (compositor Glare/Bloom, threshold 1.0) is limited to the hot spots and the companion. Gentle vignette.
- "Huge next to small": the companion is a single bright point next to the 1,000-solar-radius star.

## Truth layer
| Element | Status |
|---|---|
| Background stars and Milky Way band | **Real.** ESA Hipparcos (`voyager/assets/hipparcos.tsv`) via `real-sky/blender_sky.py`. The camera aims at Betelgeuse's real RA/Dec (88.793°, +7.407°), so the background is the real sky behind Orion: the galactic anticentre side, b ≈ −9°. The view is rolled −35° about the line of sight for a diagonal composition, and the image is not mirrored (east is left). Parallax from Betelgeuse's position is ignored. |
| Giant convection cells | **Derived.** About 7 cells across the disc, as interferometry of Betelgeuse shows. Voronoi SMOOTH_F1 with bright centres, scale normalised by the radius (failure-modes fix), domain-warped, plus a sub-cell layer. |
| Limb darkening, cooler limb | **Derived.** Emission ∝ 0.15 + 0.85·μ^0.9; the temperature drops 500 K towards the limb. |
| Lumpy, non-spherical silhouette | **Stylised** (3.5% displacement). Real Betelgeuse is measurably asymmetric. |
| Surface colour | **Blackbody, shifted cooler.** Blackbody node driven by 2250–3750 K (lanes to hot cells). Betelgeuse's Teff is about 3500 K. A true 3500 K blackbody renders pale peach in sRGB (measured in iter3). The palette is shifted cooler for a saturated orange, the same "filtered" trick the skill uses for the Sun. Say so if asked. |
| Extended atmosphere and plumes | **Stylised.** Eevee volume shell to 2.3 R: thin bright layer exp(−10h) plus noisy plumes exp(−4.5h), reddening with height. Brightness is exaggerated. The optically-thin glow in front of the disc is dimmed for clarity. |
| Dark dust clumps (stronger on the southern side) | **Stylised** nod to the 2019–20 "Great Dimming" dust cloud. |
| Companion point (upper left) | **Stylised placement.** It stands in for the companion reported in 2025 (α Ori B, "Siwarha"). The projected separation (1.32 R) is chosen on its orbit, and the colour and glow are invented. It is point-like, as it would be at this scale. Check the published numbers before quoting them in a caption, or drop it with `--companion 0`. |
| Colour grade | **Post.** Per-channel curves in ffmpeg (`grade.sh`). It lifts orange mid-tones and crushes the brown haze to black. It was applied because the 4-render budget ran out. Next render: move this into the scene (strength ≈1.8 and lanes ≈2000 K, or a compositor RGB Curves node) and drop the post grade. |

Caption credit: "Stars: ESA Hipparcos. Star surface and atmosphere: simulated."

## Iterations (4 renders, about 75 s each)
1. **Blown out to yellow-white.** Volume emission is per unit length and the paths are about 300 units, so the atmosphere integrated to more than 5×. Fix: normalise the volume densities by R.
2. **Beige "marble ball".** The disc was too dim (dim orange reads as brown in sRGB), fine noise and warp swamped the giant cells, and a broad haze covered the sky. Fix: brighter, high-contrast cells, stronger limb darkening, tighter halo.
3. **Cells read well but everything is peach and foggy.** Pixel sampling showed the lanes at linear (0.77, 0.28, 0.05), the physical colour of the blackbody, and the sky haze at (85, 50, 22). Fix: cooler palette, filamentary halo, foreground glow suppressed, more dust.
4. **Best structure and darker sky, but the disc read brown** (lanes at linear 0.30, 0.10, 0.01: too dim). Fixed with the curves grade (see above).

## Checks done
- Output is 1080x1920, rgb24, 9:16 (ffprobe). No Python errors or tracebacks in `render1-4.log`.
- Looked at every still and at the contact sheet at thumbnail size: the hero reads, the colour is alive, the cells read as huge, and the limb separates from the black sky.
- Failure-mode list: cells are not sub-pixel (scaled by R); there are no tile cracks (SMOOTH_F1); the image is not washed out (Standard transform plus grade); there is no faceting on stars or companion; clip range is 1 … 1e6.
- Background (sky at the top) after grade is about (31, 12, 5); hot spots reach about (255, 233, 150) only in the cell centres.

## Known weaknesses
- A faint lighter rim runs exactly along the silhouette, where the limb volume layer meets the surface. It is barely visible at phone size.
- The Milky Way band is too faint to see under the Standard transform (milky = 0.08); only individual Hipparcos stars show.
