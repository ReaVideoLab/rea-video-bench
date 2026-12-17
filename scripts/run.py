"""Compare models on your own videos, from raw clip to score table.

  python scripts/run.py clip.mp4 --models gpt,opus -o out/my-test
  python scripts/run.py clip.mp4 --answer mymodel=answer.md --models gpt -o out/my-test

Per clip: strip metadata, measure with tools, let each model analyze the clip on its own,
have the referee write a reference, transcribe every answer into the same fields, then score.
Models are configured in agents.yaml.

Every finished step is kept in the output folder. Run the same command again to continue
after a failure, or add a model later: it is judged against the reference already there.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import facts  # noqa: E402
from aggregate import aggregate  # noqa: E402
from breakdown import errors  # noqa: E402
from measure import measure, probe  # noqa: E402
from scoring import VERSION, WEIGHTS  # noqa: E402

PROMPTS = ROOT / "docs/prompts"
RULES = {"docs/annotation.md": "annotation.md", "docs/eval.md": "eval.md", "docs/taxonomy.md": "taxonomy.md",
         "docs/prompts/judge.md": "judge.md", "schema/truth.schema.json": "truth.schema.json",
         "tests/fixtures/pilot.yaml": "example.yaml"}
NAMES = {"edit": "Editing", "production": "Visual form", "narrative": "Story", "identity": "Subjects",
         "visual": "Camera", "motion": "Actions", "packaging": "Graphics", "audio": "Audio", "sync": "AV sync"}
CHECK = """import sys, yaml
sys.path.insert(0, {scripts!r})
from breakdown import errors
found = errors(yaml.safe_load(open(sys.argv[1], encoding="utf-8")), {duration}, {fps}, prediction={prediction})
print("\\n".join(found) if found else "valid")
"""


class Stop(Exception):
    """A step failed. What is already on disk stays, so the next run continues from there."""


def say(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def fill(template: str, **values) -> str:
    """Replace {NAME} placeholders. str.format would trip over the FFmpeg examples."""
    for key, value in values.items():
        template = template.replace("{" + key + "}", str(value))
    return template


RUNNING: set[subprocess.Popen] = set()
CANCELLED = threading.Event()


def cancel():
    """Stop paying for agents that are still running."""
    CANCELLED.set()
    for process in list(RUNNING):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def call(agent: dict, prompt: str, folder: Path, timeout: int) -> tuple[str, dict]:
    """Run one agent in its folder. Returns its final text and the run record."""
    command = [fill(str(x), prompt=prompt, timeout=timeout) for x in agent["command"]]
    if CANCELLED.is_set():
        raise Stop("cancelled")
    start = time.time()
    with open(folder / "agent.log", "w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=log, text=True, start_new_session=True)
        RUNNING.add(process)
        try:
            out, _ = process.communicate(timeout=timeout)
            status = "ok" if process.returncode == 0 else f"exit {process.returncode}"
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            out, _ = process.communicate()
            status = "timeout"
        finally:
            RUNNING.discard(process)
    meta = {"status": status, "seconds": round(time.time() - start)}
    kind, _, name = agent.get("output", "stdout").partition(":")
    text = out or ""
    if kind == "file":
        text = (folder / name).read_text(encoding="utf-8") if (folder / name).exists() else ""
    elif kind == "claude-json":
        try:
            reply = json.loads(out)
            text = reply.get("result") or ""
            meta["cost_usd"] = reply.get("total_cost_usd")
            if reply.get("is_error") and status == "ok":
                meta["status"] = "error"
        except (json.JSONDecodeError, AttributeError):
            text = ""
    if not text.strip() and meta["status"] == "ok":
        meta["status"] = "empty"
    if meta["status"] != "ok":
        tail = (folder / "agent.log").read_text(encoding="utf-8", errors="replace")[-600:] or (out or "")[-600:]
        meta["error"] = tail.strip()
    return text, meta


def contestant_prompt(info: dict) -> str:
    """What every contestant receives: the task, the facts table and the input note."""
    shape = "竖屏" if info["height"] > info["width"] else "横屏" if info["width"] > info["height"] else "方屏"
    parts = [(PROMPTS / name).read_text(encoding="utf-8").strip() for name in ("baseline.md", "facts.md", "baseline_input.md")]
    return fill("\n\n".join(parts), DURATION=f"{info['duration']:.2f}", FPS=f"{info['fps']:g}",
                SHAPE=f"{shape} {info['width']}x{info['height']}", AUDIO="带音轨" if info["audio"] else "没有音轨")


class Clip:
    """One video and its files, in the layout scripts/aggregate.py reads."""

    def __init__(self, source: Path, run: Path, args, config: dict):
        self.source, self.run, self.args, self.agents = source, run, args, config["agents"]
        self.id = re.sub(r"[^a-z0-9]+", "_", source.stem.lower()).strip("_")
        if not source.stem.isascii():  # keep names such as 视频1 and 影片1 apart
            self.id = f"{self.id or 'clip'}_{hashlib.sha256(source.stem.encode()).hexdigest()[:6]}"
        self.referee = self.agents[args.referee]
        self.video = run / "videos" / f"{self.id}.mp4"
        self.measured = run / "measure" / self.id
        self.answers = run / "answers" / self.id
        self.truth = run / "truth" / f"{self.id}.yaml"
        self.judged = run / "judged" / self.id

    def todo(self) -> dict:
        """Agent calls still needed, for the preview."""
        return {
            "answers": [m for m in self.args.models if not self.answered(m)],
            "reference": not self.truth.exists() and not self.args.truth,
            "judgments": [m for m in self.args.everyone if not (self.judged / f"{m}.pred.yaml").exists()],
        }

    def answered(self, model: str) -> bool:
        return (self.answers / f"{model}.md").exists() and read_json(self.answers / f"{model}.meta.json").get("status") == "ok"

    def prepare(self):
        mark = self.run / "videos" / f"{self.id}.sha256"
        digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        if mark.exists() and mark.read_text() != digest:
            raise Stop(f"{self.run} already holds another video called {self.id}. Use a new output folder.")
        if not self.video.exists():
            self.video.parent.mkdir(parents=True, exist_ok=True)
            part = self.video.with_suffix(".part.mp4")
            base = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(self.source), "-map", "0:v:0", "-map", "0:a:0?",
                    "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1"]
            if subprocess.run([*base, "-c", "copy", str(part)], capture_output=True).returncode:
                say(self.id, "re-encoding, this file cannot be copied into MP4")
                done = subprocess.run([*base, "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac",
                                       str(part)], capture_output=True, text=True)
                if done.returncode:
                    raise Stop(f"FFmpeg cannot read {self.source}: {done.stderr.strip()[-300:]}")
            part.replace(self.video)
            mark.write_text(digest)
        record = self.measured / "tools.json"
        if not record.exists():
            say(self.id, "measuring, this can take a few minutes")
            found = measure(self.video, self.measured)
            record.write_text(json.dumps(found), encoding="utf-8")
        found = read_json(record)
        self.info, self.tools = found["video"], found["tools"]

    def answer(self, model: str):
        if self.answered(model):
            return
        self.answers.mkdir(parents=True, exist_ok=True)
        folder = self.args.work / f"{self.id}_{model}"
        folder.mkdir()
        shutil.copy(self.video, folder / "video.mp4")
        say(self.id, model, "analyzing")
        text, meta = call(self.agents[model], contestant_prompt(self.info), folder, self.args.timeout)
        (self.answers / f"{model}.md").write_text(text, encoding="utf-8")
        (self.answers / f"{model}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        say(self.id, model, "answer", meta["status"], f"{meta['seconds']} s")

    def job(self, name: str, prediction: bool) -> Path:
        """A folder holding everything the referee may look at."""
        folder = self.args.work / f"{self.id}_{name}"
        (folder / "work").mkdir(parents=True)
        (folder / "rules").mkdir()
        for src, dst in RULES.items():
            shutil.copy(ROOT / src, folder / "rules" / dst)
        shutil.copy(self.video, folder / "video.mp4")
        shutil.copy(self.measured / "anchors.yaml", folder)
        shutil.copytree(self.measured / "sheets", folder / "sheets")
        (folder / "check.py").write_text(CHECK.format(
            scripts=str(ROOT / "scripts"), duration=self.info["duration"], prediction=prediction,
            fps=None if prediction else self.info["fps"]), encoding="utf-8")
        return folder

    def refer(self, task: str, folder: Path, **values) -> dict:
        prompt = fill((PROMPTS / task).read_text(encoding="utf-8"), DURATION=self.info["duration"],
                      FPS=f"{self.info['fps']:g}", CHECK=f"{shlex.quote(sys.executable)} check.py", SPEC=VERSION, **values)
        return call(self.referee, prompt, folder, self.args.referee_timeout)[1]

    def accept(self, made: Path, dest: Path, meta: dict, record: Path, prediction: bool):
        """Keep the referee's file only when it parses and passes the schema."""
        record.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = read_yaml(made)
            found = errors(data, self.info["duration"], None if prediction else self.info["fps"], prediction)
        except (OSError, yaml.YAMLError, KeyError, TypeError) as exc:
            found = [f"no usable file: {exc}"]
        if meta["status"] not in ("ok", "empty"):  # cut off mid-way, even if the file looks complete
            found.insert(0, "the referee did not finish.")
        meta["invalid"] = found[:10]
        record.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        if found:
            if made.exists():
                shutil.copy(made, dest.with_suffix(".rejected"))
            raise Stop(f"{self.id}: referee output rejected ({meta['status']}): {found[0]} {meta.get('error', '')}".strip())
        dest.write_text(made.read_text(encoding="utf-8"), encoding="utf-8")

    def reference(self):
        if self.truth.exists():
            return
        folder = self.job("truth", prediction=False)
        (folder / "answers").mkdir()
        models = list(self.args.everyone)
        random.SystemRandom().shuffle(models)  # the referee must not know who wrote what
        letters = [chr(65 + i) for i in range(len(models))]
        for letter, model in zip(letters, models):
            shutil.copy(self.answers / f"{model}.md", folder / f"answers/{letter}.md")
        say(self.id, "writing the reference")
        meta = self.refer("truth_task.md", folder, ID=self.id, N=len(models),
                          ANSWERS="、".join(f"`answers/{x}.md`" for x in letters),
                          DRAFTED_BY=", ".join([f"answer {x}" for x in letters] + self.tools),
                          EVIDENCE=self.args.evidence or "没有")
        meta["letters"] = dict(zip(letters, models))
        self.accept(folder / "truth.yaml", self.truth, meta, self.truth.with_suffix(".meta.json"), prediction=False)
        say(self.id, "reference ready", f"{meta['seconds']} s")

    def judge(self, model: str):
        dest = self.judged / f"{model}.pred.yaml"
        if dest.exists():
            return
        folder = self.job(f"judge_{model}", prediction=True)
        shutil.copy(self.truth, folder / "truth.yaml")
        shutil.copy(self.answers / f"{model}.md", folder / "answer.md")
        say(self.id, model, "judging")
        table, problem = self.facts(model)
        meta = self.refer("judge_task.md", folder, FACTS="valid, so the scorer reads it directly" if table
                          else f"not usable ({problem}), so transcribe every field from the text")
        meta["facts"] = problem or "used"
        made = folder / "pred.yaml"
        if table and made.exists():
            merged = facts.merge(table, read_yaml(made))
            made.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
        self.accept(made, dest, meta, self.judged / f"{model}.judge.meta.json", prediction=True)
        if (folder / "extras.md").exists():
            shutil.copy(folder / "extras.md", self.judged / f"{model}.extras.md")
        say(self.id, model, "judged", f"{meta['seconds']} s")

    def facts(self, model: str) -> tuple[dict | None, str]:
        """The ```json facts table of an answer (docs/prompts/facts.md), or why it cannot be used."""
        try:
            table = facts.extract((self.answers / f"{model}.md").read_text(encoding="utf-8"))
        except ValueError as exc:
            return None, str(exc)
        found = facts.errors(table, self.info["duration"])
        return (None, found[0]) if found else (table, "")

    def keep(self, given: Path, dest: Path, used: bool):
        """Copy a file the user gave, unless scores already depend on a different one."""
        if used and dest.read_bytes() != given.read_bytes():
            raise Stop(f"{dest} was already used for scoring and differs from {given}. Use a new output folder.")
        shutil.copy(given, dest)

    def process(self):
        self.prepare()
        for model, path in self.args.answer.items():
            self.answers.mkdir(parents=True, exist_ok=True)
            self.keep(path, self.answers / f"{model}.md", (self.judged / f"{model}.pred.yaml").exists())
            (self.answers / f"{model}.meta.json").write_text('{"status": "ok", "source": "provided"}', encoding="utf-8")
        if self.args.truth:
            found = errors(read_yaml(self.args.truth), self.info["duration"], self.info["fps"])
            if found:
                raise Stop(f"{self.args.truth}: {found[0]}")
            self.truth.parent.mkdir(parents=True, exist_ok=True)
            self.keep(self.args.truth, self.truth, self.truth.exists())
        together(self.answer, self.args.models)
        failed = [m for m in self.args.everyone if not self.answered(m)]
        if failed:
            why = read_json(self.answers / f"{failed[0]}.meta.json")
            raise Stop(f"{self.id}: no answer from {', '.join(failed)} ({why.get('status')}: {why.get('error', '')[-300:]})")
        self.reference()
        together(self.judge, self.args.everyone)


