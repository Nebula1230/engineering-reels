# Second audit pass: shots A, Q, B, C, D, E (preview prev3, rendered 2026-12-02 23:25 to 12-03 00:47)

Source: `scratchpad/prev3/run/{A,Q,B,C,D,E}/frames` (540x960, every 30th frame: A 4, Q 8, B 8, C 6, D 11, E 4 = 41 frames, all viewed), plus `passes/` (depth, normal, people, lineart), `sceneqa.json`, `STILLCHECK.md` and `logs/build.log`.
Comparison: `scratchpad/prev2/out/pyramid/preview/` holds frames only for B (0360-0448). The A, Q, C, D and E folders there have only logs and sceneqa.
Boxes: x0-x1, y0-y1 as fractions of the frame, **y measured from the bottom**.
Status values: **verified** (fixed), **partly** (better but still visible), **open** (unchanged), **reopened** (marked fixed but visible again), **worse**, **n/a** (not in frame, cannot be checked).

## Headline

- **A shows no fix at all.** The frames match the first-pass description: glass pyramid, orange band, hollow runners, pipe cage, no ropes, T-pose, ruled cartouche, clean white cubes. A also has **no `sceneqa.json`**. The build log does create the new `crew_mark` decal, but the rendered block still shows the old ruled cartouche. A looks built by the still-era path.
- **Fixes reported as done are visible again:** salt-and-pepper noise (Q, B water, E), floating porters (Q), the D block drop (0780), the E orange ramp and dust blobs, the B camera height, and the sequence-wide light and sky.
- **B regressed against prev2.** prev2 B had a high camera over the deck (z 6.4 m, pitch -0.39), kneeling rowers and blue reflective water. prev3 B has the camera at z 3.0 m, pitch -0.05 (horizon 0.534), standing rowers and olive, speckled water.
- **Real improvements:** the B hull now has curved horizontal strakes and a planked stern (AQBC-36, 43). D has one continuous rope through the haulers' hands (DEFG-07), no modern jug, box or coil (DEFG-11), no lens blob (DEFG-16), and the overseer no longer hides the block (DEFG-10, part). The Q spoil heap is now a textured mound. The Q mark is revealed over the shot. The C water has reflections, and the palms have crowns.

---

## Shot A (0000-0090): verdict FAIL, unchanged

### First-pass rows
| id | status | frame | box x0-x1, y0-y1 | evidence |
|---|---|---|---|---|
| AQBC-01 | open (blocker) | 0000, 0030, 0060 | 0.00-0.80, 0.45-0.63 | Pyramid is a smooth pale lavender-white wedge the colour of the sky, with no courses. A dithered fizzy edge at its foot (0000: 0.00-0.05, 0.50-0.56). |
| AQBC-02 | open | 0000-0060 | 0.00-0.60, 0.44-0.53 | Saturated orange band at the pyramid base, hard line against the pale ripple sand |
| AQBC-03 | open | 0000; 0060 | 0.19-0.68, 0.12-0.23; 0.00-0.75, 0.04-0.15 | Runners are hollow bark tubes with a black inside |
| AQBC-04 | open | 0000-0060 | 0.30-0.83, 0.28-0.45 | Cream rail cage on the block top and right side (layered "pages" on the right face) |
| AQBC-05 | open (blocker) | 0000, 0030 | 0.80-1.00, 0.33-0.45 | Haulers hold short rigid rods. No rope reaches the sledge. |
| AQBC-06 | open | 0000 | 0.83-0.90, 0.35-0.42 | Short white stick through the hand of the nearest hauler |
| AQBC-07 | open | 0000; 0030 | 0.21-0.40, 0.38-0.55; 0.11-0.35, 0.40-0.56 | Worker left of the block with arms spread wide |
| AQBC-08 | open | 0000; 0090 | 0.48-0.66, 0.44-0.54; 0.52-0.66, 0.65-0.76 | Torso behind the block with a floating hand. In 0090 a head sits on the block top. |
| AQBC-09 | open | 0060 | 0.04-0.19, 0.36-0.60 | "Bather" pose, towel kilt |
| AQBC-10 | open | 0000-0090 | 0.17-0.90, 0.20-0.47 | Hero block is white with grey marble veins. It differs from Q (grey, noisy), D (glaring white) and E (grey weathered). |
| AQBC-11 | open, still in A only | 0000-0090 | 0.33-0.72, 0.27-0.36 | Ruled royal cartouche plus a levelling line, while Q, B and D show the new crew mark. This is now also a continuity break A→Q. |
| AQBC-12 | open | 0000-0060 | 0.00-1.00, 0.00-0.38 | Uniform ripples with no track and no footprints |
| AQBC-13 | open | 0000, 0030 | 0.00-0.27, 0.33-0.49 | Clean white cubes carrying small ruled cartouches. A loose log and plank lie in front. |
| AQBC-14 | open | 0090 | blur 0.00-0.07, 0.66-0.71; crop 0.90-1.00, 0.10-0.55 | Blurred limb at the left edge, mark cut by the right edge |
| AQBC-18 | open | 0000 | 0.70-1.00, 0.40-0.50 | Haulers share one body, cap and haircut |
| AQBC-19 | open | 0000 | 0.85-1.00, 0.36-0.44 | Bell or towel kilts, glossy skin |
| AQBC-45 | open | A 0000 vs B 0420 | A 0.30-0.83, 0.20-0.47; B 0.50-0.69, 0.47-0.54 | Block reaches the workers' chest in A and the rowers' hip in B |
| sequence light (known-fixed) | reopened | all | sky | A uses `syferfontein_6d_clear` with the sun at 6 deg (golden hour). The other shots use four other HDRIs (see Continuity). |

