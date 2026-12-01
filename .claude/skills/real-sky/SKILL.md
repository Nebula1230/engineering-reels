---
name: real-sky
description: Build a scientifically real night sky or star background for 3D scenes and videos, using about 115,000 real stars from the ESA Hipparcos catalogue in their true positions and colours, plus a Milky Way band in true galactic coordinates. Works in Blender (instanced stars that stay infinitely far) or as an 8K equirectangular texture for GPU shaders. Use it whenever a space scene, night sky, astrophotography-style landscape, starfield, Milky Way shot or lensed background is needed, instead of random stars or an AI or stock sky, even if the user just says "add stars" or "make the background prettier".
---

# Real sky

A real star field reads as "real" even when viewers can't say why: constellations, the Pleiades, the Milky Way's dust lanes and its bright core near Sagittarius. Random stars look like noise. This skill gives you the real sky in two forms.

## 1. Get the catalogue (once per machine)
```bash
curl -s --max-time 600 -o hipparcos.tsv "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=I/239/hip_main&-out.max=unlimited&-out=HIP,RAICRS,DEICRS,Vmag,B-V&Vmag=%3C11"
```
This gives about 115k rows of HIP, RA, Dec (degrees, ICRS), V magnitude and B−V. The project already has a copy at `~/Documents/engineering-reels/voyager/assets/hipparcos.tsv`; set `HIPPARCOS_TSV` to point elsewhere.

## 2. Blender: `scripts/blender_sky.py`
```python
import sys; sys.path.insert(0, '<this skill>/scripts')
import blender_sky as bs
bs.set_scene(bpy.context.scene, cam)          # after read_factory_settings and creating the camera
sky = bs.build_sky(R=np.eye(3), radius=9e5, milky=0.4, size_k=1.0)
```
- **How it works:** RA/Dec (equatorial) are rotated into the **ecliptic** frame (obliquity 23.4393°), the same frame as JPL Horizons vectors, so planets and stars agree. Each star is a point; geometry nodes instance a tiny sphere scaled by magnitude, coloured by blackbody temperature from B−V (Ballesteros 2012), with emission ∝ 10^(−0.32(V−6.5)).
- The sky object **copies the camera's location**, so the stars behave as infinitely far away. Keep `radius` below the camera's `clip_end`.
- The world shader adds the **Milky Way**: a band around the galactic plane (`exp(-8|dot(dir, GNP)|)`), brighter towards the galactic centre, with noise-modulated dust. Increase `milky` (3+) for landscape astrophotography looks, and decrease it (0.1–0.3) when planets are the subject.
- `R` (3×3) rotates the whole sky. For a **ground scene**, build a local horizon frame where the galactic centre sits about 25–35° above the horizon, then put the terrain in that frame (see `night_ridge` in `~/Documents/engineering-reels/timemachine/blender/concepts.py`).
- **Close-up rule:** if the camera moves close to instanced points, stars become visible spheres. For the main sky this never happens (it follows the camera), but for star *clusters* in the scene, shrink them with camera distance.

## 3. GPU shaders: `scripts/make_sky_texture.py`
Generates an 8192×4096 equirectangular PNG in **galactic coordinates** (Milky Way horizontal through the centre, the galactic centre at u = 0.5) with stars splatted as small kernels and a procedural Milky Way with dust lanes. Run it with any Python that has numpy (for example the project's `tools/piper-venv`). Sample it in the shader with `uv = (0.5 − atan(d.y, d.x)/2π, 0.5 − asin(d.z)/π)`, and rotate `d` with a sky matrix to place the band where the composition needs it. For lensing, blur by ray winding (texture LOD bias) to avoid moiré near the photon ring.

## Taste notes
- A starfield behind a bright planet should be **sparse**. Reduce `size_k` and `milky`, or the planet competes with the noise.
- For landscape night skies, push the Milky Way, keep the terrain as a near-black silhouette, and add a faint green **airglow** gradient on the horizon. It's real, and it sells the realism.
- Under the **Standard** view transform (used for saturated self-luminous scenes), the Milky Way glow is about 3× brighter than under AgX and can turn the whole background grey. Drop `milky` to about 0.05–0.1 there.
- Credit "Stars: ESA Hipparcos" in captions.
