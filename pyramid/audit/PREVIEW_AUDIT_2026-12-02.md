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
