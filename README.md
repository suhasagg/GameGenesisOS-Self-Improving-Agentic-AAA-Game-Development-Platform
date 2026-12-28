# GameGenesisOS — Self-Improving Agentic AAA Game Development Platform

## Playable 3D game — download & run

**[Download RelicSignal.pck](demos/RelicSignal.pck)** and launch with Godot 4.8:

```bash
godot --main-pack demos/RelicSignal.pck
```

Or compile a new seeded original 3D adventure from a natural-language brief:

```bash
pip install -e .
genesis build-game examples/brief.json output/my-game --seed 42 --theme forest --playtest --improve
godot --path output/my-game
genesis pack-game output/my-game output/MyGame.pck
```

The verified native runtime includes procedural 3D world geometry, third-person camera and physical locomotion, NPC expression/dialogue, guardian pursuit/combat, objective gates, medkit/relic inventory, persistence, automated full-mission playtesting and bounded balance refinement. It supports five environment palettes and three difficulty modes. The PCK is game data requiring a compatible Godot engine; standalone desktop/web exports require matching templates.

- [Playable game guide](docs/PLAYABLE_GAME.md) · [PCK engine report](demos/playtest-pack-report.json) · [validation evidence](demos/validation.json)
- Unreal Editor level-generation and packaging handoff scripts are provided under `unreal/tools/` (Unreal unverified locally). The tested Godot runtime is a stylized playable vertical slice, not a console-quality photoreal game or arbitrary genre generator.

## Visual demo — Relic Signal

[Explore the 34-screen visual gallery](docs/visual-demo/README.md) — 30 original AI-generated character, expression, environment, gameplay and cinematic concepts, plus four actual Blender face-rig renders. Concept images specify the intended visual direction; they are not captured Unreal/PS5 gameplay.

[![Relic Signal cinematic visual target](docs/visual-demo/cinematics/25-aerial-establishing-shot.jpg)](docs/visual-demo/README.md)

An original, reviewable game-production platform with an agent workflow, performance-driven 3D facial motion, a reproducible character asset generator, an Unreal Engine runtime bridge, and optional paid cinematic generation. Designed for **console-quality targets**, not a claim of PS5 certification or a finished AAA game.

## What works now

- Nine deterministic production agents build a machine-readable vertical-slice design: gameplay, world topology, original characters, quests/dialogue, face rigs, cinematics, optimization budgets, playtest checks and bounded repair. Optional LangGraph orchestration and an optional OpenAI-compatible creative director add graph execution and model-generated creative notes; native execution has no model cost.
- Canonical 52-channel facial animation contract (ARKit-style curve names), independent asymmetric eye and mouth motion, calibration, time-domain smoothing, fast blink onset, tracking-loss decay, optional phoneme/viseme mapping and rig retargeting. A consenting performer's local webcam or video can drive curves through optional MediaPipe Face Landmarker; no camera frames leave the machine. Actual capture requires separately supplied model weights and a consenting performer.
- Reproducible original Blender character, skeletal hierarchy, shape keys on the face, skin/cloth/metal materials and GLB export. Preview art is procedural and stylized, with a subset of the full facial contract; replace with a licensed photoreal custom rig for the high-fidelity pipeline.
- Unreal C++ Blueprint-spawnable component parses timestamped facial clips and interpolates explicitly mapped skeletal morph targets. MetaHuman users can use Epic's native Animator/Live Link rather than assuming generic morph names match MetaHuman's control rig.
- Authenticated FastAPI planning/review API, durable SQLite manifests, transactional idempotency and graph-neighborhood retrieval for characters, locations and quests. Local MCP tools support planning and curve creation. Runway REST adapter submits approved offline cinematic requests; no generation is triggered by planning.
- Tests, Dockerfile, CI, architecture and engine integration guide.

## Original art direction

