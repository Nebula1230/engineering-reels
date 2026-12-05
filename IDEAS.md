# Idea bank: niche engineering stories, rendered from code

Every idea follows `science-documentary-scenario` → `references/originality-and-craft.md`:
- a **named protagonist** with a want, an obstacle, a turn and a price;
- a **one-sentence truth**;
- an **only-us moment** (a simulation or exact geometry the viewer watches);
- a **saturation note** from the not-in-the-feed test.

Facts marked ⚠ must go to a fact sheet with primary sources before any writing (search results only, 2026-12-05).

## Ranked bank (2026-12-05)
| # | Working title | Protagonist and arc | One-sentence truth | Hook A | Only-us moment | Saturation |
|---|---|---|---|---|---|---|
| 1 | **Two tunnels, one mountain** | Eupalinos of Megara, ~530 BC, Samos. Two crews dig toward each other through a mountain with no compass; ⚠ ~1 km; they hear each other's chisels, and he bends both tunnels so they cannot miss | "With geometry and a dogleg, two blind crews met inside a mountain." | "Two crews. One mountain. They started from opposite sides." | The exact geometry: two headings with their error cones, then the deliberate dogleg turning a near miss into a certain hit (2D/3D sim) | Low: articles only, no shorts found |
| 2 | **They bombed the Moon rocket** | Rocketdyne F-1 team, 1962–65. The engine shakes itself apart (combustion instability, ⚠ 28 Jun 1962 failure); they set off small bombs inside the running engine until the redesigned injector calmed the chaos in ⚠ ~45 ms | "To make the Saturn V safe, engineers set off bombs inside its engines." | "To fix the Moon rocket, they put a bomb in it." | Acoustic modes of the combustion chamber (exact Bessel modes), the spike, then the baffles damping it, with a ms counter | Low: NASA history pages, little short-form |
| 3 | **The bridge that wasn't about marching** | Millennium Bridge, London: opened 10 Jun 2000, closed 2 days later. Everyone says "people walked in step"; ⚠ a 2021 Nature Communications paper says it's how we keep balance while walking | "The famous explanation of the wobbly bridge is wrong." | "Everyone explains this bridge wrong." | Two simulations side by side: synchronised walkers vs the balance model; the critical crowd size where the wobble starts | Medium topic, **low for the 2021 angle** |
| 4 | **The worm that dug under the Thames** | Marc Brunel, 1818–1843. A shipworm in a rotten timber gives him the shield (⚠ the story is "tradition"); the river breaks in twice and his son Isambard nearly drowns | "The first tunnel under a river was copied from a worm." | "This worm taught us to tunnel under rivers." | The shield's 36 cells advancing ⚠, the brick ring behind, the river above (cutaway) | Medium |
| 5 | **The student who almost toppled a skyscraper** | Diane Hartley, Princeton thesis 1978 ⚠ (identity long uncertain), and William LeMessurier. Quartering winds, bolted joints, secret night welding, Hurricane Ella approaching | "A student's homework question saved a 59-storey tower." | "A student's homework found a flaw in a skyscraper." | Wind-load vectors on the tower: perpendicular vs quartering, the joint stress counter crossing the limit | Medium-high (99% Invisible, news): needs the student's POV |
| 6 | **Ice in the desert, no electricity** | Persian ice-makers. Shallow pools freeze on clear nights by radiating heat to the sky, even above 0 °C air ⚠ | "In the desert, the night sky is a freezer." | "They made ice in the desert, 2,000 years ago." | The energy balance of the pool, frame by frame: radiation to a ~-40 °C sky vs warm air; the ice layer growing | Medium for yakhchāls, **low for the physics** |
| 7 | **Chicago jacked itself out of the mud** | George Pullman ⚠ and the 1850s–60s raising of Chicago. Whole brick hotels lifted with thousands of screw jacks while guests stayed | "A city lifted its own buildings to dig its sewers." | "This hotel was lifted 6 feet with the guests inside." ⚠ | Thousands of jacks turned in sync, a mm counter | Medium |
| 8 | **The building that turned** | Indiana Bell, 1930, architect Kurt Vonnegut Sr. (the novelist's father). 11,000 t rotated 90° with 600 people working inside ⚠ | "They turned a building 90 degrees without hanging up a single call." | "600 people worked inside while this building turned." | The roller and jack geometry, rotation about a pivot, ⚠ 15 inch/hour | **High** (viral 2021): only with Vonnegut Sr. as the protagonist |
| 9 | **The cable they fried** | Wildman Whitehouse vs William Thomson, 1858 transatlantic cable. ⚠ Whitehouse pushes ~2,000 V and kills it after 3 weeks; Thomson's mirror galvanometer would have read the faint signal | "The first transatlantic cable was killed by its own engineer." | "This cable connected two continents for three weeks." | Signal diffusion along the cable (the telegraph equation): the pulse smearing out; why more voltage was the wrong answer | Low |
| 10 | **2 hours per tide** | Robert Stevenson, Bell Rock Lighthouse 1807–1810: a reef that is underwater except at low tide ⚠ | "They built a lighthouse on a rock you can only stand on for two hours." | "You can stand on this rock 2 hours a day." | The tide clock: the work window opening and closing, the courses of stone dovetailed (exact geometry) | Low |
| 11 | **Unstraightening Pisa** | John Burland's team 1990–2001: they pull soil from under the high side, bucket by bucket ⚠ ~38 m³, to undo 44 cm of lean without straightening it | "They saved the Leaning Tower by keeping it leaning." | "Engineers spent 11 years making this tower lean less." | Soil-extraction sim: tilt angle counter falling | Medium |
| 12 | **Gimli Glider** | Captain Bob Pearson, 1983. A 767 runs dry over Canada: fuel in pounds, not kilograms ⚠; he glides to an abandoned runway with a race day on it | "A unit conversion turned a jet into a glider." | "This airliner ran out of fuel at 41,000 feet." | Glide-ratio sim from the descent; the fuel mass counter in lb vs kg | **High**: only with a new angle (the sideslip physics) |

### Recommended next three (for the user to pick)
1. **#2 They bombed the Moon rocket:** the strongest hook; exact physics (chamber acoustic modes) that only a code channel can show.
2. **#1 Two tunnels, one mountain:** almost untouched in short video; pure geometry; a person, a blind problem and a clever turn.
3. **#3 The bridge that wasn't about marching:** a myth-buster with a 2021 paper; two simulations side by side; very shareable ("everyone explains this wrong").

## Earlier list (2026-11-29, before the originality rules)
Saturated topics (three-body problem, black holes, scale zoom): keep them only with an unseen angle and a protagonist.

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