### New bugs
| id | frame | box x0-x1, y0-y1 | category | severity | description |
|---|---|---|---|---|---|
| A-N1 | 0000, 0030 | 0.00-0.35, 0.18-0.30 and 0.80-1.00, 0.18-0.30 | light/exposure | major | Bright elliptical pools on the sand on both sides of the block read as a stage spotlight. The build log names a 720 W rim card and a 30 W kicker on the hero, with a 6 deg sun. |
| A-N2 | n/a | n/a | pipeline | major | A has no `sceneqa.json`, so no automatic checks ran on this shot, and the crew mark the log builds is not the one rendered. A seems to use the still-era composition (the handoff already notes the seg_A still-era "pour" figure). |
| A-N3 | 0000-0060 | 0.00-0.27, 0.33-0.49 | continuity | minor | The yard blocks carry the old ruled cartouche, while `materials.marked` was changed to the crew mark |

---

## Shot Q (0120-0330): verdict FAIL, regressed (noise and floating people back)

### First-pass rows
| id | status | frame | box x0-x1, y0-y1 | evidence |
|---|---|---|---|---|
| salt-and-pepper noise (known-fixed) | **reopened (blocker)** | all, worst 0150-0240 | 0.00-1.00, 0.00-1.00 | Maze-like grain over every surface. 2.1-2.7 % of pixels are outliers in 0180-0240, against 0.003 % in D. The depth pass is speckled too, which points at volume noise. |
| floating porters (known-fixed) | **reopened (major)** | 0240 | 0.08-0.16, 0.65-0.77 and 0.24-0.32, 0.59-0.73 | Carriers stand against the quarry wall. The normal pass puts the first one's feet on the vertical face, and both shadows lie detached on the mound below. sceneqa: `floating` 12 (ag_28 5.3 m, ag_33 5.2 m, ag_32 4.8 m at 359). prev2 Q had 0. |
| AQBC-15 | open (major) | 0120; 0150; 0180; 0210 | 0.00-0.78, 0.00-0.30; 0.00-0.65, 0.00-0.44; 0.00-0.55, 0.17-0.62; 0.00-0.45, 0.28-0.64 | Cracked-mud slab with a hard straight edge. It is `q_ramp`, and sceneqa `camera_inside q_ramp` fires at 120. |
| AQBC-16 | verified | 0120 | 0.78-1.00, 0.00-0.15 | Grey shadow, no black hole |
| AQBC-17 | n/a | 0150-0210 | n/a | No levering crew in frame. sceneqa: pry agents ag_2/3/4 have knees and hips 0.1-0.35 m inside `qgrid_0_7`. |
| AQBC-18 | open (minor) | 0210 | 0.80-0.93, 0.50-0.57 | Same-body pair. sceneqa `twins` ag_16/ag_24. |
| AQBC-19 | open | 0210, 0240 | 0.20-0.32, 0.75-0.88 | Bell kilts |
| AQBC-20 | verified | 0180 | 0.00-0.38, 0.38-0.70 | Left side clean. A new at-lens figure appears in 0210 (Q-N3). |
| AQBC-21 | verified | 0240 | 0.45-0.75, 0.44-0.52 | Chips read as small rubble |
| AQBC-22 | verified (box edge) | 0210 | 0.68-1.00, 0.40-0.67 | No hard-edged volume box. Overall fog is AQBC-27. |
| AQBC-23 | partly | 0240, 0270; 0270 | heap 0.10-0.55, 0.35-0.58; slabs 0.70-1.00, 0.38-0.55 | Spoil heap now a textured gravel mound. A flat dark slab and a flat beige plane remain on the right. |
| AQBC-24 | open (minor) | 0240 | 0.25-0.28, 0.46-0.49 | Small white rod above a worker lying on the slope |
| AQBC-25 | open (major) | 0210; 0240; 0270 | 0.00-1.00, 0.00-0.50; 0.15-1.00, 0.10-0.47; 0.40-1.00, 0.10-0.42 | Rows of near-identical grey blocks with equal gaps. sceneqa `clone_grid`: 148 identical `tura_inst_yard` pieces on a rigid 1.36 m grid, so the jitter fix is not in this build. |
| AQBC-26 | open (major) | 0240; 0270 | 0.72-0.86, 0.00-0.10; 0.62-0.68, 0.16-0.22 and 0.94-1.00, 0.05-0.15 | Torsos stick out of floor and blocks. sceneqa `inside`: haul hips 0.5-2.4 m under `quarry_ground_fine` and `q_ramp` (ag_16-24). |
| AQBC-27 | open (major) | 0180-0330, worst 0270 | 0.00-1.00, 0.00-0.80 | Milky grey-blue quarry with lifted shadows. Stillcheck: block contrast 0.007-0.024 at 0210-0300. |
| AQBC-28 | partly | 0180-0240 | 0.00-1.00, 0.60-0.95 | Rock texture visible on the tiers, but they are still smooth amphitheatre steps |
| AQBC-29 | open | 0270 | 0.00-0.65, 0.70-0.74 | Smooth domes on the rim |
| AQBC-30 | open (major) | 0300 | band 0.40-1.00, 0.00-0.34; discs 0.45-0.70, 0.47-0.49 and 0.53-0.95, 0.28-0.44 | Dark diagonal band, long shadow lines and flat pink discs |
| AQBC-31 | open (blocker) | 0330; 0300 | grid 0.00-0.35, 0.18-0.33; domes 0.00-0.27, 0.33-0.45 and 0.40-0.72, 0.39-0.46; blobs 0.27-0.62, 0.63-0.66 | Square grid plus a brown loop line, concentric terraced domes, flat untextured plateau, white smudge blobs |
| AQBC-32 | open (blocker) | 0300; 0330 | 0.25-0.72, 0.65-0.69; 0.08-1.00, 0.47-0.53 | River or channel is a pure black ribbon |
| AQBC-33 | open | 0330 | 0.22-0.42, 0.45-0.48 | Shelters still read as tables or solar panels |
| AQBC-34 | open (major) | 0330 | 0.00-1.00, 0.53-0.63; poles at x 0.41 and 0.96 | Flat blue-grey valley, lone white poles, no boat visible. sceneqa lists `qboat0` but it is out of frame. |
| AQBC-35 | partly | 0120→0150→0180 | 0.31-0.66, 0.43-0.50 (0180) | The mark is revealed over the shot. It reads as a soft blobby smear, not brush strokes, and no scribe or brush is in frame. |

