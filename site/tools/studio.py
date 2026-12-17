"""Build the offline pilot viewer and optional multi-dimension video reels."""

import argparse
import base64
import json
import subprocess as sp
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from replays import ROOT, MODELS, TITLES, COLORS, BG, WHITE, MUTED, read
from aggregate import aggregate, summarize
from scoring import WEIGHTS

DIMS = dict(
    zip(
        WEIGHTS, "剪辑 形式 叙事 主体 摄影 动作 包装 声音 视听同步".split(), strict=True
    )
)
TERMS = dict(
    zip(
        "hard occlusion dissolve fade wipe match morph other unknown static pan tilt zoom_in zoom_out push_in pull_out continuous overlay realistic centered warm cool photoreal hook info payoff setup cta beat drop cut flash title label subtitle person prop scene animal ELS LS FS MS MCU CU ECU".split(),
        "硬切 遮挡 叠化 淡变 擦除 匹配 转形 其他 未知 固定 横摇 纵摇 推近 拉远 前推 后拉 连续运动 叠加 写实 居中 暖调 冷调 照片质感 引入 信息展开 揭晓 铺垫 行动引导 节拍 落拍 切镜 闪光 标题 标签 字幕 人物 道具 场景 动物 大远景 远景 全身 中景 中近景 近景 特写".split(),
        strict=True,
    )
)

TERMS.update(
    dict(
        zip(
            "natural anim_2d anim_3d sfx asymmetric speech action vivid sticker push text handheld context muted pip symmetric graphic frame_by_frame turn follow pull music_change avatar full_frame key light thirds zoom slow pedestal fast mask truck template lips camera static_hold orbit mono split still_motion whip".split(),
            "自然 二维动画 三维动画 音效 非对称 语音 动作 鲜艳 贴纸 推镜 文字 手持 背景 低饱和 画中画 对称 图形 逐帧 转折 跟拍 拉镜 音乐变化 数字人 全屏 抠像 光变 三分法 变焦 慢放 升降 快放 遮罩 横移 模板 口型 运镜 定帧 环绕 单色 分屏 静图运动 甩镜".split(),
            strict=True,
        )
    )
)


def tr(v):
    if isinstance(v, list):
        return "、".join(map(tr, v))
    return TERMS.get(v, str(v))


def tracks(doc):
    lanes = {k: [] for k in DIMS}

    def add(k, t, title, detail=""):
        a, b = t if isinstance(t, list) else (t, t)
        lanes[k].append([a, b, title, detail])

    for c in doc["cuts"] + doc["speed"]:
        add("edit", c["t"], tr(c["type"]), c.get("notes", ""))
    for i, s in enumerate(doc["shots"], 1):
        p = s["production"]
        add(
            "production",
            s["t"],
            " · ".join(tr(p[k]) for k in ("representation", "motion", "composition")),
            " / ".join(
                name + tr(p[k])
                for name, k in zip(
                    ["来源 ", "生成 ", "加工 ", "真实素材 "],
                    ["source", "generation", "processing", "real_material"],
                )
            ),
        )
        style = s["style"]
        add(
            "visual",
            s["t"],
            " · ".join(
                filter(
                    None,
                    [
                        tr(s["shot_size"]),
                        tr(s["camera"]),
                        tr(style["composition"]),
                        tr(style["grade"]),
                    ],
                )
            ),
            "、".join(s["points"])
            + " / "
            + tr(style["look"])
            + " / "
            + tr(style["light"]),
        )
        cast = [c for c in doc["cast"] if i in c["shots"] and c["kind"] != "scene"]
        add(
            "identity",
            s["t"],
            f"{len(cast)} 个主体 · "
            + "、".join((c["points"] or [tr(c["kind"])])[0] for c in cast),
            " / ".join(str(c["id"]) + " · " + tr(c["points"]) for c in cast),
        )
    for s in doc["narrative"]["segments"]:
        add("narrative", s["t"], tr(s["role"]))
    for e in doc["events"]:
        add(
            "motion",
            e["t"],
            e["action"],
            "主体 "
            + str(e["subject"])
            + "  "
            + " → ".join(str(e[k]) for k in ["from_state", "to_state"] if k in e),
        )
    for e in doc["texts"]:
        add(
            "packaging",
            e["t"],
            tr(e["type"]) + " · " + (e.get("text") or "未转录"),
            f"九宫格 {e['cell']} · "
            + e.get("style", "")
            + " "
            + tr(e.get("animation", "")),
        )
    for e in doc["lines"]:
        add(
            "audio",
            e["t"],
            e["text"],
            str(e["who"]) + " · " + tr(doc["voices"].get(e["who"], "unknown")),
        )
    for t in doc["sfx"]:
        add("audio", t, "音效")
    for e in doc["sync_events"]:
        a, b = e["audio_t"], e["visual_t"]
        add(
            "sync",
            sorted([a, b]),
            f"{tr(e['audio_event'])} / {tr(e['visual_event'])}   {round((b - a) * 1000):+d} ms",
            f"声音 {a:.3f} s · 画面 {b:.3f} s",
        )
    for rows in lanes.values():
        rows.sort()
    m = doc["music"]
    notes = {
        "audio": (str(m.get("bpm", "速度未知")) + " BPM" if "bpm" in m else "有配乐")
        if m["present"]
        else "无配乐",
        "narrative": "；".join(doc["narrative"]["points"]),
        "identity": "；".join(
            f"{r['subject']} {r['relation']} {r['target']}" for r in doc["relations"]
        ),
        "edit": f"{len(doc['cuts'])} 个切点 · {len(doc['speed'])} 段变速",
    }
    return dict(lanes=lanes, notes=notes)


