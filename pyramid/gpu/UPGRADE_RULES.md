# Rules for the pyramid GPU upgrade (shared by everyone working on it)

## Context
- Vertical 9:16 educational reel about building the Great Pyramid, ~72 s, story "follow one block" (pyramid/SCENARIO_gpu.md).
- Built headless in Blender 4.5.17, rendered with Cycles on a remote GPU (Lightning AI, L4 24 GB or T4 16 GB) that the user runs. We write code; the user runs the GPU preview and sends frames back.
- Engine (generic, reusable for any future video): `~/Documents/blender-worldkit-gpu` (branch `gpu-engine`), package `worldkit/`. Docs: `docs/modules.md`, `docs/gpu.md`, `docs/pitfalls.md`.
- Reel: `~/Documents/engineering-reels/pyramid/blender/`. `reel_gpu.py` is the shot entry point (`build(quality, ["--seg", X])`); it uses `build_reel_v2.py` (shots), `world_hq.py` (boats, town), `detail_hq.py` (blocks, camps, monuments), `agents.py` (animated people).
- Shots (new story): A hook (hauling the hero block, golden hour), Q Tura quarry (dawn, east bank, terraced pit, masons), B Nile (Merer's boat, morning), C harbour drone (noon), D wet sand (noon, close), E pull back to hundreds of sledges, F timelapse (animated sun), G summit cheer (golden hour looking east), H white pyramid (noon aerial), I today (sunrise ruin).

## Split
- Generic code goes in the engine, with no pyramid names. Pyramid-specific glue goes in one new file in `pyramid/blender/` exposing an `install(seg)`-style function that the shot build calls.
- Only edit the files your task owns. `reel_gpu.py`, `build_reel_v2.py`, `detail_hq.py`, `job.json` and `make_bundle.sh` are owned by the lead: describe the lines to add there instead of editing them.

## Verification
- **Never render locally** (no Cycles, no Eevee, no `render.render`, no viewport captures). The user denies local renders; the GPU preview is the visual check.
- Verify with headless scene builds and numbers: object and vertex counts, bounds, node-tree validity, depsgraph evaluation, frame-change timing, memory.
- Every Blender run goes through the slot script (at most two at once, each capped). Never run Blender any other way:
  ```
  ~/Documents/blender-worldkit-gpu/scripts/blender_slot.sh ~/Documents/engineering-reels/tools/blender-4.5.17-linux-x64/blender -b --python-exit-code 1 --python <script> -- <args> > <log> 2>&1
  # two machine-wide slots (user-approved 2026-12-01), 7 GB cap each; pass env with `env VAR=1 <blender ...>` inside, e.g. blender_slot.sh env WORLDKIT_ALLOW_CPU=1 <blender> ...
  ```
- A full shot build, from `~/Documents/engineering-reels/pyramid/gpu`, takes minutes and ~8 GB, so prefer small test scripts:
  ```
  ... --python ~/Documents/blender-worldkit-gpu/worldkit/render.py -- build ../blender/reel_gpu.py <outdir> gpu_preview --seg A
  ```
- Logs and test outputs go in `/tmp/claude-1000/-home-hkerroum-Documents-dc-stack/2385b90c-3ae7-4214-a233-eb2bf3eb2f2d/scratchpad/<your-topic>/`.

## Constraints
- **GPU budget:** a 1080x1920 final frame must stay ≲ 20 s on an L4 and fit in ~14 GB of VRAM. Avoid per-frame CPU work: no unbaked simulations evaluated at render time, and no modifiers that re-tessellate every frame on big meshes. The GPU sat idle 70–90 % before `worldkit.gpu.freeze_for_gpu`.
- **No git commits or pushes** (the lead commits). Never read or copy secrets in `~/.config/worldkit`.
- **Assets:**
  - Public domain / CC0 only: Poly Haven, CMU motion capture, procedural. No CC BY (no credit line for now).
  - No AI-generated images.
  - New downloads go under the engine's data dir or `pyramid/assets/`, never in git.
- **Historical accuracy:** Old Kingdom Egypt c. 2560 BCE.
  - No camels, horses, wheels in use, iron, or modern objects.
  - Workers wear linen kilts; heads shaved, cropped hair, or a simple linen headcloth.
- **Lighting:** outdoor shots must not black out. A whole-world volume fog darkens everything: use bounded volumes or compositor depth effects (see `.claude/skills/space-art-direction/SKILL.md` §9).

## Report back
- files added or changed
- the exact API to call, and where in the shot build (before or after terrain / `lower_valley`)
- what you verified and how (numbers)
- what only the GPU preview can confirm
- GPU time and memory risks