### New bugs
| id | frame | box x0-x1, y0-y1 | category | severity | description |
|---|---|---|---|---|---|
| Q-N1 | 0120-0180 | 0.00-1.00, 0.00-1.00 | framing/composition | major | Opening on a near-plane cut: the camera sits inside `q_ramp` at 120 (sceneqa). 0120 is just a blank stone face and a mud slab, with no mark and nothing readable. The horizon is tilted -3.3 to -5.5 deg (stillcheck). |
| Q-N2 | 0210 | 0.15-0.35, 0.66-1.00 | framing | major | Large blurred worker at the lens, head cut by the top edge, standing on the near mound crest |
| Q-N3 | 0210; 0240 | 0.00-0.10, 0.47-0.50; 0.20-0.32, 0.42-0.47 | pose/animation | major | Workers lie spread-eagled on the slope and read as dead bodies |
| Q-N4 | 0330 | 0.35-1.00, 0.00-0.40 | noise | major | Quarry edge dissolves in a dithered speckle (alpha or volume noise) |
| Q-N5 | 0210-0330 | block | story | major | The hero block disappears into the grid: stillcheck contrast below 0.03 from 0210, out of the safe zone at 300 and out of view at 330 |
| Q-N6 | 0300 | 0.00-1.00, 0.00-0.65 | camera | minor | Whole lower frame smeared (motion and defocus) on top of the grain |
| Q-N7 | 0270 | 0.00-0.22, 0.70-0.73 | props | minor | Bright white cubes on the far rim with no shading |

---

## Shot B (0360-0570): verdict FAIL, regressed against prev2

