"""Tests for the reference-fidelity evaluator and bounded render selection."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

try:
    import numpy as np
    from PIL import Image
    HAS_GRAPHICS = True
except ImportError:
    HAS_GRAPHICS = False

from gamegenesis.graphics import RenderProfile, better, compare_frames, improve_graphics, proposals, select_ue_captures


@unittest.skipUnless(HAS_GRAPHICS, "install the graphics extra")
class GraphicsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        y, x = np.indices((128, 128))
        self.reference = np.stack([x, y, ((x // 16 + y // 16) % 2) * 100 + 50], axis=-1).astype(np.uint8)

    def write_frame(self, directory, frame, offset=0):
        directory.mkdir(exist_ok=True)
        arr = np.clip(self.reference.astype(np.int16) + offset, 0, 255).astype(np.uint8)
        Image.fromarray(arr).save(directory / f"frame_{frame:06d}.png")

    def images(self, name, offsets):
        p = self.root / name
        for i, offset in enumerate(offsets, start=1):
            self.write_frame(p, i, offset)
        return p

    def telemetry(self, name, good):
        p = self.root / name
        with p.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["frame_ms", "gpu_ms", "game_ms", "render_ms", "vram_mib"])
            for _ in range(300):
                w.writerow([14, 11, 7, 7, 4000] if good else [50, 45, 7, 7, 9000])
        return p.name

    def test_exact_reference_and_degraded_shot(self):
        ref = self.images("ref", [0, 0])
        base = compare_frames(ref, self.images("baseline", [30, 30]), (1, 2))
        exact = compare_frames(ref, ref, (1, 2))
        self.assertEqual(exact["reference_error"], 0)
        self.assertFalse(exact["photorealism_verified"])
        self.assertTrue(better(exact, base))
        regressed = compare_frames(ref, self.images("regress", [0, 40]), (1, 2))
        self.assertLess(regressed["reference_error"], base["reference_error"])
        self.assertFalse(better(regressed, base))

    def test_bad_dimensions_and_transparency(self):
        ref = self.images("ref", [0])
        cand = self.root / "candidate"; cand.mkdir()
        Image.new("RGB", (144, 128)).save(cand / "frame_000001.png")
        with self.assertRaises(ValueError):
            compare_frames(ref, cand)
        Image.new("RGBA", (128, 128)).save(cand / "frame_000001.png")
        with self.assertRaises(ValueError):
            compare_frames(ref, cand)
        with self.assertRaises(ValueError):
            compare_frames(ref, cand, (1, 1))

    def test_profiles_are_bounded_and_unique(self):
        for p in proposals(RenderProfile(240, 15)):
            self.assertLessEqual(p.samples, 256); self.assertLessEqual(p.bounces, 16)
        for args in [(0, 4, False), (1, 1, False), (1, 4, 1), (True, 4, False)]:
            with self.assertRaises(ValueError):
                RenderProfile(*args)

    def test_loop_keeps_best_and_records_timeout(self):
        ref = self.images("ref", [0])
        scene = self.root / "model.blend"; scene.write_bytes(b"local scene")
        out = self.root / "output"
        calls = []
        def render(src, d, profile, **kwargs):
            calls.append(profile)
            nr = len(calls)
            if nr == 3:
                raise subprocess.TimeoutExpired("blender", 1)
            self.write_frame(d, 1, {1: 40, 2: 5, 4: 30}[nr])
            return {"renderer": "test renderer", "wall_seconds": 1}
        with patch("gamegenesis.graphics.shutil.which", return_value="blender"), patch("gamegenesis.graphics._render", side_effect=render):
            r = improve_graphics(scene, out, reference_dir=ref, width=128, height=128, max_candidates=3)
        self.assertEqual(len(r["history"]), 4)
        self.assertTrue(r["improved"])
        self.assertEqual(r["selected"]["capture_directory"], "candidate_01")
        self.assertEqual(r["history"][2]["status"], "rejected_timeout")
        self.assertEqual(r["history"][3]["status"], "rejected_no_material_gain_or_shot_regression")
        self.assertEqual(scene.read_bytes(), b"local scene")
        self.assertEqual(json.loads((out/"selected-profile.json").read_text()), r["selected"])

    def test_missing_baseline_render_fails_closed(self):
        ref = self.images("ref", [0])
        scene = self.root/"model.blend"; scene.write_bytes(b"test")
        out = self.root/"output"
        with patch("gamegenesis.graphics.shutil.which", return_value="blender"), patch("gamegenesis.graphics._render", side_effect=RuntimeError("failed")):
            with self.assertRaises(RuntimeError):
                improve_graphics(scene, out, reference_dir=ref, width=128, height=128)
        self.assertEqual(json.loads((out/"report.json").read_text())["status"], "failed")
        self.assertFalse((out/"selected-profile.json").exists())

    def test_ue_selection_enforces_measured_budget(self):
        self.images("ref", [0]); self.images("base", [35]); self.images("too_slow", [0]); self.images("fast", [10])
        data = {"schema": "genesis.graphics.ue-captures.v1", "frames": [1], "reference": "ref",
                "profile": "performance60", "hardware": "fixture", "build": "fixture",
                "baseline": {"id": "base", "frames_dir": "base", "telemetry": self.telemetry("base.csv", True)},
                "candidates": [{"id": "slow", "frames_dir": "too_slow", "telemetry": self.telemetry("slow.csv", False)},
                               {"id": "fast", "frames_dir": "fast", "telemetry": self.telemetry("fast.csv", True)}]}
        manifest = self.root/"experiment.json"; manifest.write_text(json.dumps(data))
        result = select_ue_captures(manifest)
        self.assertEqual(result["selected"], "fast")
        self.assertEqual(result["captures"][1]["status"], "rejected_performance")
        self.assertFalse(result["ps5_certified"])
        data["candidates"][1]["frames_dir"] = "../outside"
        manifest.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            select_ue_captures(manifest)

    def test_ue_no_candidate_when_budget_and_quality_conflict(self):
        self.images("ref", [0]); self.images("base", [0]); self.images("worse", [50])
        data={"schema":"genesis.graphics.ue-captures.v1","frames":[1],"reference":"ref",
              "profile":"performance60","hardware":"fixture","build":"fixture",
              "baseline":{"id":"b","frames_dir":"base","telemetry":self.telemetry("bad.csv",False)},
              "candidates":[{"id":"worse","frames_dir":"worse","telemetry":self.telemetry("ok.csv",True)}]}
        p=self.root/"manifest.json";p.write_text(json.dumps(data))
        self.assertIsNone(select_ue_captures(p)["selected"])


if __name__ == "__main__":
    unittest.main()
