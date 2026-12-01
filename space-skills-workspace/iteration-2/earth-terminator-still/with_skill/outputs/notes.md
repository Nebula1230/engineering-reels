# Earth on the terminator: Reel cover (1080x1920)

**Shot:** 28 Nov 2026, 22:30 UTC. Camera 3,500 km above the Gulf of Mexico, right over the sunset line, looking
north-north-west along it (rolled -20° for a diagonal). Day side (Mexico, Texas, the Plains, the Gulf) on the left, with
the low sun reddening the land near the terminator. Night side on the right: the city lights of the US East Coast,
Florida, the Great Lakes and Canada running up to the limb. The limb grades from a blue day-side atmosphere to an orange
sunset band where the terminator meets it, then to a faint green airglow line over the night side. Real stars fill the
top third, which also leaves room for a title.

## Files
- `cover.png`: final still, 1080x1920, Eevee, AgX Punchy.
- `earth_cover.py`: Blender 4.5 script (`blender -b --factory-startup -P earth_cover.py -- --out cover.png --samples 64`).
  All the art direction is in `SHOT`. The module also imports without bpy, so the numpy preview uses the same camera maths.
- `work/preview.py`: a numpy ray-cast composition preview (a few seconds each, not a render). I used it to choose the
  location, heading, pitch and roll before rendering in Blender. `work/sheet*.png` are the contact sheets.
- `renders/`: render iterations with their logs.

## Truth layer
| | Element |
|---|---|
| Real | Sun direction for that UTC instant (Almanac low-precision solar position + GMST, ~0.01°). Subsolar point is 21.4°S, 160.5°W, so the terminator passes through Chicago (sunset ≈ 22:20 UTC that day) and the Florida Gulf coast. |
| Real | Earth day map, night lights and clouds: Solar System Scope 8k (CC BY 4.0), mapped analytically (lon/lat from the surface position). |
| Real | Stars: ESA Hipparcos (real-sky skill), rotated ecliptic → equatorial → Earth-fixed with the same GMST, so they show the sky really behind Earth at that moment. |
| Derived | Day/night shading from the sun direction, reddened sunlight near the terminator, limb brightening from the path length through an exponential atmosphere (computed analytically in the shader from the ray's impact parameter). |
| Stylised | The atmosphere is ~3× thicker than real (24 km scale height) so the limb reads at phone size. The green airglow is real (557.7 nm oxygen emission, about 100 km up) but drawn brighter and closer to the limb. The cloud map is a composite, not the clouds of that day. City lights are warmed (sodium tint) and gamma-sharpened. AgX Punchy, light bloom and vignette. |

Credits for the caption: "Planet textures: Solar System Scope (CC BY 4.0) · Stars: ESA Hipparcos · rendered in Blender".

## Preflight (space-art-direction §0)
1. Shadows: no foreground casters. Earth and the shell have `visible_shadow = False`, and the lamp has shadows off (shading is analytic).
2. Clip range: 0.05 to 2e4 in units of 1000 km (ratio 4e5 ≤ 1e6).
3. Orientation: Earth-fixed frame with the poles on Z. The Earth object is never rotated.
4. Colour mode: AgX (lit solid hero). The emissive parts (lights, limb) are kept in the mid-range.
5. Framing: checked with the numpy ray-cast against the 9:16 FOV (lens 22 mm, vertical half-FOV 39°). The hero sits between y≈550 and the bottom, and the top 200 px and bottom 320 px hold no key detail.

## Iterations (3 Blender renders, ~1.5–2 min each on the iGPU)
Five numpy contact sheets (`work/sheet1-5.png`) came first. Over Europe, the terminator ran parallel to the limb, which
made a flat frame. Placing the camera *over* the terminator makes it project as a straight line running into the limb.
The US East Coast at dusk gives the densest lights right next to the line.
1. `r1`: composition worked, but the analytic twilight term washed the whole night side brown and the airglow was a hard green line.
2. `r2`: twilight over the disc cut to 12% (it stays full strength only on the limb), and the airglow made thinner and 4× fainter. Clean night side.
3. `r3` = `cover.png`: sun 4.2 → 5.6, stronger warm terminator tint, a little more limb glow, airglow and star density. 64 samples.

`check_still.py cover.png`: 1080x1920, 0.0% clipped white, 47.6% pure black (the night side and sky, intended), fill 33.8%,
hero hue 231° (blue Earth), safe-zone detail 0.09%. No errors in the render logs.

## Known limits / next steps
- The orange sunset band on the limb ends fairly abruptly where it meets the airglow. A wider `tw_k` lower bound (-0.28) would soften it.
- The top ~28% is stars only. That is deliberate title space for the Reel. For a cover with no text, raise `pitch` by about 4°.
- The bottom-left corner holds the brightest day-side area (the sun is high over the Pacific). It is not clipped, but it is the strongest highlight in the frame.
