# Red supergiant cover, notes

**Output:** `cover.png` (1080x1920 RGB PNG), rendered by `supergiant_cover.py` in Blender 4.5 with Eevee Next, 64 samples, AgX with the Medium High Contrast look.
`render_v1..v4.png` are the four iterations. `cover.png` is a copy of v4.

Re-render:
`blender -b --factory-startup -P supergiant_cover.py -- --out cover.png` (optional flags: `--hip`, `--ra`, `--dec`, `--roll`, `--samples`)

## How it is built
- **Photosphere:** a smooth UV sphere with an emission-only shader built from nodes. Two levels of noise warp the shape so the cells are irregular. A few huge Voronoi cells have soft dark lanes and hotter centres, because Betelgeuse shows only a handful of giant convection cells. On top of that are mid and fine plasma noise and broad hot regions. The resulting "temperature" goes through a colour ramp from deep red to orange to pale orange.
- **Limb darkening and reddening:** these come from Layer Weight (mu = cos θ). Brightness falls off as about mu^0.95, and the temperature also drops toward the edge. This is what keeps the star from looking like a flat ball.
- **Extended atmosphere:** an additive plane faces the camera in front of the star. It has three radial shells: a thin hot rim, a plume envelope stretched outward by radial noise (brighter toward the upper left, like the asymmetric plume seen in VLT images), and a faint rust-coloured dust shell. The same plane also dims and reddens the light behind it in dust lanes, using a tinted Transparent BSDF.
- **Star field:** made from real data. I took the Hipparcos catalogue (3017 stars in frame, V 0.8–11), projected it gnomonically around RA 290°, Dec +18° (rolled 35°) to match the camera's field of view, and drew each star as a Gaussian. Size and brightness come from magnitude and colour from B−V. A faint unresolved Milky Way glow comes from heavily blurred star counts. The result is written to a float image on a background plane parented to the camera, matched to the lens shift.
- **Compositor:** bloom (threshold 1.1), a light fog glow, a slight lens dispersion, and a vignette that is off-centre and computed in numpy.
- **Composition:** the star sits low in the frame (shift_y 0.09) so the upper third of plumes and stars has room for a title.

## Iterations and what I checked (viewing each PNG)
1. **v1:** overexposed and salmon-white. The cells looked like hard cracks (a "cracked lava ball"), the glow flooded the whole frame, and a bug in the compositor ellipse mask painted a bright oval in the centre. Fixes: I replaced the vignette with a numpy image, softened and enlarged the cells, deepened the colour ramp, and toned down the bloom and corona.
2. **v2:** good colour, but the disc was darker than its own rim, so it read as an eclipse or a backlit planet rather than a star. Fixes: more emission, and a dimmer, thinner rim shell.
3. **v3:** reads as a glowing star, but the limb darkening was too weak and the disc touched the frame edges. Fixes: stronger limb darkening, a slightly more distant camera, and a warmer highlight colour.
4. **v4 (final):** the sphere has depth and an emissive centre, the edge falls off to dark red, the plumes rise into a starfield of real stars, and there are margins on both sides. I confirmed 1080x1920 with ffmpeg.

## Known limitations
- The brightest cells still lean slightly pink-salmon, which is how AgX desaturates very bright reds.
- The dust absorption lanes are subtle.
- The photosphere is emission-only, so there is no real relief or displacement. The depth comes from limb darkening and the layered atmosphere.
- Each render takes about 1–3 minutes on this iGPU. Shader compilation of the large node trees accounts for much of that.