### First-pass rows
| id | status | frame | box x0-x1, y0-y1 | evidence |
|---|---|---|---|---|
| cabin (known-fixed) | partly | 0360-0480 | 0.00-0.47, 0.45-0.60 | No cream slab now. The cabin is a box with a chipboard (OSB) look. |
| camera too low (known-fixed) | **reopened (major)** | 0360-0570 | hull 0.00-1.00, 0.28-0.47 | Camera z 3.0 m with pitch -0.05 (prev2: z 6.4 m, pitch -0.39). sceneqa `horizon_centre` 0.534. Sky fills 38-44 % of the frame. |
| palm crowns (known-fixed) | partly | 0360; 0510-0570 | 0.08-0.25, 0.60-0.66; 0.00-0.95, 0.53-0.62 | Crowns are faint see-through "dandelions". The far bank reads as bare poles. |
| AQBC-36 | **verified** | 0360-0570 | 0.00-1.00, 0.28-0.47 | Curved horizontal strakes with sheer. The planks look like clean pale laminate (minor). |
| AQBC-37 | open, worse than prev2 | 0360-0570 | 0.00-1.00, 0.00-0.30; foam 0450 0.15-0.35, 0.25-0.27 | Olive-brown water with no hull reflection and foam smudges at the hull line. prev2 had blue reflective water. |
| AQBC-38 | **reopened (major)** | 0360-0570; e.g. 0480 | 0.62-0.75, 0.12-0.63 | Rowers stand and hold steep oars like punt poles through the gunwale. They kneel in prev2 0360-0448. |
| AQBC-39 | open (major) | 0450; 0480; 0510; 0540 | 0.88-0.98, 0.47-0.63; 0.80-0.92, 0.47-0.63; 0.44-0.57, 0.47-0.64; 0.03-0.13, 0.45-0.61 | Arms raised to the sky, waving. sceneqa `gesture` ag_51 (point). |
| AQBC-40 | n/a (unclear) | 0450 | 0.68-0.74, 0.56-0.60 | Cannot tell at 540 px |
| AQBC-41 | open (major) | 0360; 0390; 0420; 0450 | 0.09-0.12, 0.58-0.60; 0.06-0.08, 0.60-0.62; 0.05-0.07, 0.61-0.63; 0.00-0.03, 0.60-0.64 | Steersman's head peeks over the cabin roof. sceneqa `inside` ag_1: hips 0.50 m inside `merer_cabin`. |
| AQBC-42 | verified | 0360-0570 | n/a | No ledge, no lone board |
| AQBC-43 | **verified** | 0570 | 0.72-1.00, 0.43-0.59 | Stern is planked, with visible inner planking |
| AQBC-44 | partly | 0540, 0570 | 0.00-1.00, 0.40-0.47 | Deck is dark grey with faint plank lines |
| AQBC-45 | open | 0420 | 0.50-0.69, 0.47-0.54 | Block at the rowers' hip, sitting on the deck with no cradle or lashing |
| AQBC-46 | open (major) | 0540, 0570 | 0.17-0.80, 0.43-0.50 | 2-3 identical blocks with no mark visible (stillcheck: out of view at 540 and 570; sceneqa `hero_framing` 67 %, outside 520-599). Horizon mid-frame. |
| AQBC-47 | open | 0360; 0420 | 0.92-0.97, 0.53-0.63; 0.96-1.00, 0.53-0.65 | Sail is a narrow white board |
| AQBC-48 | open (minor) | 0360; 0420 | 0.73-0.79, 0.94-0.98; 0.68-0.70, 0.86-0.87 | Birds read as flat white paper shapes |
| AQBC-49 | partly | 0570 | 0.00-1.00, 0.50-0.55 | Thin far bank with pole palms. Still reads as wide open water. |
| AQBC-18/19 | open | 0420 | 0.72-0.90, 0.47-0.62 | Twins, towel kilts |

### New bugs
| id | frame | box x0-x1, y0-y1 | category | severity | description |
|---|---|---|---|---|---|
| B-N1 | 0360-0570 | 0.00-1.00, 0.00-0.30 | noise (water) | major | White salt speckles over the whole river, 3.2-5.3 % outlier pixels. This is the past water-noise bug. The speckles are white, not blue. |
| B-N2 | 0360-0570 | whole shot | continuity/regression | major | This build undoes prev2's F9 camera and kneeling-rower work. The water and the sky also changed (prev2 `rustig_koppie`, prev3 `qwantani_morning`). Check which commit the B build used. |
| B-N3 | 0480, 0510 | 0.53-0.75, 0.12-0.45; 0.10-0.30, 0.10-0.55 | intersecting | minor | Oars cross the gunwale with no thole, and their shadows form a V on the hull |
| B-N4 | 0510 | 0.00-0.07, 0.45-0.61 | framing | minor | Cabin sliced by the left edge |
| B-N5 | 0360; 0420 | 0.10-0.12, 0.51-0.52; 0.04-0.06, 0.52-0.53 | props | minor | Unexplained small white triangle on the cabin wall |

---

## Shot C (0600-0750): verdict FAIL, main blockers open