Inspired by a manually reviewed sample of the owner's private cinematic and athletic action visual references: warm/cool motivated lighting, expressive reactions, tactile armor and fabrics, and strong silhouettes. The public repository includes **no private Drive images, file IDs, celebrity likenesses, existing-game characters or copied assets**. Aster Vale and the other characters are original fictional concepts.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
genesis plan examples/brief.json output/manifest.json
genesis face-demo output/face.json
python -m unittest discover -s tests -v
# Blender 4.3+ produces a skinned preview mesh with real morph keys and optional expression animation.
blender -b --python blender/build_character.py -- output/hero.glb output/face.json
# Render face expressions from original 3D geometry:
blender -b output/hero.blend --python blender/render_preview.py -- output/renders
```
The generated `.blend`, `.glb` and `.json` are yours to inspect and modify. For a prebuilt, original character preview, download [AsterVale-preview.zip](assets/AsterVale-preview.zip) (animated GLB and rig metrics). The demo uses synthetic curves; it is not recorded human facial performance. The production character can consume the same schema after retargeting.

## Real facial performance (webcam or recorded footage)

```bash
pip install -e '.[capture]'
# Download the official Face Landmarker model (`face_landmarker.task`) via MediaPipe documentation.
# Use only a local clip shot with the performer's express consent.
genesis capture private-media/actor.mov /path/to/face_landmarker.task output/actor-face.json --consent --seconds 30
# Capture from webcam device 0:
genesis capture 0 /path/to/face_landmarker.task output/live-face.json --camera --consent --seconds 15
genesis validate-face output/actor-face.json
```
Webcam capture is an offline recording workflow that exports the track after capture, not a live streaming connector. Unreal plays the timestamped track; for true realtime capture on MetaHuman use Epic's native Live Link. Single photographs are art references, not ground truth for temporal expression or real-life emotional state.

### Face pipeline

```text
Consenting performer/video -> face landmark model -> 52-channel canonical frames
    -> optional neutral calibration -> transient-preserving EMA -> tracking-loss decay
    -> target rig mapping -> Unreal component / Blender shape keys -> timed 3D deformation
NPC dialogue -> authored emotion + aligned phonemes -> canonical frames (synthetic fallback)
```

When no human performance is available, synthetic emotion/viseme clips can animate characters; they are explicitly labeled and do not masquerade as facial capture. The viseme mapper accepts aligned phonemes from a speech aligner, and does not itself recognize speech.

## Agentic production workflow

```mermaid
flowchart TD
  B[Game brief] --> D[Game Designer]
  D --> W[World Builder]
  W --> C[Character Director]
  C --> N[Narrative Agent]
  N --> F[Face Director]
  F --> S[Cinematic Director]
  S --> G[Graphics Agent]
  G --> T[Manifest Playtest]
  T --> I[Bounded Improvement]
  I -->|repair and recheck| T
  I -->|passes| H[Human review]
  I -->|exhausted| X[Quality gate failure]
  H --> U[Engine / asset artist handoff]
```

```bash
pip install -e '.[agent]'
genesis plan examples/brief.json output/graph.json --engine langgraph
# Explicit optional LLM creative enrichment; set endpoint/model/key in your local environment.
export GENESIS_LLM_BASE_URL=https://your-provider.example/v1
export GENESIS_LLM_MODEL=your-model
export GENESIS_LLM_KEY=your-secret
genesis plan examples/brief.json output/ai-manifest.json --llm
```
Model output is schema-validated and cannot execute shell commands, mutate source or spend generation credits. Creative output needs human review. Graph retrieval is a concrete SQLite adjacency store, not a vector-embedding GraphRAG product. Automated repair checks broken structural relationships; it does not evaluate photorealism or autonomously modify its own source.

## API & operational setup

```bash
export GENESIS_API_TOKEN=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
export GENESIS_DB=output/genesis.sqlite
uvicorn gamegenesis.api:app --host 127.0.0.1 --port 8000
curl -H "Authorization: Bearer $GENESIS_API_TOKEN" -H 'Content-Type: application/json' \
  -d @examples/brief.json http://127.0.0.1:8000/v1/productions
