---
name: relativistic-raytracing
description: Render physically accurate black holes and other general-relativity visuals as a GPU fragment shader (WebGL2, headless Chrome on Vulkan): Schwarzschild and spinning Kerr light paths, Interstellar-style lensed accretion discs with Doppler beaming and gravitational redshift, the photon ring, a volumetric turbulent disc with hot spots, relativistic jets, a lensed real star background, a free-falling camera with aberration, and supersampling. Includes a numerical verifier against the analytic shadow sizes. Use it whenever the user wants a black hole, event horizon, gravitational lensing, wormhole-like distortion, "what you'd see falling into a black hole", or any spacetime-curvature visual, even if they don't mention shaders or relativity.
---

# Relativistic ray tracing (GPU)

Blender can't bend light. A fragment shader can: each pixel traces its light ray backwards through curved spacetime. On an Intel iGPU that takes about 1–2 s per 1080×1920 frame with 8 rays per pixel, far faster than any Blender scene. The template lives in `assets/kerr_blackhole.html`, the renderer in `scripts/render_gpu.mjs`, and the verifier in `scripts/verify_kerr_rays.py`.

## The physics (geometric units G = c = M = 1)
- **Kerr, spin a** (Boyer–Lindquist). Separated geodesics in **Mino time** τ (dλ = Σ dτ):
  r'' = R'(r)/2, θ'' = Θ'(θ)/2, φ' = aP/Δ − a + L/sin²θ,
  with R = P² − Δ[(L − a)² + Q], P = r² + a² − aL, Θ = Q + a²cos²θ − L²cot²θ, and E = 1.
  Second-order integration avoids the sign problem at turning points.
- **Constraint projection (essential):** after each step set rd = sign(rd)·√R(r) and θd = sign(θd)·√Θ(θ) whenever R or Θ > 0. Without it, the integrator drifts and nearly every ray "falls in" (the shadow becomes 5–10× too big).
- **Camera:** a ZAMO frame. Local direction (n_r, n_θ, n_φ) gives E_loc = 1/(α + ω ϖ n_φ), L = E_loc ϖ n_φ, p_r = E_loc n_r √(Σ/Δ), p_θ = E_loc n_θ √Σ, Q = p_θ² + cos²θ(L²/sin²θ − a²), with α = √(ΣΔ/A), ϖ = √(A/Σ) sinθ, ω = 2ar/A.
- **Free fall:** aberrate the view direction for an inward velocity β ≈ √(2/r): cos θ_zamo = (cos θ' − β)/(1 − β cos θ'), and include the Doppler factor 1/(γ(1 − β cos θ')).
- **Disc** (prograde Kerr circular orbits): Ω = 1/(r^1.5 + a), uᵗ from the metric, and the exact frequency ratio g = 1/(uᵗ(1 − ΩL)) × (1/E_loc) × D_cam. Novikov–Thorne-shaped temperature profile from the ISCO (Bardeen–Press–Teukolsky formula). Colour = blackbody(T·g), intensity ∝ g⁴. The approaching side blazes white, the receding side goes dim red.
- **Volumetric disc:** thin Gaussian slab h ≈ 0.035 r, front-to-back emission and absorption, turbulence in co-rotating coordinates with high radial frequency (sheared streaks), plus orbiting hot spots.
- **Jets:** a cone along the spin axis, Doppler-boosted with β ≈ 0.92 (∝ D³), bluish synchrotron colour. This is stylised but physically motivated, so label it as such.
- **Schwarzschild special case** (v1 template in the project's `blackhole/index_v1.html`): u'' = 3u² − u in the orbital plane. Simpler, and a good teaching version.

## Verify before rendering (always)
`python3 scripts/verify_kerr_rays.py` traces single rays in Python and must reproduce:
- a = 0: the critical impact parameter **5.1962** (= 3√3);
- a = 0.9 equatorial: prograde and retrograde shadow edges of about **2.84 / 6.83** (the asymmetric D-shaped shadow).
If you change the integrator, port it to the test first. This is how the "giant shadow" bug was found in minutes instead of hours of staring at renders.

## Rendering on the GPU
`node scripts/render_gpu.mjs --stills 3,14,24` for previews, then without arguments for every frame (resumable; skips existing frames). Chrome flags: `--use-angle=vulkan --enable-features=Vulkan --ignore-gpu-blocklist --enable-gpu`. Check the WebGL renderer string shows the Intel GPU, not SwiftShader. Increase `protocolTimeout` for heavy shaders.

## Art direction specific to black holes
- The iconic frame is a **near-edge-on view (5–10° above the disc)**: the far side of the disc lensed **over and under** the shadow.
- Show the **Doppler asymmetry** clearly (a white-hot side); it's the most "wow" physics on screen.
- Close-ups blow out: lower the exposure as r drops, or keep the disc at the frame edge.
- A plunge goes physically black (the shadow fills the sky). Widen the FOV as you fall, keep the photon ring visible as long as possible, then end deliberately on black with text.
- Supersample at 8 rays per pixel, blur the lensed sky by winding (LOD bias), and smooth higher-order disc images. That kills moiré.
- **Bloom in post:** `format=gbrp,split[a][b];[b]gblur=sigma=22[g];[a][g]blend=all_mode=screen:all_opacity=0.32`. Without the RGB conversion, the blend turns the image purple.
