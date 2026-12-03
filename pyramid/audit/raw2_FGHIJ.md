# Raw audit, second pass: shots F, G, H, I, J (prev3 GPU preview)

Frames reviewed, every one at full size: F 1230-1500 (10), G 1530-1650 (5), H 1641-1911 (10), I 1905-2055 (6), J 2070-2130 (3), and E 1110-1200 (4) for continuity. Zoomed crops were made of F 1230 (ramp foot, crews), F 1500 (apex), G 1590 (hero), G 1650 (past the edge), H 1641 (foreground) and J 2130 (mark). The people pass, STILLCHECK.md, sceneqa.json and passes.json were checked for every shot.

Boxes: x0-x1, y0-y1 as fractions of the frame, **y measured from the bottom**.

**What was compared.** `prev2/` holds frames for shot B only (`prev2/out/pyramid/preview/B`). It has no F-J frames, so each first-pass row is checked against its description in `raw_DEFG.md` / `raw_HIJ.md` at the frame and box it gives.

Status values: **verified** (fixed), **partial** (better, but still visible), **open** (unchanged), **reopened** (marked fixed in the sheet, still visible), **worse**, **explained** (unchanged, accepted as traced).

---

## F: time-lapse (1230-1500)

Verdict: **not shippable.** The light still strobes every 30 frames, the ramp and pyramid are empty after 1230, the ramp is still flat orange and the placeholder capsules are still there. DEFG-39 (ramp above the summit) is still visible at 1500, as expected.

### First-pass rows

| id | status | frame / box | note |
|---|---|---|---|
| DEFG-31 (blocker) | open | F all frames | The pyramid is still grey-white "barcode" stripes. E is brown-grey bricks and G is warm cream slabs, so it is still not one monument across E→F→G. |
| DEFG-32 (major) | open | 1410 x0.53-0.87, y0.27-0.58; 1470 x0.10-0.25, y0.22-0.60; 1500 x0.06-0.45, y0.17-0.62 | Vertical slats ("louvres") on one face, with comb teeth on the arris. |
| DEFG-33 (blocker) | open | 1260-1500, whole frame | sceneqa counts 42-62 people visible, but the people pass is 0.34 % at 1260, 0.04 % at 1320 and 0.00 % from 1380 on. No sledge or crew can be read on the ramp or the base after 1230. At 1230 (x0.05-0.75, y0.15-0.40) 6 tiny haul crews walk parallel to the ramp, not toward its foot. |
| DEFG-34 (major) | open | 1230 x0.70-0.95, y0.20-0.30 | Four grey translucent upright ellipsoids with hard dark shadows (crop F1230_foot). Same as the first pass. |
| DEFG-35 (minor) | partial | 1230 x0.55-0.87, y0.25-0.38 | The blocks now lie in a dashed row along the track, but a chaotic scatter of white chips is still heaped at the ramp foot. |
| DEFG-36 (major) | open, propose **blocker** | 1230→1500 | The light still alternates every sample. Mid-frame luma: 170 / 108 / 171 / 99 / 175 / 99 / 178 / 104 / 178 / 117. Shadows flip, and the ramp side swaps between orange and dark brown. sceneqa `light_strobe`: "Sun reverses direction 20 times, 285 deg/s" and "Sky Texture reverses 10 times". The timelapse sky fix was not wired into F. |
| DEFG-37 (major) | open | all, x0-1, y0.30-0.75 | Featureless flat desert to the horizon in every frame. sceneqa shows `valley_F_*` scatter and fields exist, but none is in view. |
| DEFG-38 (major) | open | 1290 x0.33-1.00, y0.35-0.56; 1350 x0.48-1.00, y0.36-0.55; 1410/1470 right, x0.58-1.00, y0.36-0.55 | The ramp side is still a flat, untextured orange plane (dark brown in the dusk frames). Only the top surface has texture. |
| DEFG-39 (minor, known open) | open | 1500 x0.55-0.57, y0.61-0.635 (crop F1500_apex) | The ramp wall's top end pokes above the apex as an orange post. The ramp wall runs at full height to the summit. `PY.timelapse` is not wired into seg_F. |
| DEFG-40 (explained) | unchanged | 1500 x0.00-0.20, y0.00-0.18; x0.03-0.18, y0.43-0.47 | The hard shadow and the blue-grey patch are still there. They are accepted as explained, but they only exist because of the dusk/noon strobe. |
| DEFG-41 (minor) | open, propose **major** | 1260 x0.00-1.00, y0.00-0.35; 1320 x0.00-0.25, y0.00-0.12; 1350 x0.00-0.40, y0.00-0.09 | A grainy, heavily noisy foreground mound. At 1260 it covers a third of the frame with salt-and-pepper speckle (Laplacian noise 18 against 3-6 in the other F frames). |
| DEFG-42 (minor) | open | 1230 x0.62-0.87, y0.55-0.58; 1290 x0.55-0.85, y0.53-0.56; 1350 x0.60-0.85, y0.50-0.53 | Pale flat outlined rectangles that still read as tennis courts. No roof clutter can be read. |
| DEFG-43 (minor) | open | 1290 x0.00-1.00, y0.13-0.22; 1320 x0.35-1.00, y0.02-0.17; 1230 x0.00-0.65, y0.27-0.31 | Uniform grey bands that still read as tarmac roads. |
| DEFG-44 (minor) | open | 1470 x0.03-0.10, y0.33-0.40 and x0.30-0.42, y0.17-0.21; 1500 x0.45-0.62, y0.17-0.22 | White rounded "egg" boulders around the base. |
| DEFG-45 (explained) | unchanged | 1380 x0.82-0.84, y0.49-0.51 | The white cone over the ramp wall. It is the only trace of ramp traffic in the whole shot. |

