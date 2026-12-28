# UE5 high-fidelity production pipeline

The new **GenesisAAA** project compiler moves the generated game data into a native UE 5.6 C++ project. It targets desktop hardware with console-class rendering techniques, not a PS5 SKU or certified result. The existing Godot runtime remains the engine-tested vertical slice. Native UE execution, visual photorealism and measured target hardware performance are separate gates.

## Architecture

```mermaid
flowchart LR
  A[Playable game manifest] --> B[Layout and graphics planner]
  C[Original Blender assets] --> D[Licensed asset catalog]
  E[Approved external GLB or assembled native character] --> D
  D --> F[SHA / GLB / PBR / rig audit]
  B --> G[Atomic UE5 project compiler]
  F --> G
  G --> H[UE editor import and mesh Nanite settings]
  H --> I[Level + camera + native C++ adventure]
  I --> J[Sequencer and Movie Render Queue]
  I --> K[Target desktop playtest + Unreal Insights]
  K --> L[Measured budget gate and next iteration recommendations]
```

### 1. Produce an original environment library

```bash
pip install -e .
genesis build-game examples/brief.json output/aaa-game --seed 42 --playtest
blender -b --python blender/build_aaa_environment.py -- output/aaa-assets 512
genesis inspect-aaa-asset output/aaa-assets/rock.glb
genesis build-aaa output/aaa-game/game.json output/RelicSignalAAA \
  --catalog output/aaa-assets/catalog.json --profile performance60 \
  --face-plugin unreal/Plugins/GenesisFace
```

The Blender script physically creates eleven original GLBs (ground, road, crate, barrel, pillar, lamp, tree, ruin, rock, drone, relic). Each exports a beveled or sculpted procedural mesh and embedded base-color, normal and metallic/roughness maps, with a hash-pinned catalog. Texture size is configurable (256–2048). These are procedural starting assets, not scans or a claim of photorealism. The stage directory contains only approved asset sources and the generated native project. A fresh destination is required. A missing hero/guide uses a clearly identified geometric preview when strict mode is off.

### 2. Character and asset acquisition

Use assets you created or have permission to use. The existing explicit-approval Runway mesh adapter can produce candidate GLB geometry; it does not guarantee skinning, FACS blend shapes, animation, or realism. An assembled original MetaHuman, or a licensed custom skeletal character, can be migrated into the generated UE project before running the editor script. MetaHuman requires Epic's own installed tools and appropriate asset licensing, and may require enabling project-specific plugins and restarting the editor.

Append entries to the generated catalog. Native paths are *local UE content references*, not URLs or downloaded files:

```json
{"role":"hero","kind":"native","asset":"/Game/Characters/BP_Aster.BP_Aster","rig":"metahuman","approved":true,"license":"Operator records actual asset rights here"}
```

For an authorized custom self-contained GLB, use `"kind":"glb"`, `"path":"aster.glb"` relative to the catalog and `"sha256":"<actual SHA-256>"`. The compiler checks embedded textures, triangle counts, PBR slots, skeletal data and the full canonical 52 named morph channels as metadata proxies. It does not decode/validate all binary accessors, assess facial deformation, or certify PBR quality. Native assets are only resolved and type-checked in the editor. Once both characters and all required static roles are supplied, add `--strict` to reject missing/preview-only GLB inputs and source triangle overages. Native character visual/rig acceptance remains manual; this is not a release-certification flag.

For a native **SkeletalMesh**, optional catalog `animation` (AnimSequence) or `anim_class` (compatible animation Blueprint path) configures locomotion/body animation; an assembled Blueprint must already carry its proper animation components. An optional guide `facial_animation` is an authored compatible skeletal AnimSequence used for the guide cinematic, not auto-solved from images. The runtime's generic facial expressions only touch explicitly canonical morph rigs. For full performance clip playback use the copied GenesisFace component with explicit mapping. MetaHuman facial capture/control rigs use Epic's native Animator/Live Link, not guessed morph names. Consent is mandatory for performer recordings. Skin/hair/eyes, deformation and LOD quality must be artist-reviewed; static assets may be replaced with high-resolution licensed assets.

### 3. Native UE5 level build

1. Install UE 5.6, the C++ toolchain and enabled editor plugins. Open `output/RelicSignalAAA/GenesisAAA.uproject`, compile its source, and migrate any catalog-referenced native content. The map initially does not exist.
2. In the editor Python console run:
   ```python
   import runpy, unreal
   from pathlib import Path
   root = Path(unreal.Paths.project_dir())
   runpy.run_path(str(root/"Content/Python/build_level.py"), run_name="__main__")
   ```
