"""The whole scripts/run.py flow with stand-in agents, so no model is called."""

import io
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import run
except ModuleNotFoundError as exc:  # NumPy is only needed to measure clips
    raise unittest.SkipTest(str(exc)) from exc

FIXTURES = ROOT / "tests/fixtures"
CONTESTANT = "import os; assert sorted(os.listdir('.')) == ['agent.log', 'video.mp4']; print('two shots')"
BROKEN = "import sys; print('quota exceeded', file=sys.stderr); sys.exit(3)"
REFEREE = f"""
import os, subprocess, sys, yaml
if os.path.isdir("answers"):
    d = yaml.safe_load(open(r"{FIXTURES / 'pilot.yaml'}"))
    name = "truth.yaml"
else:
    d = yaml.safe_load(open(r"{FIXTURES / 'prediction.yaml'}"))
    name = "pred.yaml"
yaml.safe_dump(d, open(name, "w"), allow_unicode=True)
print(subprocess.check_output([sys.executable, "check.py", name], text=True))
"""


@unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
class Flow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        truth = yaml.safe_load((FIXTURES / "pilot.yaml").read_text(encoding="utf-8"))
        self.clip = self.dir / "My Clip.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=180x320:rate={truth['fps']}",
                        "-f", "lavfi", "-i", "sine=440", "-t", str(truth["shots"][-1]["t"][1]), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-metadata", "title=secret", str(self.clip)], check=True)
        self.config = self.dir / "agents.yaml"
        agents = {"one": CONTESTANT, "two": CONTESTANT, "broken": BROKEN, "boss": REFEREE}
        self.config.write_text(yaml.safe_dump({"referee": "boss", "agents": {
            k: {"name": k.title(), "command": [sys.executable, "-c", v, "{prompt}"]} for k, v in agents.items()}}))
        self.out = self.dir / "out"
        # The optional measuring tools are slow and not under test here.
        for name in ("rea_video", "whisper"):
            original = getattr(run.sys.modules["measure"], name)
            setattr(run.sys.modules["measure"], name, lambda *a: {})
            self.addCleanup(setattr, run.sys.modules["measure"], name, original)

    def go(self, *extra, clip=None):
        self.log = io.StringIO()
        with redirect_stdout(self.log), redirect_stderr(self.log):
            return run.main([str(clip or self.clip), "-o", str(self.out), "--config", str(self.config), "--yes", *extra])

    def test_end_to_end_resume_and_add_a_model(self):
        self.assertEqual(self.go("--models", "one"), 0, self.log.getvalue())
        scores = json.loads((self.out / "scores.json").read_text())
        self.assertAlmostEqual(scores["per_video"]["my_clip/one"]["scores"]["total"], 93.09)
        tags = subprocess.check_output(["ffprobe", "-v", "error", "-show_format", str(self.out / "videos/my_clip.mp4")], text=True)
        self.assertNotIn("secret", tags)
        truth = self.out / "truth/my_clip.yaml"
        before = truth.stat().st_mtime_ns
        mine = self.dir / "mine.md"
        mine.write_text("my own answer")
        self.assertEqual(self.go("--models", "two", "--answer", f"mine={mine}"), 0, self.log.getvalue())
        self.assertIn("1 answer(s), 0 reference(s) and 2 judgment(s)", self.log.getvalue())
        self.assertEqual(truth.stat().st_mtime_ns, before)
        self.assertEqual(set(json.loads((self.out / "scores.json").read_text())["overall"]), {"one", "two", "mine"})
        mine.write_text("changed afterwards")
        self.assertEqual(self.go("--answer", f"mine={mine}"), 1)
        self.assertIn("already used for scoring", self.log.getvalue())

    def test_facts_table_reaches_the_score(self):
        pred = yaml.safe_load((FIXTURES / "prediction.yaml").read_text(encoding="utf-8"))
        table = {k: pred[k] for k in ("cuts", "speed", "texts", "sfx", "music", "sync_events")}
        table["texts"] = [{k: v for k, v in x.items() if k not in ("style", "animation")} for x in table["texts"]]
        table |= {"cuts": [{"t": 3.0, "type": "hard"}], "duration": 4, "segments": [{"t": [0, 4], "generation": "unknown"}]}
        answer = self.dir / "answer.md"
        answer.write_text("two shots\n```json\n" + json.dumps(table) + "\n```\n")
        self.assertEqual(self.go("--answer", f"good={answer}"), 0, self.log.getvalue())
        judged = self.out / "judged/my_clip"
        made = yaml.safe_load((judged / "good.pred.yaml").read_text())
        self.assertEqual(made["cuts"], table["cuts"])
        self.assertEqual(made["texts"], pred["texts"])  # the judge still words the style
        self.assertEqual(json.loads((judged / "good.judge.meta.json").read_text())["facts"], "used")
        table["segments"] = []
        answer.write_text("```json\n" + json.dumps(table) + "\n```")
        self.out = self.dir / "second"
        self.assertEqual(self.go("--answer", f"bad={answer}"), 0, self.log.getvalue())
        judged = self.out / "judged/my_clip"
        self.assertEqual(yaml.safe_load((judged / "bad.pred.yaml").read_text())["cuts"], pred["cuts"])
        self.assertIn("segments", json.loads((judged / "bad.judge.meta.json").read_text())["facts"])

    def test_failed_answer_stops_before_the_referee(self):
        self.assertEqual(self.go("--models", "one,broken"), 1)
        self.assertIn("quota exceeded", self.log.getvalue())
        self.assertFalse((self.out / "truth").exists())
        self.assertEqual(self.go("--models", "one"), 0, self.log.getvalue())
        self.assertIn("0 answer(s), 1 reference(s)", self.log.getvalue())

    def test_interrupt_stops_running_agents(self):
        config = yaml.safe_load(self.config.read_text())
        config["agents"]["slow"] = {"command": [sys.executable, "-c", "import time; time.sleep(60)", "{prompt}"]}
        self.config.write_text(yaml.safe_dump(config))
        command = [sys.executable, str(ROOT / "scripts/run.py"), str(self.clip), "-o", str(self.out),
                   "--config", str(self.config), "--models", "slow", "--yes"]
        # Keep the optional measuring tools out of PATH so this stays quick.
        tools = self.dir / "bin"
        tools.mkdir()
        for name in ("ffmpeg", "ffprobe"):
            (tools / name).symlink_to(shutil.which(name))
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   env={**os.environ, "PATH": str(tools), "PYTHONUNBUFFERED": "1"})
        for line in process.stdout:
            if "analyzing" in line:
                break
        time.sleep(1)
        process.terminate()  # SIGINT is ignored when the tests run as a shell background job
        rest, _ = process.communicate(timeout=20)
        self.assertEqual(process.returncode, 1, rest)
        self.assertIn("Run the same command again", rest)

    def test_another_video_with_the_same_name_is_refused(self):
        self.assertEqual(self.go("--models", "one"), 0, self.log.getvalue())
        other = self.dir / "other" / self.clip.name
        other.parent.mkdir()
        other.write_bytes(self.clip.read_bytes() + b"\0")
        self.assertEqual(self.go("--models", "one", clip=other), 1)
        self.assertIn("another video", self.log.getvalue())


