"""Render event comparisons without source media."""

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from scoring import align_shots, identity, iou, motion_pairs  # noqa: E402

MODELS = ("gpt", "gemini", "opus")
NAMES = ("合成标答", "GPT 6.3 Astra", "Gemini 4 Neon", "Opus 5.5")
WHITE, MUTED, LINE, BG = "#f4f4f0", "#b6c0cc", "#334156", "#101823"
COLORS = (WHITE, "#bef264", "#ff9070", "#8ecbff")
TITLES = {
    "live_edit_unboxing": "实拍开箱",
    "live_transition_outfit": "列车遮挡换装",
    "mixed_ai_tool_tutorial": "AI 工具教程",
    "ai_single_shot_mv": "AI 单镜 MV",
    "ai_story_skydive_ad": "跳伞剧情广告",
    "ai_live_mix_lipstick": "口红混剪",
    "ai_motion_transfer_cat": "猫咪动作迁移",
    "avatar_heygen": "数字人发布会",
    "live_ai_dub_vlog": "AI 配音 Vlog",
    "code_render_esfp": "代码动画 ESFP",
    "cg3d_gear_sim": "齿轮物理模拟",
    "anim2d_hair_love": "二维动画",
    "stop_motion_guacamole": "定格动画",
    "film_fan_edit_joker": "影视混剪",
    "still_motion_comic_tts": "配音漫剧",
    "live_replay_cucumber": "双刀切黄瓜",
    "live_hidden_cut_mirror": "爬进镜子",
}


def read(path):
    return yaml.load(
        path.read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    )


def highlights(gold, predictions):
    """Pick the most divergent matched example in each third of the event list."""
    matched = []
    for pred in predictions:
        _, mapping = identity(gold, pred, align_shots(gold, pred))
        matched.append(
            {i: pred["events"][j]["t"] for i, j, _ in motion_pairs(gold, pred, mapping)}
        )
    events = sorted(enumerate(gold["events"]), key=lambda pair: pair[1]["t"][0])
    groups = [[] for _ in range(3)]
    for pos, (i, event) in enumerate(events):
        ref = event["t"]
        spans = [m.get(i) for m in matched]
        hits = [iou(ref, s) if s else 0 for s in spans]
        groups[3 * pos // len(events)].append(
            (max(hits) - min(hits), event["action"], [ref, *spans])
        )
    for group in groups:
        if group:
            yield max(group, key=lambda item: item[0])[1:]


@lru_cache(None)
def font(size, latin):
    if args.font:
        return ImageFont.truetype(args.font, size)
    family = "HelveticaNeue" if latin else "STHeiti Medium"
    return ImageFont.truetype(f"/System/Library/Fonts/{family}.ttc", size, index=1)


