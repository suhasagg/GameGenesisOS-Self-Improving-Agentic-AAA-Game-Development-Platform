# Engine integration and facial realism

**New:** [UE5 high-fidelity production pipeline](AAA_PIPELINE.md) includes a generated native C++ project, imported assets, graphics configuration, cinematics and a gameplay prototype. The graybox handoff described below remains available. The new native code still requires an Unreal build and PIE validation.

1. Create an Unreal Engine 5.6+ C++ third-person project. Copy `unreal/Plugins/GenesisFace` into the project's `Plugins` folder. Regenerate project files, compile and enable Genesis Face. The provided plugin is source-only; Unreal was unavailable for compilation in the development environment.
2. For the original procedural preview, build the GLB via Blender and import with the engine's skeletal mesh / morph target import options as available for the glTF importer. A production custom character should have morph targets intentionally sculpted for the 52 canonical names listed in `gamegenesis/face.py`. Validate all mappings visually. Preview meshes have a partial face rig and rigid segment skin weights for demonstration only.
3. Add `GenesisFaceComponent` to an NPC Actor Blueprint; set `FaceMesh` to the relevant skeletal component. Map canonical channel names to the actual morph targets in `ChannelMap`. For multiple meshes create one component per mesh if necessary. Do not use arbitrary direct names for a MetaHuman's proprietary rig.
4. Open a generated `genesis.face.v1` JSON track, pass its string to `LoadTrackJson`, then `PlayTrack` (check the bool first). The track is interpolated per tick, including asymmetric curves. `StopTrack` resets all mapped morphs. For NPC reactive expression, call `SetExpression` with a complete weight map from the service at a behavior transition. Unmapped channels remain ignored. This is local playback, not a streaming network transport.
5. MetaHuman: use the native MetaHuman Live Link plugin. Connect a mono camera or audio source through Live Link, assign the subject to the assembled character, and validate solved animation. For post-production use MetaHuman Animator from authorized footage. Keep any bridge from canonical ARKit-style weights to a MetaHuman Control Rig person/asset-specific; this repo does not ship that proprietary rig or mapping.
6. Character assets: design high-poly neutral sculpt and FACS-based corrective shapes, retopology, skin/hair/eye shaders, texture atlases/LODs, wrinkles, dental geometry, tongue and wetness, cloth and skeletal deformation. Aim at realistic eye contact, blink timing, bilateral asymmetry and coherent jaw/cheek contributions, not exaggerated expressions.
7. Gameplay: use the manifest `world.zones`, `quests`, and `characters` as authoring inputs. Connect to a project-specific locomotion, camera, dialogue, quest state and level streaming system. The code does not create a finished Unreal level or bespoke gameplay Blueprint automatically.
8. Profiling: target a 16.67 ms total frame budget for 60 fps, and measure GPU render, CPU game/animation threads, hitches, streaming and memory. Use a separate 30 fps profile where needed. Budget examples are planning gates; neither the generated preview nor the plugin establishes console certification.

## Release acceptance checklist
- Human-approved design, original character asset and performer rights.
- 52 mapped curves on target rig, calibrated per performer, no inverted left/right or duplicate targets.
- Visual closeup tests across emotion presets and captured dialogue, lips/teeth intersection, blink and tracking-loss cases.
- Native Unreal compile and automated engine tests, packaged desktop playtest, target hardware frame-time/memory evidence.
- Privacy controls for performer footage and retention, service identity and audit logging, asset license manifest, crash monitoring.

## Generated level and packaging workflow

Generate a Godot-tested `game.json` using `genesis build-game`. In an Unreal Editor project with Python Editor Script Plugin enabled, supply the absolute source and a **fresh** destination map path, then run `unreal/tools/generate_level.py` via the editor's Python console or `-ExecutePythonScript` option. Example Python console commands (substitute your actual paths):

```python
import os, runpy
os.environ['GENESIS_GAME_JSON'] = '/absolute/path/output/my-game/game.json'
os.environ['GENESIS_LEVEL_PATH'] = '/Game/Genesis/RelicSignalGenerated'
# Optional: a local, authorized GLB and an installed UE glTF/Interchange importer.
# os.environ['GENESIS_CHARACTER_GLB'] = '/absolute/path/character.glb'
runpy.run_path('/absolute/path/unreal/tools/generate_level.py', run_name='__main__')
```

The script builds the graybox, PlayerStart, light and explicit actor tags (`GenesisObjective`, `GenesisEnemy`, `GenesisGate`) for Blueprint binding. It does **not** port the Godot gameplay logic to Blueprints, synthesize high-fidelity assets, or set a project's custom GameMode. Attach your UE game-specific Blueprints or C++ gameplay system. The optional `unreal/tools/package_unreal.py` invokes a local RunUAT BuildCookRun for an already configured Unreal game project, with explicit platform and fresh archive directory; UE compile and export were not available here.

Primary editor API references: [LevelEditorSubsystem](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/LevelEditorSubsystem), [EditorActorSubsystem](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EditorActorSubsystem), [AssetImportTask](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/AssetImportTask).
