# Pyramid reel: GPU edition

The same 9 shots and 62 s timing as v3 (`../out_build/pyramid_build_instagram_v3.mp4`), so the voice, music and
text layer still fit, rendered with Cycles on a GPU at full detail by `../blender/reel_gpu.py`:

- **Everyone moves** (`agents.py`): 216 motion-captured agents (CMU + Mixamo).
  - Walkers, jar carriers, talkers, sweepers, diggers, mallet workers, rowers, cheering crews, pushers, rope haulers.
  - Shown as instances, so crowds of hundreds stay cheap.
  - Pleated linen kilts skinned to the hips and legs; skin with subsurface scattering.
- **Landscape:** the plateau, a limestone escarpment and the Nile floodplain 30 m below, with the harbour, canal, fields and boats down on it.
  - 4k Poly Haven scans with true displacement on the terrain around the site.
  - A 1 m sand patch for the wet-sand close-up; dunes on the horizon.
- **Built world** (`world_hq.py`):
  - Boats: planked hulls, rails, steering and side oars with rowers, rigging, a deck cabin.
  - Workers' town: mud-brick and plastered houses with doors, lintels, roof beams and parapets; bakeries with ovens, bread moulds, jars and smoke.
- **No plain boxes left** (`detail_hq.py`):
  - Pyramids are built of individual cut blocks: ~40,000 per pyramid, as GPU instances.
    - Each block has chipped corners and edges, its own tone and its own patch of the stone scan.
    - Some carry red-ochre levelling lines and crew marks.
    - The top course of a pyramid under construction is half laid.
    - Shot I (today) uses eroded blocks with missing stones, and Khafre keeps its casing cap.
  - Ramp: tafla-surfaced fill between battered mud-brick walls, with timber sleepers, stairs and post rows (as at Hatnub).
  - Stone stockpiles on log rollers; sledges with rounded runners, lashings and the block roped down.
  - Work camps: reed sun shelters, water-jar stations, spoil and gypsum heaps, levers, rollers, mallets, dolerite pounders.
    The baskets, pots, bowls and logs are Poly Haven models (CC0).
  - Harbour quay: ashlar face, paving, stairs into the water, mooring posts.
  - Town: yards, roof stairs, roof clutter, long galleries, the Wall of the Crow.
  - Shot H, the finished monument:
    - casing with fine joints, the pavement and the enclosure wall
    - the mortuary temple: basalt court and granite pillars
    - the roofed causeway
    - the three queens' pyramids and the Eastern Cemetery mastabas (positions approximate)
- **Finish:**
  - Bevelled stone, scattered rubble and boulders.
  - Path-traced haze, river mist and sledge dust.
  - A light handheld camera on the ground shots; motion blur and depth of field.

Checked on a laptop CPU at preview size (build + one Cycles still per shot): A (hook) peaks at 8.7 GB of RAM,
G (summit) at 6.7 GB, D (wet sand) at 5.7 GB. `--jobs auto` stops adding parallel renders when RAM or VRAM run low.

## On the GPU machine (Lightning Studio)

Unpack the bundle in the Studio folder, so you get `/teamspace/studios/this_studio/reels/pyramid/...`. blender-worldkit
(branch `gpu-engine`) must be in `/teamspace/studios/this_studio/blender-worldkit`, with `scripts/gpu_cloud_setup.sh`
run once. Then, from this folder:

```bash
cd /teamspace/studios/this_studio/reels/pyramid/gpu
python3 /teamspace/studios/this_studio/blender-worldkit/scripts/job.py --plan       # what will run
python3 /teamspace/studios/this_studio/blender-worldkit/scripts/job.py --preview    # 1 still per second, 540x960
python3 /teamspace/studios/this_studio/blender-worldkit/scripts/job.py              # full render, 1080x1920
```

Frames land in `out/pyramid/<preview|final>/<shot>/frames/f_####.png`, with `JOB_REPORT.md` next to them.
For the highest quality, change `"final": "gpu_final"` to `"gpu_max"` in `job.json` (cleaner, slower).
Bring `out/pyramid/final/` back to the laptop: `post_build.py` adds the text layer, voice and music.
