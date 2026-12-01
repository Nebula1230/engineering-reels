# "The sky is a time machine" v2: one continuous journey (about 2 min)

## The idea that makes the transitions smooth
**We follow the light backwards.** The film is one unbroken journey. The camera rides light back to where it came from, one source at a time, and every source is older than the last. There are no hard cuts: each scene **flows into the next** through a camera move, a match on shape or brightness, or a change of scale. A counter, **LIGHT LEFT … AGO**, never stops ticking. It runs *during* the transitions, so the viewer feels time stretching from seconds to billions of years.

**Visual thread:** a faint golden light ray runs through the shots. The camera follows it out of the eye and into the sky, and it reappears between scenes as the path we're travelling along.

**Length:** about 1 min 58 s. Instagram allows up to 3 minutes. A 90-second cut is listed at the end in case retention matters more than completeness.

---

## Scene by scene, with the transition into the next
Times are approximate. **T** marks a transition, which is part of the story, not a cut.

| # | Time | What you see | Transition to the next scene (how it stays smooth) | Voiceover | On screen |
|---|---|---|---|---|---|
| **0** | 0–7 s | **The ridge at night.** A lone figure on a rocky ridge (real PolyHaven rock textures), the real Milky Way arching overhead, faint green airglow. The camera rises slowly behind the figure's head (**crane-shot**). | **T1, 7–10 s, riding the ray:** a thin golden ray of moonlight enters the frame. The camera tilts up and **rides along it**, accelerating; the stars slide past and the Moon grows from a dot to a world. Continuous, no cut. | "Everything you see up there… is the past." | **The sky is a time machine.** |
| **1** | 10–17 s | **The Moon.** We skim over its cratered limb as **Earth rises** behind it, a blue crescent. Real 8k Moon and Earth textures. | **T2, 17–21 s, flash-through:** the camera banks towards the Sun. Its glare blooms across the lens to **pure white**, and the white resolves into **boiling granulation**: we're at the Sun's surface. (A match on brightness.) | "The Moon: one point three seconds ago." | LIGHT LEFT **1.3 s** ago (counting up continuously) |
| **2** | 21–30 s | **The Sun up close.** Orange convection cells and a prominence arching overhead. A tiny **Earth**, at its true 1/109 size, drifts across the disc for scale. | **T3, 30–34 s, the solar-system pull-back:** a fast pull-out along the planets' plane. The Sun shrinks to a brilliant star, faint **orbit lines** sweep past, and **Jupiter** swings into frame. | "The Sun: eight minutes and twenty seconds. If it vanished, you'd still see it shining." | **8 min 20 s** |
| **3** | 34–41 s | **Jupiter:** bands, the Great Red Spot, and Io's volcanic plume on the limb. | **T4, 41–45 s, the real trajectory:** a thin glowing line appears. It's **Voyager 1's real path** (JPL Horizons data). The camera follows it outwards, past Saturn's rings in the distance, until it catches up with the probe. | "Jupiter: more than half an hour." | **~40 min** |
| **4** | 45–52 s | **Voyager 1**, alone in the dark; the Sun is just a bright star behind it. (A callback to our Voyager Reel.) | **T5, 52–57 s, interstellar leap:** speed ramps up, stars **streak**, the Sun shrinks behind us into one star among many, and a **red dot** ahead grows. | "Our farthest probe: one full day." | **1 day** |
| **5** | 57–65 s | **Proxima Centauri:** a red dwarf throwing a flare, its planet **Proxima b** a dark crescent in front. Its bright twins, **Alpha Centauri A and B**, shine nearby. | **T6, 65–71 s, flight through the real neighbourhood:** the camera pulls back into a **true 3D star field**, real stars at their real distances (Hipparcos parallaxes). We fly towards Orion, and one red star swells from a point into a vast disc. | "The nearest star: four years. Its light left before this year's news happened." | **4.2 years** |
| **6** | 71–80 s | **Betelgeuse:** a red supergiant with giant boiling cells and a plume of gas. | **T7, 80–86 s, leaving the Milky Way:** a long pull-back. Stars merge into arms, the arms into **our galaxy** seen from above (the model from the Fermi Reel) with a **"You are here"** marker. | "Betelgeuse: about six centuries. It may already have exploded, and we wouldn't know yet." | **~600 years** |
| **7** | 86–95 s | **Andromeda**, our neighbour, at its real 77° tilt with its two companion galaxies. The camera turns from our galaxy towards it. | **T8, 95–100 s, scale cascade:** the camera keeps zooming out. More galaxies appear, then hundreds, then thousands, until galaxies are just points of light. | "Andromeda: two and a half million years. That light left before our species existed." | **2.5 million years** |
| **8** | 100–108 s | **A deep field:** we fly *through* thousands of galaxies, the farthest ones reddened by the expanding universe. | **T9, 108–112 s, the wall:** the galaxies thin out ahead. A glowing **speckled wall** emerges, and the camera can't go further: the edge of the observable universe. | "These galaxies: over thirteen billion years. Baby pictures of the universe." | **13 billion years** |
| **9** | 112–119 s | **The cosmic microwave background:** the camera pulls back to reveal it's a **sphere surrounding everything**, and we were inside it all along. Labelled "simulated". | **T10, 119–123 s, the rewind:** in about 3 seconds everything **rewinds**: the sphere, the galaxies, the stars, the Sun and the Moon fly past in reverse, back down the golden ray to the ridge. | "And beyond them… the oldest light of all. It comes from every direction at once." | **13.8 billion years** |
| **10** | 123–128 s | **Back on the ridge.** The figure under the Milky Way; the camera settles. | **End:** the counter fades out and the text fades in. | "So tonight, when you look up… you're not looking out. You're looking back." | **Look up tonight. ↑** · Follow for more |

