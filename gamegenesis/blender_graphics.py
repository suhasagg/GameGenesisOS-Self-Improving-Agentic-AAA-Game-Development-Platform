"""Run ONLY inside Blender. Render locked camera frames using bounded Cycles parameters."""
import json
from pathlib import Path
import sys
import time

import bpy


def main():
    out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    settings = json.loads((out / "settings.json").read_text())
    profile = settings["profile"]
    scene = bpy.context.scene
    if not scene.camera or scene.camera.type != "CAMERA":
        raise ValueError("scene needs an explicitly authored active camera")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = profile["samples"]
    scene.cycles.max_bounces = profile["bounces"]
    # Individual bounce caps are bounded by the global limit; preserve scene-specific caps below it.
    scene.cycles.use_denoising = profile["denoise"]
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.seed = settings["seed"]
    scene.cycles.use_animated_seed = False
    scene.render.resolution_x = settings["width"]
    scene.render.resolution_y = settings["height"]
    scene.render.resolution_percentage = 100
    scene.render.use_border = False
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    timings = []
    for frame in settings["frames"]:
        scene.frame_set(frame)
        scene.render.filepath = str(out / f"frame_{frame:06d}.png")
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        timings.append({"frame": frame, "seconds": time.monotonic() - start})
    (out / "render.json").write_text(json.dumps({
        "renderer": f"Blender {bpy.app.version_string} Cycles CPU",
        "profile": profile, "frames": settings["frames"], "render_seconds": timings,
    }, indent=2))


if __name__ == "__main__":
    main()