def together(step, items):
    """Run a step for every model at once. Let all finish, then raise the first failure."""
    with ThreadPoolExecutor(max(1, len(items))) as pool:
        jobs = [pool.submit(step, x) for x in items]
    for job in jobs:
        job.result()


def report(run: Path, agents: dict) -> str:
    result = aggregate(run)
    (run / "scores.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    models = result["rank"]
    show = lambda x: "–" if x is None else f"{x:.2f}"  # noqa: E731
    title = {m: agents.get(m, {}).get("name", m) for m in models}
    head = lambda first: [f"| {first} | " + " | ".join(title[m] for m in models) + " |",  # noqa: E731
                          "| :--- |" + " ---: |" * len(models)]
    lines = ["# ReaVideo Bench report", "", f"{len(result['videos'])} video(s), scored with {result['spec']}. "
             "0 to 100, higher means closer to the reference.", "", *head("Dimension (weight)")]
    for k, weight in WEIGHTS.items():
        lines.append(f"| {NAMES[k]} ({weight}%) | " + " | ".join(show(result["overall"][m][k]) for m in models) + " |")
    lines.append("| **Overall** | " + " | ".join(f"**{show(result['overall'][m]['total'])}**" for m in models) + " |")
    if len(result["videos"]) > 1:
        lines += ["", *head("Video")]
        for v in result["videos"]:
            lines.append(f"| {v} | " + " | ".join(show(result["per_video"][f"{v}/{m}"]["scores"]["total"]) for m in models) + " |")
    costs = [read_json(p).get("cost_usd") for p in run.glob("*/**/*meta.json") if not p.name.startswith(".")]
    known = [c for c in costs if c is not None]
    lines += ["", "- An AI referee wrote the reference. Nobody has checked it unless you did: read `truth/` before you trust small gaps.",
              "- Scores depend on the videos. Do not compare them with the published leaderboard or with another set of videos."]
    if len(models) == 1:
        lines.append("- Only one answer was available while writing the reference, so its score tends to be too high.")
    if known:
        lines.append(f"- Reported cost: ${sum(known):.2f} over {len(known)} calls. Tools that do not report a cost are not included.")
    text = "\n".join(lines) + "\n"
    (run / "report.md").write_text(text, encoding="utf-8")
    return text


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("videos", nargs="+", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True, help="run folder; reuse it to continue or to add models")
    p.add_argument("--models", default="", help="comma-separated names from agents.yaml")
    p.add_argument("--answer", action="append", default=[], metavar="NAME=FILE",
                   help="use an answer you already have (one video at a time)")
    p.add_argument("--truth", type=Path, help="use your own reference instead of the referee's (one video at a time)")
    p.add_argument("--evidence", help="what the creator or publisher says about how the video was made, with a link "
                   "(one video at a time)")
    p.add_argument("--referee", help="agent that writes the reference and judges")
    p.add_argument("--config", type=Path, default=ROOT / "agents.yaml")
    p.add_argument("--timeout", type=int, default=1800, help="seconds per answer")
    p.add_argument("--referee-timeout", type=int, default=2400, help="seconds per referee call")
    p.add_argument("-y", "--yes", action="store_true", help="start without asking")
    args = p.parse_args(argv)
    config = read_yaml(args.config)
    args.referee = args.referee or config["referee"]
    args.models = list(dict.fromkeys(x.strip() for x in args.models.split(",") if x.strip()))
    if any("=" not in x for x in args.answer):
        p.error("--answer takes NAME=FILE")
    args.answer = {k: Path(v) for k, v in (x.split("=", 1) for x in args.answer)}
    args.everyone = args.models + [m for m in args.answer if m not in args.models]
    unknown = [m for m in [*args.models, args.referee] if m not in config["agents"]]
    if unknown:
        p.error(f"not in {args.config}: {', '.join(unknown)}. Available: {', '.join(config['agents'])}")
    if not args.everyone:
        p.error("give --models, --answer or both")
    if set(args.answer) & set(args.models):
        p.error("the same model is in --models and --answer")
    if any(not re.fullmatch(r"[\w-]+", m) for m in args.everyone):
        p.error("model names may contain letters, digits, - and _")
    if len(args.videos) > 1 and (args.answer or args.truth or args.evidence):
        p.error("--answer, --truth and --evidence work with one video")
    missing = [str(f) for f in [*args.videos, *args.answer.values(), *([args.truth] if args.truth else [])] if not f.is_file()]
    if missing:
        p.error(f"file not found: {', '.join(missing)}")
    return args, config


def missing_tools(commands: set[str]) -> list[str]:
    gone = sorted(c for c in {"ffmpeg", "ffprobe", *commands} if not shutil.which(c))
    if "ffmpeg" not in gone:
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        if " drawtext " not in filters:
            gone.append("ffmpeg with the drawtext filter (libfreetype)")
    return gone


def main(argv=None) -> int:
    args, config = parse(argv)
    run = args.output.resolve()
    clips = [Clip(v.resolve(), run, args, config) for v in args.videos]
    if len({c.id for c in clips}) < len(clips):
        print("Two videos have the same file name. Rename one.", file=sys.stderr)
        return 2
    plan = [(c, c.todo()) for c in clips]
    commands = {str(config["agents"][m]["command"][0]) for _, t in plan for m in t["answers"]}
    calls = [sum(len(t["answers"]) for _, t in plan), sum(t["reference"] for _, t in plan), sum(len(t["judgments"]) for _, t in plan)]
    if calls[1] or calls[2]:
        commands.add(str(config["agents"][args.referee]["command"][0]))
    gone = missing_tools(commands)
    if gone:
        print("Not installed: " + ", ".join(gone), file=sys.stderr)
        return 2
    if sum(calls):
        print(f"{len(clips)} video(s), {sum(probe(c.source)['duration'] for c in clips):.0f} s in total")
        print(f"Calls to make: {calls[0]} answer(s), {calls[1]} reference(s) and {calls[2]} judgment(s) by {args.referee}")
        price = config["agents"][args.referee].get("usd_per_call")
        if price and calls[1] + calls[2]:
            print(f"Estimated referee cost: ${price * (calls[1] + calls[2]):.0f}. Answers cost extra.")
        print("The video is sent to each model's provider, and the calls are billed to your accounts.")
        if not args.yes:
            if not sys.stdin.isatty():
                print("Add --yes to start.", file=sys.stderr)
                return 2
            if input("Start? [y/N] ").strip().lower() not in ("y", "yes"):
                return 1
    run.mkdir(parents=True, exist_ok=True)
    failed = False
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # treat kill like Ctrl-C
    # Work outside the repository, so a contestant does not find references or other answers.
    args.work = Path(tempfile.mkdtemp(prefix="reavideo-"))
    try:
        with ThreadPoolExecutor(2) as pool:
            try:
                for clip, job in [(c, pool.submit(c.process)) for c in clips]:
                    try:
                        job.result()
                    except (Stop, ValueError, OSError, subprocess.CalledProcessError) as exc:
                        failed = True
                        say("STOPPED", clip.id, exc)
            except KeyboardInterrupt:
                failed = True
                cancel()
    finally:
        logs = run / "logs"
        for log in args.work.glob("*/agent.log"):
            logs.mkdir(exist_ok=True)
            shutil.copy(log, logs / f"{log.parent.name}.log")
        shutil.rmtree(args.work, ignore_errors=True)
    if failed:
        print("\nRun the same command again to continue. Finished steps are kept.", file=sys.stderr)
        return 1
    print("\n" + report(run, config["agents"]) + f"\nSaved to {run}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
