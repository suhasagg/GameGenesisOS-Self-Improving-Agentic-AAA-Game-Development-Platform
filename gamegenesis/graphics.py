"""Bounded, reference-guided graphics optimization and measured UE capture selection.

Reference fidelity is a technical proxy, NOT a photorealism classifier.
Only explicitly supplied local scenes/captures are read; no external API calls.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import time

from .aaa import assess_performance, digest, PROFILES

MAX_PIXELS = 1920 * 1080
MAX_FRAMES = 4
MIN_GAIN = 0.0002
FRAME_TOLERANCE = 0.002


@dataclass(frozen=True)
class RenderProfile:
    samples: int = 8
    bounces: int = 4
    denoise: bool = False

    def __post_init__(self):
        if type(self.samples) is not int or not 1 <= self.samples <= 256:
            raise ValueError("samples must be an integer in [1, 256]")
        if type(self.bounces) is not int or not 2 <= self.bounces <= 16:
            raise ValueError("bounces must be an integer in [2, 16]")
        if type(self.denoise) is not bool:
            raise ValueError("denoise must be a boolean")


def _frames(frames):
    if not isinstance(frames, (tuple, list)) or not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError("supply 1 to 4 frames")
    if any(type(f) is not int or not 1 <= f <= 999999 for f in frames) or len(set(frames)) != len(frames):
        raise ValueError("frames must be unique positive integers <= 999999")
    return tuple(frames)


def _dimensions(width, height):
    if (type(width) is not int or type(height) is not int or not 128 <= width <= 1920
            or not 128 <= height <= 1920 or width * height > MAX_PIXELS):
        raise ValueError("dimensions must be 128-1920 and at most 1920x1080 pixels")


def _filename(frame):
    return f"frame_{frame:06d}.png"


def _image(path: Path):
    # Decode only, without transforming or rewriting user images.
    import numpy as np
    from PIL import Image
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError(f"missing or oversized PNG: {path.name}")
    with Image.open(path) as im:
        if im.format != "PNG" or im.mode not in ("RGB", "RGBA"):
            raise ValueError("expected RGB/RGBA PNG")
        _dimensions(*im.size)
        if im.mode == "RGBA" and im.getchannel("A").getextrema() != (255, 255):
            raise ValueError("transparent frames cannot be compared")
        return np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0


def _frame_metrics(reference, candidate):
    import numpy as np
    if reference.shape != candidate.shape:
        raise ValueError("reference and candidate must have identical dimensions")
    # Fixed display-space RGB/luma and spatial gradients: penalize noise,
    # missing detail and color deviations; no learned realism score.
    luma = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    r, c = reference @ luma, candidate @ luma
    rgb_mae = float(np.abs(reference - candidate).mean())
    luma_mae = float(np.abs(r - c).mean())
    edge_mae = float(sum(np.abs(np.diff(r, axis=a) - np.diff(c, axis=a)).mean() for a in (0, 1)) / 2)
    # Gradient absolute differences can reach 2; normalize to [0, 1].
    error = 0.55 * rgb_mae + 0.2 * luma_mae + 0.25 * edge_mae / 2
    return {"rgb_mae": rgb_mae, "luma_mae": luma_mae, "gradient_mae": edge_mae,
            "reference_error": error, "reference_score": 1.0-error,
            "candidate_dark_fraction": float((c < 0.01).mean()),
            "candidate_highlight_fraction": float((c > 0.99).mean())}


def compare_frames(reference_dir: Path, candidate_dir: Path, frames=(1,)):
    """Compare exactly aligned, same-resolution images (camera/lighting lock is caller's responsibility)."""
    records = []
    for frame in _frames(frames):
        ref, cand = reference_dir / _filename(frame), candidate_dir / _filename(frame)
        record = _frame_metrics(_image(ref), _image(cand))
        records.append({"frame": frame, **record, "reference_sha256": digest(ref), "candidate_sha256": digest(cand)})
    mean = sum(x["reference_error"] for x in records) / len(records)
    return {"reference_error": mean, "reference_score": 1.0-mean, "frames": records,
            "metric": "display-space RGB/luma/gradient reference fidelity; lower error is better",
            "photorealism_verified": False}


def better(candidate, incumbent):
    """Require meaningful aggregate gain without an individual shot regressing."""
    aligned = [(c, i) for c, i in zip(candidate["frames"], incumbent["frames"], strict=True)]
    if any(c["frame"] != i["frame"] or c["reference_sha256"] != i["reference_sha256"] for c, i in aligned):
        raise ValueError("incomparable frame evidence")
    return (incumbent["reference_error"] - candidate["reference_error"] >= MIN_GAIN
            and all(c["reference_error"] <= i["reference_error"] + FRAME_TOLERANCE for c, i in aligned))


def _nonregression(candidate, baseline):
    aligned = [(c, i) for c, i in zip(candidate["frames"], baseline["frames"], strict=True)]
    if any(c["frame"] != i["frame"] or c["reference_sha256"] != i["reference_sha256"] for c, i in aligned):
        raise ValueError("incomparable frame evidence")
    return (candidate["reference_error"] <= baseline["reference_error"] + MIN_GAIN
            and all(c["reference_error"] <= i["reference_error"] + FRAME_TOLERANCE for c, i in aligned))


def proposals(profile):
    """Small deterministic search space; prefer denoising, sampling and then light transport."""
    opts = [RenderProfile(profile.samples, profile.bounces, True),
            RenderProfile(min(256, max(16, profile.samples * 2)), profile.bounces, profile.denoise),
            RenderProfile(profile.samples, min(16, profile.bounces + 4), profile.denoise),
            RenderProfile(min(256, max(32, profile.samples * 4)), min(16, profile.bounces + 4), profile.denoise)]
    return list(dict.fromkeys(p for p in opts if p != profile))


def _write(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def _render(scene, output, profile, *, frames, width, height, seed, blender, threads, timeout):
    """Run an installed Blender executable against an explicitly trusted local project."""
    output.mkdir()
    settings = {"profile": asdict(profile), "frames": frames, "width": width, "height": height, "seed": seed}
    _write(output / "settings.json", settings)
    script = Path(__file__).with_name("blender_graphics.py")
    cmd = [blender, "--background", "--factory-startup", "--disable-autoexec", str(scene),
           "--threads", str(threads), "--python-exit-code", "1", "--python", str(script),
           "--", str(output)]
    start = time.monotonic()
    with (output / "blender.log").open("w", encoding="utf-8") as log:
        proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout, check=False)
    elapsed = time.monotonic() - start
    if proc.returncode != 0:
        raise RuntimeError(f"Blender failed ({proc.returncode}); see {output.name}/blender.log")
    meta = json.loads((output / "render.json").read_text())
    if meta.get("frames") != list(frames) or meta.get("profile") != asdict(profile):
        raise RuntimeError("render evidence does not match requested settings")
    for frame in frames:
        if not (output / _filename(frame)).is_file():
            raise RuntimeError("Blender did not produce every requested frame")
    return {"wall_seconds": elapsed, "renderer": meta["renderer"], "render_seconds": meta["render_seconds"]}


def improve_graphics(scene: Path, output: Path, *, reference_dir: Path | None = None, frames=(1,),
                     width=640, height=360, baseline=RenderProfile(), max_candidates=4,
                     budget_seconds=600, candidate_timeout=180, threads=4, blender="blender"):
    """Render real baseline and candidates; retain the best verified profile without modifying the scene."""
    frames = _frames(frames)
    _dimensions(width, height)
    if type(max_candidates) is not int or not 1 <= max_candidates <= 8:
        raise ValueError("max_candidates must be 1-8")
    if any(type(x) not in (int, float) or not math.isfinite(x) or not 1 <= x <= 3600
           for x in (budget_seconds, candidate_timeout)) or type(threads) is not int or not 1 <= threads <= 32:
        raise ValueError("invalid time budget or threads (1-32)")
    if not isinstance(baseline, RenderProfile):
        raise ValueError("baseline must be a RenderProfile")
    scene, output = scene.resolve(), output.resolve()
    if scene.suffix.lower() != ".blend" or not scene.is_file():
        raise ValueError("a trusted local .blend file is required")
    exe = shutil.which(blender)
    if not exe:
        raise RuntimeError("Blender is not installed")
    if output.exists():
        raise FileExistsError("a fresh output directory is required")
    # Validate all references before launching an expensive renderer.
    if reference_dir is not None:
        reference_dir = reference_dir.resolve()
        for f in frames:
            if _image(reference_dir / _filename(f)).shape[:2] != (height, width):
                raise ValueError("reference does not match requested width and height")
    source_sha = digest(scene)
    output.mkdir(parents=True)
    deadline = time.monotonic() + budget_seconds
    history, seen = [], {baseline}
    best_profile, best_metrics, best_dir = baseline, None, None
    reference = output / "reference"
    source = "operator-supplied aligned reference PNGs" if reference_dir else "same-scene high-sample Cycles reference"
    def render(directory, profile, seed):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("wall-clock budget exhausted")
        result = _render(scene, directory, profile, frames=frames, width=width, height=height,
                         seed=seed, blender=exe, threads=threads, timeout=min(candidate_timeout, remaining))
        if digest(scene) != source_sha:
            raise RuntimeError("source scene changed during optimization; evidence invalid")
        return result
    report = {"schema": "genesis.graphics.improvement.v1", "source_scene_sha256": source_sha,
              "reference_source": source, "frame_ids": list(frames), "resolution": [width, height],
              "candidate_budget": max_candidates, "wall_budget_seconds": budget_seconds,
              "history": history, "photorealism_verified": False, "ps5_certified": False,
              "human_visual_review_required": True, "source_modified": False}
    try:
        if reference_dir:
            reference.mkdir()
            for frame in frames:
                shutil.copyfile(reference_dir / _filename(frame), reference / _filename(frame))
        else:
            report["reference_render"] = render(reference, RenderProfile(128, 12, False), 31)
        baseline_dir = output / "baseline"
        baseline_meta = render(baseline_dir, baseline, 7)
        best_metrics = compare_frames(reference, baseline_dir, frames)
        best_dir = baseline_dir
        history.append({"id": "baseline", "profile": asdict(baseline), "status": "baseline",
                        "metrics": best_metrics, "render": baseline_meta})
        _write(output / "report.json", report)
        for i in range(1, max_candidates + 1):
            options = [p for p in proposals(best_profile) if p not in seen]
            # If greedy branch runs out, try not-yet-tested baseline variants.
            options += [p for p in proposals(baseline) if p not in seen and p not in options]
            if not options or time.monotonic() >= deadline:
                break
            profile = options[0]
            seen.add(profile)
            candidate = output / f"candidate_{i:02d}"
            entry = {"id": candidate.name, "profile": asdict(profile)}
            try:
                entry["render"] = render(candidate, profile, 7)
                metrics = compare_frames(reference, candidate, frames)
                entry["metrics"] = metrics
                if better(metrics, best_metrics) and _nonregression(metrics, history[0]["metrics"]):
                    best_metrics, best_profile, best_dir = metrics, profile, candidate
                    entry["status"] = "accepted"
                else:
                    entry["status"] = "rejected_no_material_gain_or_shot_regression"
            except (subprocess.TimeoutExpired, TimeoutError) as exc:
                entry["status"] = "rejected_timeout"
                entry["error"] = type(exc).__name__
            except (RuntimeError, ValueError, OSError, KeyError) as exc:
                entry["status"] = "rejected_invalid_render"
                entry["error"] = str(exc)
                if digest(scene) != source_sha:
                    raise
            history.append(entry)
            _write(output / "report.json", report)
        if digest(scene) != source_sha:
            raise RuntimeError("source scene changed; evidence invalid")
        selected = {"profile": asdict(best_profile), "renderer": "Blender Cycles CPU",
                    "frames": list(frames), "resolution": [width, height], "seed": 7,
                    "source_scene_sha256": source_sha, "capture_directory": best_dir.name}
        report.update(status="completed", selected=selected, best_metrics=best_metrics,
                      improved=best_dir != baseline_dir,
                      reference_error_reduction=history[0]["metrics"]["reference_error"] - best_metrics["reference_error"])
        _write(output / "selected-profile.json", selected)
    except Exception as exc:
        report.update(status="failed", error=str(exc), source_modified=digest(scene) != source_sha)
        _write(output / "report.json", report)
        raise
    _write(output / "report.json", report)
    return report


def select_ue_captures(manifest: Path):
    """Select the best *measured* UE capture configuration, never fabricate live engine data.

    A single build/hardware/profile and locked shots are specified for the complete experiment.
    Paths are relative to the manifest; capture provenance/scene equivalence remain operator assertions.
    """
    manifest = manifest.resolve()
    if not manifest.is_file() or manifest.stat().st_size > 1024 * 1024:
        raise ValueError("invalid capture manifest")
    data = json.loads(manifest.read_text())
    if data.get("schema") != "genesis.graphics.ue-captures.v1":
        raise ValueError("unsupported capture manifest")
    frames = _frames(data["frames"])
    hardware, build, profile = data["hardware"], data["build"], data["profile"]
    if not isinstance(hardware, str) or not isinstance(build, str) or not hardware.strip() or not build.strip() or profile not in PROFILES:
        raise ValueError("hardware, build and target profile required")
    def relative(value):
        if not isinstance(value, str) or Path(value).is_absolute():
            raise ValueError("manifest paths must be relative")
        p = (manifest.parent / value).resolve()
        if not p.is_relative_to(manifest.parent):
            raise ValueError("capture path escapes manifest directory")
        return p
    reference = relative(data["reference"])
    captures = [data["baseline"], *data["candidates"]]
    if not 2 <= len(captures) <= 9 or len({c["id"] for c in captures}) != len(captures):
        raise ValueError("one baseline and 1-8 uniquely named candidates required")
    ranked, selected = [], None
    for c in captures:
        if not isinstance(c["id"], str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", c["id"]):
            raise ValueError("invalid capture id")
        metrics = compare_frames(reference, relative(c["frames_dir"]), frames)
        perf = assess_performance(relative(c["telemetry"]), profile, hardware=hardware, build=build)
        row = {"id": c["id"], "metrics": metrics, "performance": perf}
        ranked.append(row)
        if not perf["passed"]:
            row["status"] = "rejected_performance"
        elif selected is None:
            if len(ranked) == 1 or _nonregression(metrics, ranked[0]["metrics"]):
                selected = row
                row["status"] = "accepted"
            else:
                row["status"] = "rejected_visual_regression"
        elif better(metrics, selected["metrics"]) and _nonregression(metrics, ranked[0]["metrics"]):
            selected = row
            row["status"] = "accepted"
        else:
            row["status"] = "rejected_no_material_gain_or_shot_regression"
    return {"schema": "genesis.graphics.ue-selection.v1", "captures": ranked,
            "selected": selected["id"] if selected else None, "passed": selected is not None,
            "hardware": hardware, "build": build, "profile": profile, "manifest_sha256": digest(manifest),
            "photorealism_verified": False, "ps5_certified": False, "human_visual_review_required": True,
            "provenance": "operator-supplied aligned engine captures and measured CSVs; not independently verified"}