### New bugs

| id | frame(s) | box | category | severity | description |
|---|---|---|---|---|---|
| F2-01 | 1410, 1440, 1470 | x0.00-1.00, y0.25-0.62 | framing/composition | major | The camera looks straight up one face from above, so the pyramid reads as a long flat runway with its apex on the horizon line. There is no silhouette and no height. |
| F2-02 | E 1200 → F 1230 | F x0.00-0.75, y0.37-0.62 | continuity with neighbour shots | major | E shows the pyramid already tall, with our block arriving and a ramp high on the face. F opens on a low, squat frustum, so the construction rewinds. "Ours went in near the top" needs F to start at or after E's stage, or the cut must say it jumps back in time. The sky also goes from cumulus (E) to cloudless (F). |
| F2-03 | 1500 → G 1530 | F x0.45-0.60, y0.58-0.63 | continuity | major | F ends on a pointed, complete apex (with the ramp still up to it). G then shows the flat summit platform with the last block still being set, so the end of F and G disagree on whether the top is finished. |
| F2-04 | 1230-1500 (pyramid) | pyramid faces | colour mismatch / flicker | major | Within the shot the pyramid's lit face swaps between near-white (1290, 1350, 1410, 1470) and grey-brown (1260, 1320, 1380, 1440, 1500): the old "pyramid colour changes between frames" bug. Cause: DEFG-36. |
| F2-05 | 1290-1500 | hero track, e.g. 1500 x0.44-0.50, y0.58-0.61 | story | minor | STILLCHECK: the hero block is 0.85-1.0 % of frame height and "blends into its surroundings (contrast 0.000-0.02)". Nothing in the image marks "ours near the top", so only the overlay can carry it. |
| F2-06 | 1230 | x0.60-0.88, y0.25-0.37 | empty/unfinished area | minor | A long dashed single-file row of unmanned blocks on a track at the ramp foot. It looks laid out by a script, with no sledge crews attached. |

### sceneqa F (frames 1230, 1379, 1529)

Counts: light_strobe 2, sunk 9, buried 3, floating 2, fields_in_water 1, open_tube 2, on_water 12, crowding 19, gesture 22.

The 3 most serious:
1. **light_strobe** (Sun): it reverses direction 20 times at 285 deg/s, and the sky texture reverses 10 times. This is the DEFG-36 strobe, seen directly.
2. **on_water ×12 / fields_in_water**: `valley_F_10_2` has 352 instances on open water, and 58 field faces (40 317 m²) lie in the water. This is the same valley build that produces H's milky plane (HIJ-01). It is not in F's view.
3. **crowding 19 + gesture 22**: haulers interpenetrate (6-15 cm), and working roles play arms-up or T-spread gesture clips.

Also: bakery jars sunk 1.7-3.3 m, `townprops9_*` buried 3 m inside solids, and pile instance points down to -1.5 m. `hero_block` floating 123 m at 1529 is expected: it sits on the pyramid near the top.

---

## G: "Finished" summit (1530-1650)

