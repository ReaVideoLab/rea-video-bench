"""Constructed clips: the answer is written by the generator, so no referee is needed.

  build      render clips from archived source groups into a NEW directory
  score      score structured answers (scripts/facts.py) against the hidden key
  calibrate  score a referee's answers and mark which dimensions it can be trusted on

  python scripts/constructed.py build out/constructed-demo --synthetic --groups 6
  python scripts/constructed.py build out/constructed-test --split test --groups 30
  python scripts/constructed.py score out/constructed-test out/answers/gpt
  python scripts/constructed.py calibrate out/constructed-test out/answers/referee -o calibration.json

--synthetic draws its footage with FFmpeg and needs no source files. Every clip is then
code_render, so it tests cuts, speed, text, sound and sync, but not production methods.

Each clip is 6 s at 30 fps. Two source groups with different production methods share a
clip only through a hard cut or a dissolve, so the method timeline is known to the frame.
Give a contestant only <bundle>/inputs and <bundle>/prompt.md. key.json holds the answers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import secrets
import shutil
import subprocess
import sys
from array import array
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, median

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import facts as facts_schema  # noqa: E402
from scoring import blend, edit, f1, match, overlap, packaging, sync  # noqa: E402

FPS, W, H, RATE = 30, 540, 960, 48000
DURATION = 6.0
N = int(DURATION * FPS)
KINDS = ("cut", "light", "dissolve", "speed", "cut", "none")
SOURCES = ("code_render", "screen_capture", "ai_video", "curated_mixkit_live_action")
# Moving FFmpeg patterns for --synthetic. Each look is one source group. The crop removes the
# running timecode that testsrc2 prints, which the answer key would not list.
PATTERNS = ("testsrc2,crop=iw:ih*0.9:0:ih*0.1", "mandelbrot=end_scale=0.01", "gradients=speed=0.12:seed=7", "sierpinski=seed=3",
            "testsrc2,crop=iw:ih*0.9:0:ih*0.1,hue=h=150", "mandelbrot=start_x=-1.2:start_y=0.2:end_scale=0.02,negate",
            "gradients=speed=0.05:seed=21:nb_colors=5", "sierpinski=type=triangle:seed=9,hue=h=90")
WORDS = ("今日推荐", "第一步", "NEW", "限时", "结果揭晓", "BEFORE", "AFTER", "注意看")
FONTS = ("/System/Library/Fonts/Hiragino Sans GB.ttc", "/System/Library/Fonts/STHeiti Medium.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
# Provisional bars a referee must clear before its wild labels count for that dimension.
THRESHOLDS = {"edit": 90, "packaging": 80, "sfx": 85, "sync": 70, "generation": 80}
MIN_CLIPS = 10  # fewer scored clips than this and the referee is not trusted on that dimension
WILD = {"edit": "edit", "packaging": "packaging", "sfx": "audio", "sync": "sync", "generation": "production_tech"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args) -> bytes:
    return subprocess.check_output(args, stderr=subprocess.PIPE)


def sources(split: str) -> dict[str, list[dict]]:
    """Archived constructed or curated groups of one split, keyed by group."""
    groups = defaultdict(list)
    for name in SOURCES:
        if not (ROOT / f"manifests/archive/{name}.yaml").exists():
            sys.exit("Source footage is not in the repository. Add --synthetic to draw it with FFmpeg.")
        for e in yaml.safe_load((ROOT / f"manifests/archive/{name}.yaml").read_text(encoding="utf-8"))["videos"]:
            label = e["label"][0] if isinstance(e["label"], list) else e["label"]
            if e.get("split") == split and (ROOT / e["file"]).exists():
                groups[e["group"]].append({**e, "generation": label})
    return dict(sorted(groups.items()))


def synthetic(folder: Path) -> dict[str, list[dict]]:
    """Draw the footage, so a fresh clone can build clips."""
    def draw(item):
        i, pattern = item
        name, path = f"pattern_{i}", folder.resolve() / f"pattern_{i}.mp4"
        head, _, rest = pattern.partition(",")
        head += f"{':' if '=' in head else '='}size={W}x{H}:rate={FPS}"
        run("ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i", head + ("," + rest if rest else ""),
            "-t", str(2 * DURATION), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(path))
        return name, [{"id": name, "file": str(path), "generation": "code_render"}]

    with ThreadPoolExecutor(4) as pool:
        return dict(pool.map(draw, enumerate(PATTERNS)))


def frames(t: float) -> int:
    return round(t * FPS)


def plan(rnd: random.Random, kind: str, base: dict, partner: dict) -> dict:
    """Everything about one clip, decided before rendering. The truth is derived from it."""
    at = frames(rnd.uniform(2.0, 4.0))
    offset = rnd.choice((-120, 0, 120))
    cue = round(at / FPS + offset / 1000, 4) if kind in ("cut", "light") else None
    beeps = [cue] if cue is not None else []
    while len(beeps) < 2:  # one linked cue at most, plus distractors
        t = round(rnd.uniform(0.5, DURATION - 0.5), 3)
        if all(abs(t - b) > 0.6 for b in beeps):
            beeps.append(t)
    text = None
    if rnd.random() < 0.5:
        start = round(rnd.uniform(0.5, 2.0), 2)
        text = {"t": [start, round(start + rnd.uniform(1.5, 3.0), 2)], "cell": rnd.randint(1, 9),
                "text": rnd.choice(WORDS)}
    bpm = rnd.choice((90, 100, 120, 128)) if rnd.random() < 0.5 else None
    return {"kind": kind, "at": at, "offset_ms": offset, "cue": cue, "beeps": sorted(beeps), "text": text, "bpm": bpm,
            "base": base, "partner": partner if kind in ("cut", "dissolve") else None}


def truth(p: dict) -> dict:
    t, kind = p["at"] / FPS, p["kind"]
    a, b = p["base"]["generation"], (p["partner"] or {}).get("generation")
    cuts, speed, sync_events = [], [], []
    segments = [{"t": [0, DURATION], "generation": a}]
    if kind == "cut":
        cuts = [{"t": t, "type": "hard"}]
    if kind == "dissolve":
        cuts = [{"t": [(p["at"] - 7) / FPS, (p["at"] + 8) / FPS], "type": "dissolve"}]
    if kind in ("cut", "dissolve"):
        segments = [{"t": [0, t], "generation": a}, {"t": [t, DURATION], "generation": b}]
    if kind == "speed":
        speed = [{"t": [t, DURATION], "type": "fast"}]
    if kind in ("cut", "light"):
        sync_events = [{"audio_t": p["cue"], "visual_t": round(t, 4), "audio_event": "sfx", "visual_event": kind}]
    texts = []
    if p["text"]:
        texts = [{"t": p["text"]["t"], "type": "title", "cell": p["text"]["cell"], "text": p["text"]["text"],
                  "added": True}]
    music = {"present": True, "bpm": p["bpm"]} if p["bpm"] else {"present": False}
    return {"duration": DURATION, "cuts": cuts, "speed": speed, "texts": texts, "sfx": p["beeps"],
            "music": music, "sync_events": sync_events, "segments": segments}


def audio_expr(p: dict) -> str:
    terms = []
    for b in p["beeps"]:
        s = round(b * RATE)
        hz = 1000 if b == p["cue"] else 2000  # the linked cue and the distractors sound different
        terms.append(f"0.3*sin(2*PI*{hz}*t)*between(n,{s},{s + 3839})")
    if p["bpm"]:
        beat = 60 / p["bpm"]
        k = 0
        while 0.25 + k * beat < DURATION - 0.1:
            s = round((0.25 + k * beat) * RATE)
            terms.append(f"0.12*sin(2*PI*60*t)*between(n,{s},{s + 2879})")
            k += 1
    return "+".join(terms)


def render(path: Path, p: dict, font: str, work: Path):
    fit = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:out_range=tv,crop={W}:{H},setsar=1,format=yuv420p"
    args = ["-stream_loop", "-1", "-i", str(ROOT / p["base"]["file"])]
    at, kind = p["at"], p["kind"]
    if p["partner"]:
        args += ["-stream_loop", "-1", "-i", str(ROOT / p["partner"]["file"])]
    if kind == "cut":
        video = (f"[0:v]{fit},trim=end_frame={at},setpts=PTS-STARTPTS[a];"
                 f"[1:v]{fit},trim=end_frame={N - at},setpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=1:a=0")
    elif kind == "dissolve":
        video = (f"[0:v]{fit},trim=end_frame={at + 8},setpts=PTS-STARTPTS,fps={FPS}[a];"
                 f"[1:v]{fit},trim=end_frame={N - at + 7},setpts=PTS-STARTPTS,fps={FPS}[b];"
                 f"[a][b]xfade=transition=fade:duration=0.5:offset={(at - 7) / FPS}")
    elif kind == "speed":
        video = (f"[0:v]{fit},split[x][y];[x]trim=end_frame={at},setpts=PTS-STARTPTS[a];"
                 f"[y]trim=start_frame={at}:end_frame={at + 2 * (N - at)},setpts=0.5*(PTS-STARTPTS),fps={FPS}[b];"
                 "[a][b]concat=n=2:v=1:a=0")
    elif kind == "light":
        video = f"[0:v]{fit},trim=end_frame={N},setpts=PTS-STARTPTS,drawbox=c=white:t=fill:enable='between(n,{at},{at + 2})'"
    else:
        video = f"[0:v]{fit},trim=end_frame={N},setpts=PTS-STARTPTS"
    if p["text"]:
        label = work / f"{path.stem}.txt"
        label.write_text(p["text"]["text"], encoding="utf-8")
        col, row = (p["text"]["cell"] - 1) % 3, (p["text"]["cell"] - 1) // 3
        a, b = p["text"]["t"]
        video += (f",drawtext=fontfile='{font}':textfile='{label}':fontsize=56:fontcolor=white:borderw=4:"
                  f"bordercolor=black:x='max(12,min({W - 12}-text_w,{col * W // 3}+({W // 3}-text_w)/2))':y={row * H // 3}+({H // 3}-text_h)/2:"
                  f"enable='between(t,{a},{b})'")
    graph = f"{video},trim=end_frame={N}[v];aevalsrc='{audio_expr(p) or '0'}':s={RATE}:d={DURATION}[s]"
    run("ffmpeg", "-nostdin", "-v", "error", "-n", *args, "-filter_complex", graph, "-map", "[v]", "-map", "[s]",
        "-map_metadata", "-1", "-frames:v", str(N), "-r", str(FPS), "-fps_mode", "cfr", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "128k", str(path))


def check(path: Path, p: dict, t: dict) -> float:
    """Re-measure the encoded file. Returns the worst sound onset error in milliseconds."""
    stamps = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "frame=best_effort_timestamp_time", "-of", "json", str(path)))["frames"]
    if len(stamps) != N or any(abs(float(x["best_effort_timestamp_time"]) - i / FPS) > 1e-4
                               for i, x in enumerate(stamps)):
        raise ValueError("unexpected frame timestamps")
    thumbs = run("ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", "scale=16:16:flags=area,format=gray",
                 "-f", "rawvideo", "-")
    tiles = [thumbs[i * 256:(i + 1) * 256] for i in range(N)]
    diff = [0] + [sum(abs(x - y) for x, y in zip(a, b)) for a, b in zip(tiles, tiles[1:])]
    at = p["at"]
    if p["kind"] == "cut" and diff[at] < 2 * median(diff) + 256 or p["kind"] == "cut" and diff[at] != max(diff):
        raise ValueError("cut is not the largest frame change")
    if p["kind"] == "light" and min(sum(tiles[i]) / 256 for i in range(at, at + 3)) < 200:
        raise ValueError("flash frames are not bright")
    pcm = array("h", run("ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(RATE),
                         "-f", "s16le", "-"))
    if sys.byteorder != "little":
        pcm.byteswap()
    worst = 0.0
    for b in t["sfx"]:
        lo = round((b - 0.01) * RATE)
        onset = next((i for i in range(lo, lo + round(0.03 * RATE)) if abs(pcm[i]) > 6500), None)
        if onset is None:
            raise ValueError(f"no sound onset near {b}")
        worst = max(worst, abs(onset / RATE - b) * 1000)
    if worst > 2:
        raise ValueError(f"sound onset off by {worst:.2f} ms")
    return round(worst, 3)


def build(dest: Path, split: str, groups: int, per_group: int, seed: int, font: str, drawn: bool = False):
    if drawn:
        split = "synthetic"
        if groups > len(PATTERNS):
            raise ValueError(f"--synthetic has {len(PATTERNS)} source groups, asked for {groups}. Raise --per-group instead")
        pool = {f"pattern_{i}": [{"generation": "code_render"}] for i in range(len(PATTERNS))}
    else:
        pool = sources(split)
    if len(pool) < groups:
        raise ValueError(f"{split} has {len(pool)} source groups here, asked for {groups}. "
                         "The footage is not in the repository; add --synthetic to build without it")
    rnd = random.Random(seed)
    # Take groups in turn from each production method so the largest one does not dominate.
    by_method = defaultdict(list)
    for g in sorted(pool):
        by_method[pool[g][0]["generation"]].append(g)
    for names in by_method.values():
        rnd.shuffle(names)
    order = [names[i] for i in range(max(map(len, by_method.values())))
             for _, names in sorted(by_method.items()) if i < len(names)]
    chosen = order[:groups]
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "inputs").mkdir()
    work = dest / ".work"
    work.mkdir()
    if drawn:
        pool = synthetic(work)
    prompt = [ROOT / "docs/prompts/baseline.md", ROOT / "docs/prompts/facts.md"]
    (dest / "prompt.md").write_text("\n\n".join(x.read_text(encoding="utf-8") for x in prompt), encoding="utf-8")
    key = {"seed": seed, "split": split, "fps": FPS, "clips": {}}
    k = 0
    for group in chosen:
        base = rnd.choice(pool[group])
        for _ in range(per_group):
            kind = KINDS[k % len(KINDS)]
            k += 1
            for attempt in range(4):
                others = [g for g in pool if g != group and (drawn or pool[g][0]["generation"] != base["generation"])]
                partner = rnd.choice(pool[rnd.choice(others)]) if others else None
                if kind in ("cut", "dissolve") and partner is None:
                    kind = "light"
                p = plan(rnd, kind, base, partner)
                t = truth(p)
                name = secrets.token_hex(10)
                path = dest / "inputs" / f"{name}.mp4"
                try:
                    render(path, p, font, work)
                    error_ms = check(path, p, t)
                    break
                except (ValueError, subprocess.CalledProcessError) as exc:
                    path.unlink(missing_ok=True)
                    if attempt == 3:
                        raise ValueError(f"{group}/{kind}: {exc}") from exc
            key["clips"][name] = {
                "truth": t, "kind": kind, "group": group, "offset_ms": p["offset_ms"],
                "sources": [x["id"] for x in (p["base"], p["partner"]) if x], "sha256": digest(path),
                "onset_error_ms": error_ms,
            }
    shutil.rmtree(work, ignore_errors=True)
    (dest / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    kinds = defaultdict(int)
    for c in key["clips"].values():
        kinds[c["kind"]] += 1
    print(f"{len(key['clips'])} clips from {groups} groups in {dest / 'inputs'}: {dict(kinds)}")


def evaluate(g: dict, p: dict) -> dict:
    """Constructed-track scores, 0-100. None when neither side has anything to score."""
    shim = {"fps": FPS, "shots": [{"t": [0, g["duration"]]}]}
    out = {"edit": edit({**shim, "cuts": g["cuts"], "speed": g["speed"]}, {"cuts": p["cuts"], "speed": p["speed"]})}
    out["packaging"] = f1(g["texts"], p["texts"], packaging)
    out["sfx"] = f1(g["sfx"], p["sfx"], lambda x, y: abs(x - y) <= 0.20000001)
    m, n = g["music"], p["music"]
    out["music"] = None
    if m["present"] or n["present"]:
        parts = [m["present"] == n["present"]]
        if "bpm" in m:
            parts.append(abs(n.get("bpm", 0) / m["bpm"] - 1) <= 0.03000001)
        out["music"] = mean(parts)
    out["sync"] = f1(g["sync_events"], p["sync_events"], sync)
    right = sum(overlap(a["t"], b["t"]) for a in g["segments"] for b in p["segments"]
                if a["generation"] == b["generation"])
    out["generation"] = right / g["duration"]
    out = {k: None if v is None else round(100 * v, 2) for k, v in out.items()}
    pairs = match(g["sync_events"], p["sync_events"], sync)
    out["false_cuts"] = len(p["cuts"]) if not g["cuts"] else None
    out["sync_signed_error_ms"] = (
        round(1000 * mean((p["sync_events"][j]["audio_t"] - p["sync_events"][j]["visual_t"])
                          - (g["sync_events"][i]["audio_t"] - g["sync_events"][i]["visual_t"]) for i, j, _ in pairs), 1)
        if pairs else None)
    return out


def load_answer(answers: Path, name: str):
    for suffix, read in ((".json", json.loads), (".md", facts_schema.extract)):
        f = answers / f"{name}{suffix}"
        if f.exists():
            return read(f.read_text(encoding="utf-8"))
    raise FileNotFoundError(name)


def summarize(bundle: Path, answers: Path) -> dict:
    key = json.loads((bundle / "key.json").read_text(encoding="utf-8"))
    rows, failures = {}, {}
    seconds, right = defaultdict(float), defaultdict(float)
    for name, clip in key["clips"].items():
        if digest(bundle / "inputs" / f"{name}.mp4") != clip["sha256"]:
            raise ValueError(f"{name}: clip changed")
        g = clip["truth"]
        try:
            p = load_answer(answers, name)
            issues = facts_schema.errors(p, g["duration"])
            if issues:
                raise ValueError("; ".join(issues[:3]))
        except (OSError, ValueError) as exc:
            failures[name] = str(exc)
            p = {"duration": g["duration"], "cuts": [], "speed": [], "texts": [], "sfx": [],
                 "music": {"present": False}, "sync_events": [], "segments": [{"t": [0, g["duration"]], "generation": "unknown"}]}
        row = evaluate(g, p)
        if name in failures:  # a failed answer scores 0 wherever the truth has something to score
            row = {k: v if k in ("false_cuts", "sync_signed_error_ms") else 0 if v is not None or k == "edit" else None
                   for k, v in row.items()}
        rows[name] = {"kind": clip["kind"], "group": clip["group"], **row}
        for a in g["segments"]:
            seconds[a["generation"]] += a["t"][1] - a["t"][0]
            right[a["generation"]] += sum(overlap(a["t"], b["t"]) for b in p["segments"] if b["generation"] == a["generation"])
    dims = list(THRESHOLDS) + ["music"]

    def avg(key_, subset):
        vals = [r[key_] for r in subset if r.get(key_) is not None]
        return (round(mean(vals), 2), len(vals)) if vals else (None, 0)

    means = {k: avg(k, rows.values()) for k in dims}
    by_kind = {kind: {k: avg(k, [r for r in rows.values() if r["kind"] == kind])[0] for k in dims}
               for kind in sorted({r["kind"] for r in rows.values()})}
    recall = {c: round(100 * right[c] / seconds[c], 2) for c in sorted(seconds)}
    one_shot = [r["false_cuts"] for r in rows.values() if r["false_cuts"] is not None]
    signed = [r["sync_signed_error_ms"] for r in rows.values() if r["sync_signed_error_ms"] is not None]
    return {
        "clips": len(rows), "groups": len({r["group"] for r in rows.values()}), "failures": failures,
        "means": {k: v[0] for k, v in means.items()}, "n": {k: v[1] for k, v in means.items()},
        "by_kind": by_kind, "generation_recall": recall,
        "generation_macro": round(mean(recall.values()), 2) if recall else None,
        "one_shot_clips_with_false_cuts": f"{sum(x > 0 for x in one_shot)}/{len(one_shot)}",
        "sync_mean_signed_error_ms": round(mean(signed), 1) if signed else None,
        "per_clip": rows,
    }


def calibrate(summary: dict) -> dict:
    """Per dimension: the referee's constructed score and whether its wild labels count."""
    out = {}
    for k, bar in THRESHOLDS.items():
        value = summary["means"][k]
        out[WILD[k]] = {"constructed_dim": k, "score": value, "threshold": bar, "n": summary["n"][k],
                        "trusted": value is not None and value >= bar and summary["n"][k] >= MIN_CLIPS}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("bundle", type=Path)
    b.add_argument("--split", default="dev", choices=("dev", "test", "private"))
    b.add_argument("--synthetic", action="store_true", help="draw the footage with FFmpeg instead of using source files")
    b.add_argument("--groups", type=int, help="source groups (default 30, or 8 with --synthetic)")
    b.add_argument("--per-group", type=int, default=2)
    b.add_argument("--seed", type=int, default=20261216)
    b.add_argument("--font", default=next((f for f in FONTS if Path(f).exists()), None))
    for name in ("score", "calibrate"):
        s = sub.add_parser(name)
        s.add_argument("bundle", type=Path)
        s.add_argument("answers", type=Path)
        s.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    try:
        if args.cmd == "build":
            if not args.font:
                parser.error("no CJK font found; pass --font")
            build(args.bundle, args.split, args.groups or (len(PATTERNS) if args.synthetic else 30), args.per_group,
                  args.seed, args.font, args.synthetic)
        else:
            result = summarize(args.bundle, args.answers)
            if args.cmd == "calibrate":
                result = {"calibration": calibrate(result), "summary": {k: v for k, v in result.items() if k != "per_clip"}}
            text = json.dumps(result, ensure_ascii=False, indent=1)
            if args.output:
                args.output.write_text(text + "\n", encoding="utf-8")
            print(text if not args.output else json.dumps(result.get("calibration", result.get("means")), indent=1))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
