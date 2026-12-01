# Voyager 1: "One light-day from home" (plan for the next session)

Read `../CLAUDE.md` first. Rules: nothing AI-generated, keep this work out of dc-stack, and check stills before any long render. Use the Blender skills in `../.claude/skills/` through Blender MCP (Blender GUI open, add-on auto-starts on :9876). Adapt every skill to **vertical 1080×1920, 30 fps**; their defaults are landscape product shots.

## Verified facts (`data/` holds NASA JPL Horizons vectors: heliocentric, ecliptic, AU)
`data/fetch_horizons.py` produced these. The values below were checked on 2026-11-27.
- **Launch:** 5 Sept 1977. **Jupiter flyby:** 5 Mar 1979. **Saturn flyby:** 12 Nov 1980. Our current samples land a few days off because the planets were fetched every 5–10 days, so **fetch hourly vectors around both flybys** before animating them.
- **One light-day from Earth:** 18 Nov 2026. Horizons gives Earth distance 173.14 AU = 25.90 billion km = **24.00 light-hours**, exactly matching NASA. This is the first human-made object to reach that distance.
- **Pale Blue Dot:** 14 Feb 1990, 40.4 AU from the Sun. **Heliopause crossing:** 25 Aug 2012, 121.6 AU.
- **Commonly cited, check before use:** about 17 km/s; transmitter about 23 W; data rate about 160 bit/s; onboard memory about 69 KB; powered by plutonium-238 RTGs; the Golden Record is on board. Voyager 1 is expected to pass one light-day from the *Sun* around 4 Feb 2027, and Voyager 2 to reach one light-day around 2035.
- Sources: NASA SVS 15120 (svs.gsfc.nasa.gov/15120), EarthSky "Voyager 1 one light-day from Earth November 17–18 2026".

## Scenario (60 s; Kokoro `bm_george` with the cinematic reverb, as in fermi/voice)
About 130 words of voiceover, which fits a calm pace of about 2.3 words per second. Each section ends on a small surprise that hooks the next one; this matters for retention at 60 s.

| # | Time | Visual | Voiceover | On screen |
|---|---|---|---|---|
| 1 | 0–4 s | Slow push in on Voyager drifting in the dark, the Sun a bright star behind it (**slow-zoom**) | "Nine days ago, this machine did something no human object has ever done." | **No human object has ever done this.** |
| 2 | 4–10 s | Orbit around the probe: the dish, the RTG boom, a glint of the Golden Record (**dolly-rotate**) | "It left Earth in 1977, with about sixty-nine kilobytes of memory: less than one photo on your phone." | 1977 · 69 KB |
| 3 | 10–18 s | Pull back; the real trajectory draws itself from Earth, with a date counter. A close, textured pass of Jupiter, its moons and Great Red Spot | "Eighteen months later, it swung past Jupiter, stealing some of the giant's speed: a gravitational slingshot." | JUPITER · MAR 1979 |
| 4 | 18–25 s | Saturn with its rings, then a near pass of Titan; the trajectory bends up and out of the planets' plane (**crane-shot** reveal) | "Then Saturn. Scientists sent it close to Titan, which flung it up and out of the planets' plane, forever." | SATURN · NOV 1980 |
| 5 | 25–32 s | The camera turns back toward the inner system; Earth is a single blue pixel in a sunbeam | "In 1990, six billion kilometres out, at Carl Sagan's request, it turned around for one last photo: Earth, a pale blue dot." | PALE BLUE DOT · 1990 |
| 6 | 32–39 s | A huge translucent "bubble" of the Sun's influence; Voyager pierces it in a shimmer | "In 2012, it crossed the edge of the Sun's bubble: the first spacecraft in interstellar space." | INTERSTELLAR SPACE · 2012 |
| 7 | 39–49 s | Wide shot from Earth to Voyager; a light pulse crawls between them while the counter climbs 1 h… 6 h… 12 h… **24 h** | "Today it's so far away that its whisper, just twenty-three watts, takes a full day to reach us, at the speed of light." | **24 hours** at light speed |
| 8 | 49–55 s | On Earth: a giant 70 m Deep Space Network dish turns to the sky at dusk | "And every day, giant antennas on Earth are still listening." | 25.9 billion km |
| 9 | 55–60 s | Back to the probe, alone; the Sun is now a tiny star. Final text | "Forty-nine years later… it's still calling home." | 49 years · 23 watts · still talking · *Follow for more ↓* |

## ACTION PASS (requested by the user: this supersedes the calm pacing above; the facts stay the same)
Style: a trailer. Fast cuts on the voiceover's beats, **speed ramps** (slow-motion at each "wow", then a whip to the next shot), motion blur, camera shake on big events, and a punchy, slightly faster read. Use the **dynamic-full-loop** skill's speed-ramp and whip-transition logic for the cuts, and **dolly-rotate** and **crane-shot** for the reveals.