---

## How each kind of transition is built (all feasible with our pipeline)
1. **Riding the ray and continuous flights** (T1, T4, T5): one camera path across scales, with distance interpolated on a **logarithmic scale**, so the speed *feels* constant from 1,000 km to a billion. That's the key to scale changes feeling smooth instead of jumpy.
2. **Flash-through** (T2): a lens flare and bloom that ramps to pure white over about 8 frames, then fades into the Sun's surface. The white frame hides the scene change.
3. **Seamless scale handoffs** (T3, T6, T7, T8): each scene is built so that its **last frame shows the next subject as a single point at an exact screen position**, and the next scene **starts from that same point**. The switch happens while the subject is just a dot, so it's invisible.
4. **Real-data paths:** Voyager's trajectory from JPL Horizons (T4), and a real 3D star field from Hipparcos **parallaxes** (T6; I'd add the parallax column to our catalogue download).
5. **The rewind** (T10): the earlier shots' frames played in reverse at high speed, with streak blur, as a 3-second montage.
6. **The continuous counter:** the HTML text layer interpolates the "light left" time **logarithmically across transitions**, so it keeps climbing smoothly between the big numbers.
7. **Sound** (if you add music in Instagram or TikTok, or give me a track): a riser during each transition, the voice only during the holds, a white "whoosh" on the flash, and a rewind sound at the end.

## Facts used (to check before production)
- Light travel times: Moon 1.28 s, Sun 8 min 20 s, Jupiter about 33–54 min, Voyager 1 one day (18 Nov 2026), Proxima 4.24 ly, Betelgeuse about 550–720 ly, Andromeda 2.5 Mly, the oldest galaxies about 13.4 Gyr, the CMB 13.8 Gyr.
- Earth seen from the Sun's distance is 1/109 of its diameter. Proxima is about 0.2 ly from Alpha Centauri A and B. Betelgeuse is in Orion. The Sun is about 26,000 ly from the galactic centre. Andromeda is tilted about 77°.
- **Stylised and labelled:** the golden light ray (a visual device), the CMB (simulated), cinematic star colours, and the speed of every flight.

## A 90-second cut, if you want it shorter
Drop Jupiter (merge T3 straight into the Voyager path) and shorten the holds to about 5 s. The rest stays the same, including all transitions.

## Production estimate
- **New elements to build:** the ridge with PolyHaven rocks and a proper human silhouette; the light ray; the 3D Hipparcos neighbourhood; the orbit lines; the scale-handoff choreography; the rewind montage.
- **Rendering:** about 3,500 frames, roughly **10–14 hours**, run overnight in two batches, **2 renders at a time at most** so the PC stays usable.
- **Preview stills of every scene *and every transition*** for your approval before the long render.