Verdict: **better, still not shippable.** The storm sky is gone, the jars are clay and the frame edge is clean until 1650. Still open: there is no hero mark (the hero is not even registered in G's sceneqa), the people are identical with white tube kilts, the fields are a checkerboard, and the summit courses show steps where H shows smooth casing.

### First-pass rows

| id | status | frame / box | note |
|---|---|---|---|
| DEFG-09 (major) | open | 1530-1650, platform x0.00-1.00, y0.40-0.62 (crop G1590_hero) | The same body, skin and haircut everywhere. The kilts are stiff white tubes like towels, the skin is glossy and plastic, and there are two poses (arms up and T-spread). sceneqa: crowding 15, gesture 17, `rigid_garment` ag_957 (cheer). The F1 "kilts hang, matte skin" fix does not show here. |
| DEFG-31 (blocker) | open | G vs F/H | The summit is warm cream smooth slabs. F is grey barcode stripes and H is cold neutral white. |
| DEFG-46 (major) | partial | sky 1530 y0.55-1.00 | The overcast and storm clouds are gone. Long, warm, low-sun shadows now agree with the sun. But the sky is a saturated deep navy (top of frame RGB 38/70/104 at 1530) with a brown haze band, not a golden-hour sky. It still does not match F (pale), H (cumulus) or I (pale blue). |
| DEFG-47 (major) | open | 1590 x0.00-1.00, y0.53-0.63; 1650 x0.00-1.00, y0.70-0.85 | A flat patchwork of rectangles to the horizon: a game-like grid. There is a little tonal variation now, but no irrigation, palms or villages. |
| DEFG-48 (major) | partial, propose **minor** | 1590 x0.00-1.00, y0.60-0.63; 1650 x0.00-1.00, y0.82-0.85 | Now a band of water with desert beyond, so it can read as the Nile. It is still too straight, too uniform and too wide. |
| DEFG-49 (blocker) | partial, propose **major** | 1650 x0.00-1.00, y0.55-0.75 (crop G1650_beyond) | The plane below is now textured ground with a harbour basin and boats. Still wrong: (a) a smooth sand bulge at x0.70-1.00, y0.52-0.65 that reads as a dune right under the edge; (b) the platform edge cuts straight to the ground with no face below it, so there is still no feel of a 146 m drop; (c) a wavy blob shadow at x0.35-0.83, y0.60-0.65; (d) white sparkles along the basin edge at x0.12-0.50, y0.60-0.64. |
| DEFG-50 (minor) | open | 1530 x0.00-0.38, y0.47-0.55; 1650 x0.00-0.35, y0.50-0.62 | A saturated orange-brown timber structure with posts and a row of white blocks. It reads as a wooden deck or bleachers, and it is not the grey-brown weathered timber the fix describes. |
| DEFG-51 (major) | open | 1590 x0.38-0.57, y0.40-0.52; 1650 x0.37-0.55, y0.40-0.47 | The central block is plain white, with no ochre mark on any visible face. sceneqa `heroes: {}`: G does not register a hero at all. |
| DEFG-52 (minor) | **verified** | 1590 x0.15-0.22, y0.37-0.43 | The jars are now fired-clay terracotta, not white plastic. |
| DEFG-53 (minor) | partial | 1530 x0.00-0.55, y0.12-0.22; 1650 x0.00-0.45, y0.00-0.13 and the diagonal x0.15-0.85, y0.25-0.29 | The voids are smaller, but a dark trench still runs between the summit slabs and the course below. |
| DEFG-54 (minor) | verified 1530-1620, **reopened at 1650** | 1650 x0.95-1.00, y0.29-0.37 and x0.96-1.00, y0.40-0.46 | Two cheering men are cut by the right edge in the last frame. |

### New bugs

| id | frame(s) | box | category | severity | description |
|---|---|---|---|---|---|
| G2-01 | 1530-1650 | 1530 x0.00-1.00, y0.00-0.30 | historical plausibility / continuity | major | The courses under the summit platform are stepped blocks with no casing. The casing was set course by course, and H shows a smooth white skin to the apex. The G→H cut contradicts itself, and "finished … white" does not show on the summit. |
| G2-02 | 1530-1650 | sky y0.40-1.00 | colour mismatch | major | A deep navy sky, the darkest in the reel, between a pale F and a cumulus H. It pops on both cuts. |
| G2-03 | 1530-1650 | hero x0.38-0.57, y0.40-0.52 (1590) | continuity (F2 family) | major | The hero is a clean, sharp-edged white cube here and a pink cracked-relief block in J. It is not the same stone. |
| G2-04 | 1650 | x0.27-0.56, y0.62-0.69 | historical plausibility | minor | The harbour basin with boats seems to sit at the foot of the pyramid. The harbour was at the valley temple, at the plateau's edge on the floodplain. Check its distance. |
| G2-05 | 1650 | x0.12-0.50, y0.60-0.64 | noise/fireflies | minor | A row of white speckles (fireflies or foam) around the basin. |

### sceneqa G (frames 1530, 1594, 1658)

Counts: buried 6, sunk 4, floating 16, fields_in_water 1, open_tube 2, on_water 12, crowding 15, rigid_garment 1, gesture 17.

The 3 most serious:
1. **No hero entry** (`heroes: {}`): there is no hero block to check, which is why DEFG-51 cannot be guarded.
2. **buried / sunk people**: `ag_544` is 3.3 m inside a solid at 1530 and `ag_608` is 1.53 m below the ground at 1594. Neither is visible in the frames reviewed, but each is a body inside the pyramid.
3. **crowding 15 + rigid_garment + gesture 17**: bodies interpenetrate (9-13 cm), the ag_957 cheer has a rigid head piece, and working roles play gesture clips.

`floating` ag_943-945 at 136 m are summit people standing on the pyramid, a false positive. There are also `on_water` ×12 (`valley_G_*`, 336-352 instances on water) and fields_in_water (58 faces).

---

## H: the white pyramid (1641-1911)

Verdict: **not shippable.** The milky plane over the palm grove (HIJ-01, blocker) is unchanged. There are no people, the casing is a flat untextured white that ends in a tiled close-up, the background is empty and the hero is never singled out.

### First-pass rows

| id | status | frame / box | note |
|---|---|---|---|
| HIJ-01 (blocker) | **open** | 1641 x0.00-1.00, y0.00-0.26; 1671 x0.00-1.00, y0.00-0.17; 1701 x0.45-1.00, y0.00-0.12 (crop H1641_bottom) | The same milky opaque plane, with palm trunks and field outlines showing through. sceneqa traces it: `valley_H_*` has 113-146 instances on open water, and 20 field faces lie in the water. The water covers the valley fields and the palm scatter. |
| HIJ-02 (major) | partial | 1641 x0.84-0.93, y0.12-0.21 | The lollipop is now a foliage clump tree, but it still stands inside the milky water. |
| HIJ-03 (major) | open | 1671 x0.05-0.70, y0.35-0.47; 1701 x0.27-0.85, y0.33-0.45; 1731 x0.46-1.00, y0.30-0.43 | The queens' pyramids are still white cardboard triangles that merge into the main face. |
| HIJ-04 (major) | open | 1641-1911 | Washed out, neutral, low contrast. STILLCHECK flags 1851, 1881 and 1911 as over-exposed (median luma 205-207). |
| HIJ-05 (major) | partial | 1731-1851 faces | The grainy terrazzo is gone. The faces are now flat, untextured plaster white, with no polish sheen and no hairline joints, so they read as CG primitives. |
| HIJ-06 (major) | open | 1881, 1911, x0.00-1.00, y0.00-0.85 | A regular tile grid of faint rectangles. The pattern repeats, and it pops in after 1851. |
| HIJ-07 (major) | open | 1881, 1911, x0.30-0.80, y0.60-1.00 | The push-in ends on a blank face at the apex. No block, mark or highlight is there. STILLCHECK: "spot blends into its surroundings (contrast 0.001)" in every frame. |
| HIJ-08 (minor) | partial | 1701 x0.28-1.00, y0.27-0.37 | The mastabas are now battered with a top edge, but at this distance they still read as plain blocks. No niches or chapel can be read. |
| HIJ-09 (major) | **reopened** | 1641 x0.05-0.85, y0.25-0.40; 1701 x0.15-0.95, y0.05-0.33; 1731 x0.55-0.95, y0.05-0.25 | Palms still stand on the plateau among the mastabas, although the sheet says they now start on the floodplain. The crowns are better, but still thin. |
| HIJ-10 (minor) | open | 1671 x0.00-1.00, y0.16-0.26; 1701 x0.40-1.00, y0.00-0.18 | The escarpment rock is smeared. |
| HIJ-11 (minor) | partial | 1701 x0.00-0.35, y0.15-0.40; 1761 x0.00-0.60, y0.05-0.30 | Sparser, but the dark brown specks still read as dirt on the pale sand. |
| HIJ-12 (major) | open | 1641-1761 horizon band y0.40-0.46 | An empty flat plane. No Khafre or Menkaure, no valley relief. |
| HIJ-13 (minor) | partial | 1761 x0.00-0.92, y0.27-0.33 | The pale pavement plinth now shows at the base. There is no pyramidion and no mortuary temple. |
| HIJ-15 (major) | open | H all | The people pass is 0.00 % in all 10 frames. sceneqa has agents (`ag_29`, `ag_41`-`ag_54`) but `people_visible` is 0 at every sample. |
| HIJ-16 (major) | open | H 1911 vs I 1905 | H ends pushed into the face with the apex at the top edge. I opens wider and nearly static on a stepped core, with its flat top at y0.85. The poses still do not match. |
| HIJ-17 (minor) | explained | | The cumulus H sky versus the clear I sky. Deliberate. |

### New bugs

| id | frame(s) | box | category | severity | description |
|---|---|---|---|---|---|
| H2-01 | 1641-1911 | pyramid faces | colour mismatch | major | The casing is cold neutral grey-white (R≈G≈B, 154-209), while G's summit casing is warm cream and the sand is beige. "White polished limestone shining" reads as a primer-grey primitive. |
| H2-02 | 1791-1911 | x0.00-1.00, y0.00-0.70 | empty/unfinished area | major | About 4 s (5 samples) of a blank white face filling most of the frame. There is no detail, scale cue or target. Same root as HIJ-05/06/07. |
| H2-03 | 1641, 1671 | 1641 x0.00-1.00, y0.25-0.27; 1671 x0.00-1.00, y0.16-0.17 | noise | minor | A fizzy, dithered line along the water/escarpment boundary. |
| H2-04 | 1761 | x0.71-1.00, y0.15-0.36 | framing | minor | A queen's pyramid is cut by the bottom-right corner, with no contact shadow, and reads as a paper triangle. |
| H2-05 | H all | horizon | framing | minor | sceneqa `horizon_centre` 0.442: the horizon splits the frame in half. |

### sceneqa H (frames 1641, 1787, 1934)

Counts: horizon_centre 1, sunk 2, floating 4, fields_in_water 1, open_tube 2, on_water 12, gesture 1.

The 3 most serious:
1. **on_water ×12 + fields_in_water**: `valley_H_7_0` has 146 instances on open water, and 20 field faces (13 647 m²) lie in the water. This is the cause of HIJ-01/02.
2. **People not seen, some misplaced**: `ag_41` is 2.1 m under the terrain and `ag_44` 1.53 m below the ground at 1934. `ag_52` and `ag_54` float 4.7-5.7 m. `people_visible` is 0 in every sample, so the agents are placed but never framed.
3. **floating `valley_H_4_-1`**: 146/146 instance points above the ground (worst +4.43 m), so the palms or valley scatter may hover.

Also: horizon_centre 0.442, and open_tube on boulders (101).

---

## I: the stripped core (1905-2055)

Verdict: **not shippable.** No row from the first pass is fixed. The thin tilted slabs on smooth stepped risers, the cobble look and the missing ground are all unchanged. The horizon fix noted in the sheet is not in this render.

### First-pass rows

| id | status | frame / box | note |
|---|---|---|---|
| HIJ-15 (major) | open | I all | The people pass is 0.00 %. sceneqa has agents (`ag_1`, `ag_2`, `ag_12` …), but `people_visible` is 0. |
| HIJ-16 (major) | open | I 1905 | See H. |
| HIJ-18 (major) | open | 1905-1965, whole face (e.g. 1905 x0.30-0.50, y0.58-0.63; x0.40-0.70, y0.13-0.17) | Thin slabs at random tilts, with sliver and wedge shards across the face. |
| HIJ-19 (major) | open | 1905-2055 | Continuous olive-brown smooth risers with pale blocks lying on the treads. Not courses built of blocks. |
| HIJ-20 (major) | open | 1995-2055, x0.00-1.00, y0.00-0.70 | Rounded cobbles and pebbles, all the same pale cream. |
| HIJ-21 (minor) | partial | 2025, 2055 (e.g. x0.28-0.32, y0.33-0.36; x0.66-0.70, y0.34-0.36) | The holes are now dark brown rather than pure black, but they still read as a regular scatter of voids. |
| HIJ-22 (major) | **open (horizon fix reopened)** | 2055 x0.00-0.10 and x0.95-1.00, y0.40-0.48 | Still no ground: the pull-back ends with the pyramid filling the frame, and only haze shows beside the flanks. sceneqa `horizon_centre` 0.446, while the sheet's "horizon I fixed now" promised 0.65-0.73 and a high camera over the plateau. There are no other pyramids and no Cairo. |
| HIJ-23 (minor) | open | 2025, 2055 right arris x0.62-1.00, y0.25-0.67 | The arrises are still ruler-straight. The corner erosion does not show. |

### New bugs

| id | frame(s) | box | category | severity | description |
|---|---|---|---|---|---|
| I2-01 | 1905-2055 | whole frame | story | major | "Then the casing was stripped … to build medieval Cairo": the shot shows an already-bare core, static, then a pull-back. There are no workers prising off casing, no casing remnants at the base and no blocks leaving. The action of the narration is never shown. |
| I2-02 | 1905-2055 | blocks on the face | colour mismatch | major | The core blocks are pale cream, close to the casing white, on olive-brown risers. The core should read as buff/yellow-brown local limestone, clearly darker and warmer than H's casing. This is the "buff core" continuity target. |
| I2-03 | 1905-1965 | whole frame | pose/animation (camera) | minor | The camera barely moves for 2 s (1905-1965), then pulls back. Over the overlap with H's fast push-in this is a dead stop (HIJ-16). |

### sceneqa I (frames 1905, 1987, 2069)

Counts: horizon_centre 1, open_tube 2, gesture 8.

The 3 most serious:
1. **horizon_centre 0.446**: the horizon sits mid-frame, and the planned high camera over the plateau did not land (HIJ-22).
2. **gesture ×8**: the placed visitor agents play arms-up clips, but none is seen, so the shot is still empty (HIJ-15).
3. **open_tube**: `boulder_01` has 117 open ends. It is not visible in I's frames.

---

## J: the Cairo wall (2070-2130)

Verdict: **not shippable.** The payoff fails. The hero block is still salmon-pink, the mark is a few grey speckle dabs, and heavy salt-and-pepper noise is back over the shadow and the block. The mortar, the socket fit and the white disc are fixed.

### First-pass rows

| id | status | frame / box | note |
|---|---|---|---|
| HIJ-15 (major) | open | J all | No people and no street life. |
| HIJ-24 (blocker) | **open** | 2070 x0.31-0.69, y0.43-0.57; 2100 x0.26-0.76, y0.41-0.60; 2130 x0.17-0.87, y0.37-0.63 | The hero block is still salmon/peach pink, with a cracked-plaster relief. It is not white Tura and does not match G or H. |
| HIJ-25 (blocker) | **open** | 2130 x0.25-0.75, y0.45-0.55 (crop J2130_mark) | The mark is grey, speckled dabs with no legible strokes and no red ochre. The new `crew_mark` brush does not show. |
| HIJ-26 (major) | **verified** | 2130 x0.15-0.88, y0.36-0.64 | The block now fills its course slot with thin pale lime joints. No grey cement socket. |
| HIJ-27 (major) | **verified** | 2070 x0.00-0.40, y0.00-0.16 | No clipped white disc at the wall foot. |
| HIJ-28 (minor) | open | 2070 x0.00-0.12, y0.00-0.15 | Rippled desert sand is still the street ground, with moiré in the ripples. The `street` ground is not applied. |
| HIJ-29 (minor) | partial | 2130 x0.94-1.00, y0.55-0.70; 2070 x0.66-0.75, y0.96-1.00 | Pale mortar behind the joints now, so it is not see-through. A few blocks are still tilted and stick out. |
| HIJ-30 (minor) | partial | 2070 below the diagonal from (0.12, 0.00) to (1.00, 0.47) | The shadow now has fill and the blocks can be read, but see J2-01 for the noise. |
| HIJ-31 (minor) | **open** | passes | The depth range is still 0.109-7.33 m (passes.json), so something is still 11 cm from the lens. |
| HIJ-32 (major) | open | J all | Still only a wall close-up, with no minaret, street or gate to establish "medieval Cairo, today". |
| HIJ-33 (minor) | open | 2070 x0.44-0.80, y0.96-1.00 | A pinkish block in the top row echoes the hero's tint. |
| HIJ-34 (noise, known-fixed) | **reopened, worse** | J all | See J2-01. |

### New bugs

| id | frame(s) | box | category | severity | description |
|---|---|---|---|---|---|
| J2-01 | 2070, 2100, 2130 | 2070 x0.10-1.00, y0.00-0.45 and the hero x0.31-0.69, y0.43-0.57; 2130 x0.25-1.00, y0.00-0.30 | noise/fireflies | **blocker** | Heavy salt-and-pepper noise over the shadow and on the hero block, and therefore over the mark. Laplacian noise is 48 / 35 / 21, the highest in the reel; F, G, H and I sit at 2-13. The salt-and-pepper fix did not reach J. E 1110 also has it (27). |
| J2-02 | 2070-2130 | hero block | missing or flat material | major | The hero face is a cracked-stucco relief, unlike any limestone block. A Tura casing block reused as spolia should show a dressed, smooth outer face, possibly with one bevelled (casing-angle) edge. |
| J2-03 | 2070-2130 | n/a | pipeline | minor | sceneqa J has `counts: {}` and `heroes: {}`. No check ran on J's hero (no `hero_mark_faint` or `hero_lookalike`), although STILLCHECK tracks the block. That is why HIJ-24/25/33 reached the render. |

### sceneqa J (frames 2070, 2114, 2159)

Counts: none. The report is empty. The three most serious points are therefore absences: no hero entry, no people (`people_visible` 0), and no mark-contrast check. See J2-03.

---

## Continuity across E→F→G→H→I→J

| aspect | E | F | G | H | I | J | verdict |
|---|---|---|---|---|---|---|---|
| Sand | pale grey-beige (165/154/141) | pale beige (175/162/149) | brown-grey far below, in shade | beige (162/149/133 at 1731); milky white water foreground | none in view | rippled desert sand (wrong for a street) | E/F/H consistent; I has none; J has the wrong ground |
| Limestone | brown-grey small bricks, orange ramp face (E "orange ramp" fix not in this render) | grey-white "barcode", one face louvred | warm cream slabs, stepped courses | cold neutral white, flat, tiled at the end | pale cream blocks on olive risers | buff wall, **salmon** hero | **fails**: the white-casing target (G/H) differs in tone and texture; the buff-core target (I) is too pale; the J hero is pink |
| Sky | cumulus, pale | cloudless gradient, strobing noon↔dusk | saturated navy, clear | cumulus, blue | clear pale blue, dawn-warm | not in view | **fails** at E→F and F→G→H: three different skies in 12 s, G the outlier |
| Exposure | mid | strobes 99↔178 every sample | stable, mid (113-130) | rises to over-exposed (205-207 at 1851-1911) | stable (152-154) | stable (144-151) | F strobe and H over-exposure |
| Flicker within a shot | — | **yes**: the pyramid face alternates white and grey-brown every sample | none | the texture pops to tiles at 1851→1881 | none | none | F is the blocker |
| Noise | heavy at 1110 (27) | heavy foreground at 1260 (18), else clean | clean, plus sparkles at 1650 | fizzy waterline at 1641-1671 | clean (high values come from block detail) | **heavy** (48/35/21) | J blocker; E 1110 and F 1260 regressions |
| Hero block | on the sledge (E) | ~1 % of the frame, blends in | white cube, no mark, not registered | never shown | none | pink, grey dabs | **fails**: not one stone across the reel |

## Summary of old rows (my shots)

- **Verified (3 rows + 1 partly):** DEFG-52, HIJ-26, HIJ-27, and DEFG-54 for 1530-1620 only. The salt-and-pepper fix also holds in G, H and I.
- **Partial (13):** DEFG-35, 46, 48, 49, 53; HIJ-02, 05, 08, 11, 13, 21, 29, 30.
- **Open (35, HIJ-22 included):** DEFG-09, 31, 32, 33, 34, 36, 37, 38, 39, 41, 42, 43, 44, 50, 51; HIJ-01, 03, 04, 06, 07, 10, 12, 15, 16, 18, 19, 20, 22, 23, 24, 25, 28, 31, 32, 33.
- **Reopened (sheet said fixed):** HIJ-09 (palms on the plateau), HIJ-22 (horizon I), HIJ-34 (noise in J, worse), DEFG-54 (at 1650), and E's "orange ramp" known-fix (E 1140-1200).
- **Explained, unchanged:** DEFG-40, DEFG-45, HIJ-17.
