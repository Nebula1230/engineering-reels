# Voyager 1: "Still calling home" (60 s action Reel)

**File:** `out/voyager_reel_voice.mp4` (1080×1920, 30 fps, George voiceover with the cinematic reverb).
**Rebuild:**
1. Render: `blender/build_voyager.py --shot <X> --until <s> --resume` for every shot in `blender/edit.json`.
2. Transitions: `blender/render_transitions.sh` re-renders the 0.4 s on each side of every cut as a motion-blurred whip (directions in `edit.json` `"cuts"`); the frames it replaces are kept in `out/pre_transitions/`.
3. Composite: `node composite.mjs`.
4. Voice: `python3 voice/mix_voice.py kokoro_bm_george --fx cinematic --mux`.

## Edit (11 shots)
| Time | Shot | Voiceover | On screen |
|---|---|---|---|
| 0–4 s | **L:** Titan IIIE–Centaur liftoff. Slow-motion ignition, then a speed ramp; smoke and camera shake | "September fifth, nineteen seventy-seven. Ignition." | SEPT 5, 1977 · CAPE CANAVERAL / **Ignition.** |
| 4–9 s | **S:** above Earth, the Centaur drops away; whip-pan around Voyager | "On board: a probe with less memory than one photo on your phone." | **69 KB of memory** |
| 9–13.5 s | **B:** behind the probe, Jupiter looms | "Jupiter. Slingshot." | JUPITER · MARCH 1979 |
| 13.5–18 s | **I:** Io's volcanic plume on the limb, Jupiter behind | "And on its moon Io, volcanoes, erupting. Nobody expected that." | **Volcanoes!** |
| 18–22 s | **R:** a dive through Saturn's ring plane | "Saturn…" | SATURN · NOVEMBER 1980 |
| 22–25 s | **T:** whipped past Titan, flung upward | "…Then Titan whips it out of the planets' plane. Forever." | **Out of the plane. Forever.** |
| 25–31 s | **P:** looking back past the probe at the Sun; Earth 1.39° away (the real geometry) | "Nineteen ninety. It looks back… a pale blue dot." | FEB 14, 1990 / **A pale blue dot** / "Earth ↓" |
| 31–38 s | **H:** it punches through the edge of the Sun's bubble; flash, ripple, shake | "Twenty twelve. It smashes through the edge of the Sun's bubble. Interstellar space." | AUGUST 25, 2012 / **Interstellar space** |
| 38–48 s | **X:** chasing its signal home at light speed | "Its signal races home at light speed… and still needs a full day." | Counter **0 h → 24 h 00 m** · 25.9 billion km |
| 48–54 s | **C:** a 70 m Deep Space Network dish at dusk slews and locks on | "And on Earth, giant antennas lock on. Every. Single. Day." | **Still listening.** |
| 54–60 s | **E:** Voyager alone; the camera pulls away | "Forty-nine years. Twenty-three watts. Still calling home." | **Still calling home.** · credits |

## Instagram caption
> Nine days ago, Voyager 1 became the first human-made object ever to be one light-day from Earth. 🚀
>
> Launched in 1977 with about 69 KB of memory, it swung past Jupiter, discovered volcanoes on Io, was flung out of the planets' plane by Titan, took the Pale Blue Dot photo, and crossed into interstellar space in 2012.
>
> Today its 23-watt signal needs 24 hours to reach us, and giant antennas are still listening. 📡
>
> Credits: Voyager model, NASA · planet textures, Solar System Scope (CC BY 4.0) · star positions, ESA Hipparcos · environments, Poly Haven (CC0). Trajectory data: NASA JPL Horizons.

**Hashtags (choose 5 to 8):** #voyager1 #nasa #space #astronomy #interstellar #palebluedot #science #3danimation #spaceexploration

**Pinned comment:** "Voyager 1 was 25.9 billion km from Earth on 18 November 2026: exactly 24 light-hours. What should we send the next probe to see? 👇"

## Fact sheet (checked 2026-11-27)
- **Launch:** 5 Sept 1977 on a Titan IIIE–Centaur from Cape Canaveral. The two solid boosters fired at liftoff; the core stage ignited about 2 minutes later, and the animation shows this.
- **Jupiter flyby:** Mar 1979. Voyager 1 discovered active volcanism on Io.
- **Saturn flyby:** Nov 1980. The close Titan flyby bent its path out of the ecliptic.
- **Pale Blue Dot:** 14 Feb 1990, at Carl Sagan's request, at about 40.4 AU (6 billion km). JPL Horizons gives a Sun–Earth separation of 1.39° as seen from Voyager that day.
- **Heliopause:** 25 Aug 2012, at about 121.6 AU. First spacecraft in interstellar space.
- **One light-day:** 18 Nov 2026, 173.14 AU = 25.90 billion km = 24.00 light-hours (JPL Horizons and NASA SVS 15120).
- **Commonly cited figures:** about 69 KB of onboard memory, about 23 W transmitter.
- **Stylised for the edit:** the probe is shown much larger than true scale next to Titan, ring chunks are exaggerated in size, and the heliopause is drawn as a glowing wall (in reality it's invisible plasma). The launch rocket and the 70 m DSN dish are original models built to real proportions.
