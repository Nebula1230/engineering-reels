# Preview audit, 2026-12-02 (preview of 12:37, before the day's fixes)

The detailed rows are in `raw_AQBC.md`, `raw_DEFG.md` and `raw_HIJ.md`: 152 rows (14 blocker, 79 major, 57 minor, 2 known-fixed). Each row has a frame, a screen box, a category and the likely cause.

**Fixed between the preview and this audit (to verify on the next preview):**
- salt-and-pepper noise;
- B: cabin, camera height, palms without crowns;
- Q: floating porters;
- D: block drop and dust bank;
- E: orange ramp and dust blobs;
- sequence light and palette (A–E).

## Root-cause families (fix once, many rows close)
| # | Family | Rows (main) | Where the fix lives | Owner | Status |
|---|---|---|---|---|---|
| F1 | **People**: kilts as rigid sacks or towels, plastic skin, twins, poses (waving, T-pose, rowing as punting, nonsense levering), no ropes in hands, crews interpenetrating, steersman sunk in the cabin | DEFG-01 07 08 09, AQBC-05 07 08 17 18 19 20 26 38 39 41 | engine `agents`, kit `costume*`, project role table | helper P | open |
| F2 | **Hero block identity**: one white Tura block with a visible red ochre mark in every shot (A Q B D E G H J), same size, same sledge; never lost among the others | AQBC-10 45 46, DEFG-19 22 51, HIJ-07 24 25 26 | engine `hero`/`decal`, kit `stone`, `hauling` | helper M | open |
| F3 | **One pyramid**, at a construction stage, built by one generic builder for every shot: courses, ramp, casing progress, apex. Today it is squat and flat-topped in C/D, bricks in E, barcode in F, slabs in G, grainy and tiled casing in H, slabs and pebbles in I | DEFG-12 31 32 38, AQBC-01 50 51, HIJ-03 05 06 18 19 20 | kit `pyramid` (new) + `detail` materials | helper M | open |
| F4 | **Ground and landscape**: checker grid on the plateau, an orange band, ripples without tracks, a mud patch in the quarry, box spoil heaps, a tiled wall, white wet sand, flat green fields over the canal, a sea at the horizon, empty desert in F, no ground in I, a milky plane in H | AQBC-02 12 15 23 31 34 53 54 56, DEFG-02 37 47 48 49, HIJ-01 04 12 22 | engine `terrain`, `biome` (fields), project world glue | helper L | open |
| F5 | **Water**: black river (Q), muddy water with no reflection (B), wakes as white roads (C) | AQBC-32 37 55 | engine `water` | helper L | open |
| F6 | **Props and vehicles**: sledge runners as tubes, a pipe cage, the sledge changing design D→E, modern white jug/box/coil, a lump on the sledge, boats with fence hulls, billboard sails and a black stern, proxy capsules in F | AQBC-03 04 36 43 58, DEFG-04 05 06 11 34 | kit `hauling`, `boats`, `proplib` | helper L | open |
| F7 | **Activity**: F empty of workers, harbour empty, E clones on a grid with unmanned sledges, H/I/J with no people, J with no establishing cue | DEFG-20 24 33, AQBC-52 61, HIJ-15 32 | project shots + `crowdsim` / behaviours | me | open |
| F8 | **Light and atmosphere**: A pyramid like glass, G overcast instead of golden, F strobing day/dusk, Q milky fog and a visible volume box, H washed out, J white disc, E tilt-shift blur | AQBC-01 22 27, DEFG-26 36 46, HIJ-04 27 | `sky` choice, `atmosphere`, `lighting`, project CONFIG | me | open |
| F9 | **Camera and framing**: D overseer hides the block, C cuts the pyramid, B horizon at mid-frame, H→I overlap mismatch, H approach never singles out the block | DEFG-10, AQBC-46 51, HIJ-07 16 | project camera keys | me | open |

Minor rows not listed above stay in the raw files. Each one is closed with its family, or individually after the next preview.