### First-pass rows
| id | status | frame | box x0-x1, y0-y1 | evidence |
|---|---|---|---|---|
| AQBC-50 | open (blocker) | 0600-0750; 0750 | 0.00-0.83, 0.52-0.68; brown 0.25-0.83, 0.55-0.67 | Squat flat-topped pyramid. The left face is white grain and the grey course band is still there. The right face is a huge flat orange-brown wedge, the ramp, with tiny figures along its crest: same look as the E "orange ramp". |
| AQBC-51 | open (major) | all | 0.00, 0.52-0.68 | Pyramid cut by the left edge in every frame |
| AQBC-52 | partly | 0750 | 0.78-0.85, 0.53-0.56 | Ramp and block piles at the foot, but no readable workers |
| AQBC-53 | partly | 0600; 0750 | 0.00-1.00, 0.46-0.51; 0.00-1.00, 0.41-0.52 | Hex tiling gone (rock texture with diagonal streaks), but still a ruler-straight full-width wall |
| AQBC-54 | open (blocker) | 0600; 0630; 0660 | 0.00-0.45, 0.00-0.37 (patch 0.33-0.47, 0.33-0.37); 0.00-0.45, 0.00-0.33; 0.00-0.35, 0.00-0.20 | Green and wheat fields run under or over the canal, and boats sail through crops. sceneqa `fields_in_water`: 58 faces, 40317 m². |
| AQBC-55 | open (major) | 0600; 0630; 0660; 0690 | 0.10-0.40, 0.03-0.30; 0.15-0.30, 0.10-0.22; 0.28-0.35, 0.25-0.32; 0.07-0.20, 0.00-0.08 | Wakes are straight opaque white beams |
| AQBC-56 | partly | 0600 | 0.62-1.00, 0.00-0.37 | Crop texture added, but the quads are still lime green with perfect edges |
| AQBC-57 | partly | 0660 | 0.72-0.85, 0.13-0.22 | Palms have crowns. Acacias are blobby green clumps. |
| AQBC-58 | open (major) | 0690-0750; 0720 | 0.00-0.85, 0.15-0.42 | Identical boats, each with an upright white rectangle sail |
| AQBC-59 | open | 0720; 0690 | 0.00-0.62, 0.10-0.14; 0.15-0.55, 0.27-0.28 | Reed tufts in open water. sceneqa (E listing) `canal_reeds` 16 on water. |
| AQBC-60 | open | 0690; 0720; 0750 | 0.42-0.44, 0.18-0.20; 0.40-0.44, 0.31-0.33; 0.36-0.39, 0.22-0.24 | Brown rocks on the water. sceneqa `on_water`: stones_static 156-163 per instancer. |
| AQBC-61 | open (major) | 0600-0750 | 0.20-1.00, 0.35-0.55 | No readable people on the quays or the plateau |
| AQBC-62 | open | all | 0.00-1.00, 0.55-1.00 | Partly cloudy `kloofendal_38d` between clear B and clear D |
| AQBC-63 | open | 0660; 0750 | 0.00-0.90, 0.35-0.44; 0.10-1.00, 0.35-0.39 | Perfect rectangular basin with a row of white coping slabs |
| noise around boats (known-fixed) | partly | 0600-0660 | 0.00-0.45, 0.00-0.35 | White speckle where fields meet the canal water. Clean elsewhere. |
| horizon C (fixed now, 2/3) | **reopened** | all | horizon y 0.57 | sceneqa `horizon_centre` 0.569 |

### New bugs
| id | frame | box x0-x1, y0-y1 | category | severity | description |
|---|---|---|---|---|---|
| C-N1 | 0600-0720 | 0.65-0.86, 0.53-0.57 | volume/material | minor | Grey translucent ghost blobs at the far site, likely dust volumes |
| C-N2 | 0600-0750 | block | story | major | The hero block is invisible: 0.4-1.1 % of the frame height, contrast 0.02 (stillcheck). No boat reads as Merer's. sceneqa also flags `hero_block` floating 1.86 m at 779. |
| C-N3 | 0660 | 0.03-0.15, 0.00-0.08; 0.55-1.00, 0.00-0.22 | framing | minor | Blurred boat and trees at the lens in the bottom corners |
| C-N4 | all | 0.00-0.83, 0.52-0.68 | continuity | major | Pyramid look differs from D (pinkish frustum, no ramp) and E (steep brown-grey bricks, orange ramp) |

---

## Shot D (0780-1080): verdict FAIL, partly improved

