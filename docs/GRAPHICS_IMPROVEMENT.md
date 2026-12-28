# Reference-guided autonomous graphics improvement

GameGenesisOS adds a bounded **render → evaluate → propose → rerender → select** loop. The offline path renders actual 3D scene geometry in Blender Cycles rather than animating concept images or claiming that image statistics alone measure photorealism. The UE capture path selects among actual operator-captured engine configurations with measured frame-time and VRAM gates.

## Architecture

```mermaid
flowchart LR
  A[Trusted 3D scene and fixed camera frames] --> B[High-sample reference or aligned approved PNGs]
  A --> C[Baseline Cycles render]
  B --> D[Reference fidelity evaluator]
  C --> D
  D --> E[Bounded render-profile proposal]
  E --> F[Actual Cycles candidate render]
  F --> G[Compare aggregate fidelity and per-shot regressions]
  G -->|Accept best or reject| E
  G --> H[Auditable chosen profile and frames]
  H --> I[Human art-direction review]
  J[Native UE candidate shots + telemetry] --> K[Visual fidelity / p95-p99 / memory gates]
  K --> I
```

## Offline rendering (no paid API)

Install Blender 4.3+ with Cycles and `pip install -e '.[graphics]'`. Work only with trusted local Blender projects; linked textures, libraries and plug-ins must already be available. Automatic script execution is disabled on Blender launch, but this is not an operating-system sandbox for untrusted projects.

```bash
# Reproducible original lit PBR game-prop scene
blender -b --factory-startup --python-exit-code 1 \
  --python blender/build_graphics_demo.py -- output/graphics-demo.blend

genesis improve-graphics output/graphics-demo.blend output/graphics-experiment \
  --width 640 --height 360 --frames 1 --samples 8 --bounces 4 \
  --max-candidates 4 --budget-seconds 600 --candidate-timeout 180 --threads 4
```

The scene must have an active authored camera. The compiler uses the same scene, frame IDs, camera, materials, lights, color management, resolution and candidate RNG seed. It uses an independent seed for the 128-sample / 12-bounce reference; this is an approximate reference, not ground truth. It adjusts only Cycles sample count, denoising and global light-transport bounce limits, and chooses better settings for subsequent trials. A Blender build without OpenImageDenoise may reject denoise candidates; sample and bounce candidates remain available. The scene itself is never saved over. The chosen settings are written to `selected-profile.json` so an artist can apply the exact values to the original scene. No textures, character geometry, or game source are mutated or automatically regenerated.

### External art targets

```bash
genesis improve-graphics output/graphics-demo.blend output/target-experiment \
  --reference-dir /authorized/aligned-reference --frames 1 20 \
  --width 640 --height 360
```

The reference directory must contain `frame_000001.png`, `frame_000020.png`, etc., RGB/RGBA opaque PNGs with matching dimensions and same camera/composition, lighting and animation state. A generic concept painting or a different face can be an art-direction reference but is not suitable for pixel-aligned technical metrics. References are copied locally into the experiment as evidence and are neither uploaded nor sent to any model. Keep private assets and experiment outputs out of the public repository.

### Evaluation, stopping, evidence

- Error is a weighted normalized combination of RGB mean absolute error (55%), luminance MAE (20%), and luma spatial-gradient MAE (25%, divided by 2). Decreasing reference error is the objective; high-frequency differences capture both noise and missing detail, not a learned aesthetics or human-likeness score.
- An accepted candidate must reduce aggregate error by at least 0.0002 against the current best and regress no shot by more than 0.002 against current best **or baseline**. No change is accepted for identical scores. Dark and highlight clipping fractions are diagnostic.
- Up to 1–8 candidates, 1–4 unique frame IDs, maximum 1920x1080 pixels, sample/bounce caps and per-process and experiment render deadlines. Render times use the actual monotonic clock; they are not real-time FPS. Timeouts, missing/unreadable frames and invalid candidates are recorded and rejected. A failed baseline/reference or a changed source scene fails the entire experiment.
- The experiment directory must be new. `report.json` contains all attempted profiles, render durations, explicit decisions, per-frame metrics, frame SHA-256 values and source scene hash. `selected-profile.json` points to the winning actual capture directory. `baseline/` and all candidate renders remain available for comparison and rollback. The baseline is retained if no materially better candidate is found.
- Source scene hashes do not capture dependencies outside the blend file; keep dependencies stable and review their provenance. The optimizer does not change scene content and cannot create photorealistic characters or guarantee that the high-sample reference is aesthetically good.

## Native Unreal capture selection

The generated UE project exposes console-class rendering profiles and editor-built scenes. Measure candidate settings on a fixed build/hardware with identical cameras, scenes, screen output size and warm-up. Export matched PNGs to folders and measured telemetry CSVs as shown in [AAA pipeline](AAA_PIPELINE.md). The selector does **not** run Unreal Editor or silently apply new scalability settings; it automates the evidence comparison and selection step.

Create a manifest in your capture directory (all paths relative to manifest; sample names are illustrative):

```json
{
  "schema": "genesis.graphics.ue-captures.v1",
  "frames": [1, 2],
  "reference": "path_traced_reference",
  "hardware": "actual GPU and CPU",
  "build": "actual build commit",
  "profile": "performance60",
  "baseline": {
    "id": "baseline",
    "frames_dir": "base_frames",
    "telemetry": "base.csv"
  },
  "candidates": [
    {"id": "higher_lumen", "frames_dir": "higher_lumen_frames", "telemetry": "higher_lumen.csv"},
    {"id": "optimized_tsr", "frames_dir": "optimized_tsr_frames", "telemetry": "optimized_tsr.csv"}
  ]
}
```

```bash
genesis select-ue-graphics captures/experiment.json --output captures/selection.json
```

Every capture must have aligned images and at least 300 measured positive finite rows of `frame_ms,gpu_ms,game_ms,render_ms,vram_mib`. The existing `assess_performance` gate rejects over-budget p95, p99 or peak VRAM. The selector retains the best passing capture with meaningful visual gain and per-shot non-regression. If the baseline violates performance, a passing non-regressing candidate may replace it; if none qualifies, selection is null and the command exits 1. The capture configuration ID is returned without overwriting the UE project. Source/hardware/frame alignment provenance is the operator's responsibility; the tool hashes the supplied evidence, not the actual hardware.

## Validation and limitations

- Unit tests cover comparable frames, shot regression, exact matches, invalid images, timeout rejection, bounded profiles, baseline failure, source preservation, and measured performance rejection. Synthetic unit test fixtures are not performance evidence.
- Real local Blender 4.3.2 CPU smoke experiment: an explicitly low-sample baseline (2 samples) was improved to 32 samples at 320×180. Reference error fell from 0.062559 to 0.009569 (84.70% lower); two unsupported-denoiser candidates were rejected. This measures reference fidelity/noise, not a photorealism percentage. See [graphics validation](GRAPHICS_VALIDATION.json) for timings, decisions and hashes.

| Baseline (2 samples) | Selected (32 samples) | Reference (128 samples) |
| --- | --- | --- |
| ![Actual noisy baseline](graphics-demo/baseline.png) | ![Actual selected Cycles render](graphics-demo/selected.png) | ![Actual high-sample reference](graphics-demo/reference.png) |

These are actual engine renders of the original procedural demo scene, not AI-generated concept images.

- The offline loop can improve render fidelity to a reference, not create true photorealistic human assets, perform semantic material repair or prove PS5-level graphics. Visual verification with licensed assets and real hardware remains necessary. Native UE automated render/capture and deployment are not yet exercised. No console certification or independent GPU measurements are claimed.