| # | Time | Action beat | Voiceover (punchier) |
|---|---|---|---|
| 1 | 0–4 s | **COLD OPEN: LAUNCH.** A Titan IIIE–Centaur ignites at Cape Canaveral: engine flash, billowing smoke, heavy camera shake. The rocket roars past the lens (slow-motion, then a speed ramp up) | "September 5th, 1977. Ignition." |
| 2 | 4–9 s | Hard cut to space: Centaur burn, separation; Voyager's booms **snap open**; a whip-pan around the probe | "On board: a probe with less memory than one photo on your phone." |
| 3 | 9–18 s | **JUPITER at full speed.** The camera tracks alongside, Jupiter fills the frame and rushes past. Cut to **Io erupting**: a volcanic plume shooting into space (Voyager 1 discovered active volcanism on Io, Mar 1979) | "Jupiter. Slingshot. And on its moon Io: volcanoes, erupting. Nobody expected that." |
| 4 | 18–25 s | **SATURN.** A dive through the ring plane with ice particles streaking past, then a **Titan whip**: the trajectory snaps up and out of the planets' plane (speed ramp + shake) | "Saturn. Then Titan whips it out of the solar system's plane. Forever." |
| 5 | 25–31 s | **BREATH:** sudden silence and slow-motion. The camera turns back: Earth is one blue pixel in a sunbeam | "1990. It looks back… a pale blue dot." |
| 6 | 31–38 s | **IMPACT:** Voyager slams through the Sun's bubble. A shockwave ripple, plasma shimmer, a flash, camera shake | "2012. It smashes through the edge of the Sun's bubble. Interstellar space." |
| 7 | 38–48 s | **THE RACE:** the camera chases a photon from Voyager to Earth, stars streaking, while the counter slams 1 h… 6 h… 12 h… **24 h** | "Its signal races home at light speed… and still needs a full day." |
| 8 | 48–54 s | **LOCK-ON:** a 70 m Deep Space Network dish slews hard at dusk and locks on. Data glyphs flicker in | "And on Earth, giant antennas lock on. Every. Single. Day." |
| 9 | 54–60 s | Smash cut to silence: the probe alone, the Sun a tiny star. Final text | "Forty-nine years. Twenty-three watts. Still calling home." *Follow for more ↓* |

Action-pass facts to re-check:
- The launch vehicle was a Titan IIIE–Centaur from Cape Canaveral, 5 Sep 1977.
- Voyager 1 found active volcanoes on Io (first seen in its images in Mar 1979, by Linda Morabito).
- Modelling notes: build the rocket, the Io plume and the DSN dish as original models, accurate in proportion. Use Blender particles or smoke for the launch and the plume, and keep it Eevee-friendly.

Facts to re-check before rendering:
- The Titan flyby is what sent Voyager 1 out of the ecliptic.
- Sagan requested the Pale Blue Dot photo, taken 14 Feb 1990 at about 6 billion km.
- The 70 m DSN dishes are at Goldstone, Canberra and Madrid.
- Transmitter power is about 23 W.

Render budget: 1,800 frames. With textured planets and the probe, expect 10–20 s per frame in Eevee, so 5–10 hours: an overnight render, resumable with `--resume`.

## Beautiful scenery: what to use
- **Space background:** NASA SVS "Deep Star Maps 2020" (public domain): a real star and Milky Way panorama as the world texture (EXR/TIF). Don't use PolyHaven HDRIs for space; they're earthly studios and landscapes.
- **Planets:** real Jupiter and Saturn texture maps (NASA/JPL Cassini and Juno maps are public domain; Solar System Scope maps are CC BY 4.0, which needs a credit in the caption), Saturn's rings with a transparency map, and a thin atmosphere glow (rim shader).
- **Voyager probe:** NASA's official 3D model from science.nasa.gov 3D resources (NASA media guidelines: free to use; don't imply NASA endorsement). Apply metals with the **polyhaven-texture-apply** skill (brushed aluminium bus and dish), plus a gold-foil look for the insulation blankets.
- **Sun:** a bright emissive sphere with glare (Eevee bloom via a compositor Glare node). Subtle volumetric haze only near the Sun.
- **Camera skills to adapt:** `slow-zoom` (hook), `dolly-rotate` (probe reveal), `crane-shot` (solar-system reveal), `perfect-loop` if we want a seamless ending.
- **Scale:** the trajectory is exact in AU. Camera pull-backs between shots should be exponential, because the distances span 1 AU to 173 AU.

## Pipeline (reuse from fermi/)
- Blender Eevee with an HTML text layer (counter, labels projected from Blender's camera to JSON), then ffmpeg compositing.
- Voice: `fermi/voice/make_voice_kokoro.py` and `mix_voice.py --fx cinematic`. Copy them and adapt `lines.py`.
- Instagram safe zones: keep text between y≈200 and y≈1600.
