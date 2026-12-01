# 1-minute Reel ideas (rendered from code, nothing AI-generated)

Machine: rendering in Blender uses the Iris Xe graphics chip, so only one Blender render at a time. Three.js renders run on the CPU and can run alongside a Blender render.

| # | Idea | Hook (first 2 s) | What's real | Pipeline | Runs in parallel? | Render |
|---|---|---|---|---|---|---|
| 1 | **The Three-Body Problem** | "Three suns. One planet. No way to predict what happens next." | An exact N-body simulation (RK4 / Verlet): the famous stable figure-8 orbit (Chenciner–Montgomery, 2000), then a tiny nudge leads to chaos and ejection. A planet's sky: three suns rising and setting unpredictably | Three.js (glowing stars, trails, planet surface view) | ✅ Yes, on the CPU | ~1–2 h |
| 2 | **Chaos: 1,000 double pendulums** | "These 1,000 pendulums start one billionth of a degree apart." | An exact double-pendulum integration. Identical paths split into total chaos (the butterfly effect), with a "Lyapunov" divergence counter | Three.js, colour-coded rainbow fan | ✅ Yes, on the CPU | ~1 h |
| 3 | **Falling into a black hole (real Einstein physics)** | "What you'd actually see falling into a black hole." | Per-pixel ray tracing of light paths around a Schwarzschild black hole: an Einstein ring, the photon sphere, a Doppler-boosted disc of matter, and a time-dilation counter for the outside observer | WebGL ray-tracing shader | ⚠️ On the CPU it's heavy; better after Voyager, or on the GPU | ~3–6 h |
| 4 | **The scale of everything (one continuous zoom)** | "Start: your hand. End: the edge of the observable universe." | Real Earth textures and real Hipparcos stars, reusing the Fermi galaxy model and Voyager's assets. Local Group positions, the cosmic-web statistics | Blender (after Voyager) | ❌ GPU | ~6–8 h |
| 5 | **Inside your phone's chip** | "Your phone has 15 billion switches. Here's one." | The real structure of a FinFET or gate-all-around transistor at 3 nm scale: electrons flowing when the gate switches, billions per chip, gigahertz rates | Blender (after Voyager) | ❌ GPU | ~6 h |
| 6 | **The slingshot trick (gravity assist explained)** | "How do you speed up a spacecraft without fuel?" | Real Voyager 2 trajectory data (JPL Horizons): speed relative to the Sun jumps at each planet; a frame-of-reference explanation | Three.js plus the existing Horizons data | ✅ Yes, on the CPU | ~1 h |

## Recommendation
- **Now, in parallel:** #1 Three-Body Problem. It's very shareable (the Netflix series made it famous), it's real physics, and it renders cheaply on the CPU.
- **After Voyager, on the GPU:** #3 black hole or #4 scale zoom, for the most cinematic results.
