import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aggregate import aggregate  # noqa: E402
from breakdown import errors  # noqa: E402

EXAMPLE = ROOT / "examples/cucumber"


class Example(unittest.TestCase):
    def test_published_scores_reproduce(self):
        totals = {m: x["total"] for m, x in aggregate(EXAMPLE)["overall"].items()}
        self.assertEqual(totals, {"gpt": 86.96, "gemini": 93.68, "opus": 87.45})

    def test_files_are_valid(self):
        truth = yaml.safe_load((EXAMPLE / "truth/live_replay_cucumber.yaml").read_text(encoding="utf-8"))
        duration = truth["shots"][-1]["t"][1]
        self.assertEqual(errors(truth, duration, truth["fps"]), [])
        for path in EXAMPLE.glob("judged/*/*.pred.yaml"):
            self.assertEqual(errors(yaml.safe_load(path.read_text(encoding="utf-8")), duration, prediction=True), [])


if __name__ == "__main__":
    unittest.main()
