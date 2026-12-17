"""Local-only video comparisons. Requires FFmpeg, Pillow, OpenCV, PyYAML."""

import argparse
import json
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile

import cv2
from PIL import Image, ImageDraw, ImageFont, ImageOps

from replays import (
    ROOT,
    COLORS,
    TITLES,
    NAMES,
    BG,
    WHITE,
    MUTED,
    LINE,
    read,
    highlights,
)

FPS = 30
SIZE = 1080


@lru_cache(None)
def face(size, latin, custom):
    if custom:
        return ImageFont.truetype(custom, size)
    family = "HelveticaNeue" if latin else "STHeiti Medium"
    return ImageFont.truetype(f"/System/Library/Fonts/{family}.ttc", size, index=1)


def label(draw, x, y, text, size, color=WHITE, width=1050, anchor="lm"):
    font = face(size, text.isascii(), options.font)
    while font.getlength(text) > width:
        size -= 1
        font = face(size, text.isascii(), options.font)
    draw.text((x, y), text, font=font, fill=color, anchor=anchor)


def frame_at(cap, t):
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(
        cv2.CAP_PROP_POS_FRAMES, min(count - 1, round(t * cap.get(cv2.CAP_PROP_FPS)))
    )
    ok, frame = cap.read()
    if not ok:
        raise ValueError(f"Cannot read frame at {t}")
    return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


def layout(video, part, action, spans, cap):
    portrait = video["height"] > video["width"]
    base = Image.new("RGB", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(base)
    valid = [s for s in spans if s]
    edge = max(
        (1, 0), key=lambda k: max(s[k] for s in valid) - min(s[k] for s in valid)
    )
    which = ("开始", "结束")[edge]
    spread = max(s[edge] for s in valid) - min(s[edge] for s in valid)
    missed = 4 - len(valid)
    headline = (
        f"{missed} 家未匹配到这个动作" if missed else f"{which}时间相差 {spread:.2f} 秒"
    )
    if not missed and spread < 0.005:
        headline = "三家与标答时间一致"
    title = TITLES[video["id"]]
    if portrait:
        box = (0, 0, 558, 1080)
        label(d, 590, 50, f"0{part} / 03    {title}", 28, COLORS[1], 460)
        label(d, 590, 125, action, 53, width=465)
        label(d, 590, 198, headline, 34, width=462)
        label(d, 590, 260, f"{which}帧对照  ·  亮框表示动作中", 25, MUTED)
    else:
        box = (0, 0, 1080, 606)
        label(d, 26, 656, f"0{part} / 03    {action}", 37, width=534)
        label(d, 1054, 656, headline, 31, COLORS[1], 466, "rm")
        label(
            d, 26, 709, f"{title}    /    {which}帧对照  ·  亮框表示动作中", 24, MUTED
        )
    tracks = []
    for i, (name, color, span) in enumerate(zip(NAMES, COLORS, spans)):
        if portrait:
            x, y, w, h = 582, 296 + 172 * i, 475, 157
            tx, ty, tw, th = x + 9, y + 9, 122, 139
            lx, ly, length = x + 150, y + 38, 302
        else:
            x, y, w, h = 20 + 263 * i, 744, 251, 273
            tx, ty, tw, th = x + 9, y + 9, 233, 130
            lx, ly, length = x + 12, y + 166, 227
        d.rounded_rectangle((x, y, x + w, y + h), 17, "#1d2a3b")
        if span:
            thumb = ImageOps.fit(
                frame_at(cap, span[edge]), (tw, th), centering=(0.5, 0.41)
            )
            base.paste(thumb, (tx, ty))
        else:
            d.rectangle((tx, ty, tx + tw, ty + th), "#152030")
            label(d, tx + tw / 2, ty + th / 2, "—", 42, MUTED, anchor="mm")
        label(d, lx, ly, name, 29, color, length)
        timing = f"{span[0]:.2f} – {span[1]:.2f} s" if span else "未匹配"
        label(d, lx, ly + 45, timing, 27, WHITE if span else MUTED, length)
        tracks.append((lx, ly + 86, length, span, color, (x, y, x + w, y + h)))
    if portrait:
        label(d, 586, 1010, "合成标答未人工复核", 22, MUTED)
        label(d, 586, 1049, "未匹配也可能源于主体或表述差异", 22, MUTED)
    else:
        label(
            d,
            24,
            1048,
            "合成标答未人工复核   ·   未匹配也可能源于主体或表述差异",
            22,
            MUTED,
        )
        label(d, 1053, 1048, "rea-video-bench", 23, WHITE, anchor="rm")
    return base, box, tracks


def segment(source, dest, scene, start, stop, speed):
    base, (x, y, w, h), tracks = scene
    n = max(1, round((stop - start) * FPS / speed))
    duration = n / FPS
    # Keep original sound on the first pass. Slow motion is muted.
    audio = (
        [
            "-ss",
            str(start),
            "-i",
            str(source),
            "-af",
            f"aresample=48000,apad,afade=in:d=0.05,afade=out:st={duration - 0.1}:d=0.1",
        ]
        if speed == 1
        else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    )
    ff = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y"]
    cmd = ff + [
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1080x1080",
        "-r",
        "30",
        "-i",
        "-",
        *audio,
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ac",
        "2",
        "-ar",
        "48000",
        str(dest),
    ]
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    first = round(start * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, first)
    current = first - 1
    still = None
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for k in range(n):
            t = start + k * speed / FPS
            while current < round(t * fps):
                ok, raw = cap.read()
                current += 1
                if ok:
                    scale = min(w / raw.shape[1], h / raw.shape[0])
                    rgb = cv2.resize(
                        raw, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR
                    )
                    still = Image.fromarray(cv2.cvtColor(rgb, cv2.COLOR_BGR2RGB))
            frame = base.copy()
            frame.paste(
                still, (x + (w - still.width) // 2, y + (h - still.height) // 2)
            )
            d = ImageDraw.Draw(frame)
            d.rounded_rectangle((18, 18, 354, 75), 14, BG)
            label(
                d, 35, 46, "原速" if speed == 1 else f"{speed:g}× 慢放", 26, COLORS[1]
            )
            label(d, 333, 46, f"{t:.2f} s", 28, anchor="rm")
            if w < SIZE:
                d.rounded_rectangle((18, 1008, 273, 1060), 10, BG)
                label(d, 34, 1034, "rea-video-bench", 25)
            for left, cy, length, span, color, bounds in tracks:
                if not span:
                    continue

                def px(value):
                    return left + round(length * (value - start) / (stop - start))

                d.rounded_rectangle((left, cy - 5, left + length, cy + 5), 5, LINE)
                a, b = map(px, span)
                active = span[0] <= t <= span[1]
                if active:
                    d.rounded_rectangle(bounds, 17, outline=color, width=5)
                r = 9 if active else 5
                d.rounded_rectangle((a, cy - r, max(a + 2, b), cy + r), r, color)
                cx = px(t)
                d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), WHITE, outline=BG, width=2)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(dest)
    cap.release()


