# The sky is a time machine: "Everything you see in the sky is the past" (~2 min 11 s, 9:16 Reel)

**Idea:** light takes time to travel, so every object in the sky is an older photograph. The further we go, the older it is, until the oldest light of all, which surrounds us.
**Structure:** a journey / scale ladder (see `science-documentary-scenario`): human → 10 sources, each older than the last → back to the human.
**Final image and line (designed first):** the lone figure under the Milky Way. *"You're not looking out. You're looking back."*
**Tone and voice:** awe, calm, curious. George (Kokoro `bm_george`) with the cinematic reverb; silent during in-camera transitions.
**Thread:** a faint golden light ray, plus the **LIGHT LEFT … AGO** counter, which never stops, climbing in log space during transitions.

| # | Time | Scene (what you see) | Transition out | Voiceover | On screen | Fact (source) | Truth |
|---|---|---|---|---|---|---|---|
| 0 | 0–7 s | A lone figure on a ridge; the real Milky Way overhead; green airglow; the camera cranes up behind the head | **Ride the ray** (7–10 s): a golden moonbeam enters; the camera rides it; log flight to the Moon | "Everything you see up there is the past." | **The sky is a time machine.** | Light speed 299,792 km/s (CODATA) | real sky; stylised ray |
| 1 | 10–17 s | The Moon's cratered limb; **Earthrise** behind it (clouds, day-side atmosphere) | **Flash-through** (17–21 s): bank to the Sun; glare blooms to white; the white resolves into granulation | "The Moon you see is the Moon of one point three seconds ago." | LIGHT LEFT **1.3 s** ago | 384,400 km ÷ c = 1.28 s (NASA) | real textures |
| 2 | 21–30 s | Sun close-up: convection cells, a prominence arch; Earth at its true 1/109 scale crossing the disc | **Scale pull-back** (30–34 s): a log flight out along the ecliptic; faint orbit lines; Jupiter swings in | "The Sun: eight minutes and twenty seconds. If it vanished, you'd still see it shining." | **8 min 20 s** | 1 AU ÷ c = 499 s (IAU) | cinematic star colours (labelled) |
| 3 | 34–41 s | Jupiter: bands, the Great Red Spot, Io's plume on the limb | **Ride the line** (41–45 s): Voyager 1's real trajectory line; follow it past Saturn to the probe | "Jupiter: more than half an hour." | **~40 min** | 33–54 min by geometry (JPL) | real textures; real path |
| 4 | 45–52 s | Voyager 1 alone; the Sun a bright star behind it | **Warp streak** (52–57 s): star streaks; the Sun becomes one star; a red dot ahead grows | "Our farthest probe: one full day." | **1 day** | 1 light-day on 18 Nov 2026 (NASA SVS 15120) | NASA model |
| 5 | 57–65 s | Proxima Centauri flaring; Proxima b as a crescent; the Alpha Centauri A and B pair nearby | **3D star flight** (65–71 s): real stars at real distances (Hipparcos parallaxes); fly to Orion; one red star swells | "The nearest star: four years. Its light left before this year's news happened." | **4.2 years** | 4.24 ly (ESA Gaia/Hipparcos) | real 3D positions; stylised flare |
| 6 | 71–80 s | Betelgeuse: giant convection cells, a gas plume | **Galactic pull-back** (80–86 s): stars merge into arms; our galaxy from above; **"You are here"** | "Betelgeuse: about six centuries. It may already have exploded, and we wouldn't know yet." | **~550–720 years** | Distance estimates vary (Joyce et al. 2020; Harper et al.) | real cells scale; stylised colours |
| 7 | 86–95 s | Andromeda at its real 77° tilt, with M32 and M110 | **Dip through darkness** (95–100 s): we leave the Local Group's light; black for 0.5 s; thousands of galaxies fade in | "Andromeda: two and a half million years. That light left before our species existed." | **2.5 million years** | 2.5 Mly; Homo sapiens ~300 kyr | procedural galaxy at the real tilt |
| 8 | 100–108 s | Deep field: flying through thousands of galaxies, reddening with depth | **Approach the wall** (108–112 s): the galaxies thin out; a glowing speckled wall blocks the way | "These galaxies: over thirteen billion years. Baby pictures of the universe." | **13 billion years** | JWST galaxies at 13.4–13.5 Gyr look-back | procedural galaxies |
| 9 | 112–119 s | The CMB: pulling back reveals a sphere surrounding everything | **Rewind** (119–123 s): every scene in reverse at speed, down the golden ray | "And beyond them, the oldest light of all. It comes from every direction at once." | **13.8 billion years** | Planck 2018: 13.8 Gyr | **simulated** pattern (labelled) |
| 10 | 123–131 s | Back on the ridge: the figure under the Milky Way; the camera settles | End card | "So tonight, when you look up, you're not looking out. You're looking back." | **Look up tonight. ↑** · Follow for more | | |

## Retention check
- **Hook at 0–2 s:** the Milky Way over a lone figure, plus "Everything you see up there is the past."
- **A new reveal every 6–9 s:** each scene is a new world and a bigger number, escalating from 1.3 s to 13.8 Gyr.
- **Motif:** the golden ray and the continuous counter.
- **Twist:** the CMB surrounds *us*. **Payoff:** the return to the human, with a reframing line.
- **CTA:** "Look up tonight."
- **Transition variety:** no two identical in a row (ray → flash → scale → line → warp → 3D flight → scale → dip → approach → rewind).

## Fact sheet (sources; checked 2026-11-28)
- Moon light time 1.28 s; Sun 499 s; Jupiter 33–54 min; Voyager 1 one light-day on 18 Nov 2026 (173.14 AU); Proxima 4.24 ly; Betelgeuse ~550–720 ly; Andromeda 2.5 Mly, i ≈ 77°; JWST galaxies about 13.4–13.5 Gyr; the CMB 13.8 Gyr.
- Earth's diameter is 1/109 of the Sun's. Proxima is about 0.2 ly from Alpha Centauri A and B. The Sun is about 26,000 ly from the galactic centre.
- **Stylised and labelled:** the golden ray, cinematic star colours, flight speeds, the "simulated" CMB pattern, and the probe's scale.

## Production notes (the rendering logic)
- **One shot list** (`shots.json`) drives everything: each shot has its builder, duration, camera keys (log distance), its transition out, the counter range and the voice line.
- **Camera:** `space-transitions/camera_paths.keyed(..., log_index)` gives velocity-continuous splines in log distance. Boundary states (position, velocity, lens, the subject's screen position and size) are matched between adjacent shots for invisible hand-offs.
- **Scenes:** `celestial-bodies/scene_kit` for the Moon and Earth (analytic atmosphere, clouds, city lights) and Jupiter; `bodies.star_surface` (calibrated palette) for the Sun, Proxima and Betelgeuse; `real-sky` for the sky, plus a **3D Hipparcos field with parallaxes** for T6; the galaxy builders for the Milky Way, Andromeda and the deep field.
- **Post transitions:** `space-transitions/transitions.py`, with `flash` for T2 and `rewind` for T10; dip for T8.
- **Text and voice:** the HTML layer (counter via `counter_log`, `format_lookback`); Kokoro George with the cinematic mix.
- **Render plan:** about 3,900 frames; at most **2 renders at a time**; first the **stills for every scene and every boundary** (11 scenes plus 10 transition pairs) for approval.
