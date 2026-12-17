from copy import deepcopy
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from breakdown import errors, PRED, SCHEMA  # noqa: E402
from scoring import score, diagnose, WEIGHTS, match, cell_score, identity  # noqa: E402


class Pilot(unittest.TestCase):
    def setUp(self):
        self.g = yaml.safe_load((ROOT / "tests/fixtures/pilot.yaml").read_text())
        self.p = deepcopy(self.g)
        for k in SCHEMA["required"]:
            if k not in PRED["required"]:
                del self.p[k]
        for shot in self.p["shots"]:
            shot["production"].pop("evidence", None)

    def result(self):
        self.assertEqual(errors(self.g), [])
        self.assertEqual(errors(self.p, 4, prediction=True), [])
        return score(self.g, self.p)

    def test_self(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)
        self.assertEqual(set(self.result().values()), {100})

    def test_matching(self):
        costs = [[0.8, 0.7], [0.6, 0]]
        self.assertAlmostEqual(sum(w for _, _, w in match([0, 1], [0, 1], lambda i, j: costs[i][j])), 1.3)

    def test_instance_collapse(self):
        def actors(tracks):
            return dict(
                cast=[dict(id=str(i), shots=ss, kind="person", points=[]) for i, ss in enumerate(tracks)],
                relations=[],
                shots=[dict(t=[i, i + 1]) for i in range(3)],
            )

        g = actors([[1, 2, 3], [1], [2], [3]])
        p = actors([[1, 2, 3]])
        self.assertLess(identity(g, p, {1: 1, 2: 2, 3: 3})[0], 0.7)

    def test_finer_segments_keep_everyone(self):
        # Splitting one take into segments must not drop people seen in the shorter ones.
        for d in (self.g, self.p):
            for x in d["shots"][1:]:
                x["production"] = deepcopy(d["shots"][0]["production"])
        whole = self.result()["identity"]
        first = self.p["shots"][0]
        a, b = first["t"]
        cut = a + (b - a) * 0.7
        self.p["shots"][0:1] = [{**first, "t": [a, cut]}, {**first, "t": [cut, b]}]
        for c in self.p["cast"]:
            # Everyone in the first shot is now listed only in its shorter part.
            c["shots"] = [2 if i == 1 else i + 1 for i in c["shots"]]
        self.assertEqual(self.result()["identity"], whole)

    def test_renaming(self):
        self.p["cast"][0]["id"] = "new"
        for x in self.p["events"] + self.p["relations"]:
            x["subject"] = "new"
        self.assertEqual(self.result()["total"], 100)

    def test_center(self):
        self.assertEqual(sum(cell_score(i, 5) == 1 for i in range(1, 10)), 1)
        self.p["texts"][0]["cell"] = 5
        self.assertLess(self.result()["packaging"], 100)

    def test_extra_claim(self):
        self.p["narrative"]["points"].append("女孩跑开")
        self.assertLess(self.result()["narrative"], 100)

    def test_no_dialogue(self):
        for d in (self.g, self.p):
            d["voices"], d["lines"] = {}, []
        self.p["music"] = {"present": False}
        self.assertEqual(self.result()["audio"], 50)
        self.p["sfx"] = []
        self.assertEqual(self.result()["audio"], 0)

    def test_sync(self):
        self.p["sync_events"][0]["audio_t"] += 0.5
        result = self.result()
        self.assertEqual(result["sync"], 0)
        self.assertEqual(result["total"], 95)

    def test_order(self):
        x, y = self.p["events"]
        del y["after"]
        x["t"], y["t"] = y["t"], x["t"]
        self.assertLess(self.result()["motion"], 75)

    def test_no_double_credit(self):
        self.p["texts"] *= 2
        self.assertAlmostEqual(self.result()["packaging"], 66.67)

    def test_missing_evidence(self):
        self.g["shots"][0]["production"].pop("evidence")
        self.assertTrue(errors(self.g))

    def test_invalid(self):
        for key, value in [("agreement", 0.75), ("annotators", ["a", "a"]), ("spec", "0.9")]:
            self.assertTrue(errors(dict(self.g, **{key: value})))
        self.assertTrue(errors(dict(self.g, annotators=["a"])))
        self.g["events"][0]["after"] = "smile"
        self.g["sync_events"][0]["audio_t"] = 5
        self.g["shots"][1]["t"][0] = 2.5
        self.assertGreaterEqual(len(errors(self.g)), 3)

    def test_single_annotator(self):
        self.g["annotators"] = ["a"]
        del self.g["agreement"]
        self.assertEqual(errors(self.g), [])
        self.g["drafted_by"] = ["some-model 1.0"]
        self.assertEqual(errors(self.g), [])
        del self.g["annotators"]
        self.assertTrue(errors(self.g))

    def test_unscored(self):
        self.g["unscored"] = ["sync"]
        self.p["sync_events"] = []
        result = self.result()
        self.assertIsNone(result["sync"])
        self.assertEqual(result["total"], 100)

    def test_unknown(self):
        self.g["shots"][0]["production"]["generation"] = "unknown"
        self.p["shots"][0]["production"]["generation"] = "ai_video"
        self.assertEqual(self.result()["production"], 100)

    def test_perturbations(self):
        for key, change in [
            ("edit", lambda p: p["cuts"][0].update(t=2.2)),
            ("production", lambda p: p["shots"][0]["production"].update(representation="live_action")),
            ("visual", lambda p: p["shots"][0]["style"].update(look="ink")),
            ("packaging", lambda p: p["texts"].clear()),
        ]:
            with self.subTest(key=key):
                p = deepcopy(self.p)
                change(p)
                result = score(self.g, p)
                self.assertLess(result[key], 100)
                self.assertTrue(all(result[k] == 100 for k in WEIGHTS if k != key))

    def test_prediction_fixture(self):
        self.p = yaml.safe_load((ROOT / "tests/fixtures/prediction.yaml").read_text())
        result = self.result()
        self.assertEqual({k for k in WEIGHTS if result[k] != 100}, {"packaging", "sync", "narrative"})

    def test_empty_events(self):
        for d in (self.g, self.p):
            for k in ("cuts", "speed", "texts", "events", "sync_events", "lines", "sfx"):
                d[k] = []
            d["voices"] = {}
            d["music"] = {"present": False}
        result = self.result()
        self.assertIsNone(result["audio"])
        self.assertIsNone(result["sync"])
        self.assertEqual(result["total"], 100)
        self.p["sfx"] = [2]
        self.assertEqual(self.result()["audio"], 0)