def panel(title, part, action, spans, docs, duration, scores):
    en = args.lang == "en"
    names = ("Reference", *NAMES[1:]) if en else NAMES
    image = Image.new("RGB", (960, 960), BG)
    draw = ImageDraw.Draw(image)

    def label(x, y, value, size, color=WHITE, right=False, limit=880):
        face = font(size, value.isascii())
        while face.getlength(value) > limit:
            size -= 1
            face = font(size, value.isascii())
        draw.text((x, y), value, font=face, fill=color, anchor="rm" if right else "lm")

    label(40, 43, "rea-video-bench", 29, COLORS[1])
    label(920, 43, "2026.12.15    /    PILOT", 22, MUTED, True)
    label(40, 113, title, 49, limit=590)
    label(
        920,
        113,
        f"Action   0{part} / 03" if en else f"动作回放   0{part} / 03",
        27,
        MUTED,
        True,
    )
    draw.rounded_rectangle((24, 165, 936, 533), 22, "#1a2637")
    label(48, 214, action, 37, limit=640)
    label(909, 214, "Time range (s)" if en else "起止时间（秒）", 23, MUTED, True)
    start = min(t[0] for t in spans if t)
    end = max(t[1] for t in spans if t)

    def x(t):
        return round(278 + 412 * (t - start) / (end - start))

    for i, (name, color, span) in enumerate(zip(names, COLORS, spans)):
        y = 289 + 66 * i
        label(48, y, name, 28, color, limit=209)
        draw.rounded_rectangle((278, y - 10, 690, y + 10), 10, LINE)
        if span:
            a, b = map(x, span)
            draw.rounded_rectangle((a, y - 10, max(a + 2, b), y + 10), 9, color)
            label(909, y, f"{span[0]:.2f} – {span[1]:.2f}", 26, color, True)
        else:
            label(909, y, "No match" if en else "未匹配", 25, MUTED, True)

    label(40, 590, "All cuts" if en else "全片切点", 33)
    label(255, 590, f"0 – {duration:.2f} s", 22, MUTED)
    for x0, key in zip(
        (652, 784, 916),
        ("Cuts", "Action", "Total") if en else ("切点数", "动作分", "总分"),
    ):
        label(x0, 590, key, 25, MUTED, True)
    for i, (name, color, doc) in enumerate(zip(names, COLORS, docs)):
        y = 656 + 62 * i
        label(40, y, name, 26, color, limit=201)
        draw.line((255, y, 558, y), LINE, 4)
        for cut in doc["cuts"]:
            t = cut["t"]
            mid = sum(t) / 2 if isinstance(t, list) else t
            cx = round(255 + mid / duration * 303)
            draw.line((cx, y - 13, cx, y + 13), color, 3)
        label(652, y, str(len(doc["cuts"])), 30, color, True)
        for col, key in [(784, "motion"), (916, "total")]:
            label(col, y, f"{scores[i - 1][key]:.1f}" if i else "–", 30, color, True)
    draw.line((40, 887, 920, 887), LINE, 2)
    label(
        40,
        922,
        "Unreviewed synthetic reference. Subject or wording differences can prevent a match."
        if en
        else "标答未经人工抽查   ·   未匹配可能源于主体或动作表述差异",
        23,
        MUTED,
    )
    return image


def render(video, run, scores, output):
    vid = video["id"]
    gold = read(run / "truth" / f"{vid}.yaml")
    preds = [read(run / "judged" / vid / f"{m}.pred.yaml") for m in MODELS]
    rows = [scores[f"{vid}/{m}"]["scores"] for m in MODELS]
    frames, delays = [], []
    for part, (action, spans) in enumerate(highlights(gold, preds), 1):
        print(vid, action, spans)
        base = panel(
            TITLES[vid],
            part,
            actions[action] if args.lang == "en" else action,
            spans,
            [gold, *preds],
            video["duration"],
            rows,
        )
        base = base.quantize(colors=128, dither=Image.Dither.NONE)
        for step in range(31):
            frame = base.copy()
            cursor = round(278 + 412 * step / 30)
            draw = ImageDraw.Draw(frame)
            draw.line((cursor, 257, cursor, 511), BG, 5)
            draw.line((cursor, 257, cursor, 511), WHITE, 2)
            draw.polygon([(cursor - 7, 252), (cursor + 7, 252), (cursor, 262)], WHITE)
            frames.append(frame)
            delays.append(100 if step < 30 else 1200)
    frames[0].save(
        output / f"{vid}.gif",
        save_all=True,
        append_images=frames[1:],
        duration=delays,
        loop=0,
        optimize=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "out/run_2026-12-15")
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--font", help="Chinese TTF/OTF file (defaults to macOS system fonts)"
    )
    parser.add_argument("--video", choices=TITLES)
    parser.add_argument("--lang", choices=("en", "zh"), default="zh")
    args = parser.parse_args()
    if args.lang == "en":
        locale = ROOT / "site/locales/en"
        TITLES = {
            k: row[0]
            for k, row in json.loads((locale / "videos.json").read_text()).items()
        }
        actions = json.loads((locale / "actions.json").read_text())
    if args.output is None:
        args.output = (
            ROOT / "docs/assets" / ("replays-en" if args.lang == "en" else "replays")
        )
    args.output.mkdir(parents=True, exist_ok=True)
    scores = json.loads((args.run / "scores/per_video.json").read_text())
    for video in read(ROOT / "manifests/eval.yaml")["videos"]:
        if not (args.run / "truth" / f"{video['id']}.yaml").exists():
            continue  # not part of this run
        if not args.video or args.video == video["id"]:
            render(video, args.run, scores, args.output)