### First-pass rows
| id | status | frame | box x0-x1, y0-y1 | evidence |
|---|---|---|---|---|
| block drop (known-fixed) | **reopened (blocker)** | 0780 | 0.29-0.60, 0.62-0.75 | Hero block hovers about 2.5 m above the empty sledge. sceneqa samples 780 but does not flag it. |
| dust bank (known-fixed) | partly | 0810-1080 | 0.78-1.00, 0.40-0.62 | No bank over the sledge, but a hot milky glow at the right. sceneqa `light_spill`: `card_D_block_fill` lights its patch 3.6x more than its subject. |
| DEFG-01 | open (blocker) | 0840-1080 | 0.00-0.60, 0.42-0.55 | Kilts are rigid white buckets. sceneqa `kilt_tilt` 10 (35-52 deg off vertical). |
| DEFG-02 | partly | 0930 | 0.70-0.97, 0.43-0.45 | No white ribbon. A dark gravel-like strip lies under the sledge, but no wet sand shows in front of the runners. |
| DEFG-03 | open (major) | 0870-1080 | 0.50-0.80, 0.40-0.50 | No pourer, jar or water stream in any frame after the "wetsand" cue (29.0 s = 870) |
| DEFG-04 | verified (residual minor) | 0990 | 0.72-0.75, 0.46-0.47 | Only a small dark object left on the sledge plank |
| DEFG-05 | open (major) | 0780 | 0.20-0.71, 0.40-0.57 | Pale tubular goal-post uprights. Sledge timbers wear a grey gravel or stone texture. |
| DEFG-06 | open (major) | 0870-1080; 0990 | 0.80-0.95, 0.45-0.53 | Straight vertical rods run through the block faces |
| DEFG-07 | **verified** | 0840 | 0.00-0.70, 0.47-0.50 | One continuous rope through the hands to the sledge |
| DEFG-08 | open (major) | 0900; 1080 | 0.10-0.60, 0.43-0.55; 0.22-0.36, 0.40-0.62 | Bodies and kilts overlap. The overseer walks through the crew. |
| DEFG-09 | open (major) | 0900 | 0.00-0.70, 0.42-0.60 | Twins. sceneqa `twins` ag_10/ag_7. |
| DEFG-10 | partly | 0870-1080 | 0.00-1.00, 0.00-0.40 | The overseer no longer hides the block, which stays in frame (19.6-24.5 %). The bottom 40 % is still empty sand. Horizon 0.546 (sceneqa), so the "on_horizon 2/3 crane-up" fix is not visible. |
| DEFG-11 | **verified** | 0780-0930 | n/a | No jug, box or coil |
| DEFG-12 | partly | 0810-1080 | 0.05-0.80, 0.55-0.72 | Coursed texture now, but still a wide truncated frustum with no ramp |
| DEFG-13 | n/a | 1050, 1080 | n/a | Jars not in frame |
| DEFG-14 | open (minor) | 1080 | 0.00-0.25, 0.50-0.56 | Pale whitish bank behind the crew |
| DEFG-15 | open (minor) | 1020; 1080 | 0.03-0.05, 0.40-0.65; 0.20-0.22, 0.40-0.62 | Staff stands beside the overseer, grip unclear |
| DEFG-16 | **verified** | 0810 | 0.00-0.10, 0.00-0.12 | No lens blob. New edge cuts listed in D-N3. |
| DEFG-17 | partly | 0990 | 0.80-0.97, 0.45-0.53 | Block now glaring white and grainy. The mark is a small red blob. |
| DEFG-18 | open (minor) | 1020; 1080 | 0.10-0.12, 0.58-0.61; 0.28-0.31, 0.56-0.59 | White bib on the overseer's chest |
| DEFG-31 | open (blocker) | all | pyramid | Pinkish-beige small-block frustum, unlike C and E |

### New bugs
| id | frame | box x0-x1, y0-y1 | category | severity | description |
|---|---|---|---|---|---|
| D-N1 | 0780-1080 | 0.00-1.00, 0.00-0.60 | light/exposure | major | Washed out: luma median 173-181, near-white sand (bottom RGB about 195/181/168), edge detail 3-6 % (A and B have 15-20 %). Sun at 74 deg, against 38 deg in C and E. |
| D-N2 | 0780 | 0.20-0.71, 0.40-0.47 | missing/flat material | major | Sledge beams and runners show a grey stone or gravel texture instead of timber |
| D-N3 | 0780; 0990 | 0.00-0.06, 0.40-0.67; 0.00-0.06, 0.38-0.62 | framing | minor | Haulers sliced by the left edge. sceneqa `people_cut`: ag_4 and ag_10 83 % of the shot, ag_5 54 %. |
| D-N4 | 0870-1080 | whole frame | composition | minor | Seven seconds of locked composition: crew, block and pyramid keep the same screen positions, and the frame means differ by about 1 level |
| D-N5 | 0990, 1080 | 0.00-0.75, 0.42-0.45 | props | minor | A long pale board runs under the crew and the overseer stands on it. It reads as a plank walkway, not a sand track. |

---

## Shot E (1110-1200): verdict FAIL, two known-fixed rows back

