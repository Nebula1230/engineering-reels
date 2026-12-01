# Red supergiant cover (1080x1920)

**Deliverable:** `cover.png` (1080x1920, 8-bit RGB). Script: `supergiant_cover.py` (Blender 4.5 Eevee plus numpy post-processing in Blender's own Python, all in one script).

```
blender -b --factory-startup -P supergiant_cover.py -- --pct 100 --samples 32 --name cover.png
```
Final render: about 2 minutes while other renders shared the iGPU.

## Look / approach
- **Composition:** the star is huge, sits low and right, and runs off the frame edges, so it reads as enormous. The top ~35% is dark starfield with headroom for a Reel title.
- **Photosphere:** a displaced (slightly lumpy, non-spherical) sphere. The emission comes from a procedural *temperature* field fed into a Blackbody node, so the colour is physically driven. Components:
  - a few giant domain-warped Voronoi convection cells, as interferometry of Betelgeuse shows
  - dark intergranular lanes, medium cells and fine turbulent granulation
  - large hot plumes
  - brightness scales roughly with T^4
- **Limb:** limb darkening (cos-theta brightness term) and limb reddening (temperature drops toward the edge). Together they keep it from looking like a flat ball.
- **Envelope:** an Eevee volume around the star with a tight emissive chromospheric glow, ragged plumes and a cold dust shell. The dust absorbs and forward-scatters light from a shadowless point light at the core.
- **Background:** the starfield uses real Hipparcos stars (gnomonic projection of a Cygnus field, colours from B-V) and is composited behind the render's alpha.
- **Post-processing (numpy):** multi-scale FFT bloom, ACES tone map, cool shadow lift, vignette, light film grain.

## Iterations (4 renders)
1. Quarter-res preview: completely blown out. The surface was about 23 linear and the volume was too bright and too opaque. An earlier attempt at 128 volume samples, tile 2 and 64 TAA crawled for about 20 minutes on the shared iGPU and was killed. Its replacement settings were 64 volume samples, tile 4 and 16-32 TAA.
2. Quarter-res: exposure in range, but the disc was pale yellow, the haze muddy and the cells too regular.
3. Full-res (`_iter3.png`): good structure, but the disc was tan and flat and a brown veil covered the sky.
4. Full-res final: cooler and higher-contrast temperatures (1900-3450 K), stronger limb darkening, dimmer and more filamentary dust, a darker sky.

## Known limitations / next steps
- The dust and plume structure off the limb is subtle. A longer render with more volume samples, or a stronger `--envk` / `--lightk`, would show more of the ejected material.
- Hot spots could be pushed a little whiter for more punch, for example by raising the `heat` weight on the `hot` term.
- `_scene.blend` is saved for manual tweaks. `preview1.png`, `preview2.png` and `_iter3.png` are kept for comparison.