def waveform(src):
    raw = sp.check_output(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "8000",
            "-f",
            "f32le",
            "-",
        ]
    )
    samples = np.frombuffer(raw, dtype="<f4")
    peaks = np.max(abs(samples[: len(samples) // 600 * 600].reshape(600, -1)), axis=1)
    return (100 * peaks / max(peaks.max(), 0.001)).astype(int).tolist()


def focus(lanes):
    # Find an illustrative time, not a second scoring algorithm.
    times = sorted({(e[0] + e[1]) / 2 for lane in lanes for e in lane})

    def window(t):
        def closest(lane):
            return min(
                (e for e in lane if e[0] - 0.32 <= t <= e[1] + 0.32),
                key=lambda e: abs((e[0] + e[1]) / 2 - t),
                default=None,
            )

        return [closest(lane) for lane in lanes]

    def rank(t):
        rows = window(t)
        return (
            bool(rows[0]),
            len({e[2] if e else "" for e in rows[1:]}),
            sum(bool(e) for e in rows),
        )

    t = max(times, key=rank, default=0)
    return [round(t, 3), window(t)]


GROUPS = {
    "实拍": [
        "live_edit",
        "live_transition_fx",
        "live_speed_replay",
        "live_hidden_cut",
    ],
    "AI 生成": [
        "ai_single_shot",
        "ai_multi_shot_story",
        "ai_motion_transfer",
        "avatar",
    ],
    "实拍和 AI 混合": ["live_screen_ai_mixed", "ai_live_mix", "live_ai_processed"],
    "动画和渲染": ["code_render", "cg_3d", "anim_2d", "stop_motion"],
    "二次剪辑": ["film_edit", "still_motion_tts"],
}


def comparison_frame(path, frame):
    """Decode adjacent original frames directly, without proxy resampling."""
    jpeg = sp.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-vf",
            f"select=eq(n\\,{frame})",
            "-frames:v",
            "1",
            "-q:v",
            "2",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-",
        ]
    )
    if not jpeg:
        raise ValueError(f"Missing frame {frame} of {path}")
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def poster(src, vid, duration):
    # Local contact sheets only. Embed the frame so score pages work offline.
    seconds = {
        "live_transition_outfit": 6.2,
        "ai_motion_transfer_cat": 7.7,
        "ai_single_shot_mv": 8.5,
        "stop_motion_guacamole": 12.5,
        "ai_story_skydive_ad": 19.0,
    }
    return still(src, seconds.get(vid, duration * 0.36))


def still(src, second):
    img = sp.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(second),
            "-i",
            str(src),
            "-frames:v",
            "1",
            "-vf",
            "scale=600:600:force_original_aspect_ratio=decrease",
            "-q:v",
            "3",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-",
        ]
    )
    return "data:image/jpeg;base64," + base64.b64encode(img).decode()


# The overview uses these dimensions' existing replay points. Show context
# on both sides of a portrait frame without cropping off subtitles.
FEATURED = {
    "live_edit_unboxing": ("audio",),
    "live_transition_outfit": ("identity", "sync"),
    "mixed_ai_tool_tutorial": ("motion",),
    "stop_motion_guacamole": ("narrative",),
    "cg3d_gear_sim": ("production", "visual"),
    "ai_live_mix_lipstick": ("packaging",),
}