### First-pass rows
| id | status | frame | box x0-x1, y0-y1 | evidence |
|---|---|---|---|---|
| orange ramp (known-fixed) | **reopened (blocker)** | 1140; 1170; 1200 | 0.80-1.00, 0.60-0.85; 0.72-1.00, 0.53-0.78; 0.66-1.00, 0.43-0.72 | Flat saturated orange ramp face with no texture |
| dust blobs (known-fixed) | **reopened (major)** | 1200 | 0.70-0.82, 0.16-0.21; 0.65-1.00, 0.30-0.47 | Big white blob, and a fizzy white dissolve over the crews |
| D→E light jump (known-fixed) | **reopened (major)** | 1080→1110 | sky 0.00-1.00, 0.60-1.00 | D is clear blue (sky RGB 104/123/150) and E is a white overcast (198/201/205). Sun 74 deg in D, 38 deg in E. D sand near-white, E sand beige-grey. |
| DEFG-19 | open (major) | 1110 | 0.20-0.80, 0.34-0.55 | Dark timber sledge with curved runners and rope lashing, against the stone-textured sledge with pale rods in D. No mark visible. |
| DEFG-20 | open (major) | 1110 | 0.75-1.00, 0.38-0.48 | Ropes run off the right edge to nobody (only a blurred limb at 0.97-1.00) |
| DEFG-21 | open | 1110; 1140 | 0.00-1.00, 0.00-0.27; 0.00-0.55, 0.07-0.28 | Cracked-mud tile decal with a hard curved boundary |
| DEFG-22 | open (major) | 1140 | 0.55-0.68, 0.20-0.28 | Flat white untextured block on a sledge with no crew. The hero cannot be told apart. |
| DEFG-23 | open (major) | 1140 | 0.73-0.95, 0.24-0.31 | Kilts flare as horizontal white cards |
| DEFG-24 | open (major) | 1170; 1200 | 0.00-0.70, 0.05-0.55; 0.00-0.85, 0.05-0.45 | Cloned formations on a grid, all facing one way, mostly without sledges |
| DEFG-25 | verified | 1170 | 0.43-0.49, 0.05-0.17 | No elongated stack |
| DEFG-26 | verified (residual) | 1140-1170; 1200 | foreground; 0.80-1.00, 0.00-0.10 | Foreground crews sharp. One blurred sledge in 1200. |
| DEFG-27 | partly | 1170; 1200 | 0.32-0.40, 0.55-0.68; 0.33-0.42, 0.52-0.66 | Now reads as the lit west face, with a thin white line at its edge |
| DEFG-28 | open, worse | 1170; 1200 | 0.78-1.00, 0.53-0.56; 0.65-1.00, 0.30-0.47 | Ramp foot dissolves in fizzy speckle over a larger area |
| DEFG-29 | open | 1140; 1170; 1200 | 0.00-0.37, 0.62-0.63; 0.00-0.35, 0.60-0.62; 0.00-0.37, 0.58-0.59 | Flat dark grey slab on the horizon |
| DEFG-30 | open | 1200 | 0.63-0.67, 0.21-0.23 | Pale-blue rectangle on the sand |
| DEFG-31 | open (blocker) | 1140-1200 | pyramid | Brown-grey small bricks, unlike C and D |

### New bugs
| id | frame | box x0-x1, y0-y1 | category | severity | description |
|---|---|---|---|---|---|
| E-N1 | 1110; 1140 | 0.15-1.00, 0.32-0.92; 0.00-1.00, 0.15-0.40 | noise | blocker | Dark and white salt speckle on the sledge, blocks, pyramid face and crowds (2.1-2.75 % outliers). Same family as the "fixed" noise. |
| E-N2 | 1110 | 0.30-0.66, 0.38-0.51 | colour mismatch / hero | major | Hero block grey and weathered with no visible mark, after a glaring white block in D |
| E-N3 | 1170 | 0.15-1.00, 0.27-0.30 | ground | minor | Haul road is a hard-edged grey strip that reads as asphalt |
| E-N4 | 1140; 1170 | 0.80-0.86, 0.62-0.84; 0.68-0.73, 0.55-0.75 | material | minor | Row of black dots along the pyramid arris reads as rivets or holes |
| E-N5 | 1110 | n/a | animation | major | sceneqa `rope_hands` 47: haulers' hands 0.23-0.25 m from the rope, so whole crews mime the pull |

---

## Continuity across A Q B C D E

