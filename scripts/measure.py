"""Tool measurements for one clip, made without any contestant.

Writes <out>/anchors.yaml and <out>/sheets/*.jpg. FFmpeg and NumPy are enough for cut
candidates, sound onsets and tempo. Two optional tools add more when they are installed:
rea-video (on-screen text, stickers, speech) and whisper (speech).

  python scripts/measure.py clip.mp4 -o out/measure/clip
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import yaml

NOTE = "# 工具测量，不来自任何参评模型。时间单位秒。ASR 只作参考，唱的歌词识别率差，有烧录字幕时以字幕为准。\n"


def probe(path: Path) -> dict:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    info = json.loads(raw)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if v is None:
        raise ValueError(f"{path.name} has no video stream")
    n, d = v["r_frame_rate"].split("/")
    return {"duration": round(float(info["format"]["duration"]), 3), "fps": round(int(n) / int(d), 3),
            "width": int(v["width"]), "height": int(v["height"]),
            "audio": any(s["codec_type"] == "audio" for s in info["streams"])}


def scene_peaks(path: Path, threshold=0.10) -> list:
    log = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", str(path), "-vf", f"select='gte(scene,{threshold})',metadata=print",
         "-an", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    peaks, t = [], None
    for line in log.splitlines():
        if "pts_time:" in line:
            t = float(line.split("pts_time:")[1].split()[0])
        elif "lavfi.scene_score=" in line and t is not None:
            peaks.append([round(t, 3), round(float(line.split("=")[1]), 2)])
    return peaks


def audio_measures(path: Path, rate=22050) -> dict:
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate),
                          "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    if x.size < rate // 2 or not np.any(x):
        return {"has_audio": False}
    hop, win = 256, 1024
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (0, win)), win)[::hop]
    spec = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1))
    freqs = np.fft.rfftfreq(win, 1 / rate)
    times = np.arange(len(spec)) * hop / rate

    def onsets(band, k, gap):
        s = np.log1p(spec[:, band])
        flux = np.maximum(np.diff(s, axis=0, prepend=s[:1]), 0).sum(1)
        floor = np.convolve(flux, np.ones(31) / 31, mode="same") + k * flux.std()
        hits, last = [], -1
        for i in range(1, len(flux) - 1):
            if flux[i] > floor[i] and flux[i - 1] <= flux[i] >= flux[i + 1] and times[i] - last > gap:
                hits.append(round(float(times[i]), 2))
                last = times[i]
        return hits, flux

    full, _ = onsets(slice(None), 1.5, 0.08)
    low, low_flux = onsets(freqs < 150, 2.0, 0.15)
    db = 20 * np.log10(np.sqrt((frames**2).mean(1)) + 1e-9)
    loud = np.where(db > db.max() - 45)[0]
    # Tempo from the autocorrelation of the low band, 80-200 BPM.
    f = low_flux - low_flux.mean()
    ac = np.correlate(f, f, "full")[len(f) - 1:]
    lag = np.arange(len(ac)) * hop / rate
    ok = (lag > 0.3) & (lag < 0.75)
    return {"has_audio": True, "first_sound": round(float(times[loud[0]]), 2),
            "last_sound": round(float(times[loud[-1]]), 2), "onsets_fullband": full, "low_freq_hits": low,
            "bpm_autocorr": round(float(60 / lag[ok][np.argmax(ac[ok])]), 1) if ok.any() else None,
            "note": "起点检测分不出鼓点、人声和音效；只能说明某一刻有没有新的声音出现。"
                    "BPM 是低频能量自相关的估计，可能是真值的一半或两倍"}


def contact_sheets(path: Path, dest: Path, info: dict) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    step = max(0.2, round(info["duration"] / 240, 2))
    tall = info["height"] > info["width"]
    cols, rows, width = (6, 3, 240) if tall else (4, 4, 320)
    vf = (f"fps=1/{step},scale={width}:-2,drawtext=text='%{{pts\\:flt}}':x=4:y=4:fontsize=20:fontcolor=yellow:"
          f"box=1:boxcolor=black@0.6,tile={cols}x{rows}")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(path), "-vf", vf, "-q:v", "3",
                    str(dest / "sheet_%02d.jpg")], check=True)
    return {"dir": "sheets", "every_s": step, "grid": f"{cols}x{rows}",
            "note": "每格左上角黄字是该帧时间（秒），不属于原片"}


def rea_video(path: Path, work: Path) -> dict:
    """On-screen text, stickers and speech from rea-video. Empty when it is missing or fails."""
    if not shutil.which("rea-video"):
        return {}
    subprocess.run(["rea-video", "decompose", str(path), "-o", str(work), "--no-vlm", "--no-survey", "--no-moments"],
                   capture_output=True)
    found = work / "breakdown.json"
    if not found.exists():
        return {}
    b = json.loads(found.read_text(encoding="utf-8"))
    pack = b.get("packaging") or {}
    return {
        "text_on_screen_ocr": [[c.get(k) for k in ("t0", "t1", "text", "kind", "band")]
                               for c in pack.get("text_cues", [])],
        "stickers_detected": [{k: s[k] for k in ("t0", "t1", "kind", "bbox") if k in s}
                              for s in pack.get("stickers", [])][:60],
        "asr_sensevoice": [[s.get("start"), s.get("end"), s.get("text")]
                           for s in (b.get("speech") or {}).get("lines", [])],
    }


def whisper(path: Path, work: Path) -> dict:
    if not shutil.which("whisper"):
        return {}
    subprocess.run(["whisper", str(path), "--model", "small", "--output_dir", str(work), "--output_format", "json"],
                   capture_output=True)
    found = work / f"{path.stem}.json"
    if not found.exists():
        return {}
    w = json.loads(found.read_text(encoding="utf-8"))
    return {"asr_whisper_small": {"language": w.get("language"), "segments": [
        [round(s["start"], 2), round(s["end"], 2), s["text"].strip()] for s in w.get("segments", [])]}}


def measure(path: Path, out: Path) -> dict:
    """Write the measurements and return {"video": ..., "tools": [...]} describing what was used."""
    info = probe(path)
    work = out / "work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    rea = rea_video(path, work / "rea")
    asr = whisper(path, work / "whisper") if info["audio"] else {}
    tools = ["ffmpeg scene score", "audio onset measurement"]
    tools += ["rea-video OCR"] * bool(rea) + ["whisper ASR"] * bool(asr)
    data = {"video": {k: info[k] for k in ("duration", "fps", "width", "height")},
            "frame_diff_peaks": scene_peaks(path), "audio": audio_measures(path), **rea, **asr,
            "sheets": contact_sheets(path, out / "sheets", info),
            "not_measured": [x for x, ok in (("屏幕文字和贴纸", rea), ("语音识别", asr or rea)) if not ok]}
    shutil.rmtree(work)
    (out / "anchors.yaml").write_text(
        NOTE + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200, default_flow_style=None),
        encoding="utf-8")
    return {"video": info, "tools": tools}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    print(", ".join(measure(args.video, args.output)["tools"]))
