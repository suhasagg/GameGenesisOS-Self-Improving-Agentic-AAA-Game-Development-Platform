# Relic Signal — playable 3D game generation

GameGenesisOS now has a tested end-to-end **template-based, playable 3D adventure generator**. It compiles a natural-language brief into a seeded, data-driven Godot 4 project with five objectives, an original expedition world, procedural geometry and NPCs. This does not generate arbitrary game genres, photorealistic meshes or a finished console AAA game.

## Run the committed game pack

Install Godot **4.8** (the tested version), download [`demos/RelicSignal.pck`](../demos/RelicSignal.pck), and run:

```bash
godot --main-pack demos/RelicSignal.pck
```

A PCK is a packaged game data archive, not a standalone platform executable; it requires a compatible Godot runtime. You can also launch the engine project directly:

```bash
godot --path gamegenesis/runtime/godot
```

## Create a new playable game

```bash
pip install -e .
genesis build-game examples/brief.json output/my-game --seed 42 --difficulty normal --theme auto --playtest --improve
godot --path output/my-game
```

Change title, premise and genre in `examples/brief.json`, choose a seed and one of the supported themes (`industrial`, `forest`, `coastal`, `desert`, `snow`), or let the compiler choose from premise keywords. The current vertical slice uses the same authored adventure loop; it is not an arbitrary mechanics synthesis system. Difficulty changes number of guardians, health and damage. `build-game` never overwrites a nonempty target directory. The emitted `game.json` is reproducible, and `build-report.json` contains the reviewable plan, seed, layout checks and agent trace.

## Gameplay

| Control | Action |
| --- | --- |
| WASD / arrow keys | Move |
| Q / C or right-mouse drag | Orbit camera |
| Space | Jump |
| E | Interact / advance the guide dialogue |
| F | Short-range attack |
| H | Use medkit |
| F5 / F9 | Save / load |
| R | Restart expedition |

1. Approach the abandoned beacon and interact.
2. Travel to the field guide and advance the dialogue using E; NPC emotion curves are eased and rendered by the face proxy or imported rig.
3. Cross the now-unlocked physical gate, defeat the patrolling/chasing guardians, and manage health.
4. Collect the relic after guardians are disabled.
5. Return to the expedition hub, interact at the extract marker, and complete the mission.

The native runtime uses `CharacterBody3D`, capsule and static collisions, gravity/jump, third-person orbit/raycast camera, enemy pursuit and cooldowns, health/medkit inventory, objective gating, versioned save data and reset/restore. The world's seeded scenery includes industrial structures, ruins, rocks, trees, lamps, markers, atmospheric lighting, fog and theme palettes. Inventory is intentionally minimal (one medkit and quest relic), not a commercial RPG inventory or arbitrary combat engine.

## Real facial-performance and 3D asset import

```bash
# Inspect a locally licensed, self-contained GLB; metrics are not graphics verification.
genesis inspect-glb /path/to/character.glb
# Capture consenting performer on your local machine using prior Face Landmarker pipeline.
genesis capture /path/to/actor.mov /path/to/face_landmarker.task output/actor.json --consent
# Import the rig and track into the generated game (consent required for captured performance).
genesis build-game examples/brief.json output/rig-game --character-glb /path/to/character.glb --face-track output/actor.json --face-consent --playtest
```

The runtime imports the optional GLB as the guide NPC and drives existing morph targets from the canonical blendshape names. It interpolates authored/captured frames during dialogue and falls back to the built-in 3D facial proxy when no external model is supplied. FACS curves are scaled and smoothed in real time. A static Runway mesh is not automatically a skinned or facial-expression-ready character: supply a proper skeletal rig and corrective shape targets. An imported rig without morph targets cannot pass the optional face-rig integration check. The test used the repository's original partial GLB and synthetic facial track (not real human footage). Actual human capture remains an opt-in, locally installed MediaPipe workflow. Face tracks are not uploaded automatically; no actor audio/video is copied as part of a build.

## Agentic validation and improvement

```mermaid
flowchart LR
    A[Brief] --> B[Production agents]
    B --> C[Seeded level + gameplay compiler]
    C --> D[Grid clearance and objective audit]
    D --> E[Godot physics runtime]
    E --> F[Bot plays complete mission]
    F -->|passes| G[Review and package]
    F -->|balance/reachability fails| H[Bounded data repair]
    H --> E
```

The runtime bot physically moves through the level using the same collision, dialogue, attack, quest and save/load handlers as a human. It checks that the clearance gate blocks then unlocks, completes dialogue and combat, recovers the relic, reaches extraction, and round-trips the save. When a valid but unbalanced scenario fails, the opt-in improvement loop changes only bounded enemy stats / scenery in `game.json`, evaluates again and stops after at most two revisions. It does not alter source code, execute model-supplied code or pretend to evaluate console-grade render quality. Deliberate stress testing confirmed a failed initial scenario, failed first repair and successful second repair.

```bash
genesis playtest-game output/my-game --improve
genesis pack-game output/my-game output/MyGame.pck
godot --main-pack output/MyGame.pck
```

For a standalone desktop or web build install Godot's matching export templates:

```bash
genesis export-game output/my-game output/MyGame.x86_64 --preset Linux
genesis export-game output/my-game output/MyGame.exe --preset Windows
genesis export-game output/my-game output/web/index.html --preset Web
```

Native PCK export and headless execution are verified. Standalone executable and web exports require matching templates which were unavailable in the development environment; graphical display, web browser controls and platform compatibility require manual QA. No PS5 SDK or commercial console certification is included.

## Service integration

`POST /v1/playable-manifest` (same bearer token as production API) returns the compiled config and report; no arbitrary server-side path writing. `playable_manifest` is also exposed as an optional local MCP tool. Build, engine test, pack and export operate locally under explicit CLI commands.

## Unreal Engine handoff

`unreal/tools/generate_level.py` generates an original graybox UE map from the exact playable manifest using the editor Python API, with geometry, collision, zone/quest marker tags, gate, enemy markers, PlayerStart and light. An optional authorized local GLB is imported into a fresh content directory. Existing UE assets/levels are never replaced. Unreal remains a separate high-fidelity implementation target: map generation and packaging scripts are source-only, not locally executed or compiled. See [`UNREAL.md`](UNREAL.md).

## Evidence

- [`demos/playtest-pack-report.json`](../demos/playtest-pack-report.json) is actual output from the committed PCK.
- [`demos/validation.json`](../demos/validation.json) summarizes baseline, challenge, imported morph rig and bounded balance-repair runs.
- `tests/test_gamebuild.py` exercises compilation, seed reproducibility, five themes, collision audits, no-overwrite behavior, asset import and consent validation, physics game completion, pack creation and actual bounded improvement.
- [Visual demo gallery](visual-demo/README.md) remains concept art (30 views) plus four actual Blender rig renders. It is not evidence of the Godot game's visual quality.