def examples(video, run):
    vid = video["id"]
    truth = read(run / "truth" / f"{vid}.yaml")
    preds = [
        read(run / "judged" / vid / f"{m}.pred.yaml") for m in ("gpt", "gemini", "opus")
    ]
    for action, spans in highlights(truth, preds):
        a = min(s[0] for s in spans if s)
        b = max(s[1] for s in spans if s)
        passes = [(1, 1.15)]
        if b - a < 4:
            passes.append((0.25 if b - a < 0.65 else 0.5, 0.45))
        yield (
            action,
            spans,
            [
                (max(0, a - pad), min(video["duration"], b + pad), speed)
                for speed, pad in passes
            ],
        )


def render(video):
    vid = video["id"]
    source = ROOT / video["file"]
    cap = cv2.VideoCapture(str(source))
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        parts = []
        for i, (action, spans, passes) in enumerate(examples(video, options.run), 1):
            scene = layout(video, i, action, spans, cap)
            for start, stop, speed in passes:
                path = tmp / f"{len(parts)}.mp4"
                segment(source, path, scene, start, stop, speed)
                parts.append(f"file '{path.name}'")
        (tmp / "list.txt").write_text("\n".join(parts))
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-i",
                str(tmp / "list.txt"),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(options.output / f"{vid}.mp4"),
            ],
            check=True,
        )
    cap.release()
    print(vid, flush=True)


def gallery(output, run):
    clips = []
    for video in read(ROOT / "manifests/eval.yaml")["videos"]:
        vid = video["id"]
        if not (output / f"{vid}.mp4").exists():
            continue
        chapters = []
        offset = 0
        for action, _, passes in examples(video, run):
            chapters.append([action, offset / FPS])
            for start, stop, speed in passes:
                offset += round((stop - start) * FPS / speed)
        clips.append([vid, TITLES[vid], chapters])
    template = Path(__file__).with_name("replay_gallery.html").read_text()
    (output / "index.html").write_text(
        template.replace("/*CLIPS*/[]", json.dumps(clips, ensure_ascii=False))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", choices=TITLES)
    parser.add_argument("--output", type=Path, default=ROOT / "local-replays")
    parser.add_argument("--run", type=Path, default=ROOT / "out/run_2026-12-15")
    parser.add_argument("--font")
    options = parser.parse_args()
    options.output.mkdir(exist_ok=True, parents=True)
    cv2.setNumThreads(1)
    for item in read(ROOT / "manifests/eval.yaml")["videos"]:
        if not (options.run / "truth" / f"{item['id']}.yaml").exists():
            continue  # not part of this run
        if not options.video or options.video == item["id"]:
            render(item)
    gallery(options.output, options.run)
