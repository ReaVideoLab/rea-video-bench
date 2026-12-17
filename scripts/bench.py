#!/usr/bin/env python3
"""Manifest tools: validate entries, fetch media and print coverage.

  python3 scripts/bench.py score --truth gold.yaml --prediction answer.yaml
  python3 scripts/bench.py validate
  python3 scripts/bench.py fetch [--only id ...]
  python3 scripts/bench.py coverage

Reads the eval set (manifests/*.yaml).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import secrets
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "manifests"
SCHEMA = json.loads((ROOT / "schema" / "entry.schema.json").read_text(encoding="utf-8"))
TRUTH_SCHEMA = json.loads((ROOT / "schema" / "truth.schema.json").read_text(encoding="utf-8"))
METHODS = SCHEMA["$defs"]["method"]["enum"]
UA = "rea-video-bench/0.1 (dataset builder)"


def load() -> list[dict]:
    rows = []
    files = sorted(MANIFESTS.glob("*.yaml"))
    for f in files:
        for e in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("videos", []):
            e["_manifest"] = str(f.relative_to(MANIFESTS))
            rows.append(e)
    return rows


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(p: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(p)],
                       capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    s = d["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return {"width": s["width"], "height": s["height"], "fps": round(int(num) / int(den), 3),
            "duration": round(float(d["format"]["duration"]), 3)}


def check_truth(e: dict) -> list[str]:
    from breakdown import errors
    f = ROOT / e["truth"]
    if not f.is_file():
        return [f"truth file missing: {e['truth']}"]
    d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    errs = errors(d, e["duration"], e.get("fps"))
    if not isinstance(d, dict) or d.get("id") != e["id"]:
        errs.append("truth id does not match the entry")
    if e.get("truth_source") == "pending":
        errs.append("pending entries cannot link a scored truth")
    return errs


def cmd_score(a) -> int:
    from breakdown import errors
    from scoring import VERSION, diagnose, score
    try:
        g, p = [yaml.safe_load(Path(f).read_text(encoding="utf-8")) for f in (a.truth, a.prediction)]
        issues = errors(g)
        if not issues:
            issues = errors(p, g["shots"][-1]["t"][1], prediction=True)
        if issues:
            raise ValueError("; ".join(issues))
        if p.get("id", g["id"]) != g["id"]:
            raise ValueError("prediction id does not match truth")
        print(json.dumps(dict(spec=VERSION, truth_spec=g["spec"], truth_annotators=len(g["annotators"]),
                              truth_drafted_by=g.get("drafted_by", []),
                              scores=score(g, p), diagnostics=diagnose(g, p)), indent=2))
        return 0
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"score: {exc}", file=sys.stderr)
        return 1


def cmd_validate(_a) -> int:
    try:
        import jsonschema
        check = jsonschema.Draft202012Validator(SCHEMA).iter_errors
    except ImportError:
        print("install jsonschema to validate", file=sys.stderr)
        return 1
    bad = 0
    ids, group_split = set(), {}
    for e in load():
        where = f"{e['_manifest']}:{e.get('id')}"
        body = {k: v for k, v in e.items() if not k.startswith("_")}
        errs = [x.message for x in check(body)]
        if errs:
            for msg in errs:
                print(f"{where}: {msg}")
            bad += 1
            ids.add(e.get("id"))
            continue
        if e.get("id") in ids:
            errs.append("duplicate id")
        ids.add(e.get("id"))
        g = e.get("group")
        if g in group_split and group_split[g] != e.get("split"):
            errs.append(f"group {g} is in both {group_split[g]} and {e.get('split')}")
        group_split.setdefault(g, e.get("split"))
        if e.get("segments"):
            segs = e["segments"]
            if abs(segs[0][0]) > 1e-3 or abs(segs[-1][1] - e["duration"]) > 0.1:
                errs.append("segments do not cover the whole video")
            if any(abs(segs[i][1] - segs[i + 1][0]) > 1e-3 for i in range(len(segs) - 1)):
                errs.append("segments have gaps or overlaps")
        if e.get("agreement", 1) < .8:
            errs.append("agreement below 0.8")
        if e.get("tier") == "wild" and e.get("redistributable"):
            errs.append("wild entries are link-only")
        if e.get("truth"):
            errs += check_truth(e)
        for msg in errs:
            print(f"{where}: {msg}")
        bad += bool(errs)
    print(f"{len(ids)} entries, {bad} with problems")
    return 1 if bad else 0


def cmd_fetch(a) -> int:
    failed = 0
    for e in load():
        if a.only and e["id"] not in a.only:
            continue
        if not e.get("file") or not e.get("url"):
            continue
        dst = ROOT / e["file"]
        if dst.is_file() and (not e.get("sha256") or sha256(dst) == e["sha256"]):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        print(f"fetch {e['id']}")
        try:
            req = urllib.request.Request(e["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(dst, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
        except Exception as ex:  # noqa: BLE001
            print(f"  failed: {ex}")
            failed += 1
            continue
        if e.get("sha256") and sha256(dst) != e["sha256"]:
            print("  sha256 mismatch: the source changed, check before using")
            failed += 1
    return 1 if failed else 0


def cmd_coverage(_a) -> int:
    rows = load()
    print(f"{'method':22}{'id':28}{'seconds':>8}  {'video label':20}per-shot truth")
    seen = defaultdict(list)
    for e in rows:
        seen[e.get("method")].append(e)
    for m in METHODS + [None]:
        for e in seen.get(m, []):
            print(f"{str(m):22}{e['id']:28}{e['duration']:>8.1f}  {e['truth_source']:20}{e.get('truth') or '-'}")
        if m and not seen.get(m):
            print(f"{m:22}{'(missing)':28}")
    labelled = sum(e["truth_source"] != "pending" for e in rows)
    shots = sum(bool(e.get("truth")) for e in rows)
    print(f"\n{len(rows)} videos, {sum(e['duration'] for e in rows) / 60:.1f} min; "
          f"video label {labelled}/{len(rows)}, per-shot truth {shots}/{len(rows)}")
    return 0


def cmd_blind(a) -> int:
    """Keep the answer key outside the directory visible to the system."""
    rows = [e for e in load() if not a.only or e['id'] in a.only]
    if not rows or (a.only and set(a.only) - {e['id'] for e in rows}):
        print("unknown or empty selection", file=sys.stderr)
        return 1
    secrets.SystemRandom().shuffle(rows)
    dest = Path(a.o)
    try:
        dest.mkdir(parents=True, exist_ok=False)
        inputs = dest / "inputs"
        inputs.mkdir()
        key = {}
        for e in rows:
            src = ROOT / e["file"]
            if e.get("sha256") and sha256(src) != e["sha256"]:
                raise ValueError(f"{e['id']}: hash mismatch")
            name = secrets.token_hex(12) + ".mp4"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(src),
                            "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1",
                            "-map_metadata:s", "-1", "-map_chapters", "-1", "-c", "copy",
                            str(inputs / name)], check=True)
            key[name] = e["id"]
        (dest / "key.json").write_text(json.dumps(key, indent=2))
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"blind: {exc}", file=sys.stderr)
        return 1
    print(f"{len(rows)} files. Expose only {inputs} to the system.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    score = sub.add_parser("score", help="compare two canonical YAML files")
    score.add_argument("--truth", required=True)
    score.add_argument("--prediction", required=True)
    blind = sub.add_parser("blind", help="prepare anonymized local inputs in a NEW directory")
    blind.add_argument("-o", required=True)
    blind.add_argument("--only", nargs="+")
    f = sub.add_parser("fetch")
    f.add_argument("--only", nargs="*")
    sub.add_parser("coverage")
    a = ap.parse_args()
    return {"blind": cmd_blind, "score": cmd_score, "validate": cmd_validate, "fetch": cmd_fetch, "coverage": cmd_coverage}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