class Prompts(unittest.TestCase):
    def test_contestants_are_asked_for_the_facts_table(self):
        text = run.contestant_prompt({"width": 180, "height": 320, "duration": 4, "fps": 30, "audio": True})
        order = [text.index(x) for x in ("逐镜拆解", "# 结构化事实表", "video.mp4（4.00 秒，30 fps，竖屏 180x320，带音轨）")]
        self.assertEqual(order, sorted(order))
        self.assertNotRegex(text, r"\{[A-Z_]+\}")

    def test_every_placeholder_is_filled(self):
        known = {"baseline_input.md": "DURATION FPS SHAPE AUDIO", "judge_task.md": "DURATION FPS CHECK SPEC FACTS",
                 "truth_task.md": "DURATION FPS CHECK ID N ANSWERS DRAFTED_BY SPEC EVIDENCE"}
        for name, keys in known.items():
            text = run.fill((run.PROMPTS / name).read_text(encoding="utf-8"), **dict.fromkeys(keys.split(), "x"))
            self.assertNotRegex(text, r"\{[A-Z_]+\}")

    def test_shipped_config_is_complete(self):
        config = run.read_yaml(ROOT / "agents.yaml")
        self.assertIn(config["referee"], config["agents"])
        for agent in config["agents"].values():
            self.assertTrue(any("{prompt}" in str(x) for x in agent["command"]))


if __name__ == "__main__":
    unittest.main()