3. The script verifies staged hashes again, imports GLBs into a fresh content subtree, enables Nanite on imported static meshes, reads Nanite settings for native assets without mutating shared packages, fits mesh bounds to the validated layout, preserves separate collider envelopes, places characters, guardians, objectives, gate, atmospheric lighting and post-processing, and saves the map and `Saved/GenesisEditorReport.json`. A failed import may leave partially created content; use a new generated project rather than overwriting it.
4. Play In Editor using WASD/mouse (E interact, F attack, H heal, space jump). The C++ source implements a basic third-person capsule player, camera, objective progression, gate, guide response, guardian chase, health/medkit, combat and extraction HUD. It is a **source implementation**, not a verified UE binary. It does not yet implement Godot-identical save/load, advanced navmesh AI, locomotion state machines for arbitrary imported skeletons, or gamepad support. The colliders and blueprint-specific character integration require PIE verification.

Lumen GI and reflections, software distance fields, Virtual Shadow Maps, Nanite project configuration, TSR and Windows DX12/SM6 are set in the generated INI. Runtime profiles are starting values and may be overridden by engine/device settings. Nanite applies to appropriate **static** assets only; skeletal LODs/grooms still need authoring. This edition does not silently alter imported shared native assets.

### 4. Cinematic sequence and render

Run `Content/Python/cinematics.py` in the editor using the same runpy pattern. It builds an original 15-second three-shot sequence with keyframed camera movement and a guide close-up. Optional authored skeletal guide animation is placed on the dialogue shot. In an empty Movie Render Queue run `Content/Python/queue_render.py`. It creates a 1920x1080 PNG sequence job with temporal sampling. Press Render (Local) or set `GENESIS_RENDER_APPROVED=1` before using the script on an empty queue to explicitly start rendering. It will not delete other user jobs. Rendered MP4 can be encoded with FFmpeg after reviewing the frames. This is a cinematic sequence, not a gameplay recording.

### 5. Optimization and evidence

| Profile | Target | GPU p95 | CPU p95 per game/render thread | VRAM ceiling | Internal resolution hint |
|---|---:|---:|---:|---:|---:|
| performance60 | 60 fps | 14 ms | 14 ms | 6144 MiB | 77% |
| quality30 | 30 fps | 29 ms | 29 ms | 8192 MiB | 100% |
| cinematic | 30 fps planning only | 32 ms | 32 ms | 12288 MiB | 100% |

Use Unreal Insights/CSV profiling and platform memory tooling against a **packaged** build, warm shaders before recording and exercise all areas. Export at least 300 measured frame samples with positive finite numeric columns:

```csv
frame_ms,gpu_ms,game_ms,render_ms,vram_mib
```

The input normalization/export from Unreal is the operator's responsibility (do not use made-up data as evidence).

```bash
genesis profile-aaa captures/measured.csv --profile performance60 \
   --hardware 'Actual desktop GPU/CPU' --build 'actual build SHA'
```

The evaluator computes nearest-rank p95 and p99, peak VRAM, checks budgets and exits nonzero if they fail. It outputs targeted adjustment recommendations; rebuild with a selected new profile and measure again. It does not automatically mutate source or invent timing samples. The CSV hash is recorded, but independent provenance and visual review are necessary. No official PS5 SDK, performance measurement or console certification is supplied.

### 6. Autonomous graphics candidate selection

Use the [graphics improvement pipeline](GRAPHICS_IMPROVEMENT.md) for an actual bounded offline Cycles render-and-evaluate loop. For native Unreal builds, the capture selector compares same-shot PNGs and measured CSVs, rejects performance budget violations, and returns the strongest non-regressing candidate ID; it does not invent render data or run Unreal automatically.

### Local verification and remaining requirements

- The original Blender generator has been executed locally, with all eleven GLBs passing the bounded PBR and embedded asset metadata audit. The UE compiler staged a real project from those GLBs. See [local verification](AAA_VALIDATION.json).
- Python tests exercise the compiler, file staging, missing asset/consent gates, invalid asset metadata, full/partial canonical curve metadata, native asset unresolved status, budgets and evidence. The Godot tests remain unchanged.
- Unreal Editor/UBT are not installed in the development workspace. UE scripts have been checked for Python syntax and documented API signatures, but C++ compilation, native import, playable runtime, MRQ output and Nanite/Lumen visuals must be validated with UE 5.6. Neither actual PS5-quality graphics nor high-fidelity human asset generation is established by these source changes.

Epic API references: [Nanite mesh subsystem](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/StaticMeshEditorSubsystem?application_version=5.6), [Lumen](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine), [MovieSceneSequence](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MovieSceneSequence?application_version=5.6), [Movie Render Queue](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MoviePipelineQueueSubsystem).