```

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | liveness |
| `POST /v1/productions` | create idempotent plan |
| `GET /v1/productions/{id}` | retrieve manifest |
| `POST /v1/productions/{id}/review` | record explicit review |
| `GET /v1/productions/{id}/memory/{node}` | linked narrative context |
| `POST /v1/face/expression` | generate one canonical NPC expression frame |

`docker build -t gamegenesis .` then `docker run --rm -p 127.0.0.1:8000:8000 -e GENESIS_API_TOKEN -v genesis-data:/app/output gamegenesis`. For internet-facing or multi-tenant production deploy behind TLS, per-user identity, authorization, request-size/rate limits, managed storage, backups and proper secrets management. The included single-workspace API is not a multi-tenant cloud service.

Local MCP: `pip install -e '.[mcp]' && python -m gamegenesis.mcp_server`. This exposes three bounded tool methods on stdio; there is no A2A service, hosted vector database or distributed cluster in this version.

## Runway 3D asset and cinematic integration

Runway also supports genuine GLB mesh generation. The optional adapter supports Trellis 2, Tripo H3.1/H3.5 and Hunyuan 3D 3.1 Pro, with model-specific single/multi-view reference validation and explicit spend approval. It never submits private Drive images automatically. Use original, licensed reference art only.

```bash
# Set RUNWAYML_API_SECRET in your local environment before approving paid tasks.
genesis runway-mesh tripo3d_h3_5 --prompt 'Original fictional expedition scout, neutral A-pose, realistic proportions, charcoal technical outfit, detailed fabric and ceramic armor' --approve-paid
# Or pass a JSON array of approved hosted views: [{"uri":"https://your-authorized-host/...","type":"front"}]
genesis runway-mesh tripo3d_h3_5 --views examples/your-authorized-views.json --approve-paid
genesis runway-wait TASK_ID
```
Generated meshes are not necessarily skinned, expression-ready or game optimized: rigging, FACS morph authoring/retargeting, texture/LOD work and human review are required. See [official mesh inputs](https://docs.dev.runwayml.com/assets/inputs/#3d-mesh-inputs).

`gamegenesis.runway.Runway` accepts an explicitly approved image-to-video request using the current model, ratio, duration and a licensed HTTPS reference. `submit()` returns a task ID. `wait()` polls by ID and returns provider output URLs; archive valid outputs before expiration. POST generation is never blindly retried because it can incur charges. Set `RUNWAYML_API_SECRET` locally; never put keys in Git. No live paid task was invoked in local testing.

## UE5 AAA-target production upgrade

The new [UE5 high-fidelity production pipeline](docs/AAA_PIPELINE.md) builds a native C++ project from the playable manifest and an explicitly approved asset catalog. It includes a procedural Blender library of 11 embedded-PBR environment GLBs, hash-pinned staging, GLB structural/rig checks, UE editor asset import and Nanite enablement, Lumen/VSM/TSR profiles, gameplay source, Sequencer cameras, and a Movie Render Queue job. Hardware evidence gates assess measured frame-time percentiles and memory rather than assuming performance.

```bash
genesis build-game examples/brief.json output/aaa-game --playtest
blender -b --python blender/build_aaa_environment.py -- output/aaa-assets 512
genesis build-aaa output/aaa-game/game.json output/RelicSignalAAA --catalog output/aaa-assets/catalog.json --profile performance60 --face-plugin unreal/Plugins/GenesisFace
```

Use `--strict` with all authorized environment and fully rigged character inputs. Native MetaHuman/Blueprint references require installed, assembled content; they are not bundled. See the [documented local validation](docs/AAA_VALIDATION.json) and the engineering guide for UE import, PIE, cinematics and hardware tests. No photorealistic human asset, Unreal build, measured GPU performance or PS5 certification is claimed. The Godot demo is still the verified playable runtime.

## Autonomous graphics improvement

The [reference-guided graphics optimizer](docs/GRAPHICS_IMPROVEMENT.md) closes the feedback loop for actual offline Cycles renders. It renders a baseline and bounded candidates, evaluates RGB/luminance/detail fidelity against aligned reference frames, rejects regressions/timeouts, and emits the best measured profile with hashed image evidence. There is also an Unreal capture selector that combines aligned frame comparisons with real hardware timing and VRAM budget gates.

```bash
pip install -e '.[graphics]'
blender -b --factory-startup --python-exit-code 1 --python blender/build_graphics_demo.py -- output/graphics-demo.blend
genesis improve-graphics output/graphics-demo.blend output/graphics-experiment --width 640 --height 360
# With actual native UE captures and telemetry:
genesis select-ue-graphics captures/experiment.json --output captures/selection.json
```

This self-improves technical render fidelity through denoising, sample count and light-transport parameters, rather than claiming a learned photorealism score, generating new character geometry, or modifying engine source. Native UE capture is operator-driven; automated UE rendering and genuine photorealistic asset quality remain separate validation tasks.

## Unreal Engine / high-fidelity path

See the [new AAA pipeline](docs/AAA_PIPELINE.md) and [original engine integration guide](docs/UNREAL.md). Import a properly licensed full-body character with a visually validated facial rig, PBR textures, wrinkle maps, eye occlusion, hair and skeletal LODs. Add the `GenesisFace` plugin for generic custom rigs, or use MetaHuman Animator/Live Link for native MetaHuman control rigs. Run Unreal Insights on actual target hardware before claiming a performance target. PS5 SDKs and official console deployment are not included.

## Validation & scope

The local Python tests cover native agent execution, repair, SQLite, API authorization, facial filtering/retargeting, consent and mocked external adapters. CI includes the optional LangGraph branch. Blender is exercised locally to generate the original preview. MediaPipe capture requires its optional packages and model, paid Runway and LLM calls require credentials, and Unreal plugin build/hardware verification must run on a machine with the engine. This is a production-oriented foundation; verified high-end photoreal assets, compiled and tested Unreal gameplay, production body deformation, distributed orchestration, live service deployment and hardware-qualified certification are not supplied by this repository. Native UE5 project source, import automation and rendering configuration are supplied by the AAA pipeline. The Godot vertical slice and runtime pack are verified through actual headless physics playtests. Standalone platform builds and graphical quality still require human verification.

## Primary docs
- [MetaHuman Animator, real-time animation](https://dev.epicgames.com/documentation/metahuman/realtime-animation-for-metahumans-in-unreal-engine)
- [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python)
- [Runway API](https://docs.dev.runwayml.com/)
- [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