| aspect | A | Q | B | C | D | E | verdict |
|---|---|---|---|---|---|---|---|
| sky HDRI / mood / sun elevation | syferfontein_6d clear / golden hour / 6 deg | rustig_koppie / morning / 28 deg | qwantani_morning / morning / 20 deg | kloofendal_38d partly cloudy / noon / 38 deg | kloppenheim_05 clear / noon / **74 deg** | kloofendal_38d partly cloudy / noon / 38 deg | **reopened**: the "one journey light and sky for A-E" fix is not in this build. 5 HDRIs, clouds come and go (C cloudy, D clear, E overcast), and the sun jumps 6→28→20→38→74→38 deg. |
| sky colour (top 12 %, RGB) | 85-105 / 117-135 / 152-164 | 27-85 / 67-97 / 107-123 (deep blue) | 101-106 / 127-132 / 155-159 | 144-154 / 152-160 / 162-168 (pale) | 104 / 123 / 150 | 181-198 / 187-201 / 193-205 (white) | major jumps C→D and D→E |
| sand | pale grey-white ripples, warm, plus an orange band | tan cracked mud and grey floor | n/a | tan | near-white, pinkish | beige-grey | mismatch (D far brighter than A and E) |
| limestone / hero block | white with grey marble veins, ruled cartouche | white-grey, grainy, blob mark | white, blob mark | invisible | glaring white, grainy | grey weathered, no mark | **open**. sceneqa gives the same albedo (0.526/0.468/0.403, `tura_inst_chisel`) in Q-E, so the differences come from light, exposure and A's still-era block. |
| pyramid | smooth lavender-white wedge | n/a | n/a | squat, white face plus flat brown ramp | pinkish small-block frustum, no ramp | steep brown-grey bricks plus flat orange ramp | **blocker**: 4 different monuments (DEFG-31, AQBC-01, AQBC-50) |
| exposure (luma median) | 138-178 | 111-197 | 133-141 | 140-145 | 173-181 | 162-166 | D and E washed out, Q dark and milky |
| frame-to-frame flicker | none | none (luma changes follow the camera move) | none (sky drifts 101→106) | none | none (frames 0870-1080 almost identical) | none | **verified**: no pyramid or sky colour pops inside any shot |
| noise / fireflies | clean (0.01 %) | **heavy** (up to 2.7 %) | **water speckle** (3-5 %) | canal speckle 0600-0660 | clean (0.003 %) | **heavy** at 1110-1140 (2.75 %), dissolves at 1170-1200 | **reopened** in Q, B and E. No blue speckles: the speckles are white or dark. |

Neighbour cuts: A→Q (cartouche to crew mark, golden to cold blue), Q→B (deep blue to pale haze), B→C (clear to cumulus), C→D (cumulus to clear, pyramid redesign), D→E (clear to overcast, sledge redesign, white block to grey block).

---

## sceneqa.json summary

| shot | frames sampled | counts | 3 most serious |
|---|---|---|---|
| A | n/a | **no sceneqa.json** | none: the shot was not checked |
| Q | 120, 239, 359 | floating 12, sunk 10, inside 12, on_water 12, gesture 7, garment_clip 6, camera_inside 1, hero_framing 1, clone_grid 1, twins 1, kilt_tilt 1, rigid_garment 1 | 1. `floating` people up to 5.3 m above the ground (ag_28, ag_33, ag_32 at 359) and `sunk` up to 7.4 m under the terrain (ag_30). 2. `inside`: haulers' hips 0.5-2.4 m inside `quarry_ground_fine` and `q_ramp` (ag_16-24); the scribe ag_1 has a knee in `q_ramp`. 3. `camera_inside q_ramp` at 120, and `clone_grid` (148 identical yard blocks on a 1.36 m grid). |
| B | 360, 479, 599 | on_water 12, inside 2, horizon_centre 1, sunk 1, hero_framing 1, gesture 1 | 1. `horizon_centre` 0.534. 2. `inside`: steersman ag_1 hips 0.50 m in `merer_cabin`, ag_2 knee in `merer_cargo3`. 3. `hero_framing` 67 % (outside 520-599). |
| C | 600, 689, 779 | gesture 17, on_water 12, buried 10, sunk 6, floating 5, crowding 4, open_tube 2, horizon_centre 1, fields_in_water 1 | 1. `fields_in_water`: 58 faces, 40317 m². 2. `floating`: `hero_block` 1.86 m above the ground at 779, and people ag_730-732 1.3-1.5 m up at 600. 3. `on_water`: valley_C tiles with 195-348 instances each on open water, plus stones (156-163). |
| D | 780, 944, 1109 | kilt_tilt 10, people_cut 3, open_tube 2, horizon_centre 1, light_spill 1, twins 1, rigid_garment 1, gesture 1 | 1. `kilt_tilt` on 10 haulers (35-52 deg). 2. `people_cut`: ag_4 and ag_10 cut on 83 % of the shot. 3. `light_spill` (`card_D_block_fill` 3.6x) and `horizon_centre` 0.546. **Gap:** the floating block at 780 is not flagged. |
| E | 1110, 1169, 1229 | rope_hands 47, crowding 31, on_water 12, sunk 7, buried 3, twins 2, open_tube 2, floating 1, fields_in_water 1 | 1. `rope_hands` 47 (hands 0.23-0.25 m from the rope). 2. `crowding` 31 (bodies interpenetrate by 5-21 cm). 3. `on_water` stones (96-123 per instancer) and `canal_reeds` 16, `fields_in_water` 40317 m², and `sunk` ag_1027 1.05 m. |

**What sceneqa does not catch here:** render noise, the black river, the orange ramp, the debug grid, the A shot (never run) and the D block float at 780.