## Verification
After every family, a CPU build of the affected shots, with `sceneqa` clean and `whois` on the rows' boxes. Then a GPU preview, the second audit pass and the continuity report.

## Minor rows, 2026-12-02 pass

All 57 minor rows, the 9 major rows no family lists (AQBC-20 25 30 57, DEFG-03 23 25 27, HIJ-02 09) and the sceneqa framing flags. Objects were traced with `whois` on the audit builds. Status values:

- **fixed (family)**: today's family work already covers it (engine commit 6074e3b, reels 9f8c856).
- **fixed now**: changed in this pass, with the guard named.
- **handed**: the fix lives in a file another helper owns now (F2/F3: `hero`, `decal`, `marks`, `stone`, `detail`, `pyramid`, project `detail_hq`; garments: `costume*`, `garments`, `peopleqa`). The fix is described so the owner can apply it.
- **explained**: traced to a correct or deliberate element.
- **verify**: depends on lighting or render settings; confirm on the next GPU preview.

New engine guards in this pass: sceneqa `people_cut`, `people_at_lens`, `props_at_lens`, `horizon_off`, the shot's horizon intent, and `floating`/`sunk` for instance points; worldqa `clone_grid` and `on_water`. Tests: `tests/test_framing_dressing.py`.

| id | status | how / where |
|---|---|---|
| AQBC-06 | fixed (family) | F1: the rope runs through both hands of every hauler, `kit.rope` uses `rope_fibre`. Guard: `peopleqa.rope_hands`. |
| AQBC-09 | fixed (family) | F1: `mocap.calm` (no bather or waving pose), kilts hang (`costume.HANG`), matte skin. Guards: `peopleqa.gesture`, `kilt_tilt`. The rest of the costume is the garments helper's. |
| AQBC-11 | handed (F2) | The mark design lives in `kits/egypt_ok/marks.crew_mark`. Fix: a quick red-ochre gang name, with no ruled cartouche and no pseudo-glyphs. |
| AQBC-13 | fixed now / handed | whois: the log and plank are `pilegear*` instance points left at z = 0 on A's relief. Fix: `instancing.drop_points` now runs in `shot.run` after the ground hook (cfg `drop_props`). Guard: sceneqa `floating`/`sunk` on instance points. The white cubes are stone-kit piles (`core_inst`): handed to F2/F3 (`stone`, `detail_hq`). |
| AQBC-14 | fixed now + family | whois: the blurred limb is agent `ag_851`, cut by the edge 5 m from the lens. Fix: `crowd.clear_frame_edges` in `shot.run`. Guard: `people_cut`. The crop and focus on the mark are F9 (`subjects=@focus`, `hero_framing`) and F8 (`plausible_dof`). |
| AQBC-16 | fixed now / verify | The ramp's open foot sat right beside the block. `_q_ramp` now closes both ends. Some darkness under the levered block is physical: check the GI on the GPU preview. |
| AQBC-21 | fixed now | Q chips are now 2-8 cm with the textured `M_rubble` look (`DT.debris(sizes=, key="chips_rubble", material=)`). No generic guard: the chip library is `detail.py` (F3). |
| AQBC-24 | handed (garments/F1) | whois: the white cylinder is the `carry_shoulder` sack and the rod is the scribe's brush or pot. Hand props come from the costume plug-in. |
| AQBC-28 | fixed (family) / verify | F4: the quarry overlay is limited to cut faces, and `DT.cut_face` walls add detail. The terrain layers are already box-projected with anti-tiling, so there is no planar stretch. The smear is F9's shutter limit (`motion_smear`). |
| AQBC-29 | fixed now | The spoil mounds were on the 10 m coarse grid. Q's fine 0.5 m grid now spans x -100..105 and y -65..65. |
| AQBC-33 | fixed now | whois: `props_022`, the reed sun shelter. `proplib` now gives it a sagging, frayed, leaning reed mat on two beams instead of a flat slab on four legs. |
| AQBC-35 | handed (F2) / explained | The mark reveal is the decal's (`reveal=(t0-0.2, t0+1.7)`, `decal`/`hero`). Tools (mallets, pounders, baskets) are already in the camp `MIX` on the floor. |
| AQBC-40 | fixed (family) | F1/F6: rowers kneel and all stroke together, and `boats.bring_to_life` keys the oars on their hands. whois at 0390 finds only crew there. |
| AQBC-42 | fixed now | `boats.boat(lines=True)` rebuilds the deck inside the lofted hull's plan, 8 cm inboard, so no plate sticks out. whois: the "lone board" is `merer_steer`, a steering oar, which is correct. |
| AQBC-44 | fixed (family) | F6: the kit boat replaces the deck material with `planks()`. |
| AQBC-47 | fixed (family) | F6: the kit rig has a bipod mast, yard, boom and a breathing sail. Merer's boat is rowed with its sail lowered on purpose. |
| AQBC-48 | fixed now | `fauna`: shaped two-face wings with a dihedral (`wing_points`), gliders that keep flexing (`flap_keys`), egrets mostly beating, matte off-white. Tests cover the wings. |
| AQBC-49 | fixed (family) / verify | F4/F5: farmland and palms on both banks, fields clipped to the water, a new water material. F9: the camera now rides over the deck. |
| AQBC-59 | handed (detail_hq) + guard | whois: `harbour_reeds` and `canal_reeds` from `detail_hq.shores`. Where the canal meets the basin, reeds within 0.6 m of an edge stand in open water. Fix for the owner: skip a reed when the point 1.5 m outward lies in another water, as the bank strips already do. Guard: worldqa `on_water`. |
| AQBC-60 | fixed now | whois: `boulder_02` and other scatter stones sat on the valley floor under the canal. `reel_gpu._emitter` now cuts holes where water lies (`biome.water_rects`). Guard: worldqa `on_water`. |
| AQBC-62 | fixed (family) | F8: one "journey" light and sky for A-E, and a cloud-aware sky choice. Guard: `sky_mood`. |
| AQBC-63 | fixed (family) / handed | The white lines were field paths, fixed by F4's `biome.fields` (bare earth paths). The quay's rim is `detail_hq.quay` (`block_stone`): handed. |
| AQBC-20 (major) | fixed now | whois: the gang leader (`ag_1`, the scribe) slid in at the left edge at 4 m for 1.2 s, his white headcloth reading as the "white curved shape". The Q pull back now leans right (5.5 s and 7.5 s aims): he stays out of frame until he is under 20 % of the frame tall, and the mark rides the left third. Guards: `people_cut` (0.5 s while ≥ 25 % tall, `camera.EDGE_RULE`) and `crowd.clear_frame_edges` for free people. The torso stretch is F1 (`peopleqa.torso`). |
| AQBC-25 (major) | fixed now | Q's floor grid: each block has its own size, offset and heading, it may be flipped 180°, and 12 % are not cut to full depth (own seed). Guard: worldqa `clone_grid` (`lattice_regular`, tested). The grey-versus-Tura colour is F2's stone look. |
| AQBC-30 (major) | explained / verify | whois Q 0300: the dark band is `props_039` (a 3 m dead tree trunk at the camp) and the haul crew's ropes, which cast long shadows. The pink discs were not identified: check them on the preview. |
| AQBC-57 (major) | fixed (family) | F4 `biome`: palm crowns that read from afar, and acacias and sycamores made of foliage clumps. whois C shows biome trees. |
| DEFG-13 | fixed now | whois: `props_011`, the zir water-station row. `camps.features` now draws the row's jars from `STATION_VARIANTS` at `STATION_SCALE` 0.8-1.05, with uneven gaps, small offsets and an occasional gap. `proplib`'s zir has a neck and a rolled rim. Test: `test_jar_station_rows_vary`. |
| DEFG-14 | verify | The left area holds camp jars, a plank and a rope coil, with no volume there. The bank is most likely a gypsum heap from `camps.features`. F8 thinned the dust and soft-edged the volumes (guards: `volume_edge`, `volume_veil`). |
| DEFG-15 | handed (garments/F1) | The overseer's staff is a hand prop of the costume plug-in. |
| DEFG-16 | fixed now | whois: not a person but a wicker basket from `d_camp`, 2.9 m from the lens. `instancing.clear_near_camera` in `shot.run` now hides scattered props within 3 m of the camera path. Guards: `props_at_lens`, plus `people_at_lens` for bodies. |
| DEFG-17 | handed (F2) | Hero block albedo and mark contrast (`hero.qa`, `MIN_CONTRAST`). |
| DEFG-18 | handed (garments) | Costume piece. |
| DEFG-21 | handed (detail_hq) | The cracked plates are `detail_hq.track` haul roads, a mesh decal in `mud_cracked_dry_03` with hard edges. Fix for the owner: lay them with `terrain.add_tracks` (F4, blended into the ground material). |
| DEFG-28 | handed (F3) | The ramp foot is coplanar with the displaced terrain. The ramp belongs to the one pyramid builder: sink the foot or skirt it with spoil. |
| DEFG-29 | explained / handed | whois: `crow_wall`, the 200 m Wall of the Crow, a real monument. Its flat far look is `detail_hq`'s. |
| DEFG-30 | fixed (family) | whois: `dust_etm3_sledge`, a sledge dust box seen from above. F8 made box volumes soft-edged (`volumes.EDGE`). Guard: `volume_edge`. |
| DEFG-35 | handed (F2/F3) | Block piles come from `stone.block_piles` / `detail_hq`. Fix: lay them out in rows and stockpiles, not a random scatter. |
| DEFG-39 | handed (F3) | Ramp growth versus course growth in the timelapse belongs to the one pyramid builder. |
| DEFG-40 | explained | At F's dusk sun (F8's monotonic timelapse ends at 6° elevation), off-screen walls cast long hard shadows; this is physical. whois: the blue-grey patch is the pyramid's core courses in shade (F3's look). |
| DEFG-41 | verify | whois: a sledge dust volume crosses the near band. F8's smooth sun removes the frame-to-frame pop. |
| DEFG-42 | handed (detail_hq) | Camp footprints come from `detail_hq.site`. |
| DEFG-43 | handed (detail_hq) | Same cause as DEFG-21: the `track` mesh decal should be replaced by `terrain.add_tracks`. |
| DEFG-44 | explained / verify | whois: chip heaps (the `heap` feature, `M_core`, 2 m) and boulders at 250-280 m. Boulders are now in loose groups (see HIJ-11). |
| DEFG-45 | explained | whois: a white block on a `ramp_traffic` sledge being hauled up the ramp; this is correct. |
| DEFG-50 | handed (F3) | whois: `ramp_timber` posts on the summit, which belong to the ramp (F3). |
| DEFG-52 | fixed (family) | whois: `top_gear` uses `ceramic_vase_01` and `antique_ceramic_vase_01`. F6's `proplib.PERIOD_MATERIALS` gives them fired clay. |
| DEFG-53 | handed (F3) | Summit course packing. |
| DEFG-54 | fixed now | whois: summit agents `ag_948` and `ag_953` are sliced by the edges at 10-13 m. `crowd.clear_frame_edges` slides free people sideways on the platform and refuses a drop of more than 2.5 m. Guard: `people_cut`. |
| DEFG-03 (major) | verify (open) | The pourer is a static `P.person` "pour" template at the sledge nose, on the camera side. whois at 0900 did not find it. D's camera now rises to 2.2-2.9 m (see horizon) and looks down on the nose and the wet strip. Check the pourer object on the next D build. |
| DEFG-23 (major) | fixed (family) | whois E 1140: only hauler bodies (h2, h3, b4, b8). The white cards were their kilts, fixed by F1 (`costume.HANG`, `kilt_tilt`). |
| DEFG-25 (major) | handed (F2/F3) | whois E 1170: four `pile_small` blocks stacked into a column (`block_piles`). |
| DEFG-27 (major) | verify | Not identified at 1170: camp props and pyramid courses in the box. The ghost sheet is either a volume (F8 `volume_veil`) or F3's shell. |
| HIJ-02 (major) | fixed (family) | F4: the milky plane is gone and the bushes are biome clumps. whois: valley palms. |
| HIJ-09 (major) | fixed (family) + fixed now | Crowns: F4. Placement: the H palms now start at x ≥ 350 m on the floodplain, below the escarpment, with none on the plateau. No generic guard: where palms grow is this video's geography. |
| HIJ-08 | handed (detail_hq) | whois: `mastabas` use the paving material `pave`. Fix: give them their own masonry material, a bevel and chapel niches. |
| HIJ-10 | fixed (family) / verify | Terrain layers are already box-projected with anti-tiling, so there is no planar stretch. The smear is motion blur, now limited by F9 (`limit_motion_blur`). |
| HIJ-11 | fixed now | whois: `boulders_static` and stones. The boulder layer was a Poisson sprinkle (12 m spacing, one size); it is now loose groups (3.5 m, scale 0.25-1.4, sparser) in `reel_gpu.add_scatter`. |
| HIJ-13 | explained / handed | whois: `pavement`, `enclosure` and the queens' chapels exist; they washed out in the bleached H (F8). The pyramidion is F3 (`PY.Spec` capstone). |
| HIJ-14 | explained | whois: the specks are kites (`fauna`, H flock at 160-275 m), 5-6 px at 1080p. Their wings are now shaped (AQBC-48). |
| HIJ-17 | explained | Deliberate time jump (HIJ-35). The H→I wipe carries both skies. |
| HIJ-21 | handed (F3) | Gaps in today's ruin (`ruin_inst`, `Stage.today_of`). |
| HIJ-23 | handed (F3) | Ruin edge erosion. |
| HIJ-28 | fixed now | New kit piece `medieval_cairo.street.ground` (CONFIG `street`: packed dry earth, `brown_mud_dry`), used by J under the street. |
| HIJ-29 | fixed (family) / verify | whois: the wall has its lime-mortar core behind the stones (`cairo_wall_core`), so nothing is see-through. 6074e3b dresses the stones around the hero. Stone jitter is 2 cm. |
| HIJ-30 | verify | The shadow comes from `cairo_wall_side`, off-screen right, under the morning sun. F8 fixed the J light card, which sat at the world origin, and calibrated sky fill. |
| HIJ-31 | verify | No object is in front of the lens in the J builds (`camera_inside` is clean). The 0.109 m depth minimum matched the misplaced light card F8 fixed. |
| HIJ-33 | handed (F2) | The hero tint is shared with the other wall blocks. |
| horizon C | fixed now | `camera.fit(..., horizon=2/3)` (new): the canal and its boats fill the lower two thirds, and the pyramid and quay still fit at every key. Tested. |
| horizon D | fixed now | `camera.on_horizon(keys, 2/3, move="eye")` (new): the eye rises to 2.2-2.9 m on the same aims (crane up), then `follow` keeps the block in its zone. |
| horizon I | fixed now | `hi_keys` 68 s/72 s: the aim is (0,-40,60) at 32 mm, and `on_horizon(2/3, move="eye")` keeps the camera high over the plateau. The horizon sits at 0.65-0.73 and the truncated top stays in frame. H is unchanged: the 64.6 s stop isolates it. Visitors are moved to the foot of the south face. |
| horizon A, H | not changed | Flagged in other builds only. A is the push-in on the mark and H is F9's approach. Set cfg `horizon` (thirds / centre / free / height) if the centred line is meant. |
| intent | new | cfg `horizon` per shot, stored by `shot.run`, checked by sceneqa: `horizon_centre` for thirds, `horizon_off` for a requested height. |
