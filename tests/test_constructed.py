"""Constructed track, structured facts and run aggregation. No FFmpeg needed."""

import io
import json
import random
import shutil
import sys
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import aggregate  # noqa: E402
import constructed as c  # noqa: E402
import facts  # noqa: E402

BASE = {"id": "a", "file": "a.mp4", "generation": "code_render"}
PARTNER = {"id": "b", "file": "b.mp4", "generation": "live_action"}


def truth(kind, seed=1):
    return c.truth(c.plan(random.Random(seed), kind, BASE, PARTNER))


class Constructed(unittest.TestCase):
    def test_truths_are_valid_facts(self):
        for kind in set(c.KINDS):
            for seed in range(20):
                with self.subTest(kind=kind, seed=seed):
                    self.assertEqual(facts.errors(truth(kind, seed)), [])

    def test_self_score(self):
        for kind in set(c.KINDS):
            t = truth(kind)
            row = c.evaluate(t, t)
            self.assertTrue(all(v == 100 for k, v in row.items() if k in c.THRESHOLDS and v is not None), row)

    def test_linked_cue_matches_offset(self):
        for seed in range(30):
            p = c.plan(random.Random(seed), "cut", BASE, PARTNER)
            s = c.truth(p)["sync_events"][0]
            self.assertAlmostEqual(s["audio_t"] - s["visual_t"], p["offset_ms"] / 1000, places=3)
            self.assertIn(s["audio_t"], c.truth(p)["sfx"])

    def test_errors_cost_points(self):
        t = truth("light")
        wrong = deepcopy(t)
        wrong["cuts"] = [{"t": 3.0, "type": "hard"}]
        row = c.evaluate(t, wrong)
        self.assertEqual((row["edit"], row["false_cuts"]), (50, 1))
        seed = next(i for i in range(50) if c.plan(random.Random(i), "cut", BASE, PARTNER)["offset_ms"])
        shifted = truth("cut", seed)
        snapped = deepcopy(shifted)
        for e in snapped["sync_events"]:
            e["audio_t"] = e["visual_t"]
        self.assertAlmostEqual(c.evaluate(shifted, snapped)["sync"], 40)
        cut = truth("cut")
        guess = deepcopy(cut)
        guess["segments"] = [{"t": [0, cut["duration"]], "generation": "code_render"}]
        self.assertLess(c.evaluate(cut, guess)["generation"], 100)

    def test_calibration_needs_score_and_sample(self):
        summary = {"means": dict.fromkeys(c.THRESHOLDS, 95), "n": dict.fromkeys(c.THRESHOLDS, 12)}
        self.assertTrue(all(v["trusted"] for v in c.calibrate(summary).values()))
        summary["n"]["sync"] = 3
        summary["means"]["edit"] = 60
        result = c.calibrate(summary)
        self.assertFalse(result["sync"]["trusted"])
        self.assertFalse(result["edit"]["trusted"])
        self.assertTrue(result["audio"]["trusted"])


@unittest.skipUnless(shutil.which("ffmpeg") and any(Path(f).exists() for f in c.FONTS), "needs FFmpeg and a CJK font")
class Synthetic(unittest.TestCase):
    def test_builds_without_source_files(self):
        quick = ("testsrc2,crop=iw:ih*0.9:0:ih*0.1", "gradients=speed=0.12:seed=7")
        with TemporaryDirectory() as name, mock.patch.object(c, "PATTERNS", quick), redirect_stdout(io.StringIO()):
            bundle = Path(name) / "demo"
            c.build(bundle, "dev", 2, 1, 1, next(f for f in c.FONTS if Path(f).exists()), drawn=True)
            key = json.loads((bundle / "key.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(x["kind"] for x in key["clips"].values()), ["cut", "light"])
            self.assertEqual({p.name for p in bundle.iterdir()}, {"inputs", "prompt.md", "key.json"})
            for name_, clip in key["clips"].items():
                (bundle / f"{name_}.json").write_text(json.dumps(clip["truth"]), encoding="utf-8")
            summary = c.summarize(bundle, bundle)
            self.assertEqual(summary["failures"], {})
            self.assertEqual(summary["means"]["edit"], 100)


class Facts(unittest.TestCase):
    def setUp(self):
        self.f = truth("cut")

    def test_hard_cut_must_be_a_point(self):
        self.f["cuts"] = [{"t": [1, 5], "type": "hard"}]
        self.assertTrue(facts.errors(self.f))

    def test_segments_cover_the_clip(self):
        self.f["segments"] = [{"t": [0, 2], "generation": "live_action"}]
        self.assertTrue(facts.errors(self.f))

    def test_extract_last_json_block(self):
        md = "正文\n```json\n{\"x\": 1}\n```\n后文\n```json\n" + json.dumps(self.f) + "\n```\n"
        self.assertEqual(facts.extract(md), self.f)
        with self.assertRaises(ValueError):
            facts.extract("没有代码块")

    def test_merge_replaces_only_fixed_fields(self):
        pred = yaml.safe_load((ROOT / "tests/fixtures/prediction.yaml").read_text(encoding="utf-8"))
        merged = facts.merge(self.f, pred)
        self.assertEqual(merged["cuts"], self.f["cuts"])
        self.assertEqual(merged["narrative"], pred["narrative"])
        self.assertNotIn("segments", merged)


class Aggregate(unittest.TestCase):
    def test_run_with_failure_and_calibration(self):
        g = yaml.safe_load((ROOT / "tests/fixtures/pilot.yaml").read_text(encoding="utf-8"))
        with TemporaryDirectory() as name:
            run = Path(name)
            for vid in ("v1", "v2"):
                (run / "truth").mkdir(exist_ok=True)
                (run / "truth" / f"{vid}.yaml").write_text(yaml.safe_dump(dict(g, id=vid)), encoding="utf-8")
                (run / "judged" / vid).mkdir(parents=True)
                (run / "answers" / vid).mkdir(parents=True)
                for model in ("m1", "m2"):
                    (run / "judged" / vid / f"{model}.pred.yaml").write_text(yaml.safe_dump(g), encoding="utf-8")
                    status = "timeout" if (vid, model) == ("v2", "m2") else "ok"
                    (run / "answers" / vid / f"{model}.meta.json").write_text(json.dumps({"status": status}))
            (run / "truth" / "._v1.yaml").write_bytes(b"\xb0 AppleDouble")
            result = aggregate.aggregate(run)
            self.assertEqual(result["overall"]["m1"]["total"], 100)
            self.assertEqual(result["overall"]["m2"]["total"], 50)
            cal = {"sync": {"trusted": False}, "edit": {"trusted": True}}
            result = aggregate.aggregate(run, cal)
            self.assertEqual(result["low_confidence"], ["sync"])
            self.assertEqual(result["total_trusted_dims"]["m1"], 100)