def evidence_frames(src, v, picks):
    offsets = (-0.75, 0, 0.75) if v["height"] > v["width"] else (0,)
    frames = {}
    for dim in FEATURED.get(v["id"], ()):
        frames[dim] = []
        for offset in offsets:
            second = max(0, min(picks[dim][0] + offset, v["duration"] - 0.1))
            frames[dim].append([second, still(src, second)])
    return frames


def dataset(run, out, scores, *, public=False):
    for v in read(ROOT / "manifests/eval.yaml")["videos"]:
        vid = v["id"]
        if not (run / "truth" / f"{vid}.yaml").exists():
            continue  # not part of this run
        src = None if public else out / "source" / f"{vid}.mp4"
        if not public and not src.exists():
            src.parent.mkdir(exist_ok=True)
            sp.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-i",
                    str(ROOT / v["file"]),
                    "-vf",
                    "scale='min(1080,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-movflags",
                    "+faststart",
                    str(src),
                ],
                check=True,
            )
        truth = read(run / "truth" / f"{vid}.yaml")
        docs = [tracks(truth)] + [
            tracks(read(run / "judged" / vid / f"{m}.pred.yaml")) for m in MODELS
        ]
        rows = [scores[vid + "/" + m]["scores"] for m in MODELS]
        gaps = {
            k: round(max(vals) - min(vals), 2)
            for k in DIMS
            if None not in (vals := [r[k] for r in rows])
        }
        picks = {k: focus([d["lanes"][k] for d in docs]) for k in DIMS}
        order = sorted(gaps, key=gaps.get, reverse=True)
        item = dict(
            id=vid,
            title=TITLES[vid],
            group=next(g for g, methods in GROUPS.items() if v["method"] in methods),
            method=v["method"],
            content=v["content_type"],
            counts={
                k: len(truth[k])
                for k in ("cuts", "shots", "events", "texts", "lines", "sync_events")
            },
            making=[scores[vid + "/" + m]["diagnostics"].get("making", {}) for m in MODELS],
            runs=[
                {k: scores[vid + "/" + m][k] for k in ("seconds", "failed", "status")}
                for m in MODELS
            ],
            excluded=truth.get("unscored", []),
            duration=v["duration"],
            fps=v["fps"],
            portrait=v["height"] > v["width"],
            scores=[{k: row[k] for k in (*DIMS, "total")} for row in rows],
            gaps=gaps,
            order=order,
        )
        if public:
            # Export timestamps and short labels only. Never include speech,
            # on-screen text, full responses, media, paths or free-form notes.
            item.update(
                page=v["page"],
                attribution=v["attribution"],
                picks={k: [pick[0]] for k, pick in picks.items()},
                docs=[public_tracks(d) for d in docs],
            )
        else:
            item.update(
                before_after=(
                    [comparison_frame(ROOT / v["file"], n) for n in (412, 413)]
                    if vid == "ai_single_shot_mv"
                    else []
                ),
                frames=evidence_frames(src, v, picks),
                poster=poster(src, vid, v["duration"]),
                docs=docs,
                picks=picks,
                wave=waveform(src),
                answers=[
                    (run / "answers" / vid / f"{m}.md").read_text() for m in MODELS
                ],
            )
        yield item


def public_tracks(doc):
    def label(k, title):
        if k == "audio":
            return "音效" if title == "音效" else "语音"
        if k in ("packaging", "identity"):
            return title.split(" · ")[0]
        return title

    return dict(
        lanes={
            k: [[a, b, label(k, title)] for a, b, title, _ in events]
            for k, events in doc["lanes"].items()
        }
    )


def summarized(result, videos):
    """What the pages show next to the per-video results."""
    keys = ("videos", "overall", "pairs", "gaps", "rank", "rank_changes", "baselines")
    rows = {tuple(k.split("/")): r for k, r in result["per_video"].items()}
    groups = {g: [v["id"] for v in videos if v["group"] == g] for g in GROUPS}
    return {
        **{k: result[k] for k in keys},
        "by_group": {g: {m: summarize(rows, ids, m)["total"] for m in MODELS} for g, ids in groups.items()},
        "group_n": {g: len(ids) for g, ids in groups.items()},
        "diagnostics": {
            m: {k: result["diagnostics"][m][k] for k in ("cuts_missed", "false_cuts_per_min")} for m in MODELS
        },
        "run": {
            m: {"mean_seconds": round(sum(rows[v, m]["seconds"] for v in result["videos"]) / len(result["videos"]))}
            for m in MODELS
        },
    }


