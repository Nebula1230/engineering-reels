# Real data sources for space scenes (checked 2026-11)

| What | Source | Access | Licence and credit |
|---|---|---|---|
| Star positions, magnitudes, colours (115k) | ESA Hipparcos I/239 via VizieR | `https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=I/239/hip_main&-out.max=unlimited&-out=HIP,RAICRS,DEICRS,Vmag,B-V&Vmag=%3C11` (the CDS Strasbourg hosts were unreachable; the Harvard mirror works) | Free scientific data; credit "ESA Hipparcos" |
| Planet, probe and Moon positions | NASA JPL Horizons API | `https://ssd.jpl.nasa.gov/api/horizons.api` (vectors, CENTER 500@10, ecliptic, AU-D); see `celestial-bodies/scripts/fetch_horizons.py` | Public |
| Planet and Moon textures (8k) | Solar System Scope | `https://www.solarsystemscope.com/textures/download/8k_<body>.jpg`, rings `8k_saturn_ring_alpha.png` | **CC BY 4.0**: credit "Planet textures: Solar System Scope (CC BY 4.0)" |
| Spacecraft models | NASA 3D resources | Example: Voyager `https://assets.science.nasa.gov/content/dam/science/psd/solar/2023/09/v/Voyager.glb` | NASA media guidelines: free, don't imply endorsement; credit "model: NASA". Hide its helper meshes (`Cube`, `_root`). |
| HDRIs, ground and metal PBR textures | Poly Haven | Through the Blender MCP skills (`polyhaven-*`) or `https://api.polyhaven.com` | CC0 (credit appreciated) |
| NASA SVS star maps | svs.gsfc.nasa.gov | **Blocks automated downloads (403)**; use Hipparcos instead | Public domain |

Verified numbers worth reusing:
- Moon light-time: 1.28 s.
- Sun: 8 min 20 s.
- Voyager 1 one light-day from Earth: 18 Nov 2026 (173.14 AU).
- Pale Blue Dot: 14 Feb 1990, 40.4 AU, Sun–Earth separation 1.39° as seen from Voyager.
- Heliopause: 121.6 AU (25 Aug 2012).
- Proxima: 4.24 ly. Betelgeuse: about 550–720 ly. Andromeda: 2.5 Mly, inclination about 77°.
- CMB: 13.8 Gyr.
- Schwarzschild: photon sphere 3M, critical impact parameter 3√3 M, ISCO 6M (orbital speed 0.5c for a static observer).
