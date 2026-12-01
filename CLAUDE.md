# Engineering Reels

Educational 3D videos for Instagram Reels (vertical 1080×1920, 30 fps, H.264), built from code.

## Rules
- **No AI-generated video or imagery.** Everything is rendered from code: exact geometry, simulation and rendering engines. Do not use the Meshy skills (`image-to-3d`, `multi-image-to-3d`) unless the user asks. A local TTS voice (Kokoro) was explicitly approved for voiceovers.
- **Keep this work out of `~/Documents/dc-stack`.** All Blender and reel files, skills and MCP config belong in this folder.
- Validate geometry and physics numerically first, then render preview stills, and only then start a long render. Check frames visually before reporting a video as done.
- Instagram safe zones: keep important text between y≈200 and y≈1600 in the 1080×1920 frame.

## Layout
- `wankel/`: Wankel engine. `geometry.js` holds the exact kinematics and `blender/wankel_geom.py` is a Python port of it; `check_port.mjs` keeps the two in sync.
  - Three.js version: `render.mjs` with `loop.js` / `explainer.js`.
  - Blender version: `blender/build_wankel.py`, `build_cinematic.py` and `composite.mjs`.
  - `node_modules` here is shared through a symlink by the other projects.
- `fermi/`: Fermi paradox reel. `blender/build_fermi.py` generates the procedural galaxy and runs the probe-spread simulation (Dijkstra over a kNN star graph).
  - `overlay.html` is the text layer and `composite.mjs` produces the MP4.
  - `voice/`: Kokoro TTS (`make_voice_kokoro.py`) and `mix_voice.py` (`--fx dry|cinematic|radio`, `--mux`).
  - `SCRIPT.md` holds the scenario, caption, pinned comment and fact sheet.
- `tools/`: portable Blender 4.5 LTS, a `piper-venv` (uv, Python 3.11) with Piper and Kokoro, voice models, and `blender_mcp_addon.py`.
- `.claude/skills/`: Blender skills from github.com/kevinbadi/blender-skills. They need Blender MCP and were written for landscape product shots, so adapt them to vertical Reels.
  - github.com/arjun988/blender-skills was tried on 2026-11-29 and removed: too generic and game-oriented. Its few useful points are now in `space-art-direction` §9.

## Pipeline notes
- Machine: laptop i5-1345U, Iris Xe, no NVIDIA GPU. Use Eevee (`BLENDER_EEVEE_NEXT`) headless on the Iris Xe. Cycles would run on the CPU only and be very slow.
- Text is an HTML layer rendered with puppeteer (transparent PNGs). Labels are placed from Blender's camera projection, exported to JSON, then composited by ffmpeg (`ffmpeg-static`).
- Colour: AgX "Punchy". Use emission-only materials for coloured "gas" or glow, so hues stay true.
- Blender MCP: the add-on auto-starts a socket server on localhost:9876 when Blender opens in GUI mode. Telemetry consent is off, and the MCP server runs with `DISABLE_TELEMETRY=true`.