class Version011(unittest.TestCase):
    """Scoring loopholes and cliffs that must stay closed."""

    def setUp(self):
        self.g = yaml.safe_load((ROOT / "tests/fixtures/pilot.yaml").read_text())
        self.p = deepcopy(self.g)
        for d in (self.g, self.p):
            d["speed"] = []

    def edit(self, cuts, truth=None):
        if truth is not None:
            self.g["cuts"] = truth
        self.p["cuts"] = cuts
        return score(self.g, self.p)["edit"]

    def test_wrong_cut_gets_no_continuity_bonus(self):
        self.assertEqual(self.edit([{"t": 3, "type": "hard"}]), 0)

    def test_wide_interval_cannot_cover_a_cut(self):
        self.assertEqual(self.edit([{"t": [0.3, 3.7], "type": "hard"}]), 0)
        # A point inside a real transition span still counts as found, with the wrong type.
        dissolve = [{"t": [1.8, 2.2], "type": "dissolve"}]
        self.assertAlmostEqual(self.edit([{"t": 2, "type": "hard"}], dissolve), 100 * 50 / 70, places=2)

    def test_one_shot_clip_degrades_per_false_cut(self):
        self.assertEqual(self.edit([], []), 100)
        self.assertEqual(self.edit([{"t": 2, "type": "hard"}], []), 50)
        self.assertAlmostEqual(self.edit([{"t": 1, "type": "hard"}, {"t": 3, "type": "hard"}], []), 33.33)

    def test_clip_end_fade_is_not_a_transition(self):
        fade = {"t": [3.6, 4], "type": "fade"}
        self.assertEqual(self.edit([fade], []), 100)
        self.assertEqual(self.edit([{"t": 2, "type": "hard"}, fade], [{"t": 2, "type": "hard"}]), 100)

    # Both fixture shots share one production mapping through a YAML anchor.
    def test_technical_axes_are_diagnostic(self):
        self.p["shots"][0]["production"]["generation"] = "ai_video"
        self.assertEqual(score(self.g, self.p)["production"], 100)
        self.assertEqual(diagnose(self.g, self.p)["production_tech"], 75)
        self.assertEqual(diagnose(self.g, self.p)["production_tech_coverage"], 100)

    def test_set_fields_get_partial_credit(self):
        self.p["shots"][0]["production"]["composition"] = ["overlay", "split"]
        self.assertAlmostEqual(score(self.g, self.p)["production"], 100 * (2 + 2 / 3) / 3, places=2)

    def test_distant_actions_do_not_pair(self):
        self.p["events"] = [dict(self.p["events"][0], t=[3.0, 3.9]), self.p["events"][1]]
        self.p["events"][1] = dict(self.p["events"][1])
        self.p["events"][1].pop("after", None)
        result = diagnose(self.g, self.p)
        self.assertEqual(result["motion_recognition"], 100)
        self.assertEqual(score(self.g, self.p)["motion"], 50)

    def test_contested_items_are_neutral(self):
        self.g["contested"] = {"cuts": [{"t": 1, "type": "hard"}], "sfx": [3.0]}
        base = score(self.g, self.p)
        self.p["cuts"].append({"t": 1.02, "type": "hard"})
        self.p["sfx"].append(3.05)
        self.assertEqual(score(self.g, self.p), base)
        self.p["cuts"].append({"t": 1.04, "type": "hard"})
        self.assertLess(score(self.g, self.p)["edit"], 100)

    def split(self, **extra):
        """The prediction also lists the cat's tail, which the truth does not."""
        self.p["cast"].append({"id": "tail", "kind": "animal", "shots": [2], "points": [], **extra})
        self.assertEqual(errors(self.p, 4, prediction=True), [])
        return score(self.g, self.p)["identity"]

    def test_finer_parts_cost_nothing(self):
        self.assertEqual(self.split(part_of="cat"), 100)
        self.p["events"][1] = {**self.p["events"][1], "target": "tail"}
        self.g["events"][1] = {**self.g["events"][1], "target": "cat"}
        self.assertEqual(score(self.g, self.p)["motion"], 100)

    def test_extra_subjects_cost_unless_verified(self):
        self.assertLess(self.split(), 100)
        self.p["cast"].pop()
        self.assertEqual(self.split(unlisted=True), 100)

    def test_part_of_must_lead_to_a_whole(self):
        self.p["cast"][0]["part_of"] = "nobody"
        self.assertTrue(errors(self.p, 4, prediction=True))
        self.p["cast"][0]["part_of"] = self.p["cast"][0]["id"]
        self.assertTrue(errors(self.p, 4, prediction=True))

    def test_making_tells_wrong_from_undecided(self):
        self.assertEqual(diagnose(self.g, self.p)["making"]["generation"]["right"], 100)
        for said, kind in (("unknown", "open"), ("ai_video", "wrong")):
            self.p["shots"][0]["production"]["generation"] = said
            self.assertEqual(diagnose(self.g, self.p)["making"]["generation"][kind], 100)

    def test_blind_answers_are_valid_and_low(self):
        import baselines
        for name, p in baselines.answers(4).items():
            self.assertEqual(errors({"spec": "0.12", **p}, 4, prediction=True), [], name)
            self.assertLess(score(self.g, p)["total"], 40)

    def test_self_diagnosis(self):
        result = diagnose(self.g, self.p)
        self.assertEqual((result["cuts_missed"], result["false_cuts_per_min"]), (0, 0))
        self.assertEqual((result["sync_missed"], result["sync_extra"], result["sync_audio_error_ms"]), (0, 0, 0))