def export_public(result, run):
    videos = list(dataset(run, None, result["per_video"], public=True))
    summary = summarized(result, videos)
    data = dict(
        publicView=True,
        videos=videos,
        dims=DIMS,
        weights=WEIGHTS,
        models=MODELS,
        summary=summary,
    )
    path = ROOT / "site/data/results.json"
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1) + "\n"
    )
    print(path)


def reel(v, out, font):
    folder = out / "reviews"
    folder.mkdir(exist_ok=True)
    src = out / "source" / (v["id"] + ".mp4")
    names = ["合成标答", "GPT 6.3", "Gemini 4", "Opus 5.5"]
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        parts = []
        for i, key in enumerate(v["order"][:3] + ["total"]):
            sheet = Image.new("RGB", (1080, 1080), BG)
            draw = ImageDraw.Draw(sheet)

            def text(x, y, s, size, color=WHITE, w=1020, anchor="lm"):
                f = ImageFont.truetype(
                    font, size, index=int(font.endswith("STHeiti Medium.ttc"))
                )
                while f.getlength(s) > w and len(s) > 2:
                    s = s[:-2] + "…"
                draw.text((x, y), s, font=f, fill=color, anchor=anchor)

            def score(j, k):
                n = v["scores"][j][k]
                return "—" if n is None else f"{n:.1f}"

            path = tmp / f"{i}.mp4"
            cmd = ["ffmpeg", "-loglevel", "error", "-y"]
            if key != "total":
                t, events = v["picks"][key]
                start = max(0, min(t - 2.8, v["duration"] - 7))
                vertical = v["portrait"]
                x, y = (579, 55) if vertical else (33, 647)
                w = 472 if vertical else 1010
                text(x, y, f"0{i + 1} / 03    {v['title']}", 28, COLORS[1], w)
                text(
                    x,
                    y + (70 if vertical else 52),
                    f"{DIMS[key]}   ·   相差 {v['gaps'][key]:.1f} 分",
                    37,
                    WHITE,
                    w,
                )
                if not vertical:
                    text(1043, 648, f"原片 {t:.2f} 秒附近", 25, MUTED, anchor="rm")
                else:
                    text(x, 190, f"原片 {t:.2f} 秒附近  /  全片维度分", 25, MUTED)
                for j, e in enumerate(events):
                    cx = x if vertical else 22 + j * 262
                    cy = 246 + j * 184 if vertical else 751
                    cw = 470 if vertical else 248
                    draw.rounded_rectangle(
                        (cx, cy, cx + cw, cy + (168 if vertical else 246)),
                        18,
                        "#1d2a3b",
                    )
                    text(cx + 14, cy + 32, names[j], 26, COLORS[j])
                    if j:
                        text(
                            cx + cw - 14,
                            cy + 32,
                            score(j - 1, key),
                            28,
                            COLORS[j],
                            anchor="rm",
                        )
                    note = v["docs"][j]["notes"].get(key, "")
                    title = e[2] if e else "附近无标注"
                    if key == "sync" and e:
                        title = (
                            title.replace(" / ", "·")
                            .replace("   ", " ")
                            .replace(" ms", "毫秒")
                        )
                    if key == "audio" and (not e or e[2] == "音效"):
                        title = note + " · " + title
                    if key == "production" and e:
                        title = title.replace("连续运动 · ", "")
                    timing = f"{e[0]:.2f} – {e[1]:.2f} s" if e else "—"
                    if vertical:
                        text(cx + 14, cy + 83, title, 29, WHITE, cw - 28)
                        text(cx + 14, cy + 133, timing, 24, MUTED)
                    else:
                        lines = (
                            title.split(" ", 1)
                            if key == "sync"
                            else [title[n : n + 8] for n in range(0, len(title), 8)]
                        )
                        for line, s in enumerate(lines[:3]):
                            if line == 2 and len(title) > 24:
                                s = s[:7] + "…"
                            text(cx + 14, cy + 85 + 36 * line, s, 25, WHITE, cw - 24)
                        text(cx + 14, cy + 210, timing, 21, MUTED)
                text(
                    x,
                    1037,
                    "附近标注示例  /  合成标答未经人工复核"
                    if vertical
                    else "分数取自全片，示例为附近标注   ·   合成标答未经人工复核",
                    22,
                    MUTED,
                    w,
                )
                sheet.save(tmp / "card.png")
                vw, vh = (550, 1080) if vertical else (1080, 608)
                filters = f"[0:v]fps=30,scale={vw}:{vh}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={vw}:{vh}:(ow-iw)/2:(oh-ih)/2:color=0x101823,setsar=1[v];[1:v][v]overlay=shortest=1,drawbox=x=0:y={vh - 5}:w={vw}:h=5:color=0x506070:t=fill[bg];color=0xbef264:s={vw}x6:r=30[bar];[bg][bar]overlay=x='-w+w*t/7':y={vh - 6}:shortest=1[out]"
                cmd += [
                    "-ss",
                    str(start),
                    "-i",
                    str(src),
                    "-loop",
                    "1",
                    "-framerate",
                    "30",
                    "-i",
                    str(tmp / "card.png"),
                    "-filter_complex",
                    filters,
                    "-map",
                    "[out]",
                    "-map",
                    "0:a",
                    "-af",
                    "apad,afade=in:d=0.08,afade=out:st=6.82:d=0.18",
                    "-t",
                    "7",
                ]
            else:
                text(50, 65, "rea-video-bench", 28, COLORS[1])
                text(50, 142, v["title"] + "   ·   九维成绩", 48)
                for j in range(3):
                    text(
                        510 + j * 243, 235, names[j + 1], 34, COLORS[j + 1], anchor="rm"
                    )
                for n, k in enumerate([*DIMS, "total"]):
                    y = 310 + 72 * n
                    if k == "total":
                        draw.rounded_rectangle(
                            (26, y - 34, 1054, y + 34), 13, "#253445"
                        )
                    text(54, y, DIMS.get(k, "综合得分"), 31)
                    for j in range(3):
                        val = v["scores"][j][k]
                        xx = 510 + j * 243
                        if val is not None:
                            draw.line(
                                (xx - 175, y + 25, xx - 175 + 1.75 * val, y + 25),
                                COLORS[j + 1],
                                5,
                            )
                        text(xx, y - 3, score(j, k), 32, COLORS[j + 1], anchor="rm")
                text(54, 1030, "— 未计分    /    合成标答未经人工复核", 24, MUTED)
                sheet.save(tmp / "card.png")
                cmd += [
                    "-loop",
                    "1",
                    "-framerate",
                    "30",
                    "-i",
                    str(tmp / "card.png"),
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=48000:cl=stereo",
                    "-t",
                    "6",
                ]
            sp.run(
                cmd
                + [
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
                    str(path),
                ],
                check=True,
            )
            parts.append(f"file '{path.name}'")
        (tmp / "list").write_text("\n".join(parts))
        sp.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "concat",
                "-i",
                str(tmp / "list"),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(folder / (v["id"] + ".mp4")),
            ],
            check=True,
        )
        print(v["id"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--output", type=Path, default=ROOT / "local-replays")
    p.add_argument("--font", default="/System/Library/Fonts/STHeiti Medium.ttc")
    p.add_argument("--reels", action="store_true")
    p.add_argument(
        "--public-data",
        action="store_true",
        help="Export only the public score and annotation data for Vercel",
    )
    args = p.parse_args()
    result = aggregate(args.run)
    if args.public_data:
        if args.reels:
            p.error("--reels requires the offline viewer")
        export_public(result, args.run)
        raise SystemExit
    args.output.mkdir(exist_ok=True, parents=True)
    videos = list(dataset(args.run, args.output, result["per_video"]))
    if args.reels:
        for item in videos:
            reel(item, args.output, args.font)
    for item in videos:
        name = item["id"] + ".mp4"
        item["review"] = (args.output / "reviews" / name).is_file()
        item["action"] = (args.output / name).is_file()
    summary = summarized(result, videos)
    template = (ROOT / "site/src/studio.html").read_text()
    data = json.dumps(
        dict(videos=videos, dims=DIMS, weights=WEIGHTS, models=MODELS, summary=summary),
        ensure_ascii=False,
    ).replace("<", r"\u003c")
    (args.output / "studio.html").write_text(template.replace("/*DATA*/{}", data))
