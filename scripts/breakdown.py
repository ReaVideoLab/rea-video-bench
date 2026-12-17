"""Shared schema and timeline checks for truth and normalized predictions."""

from copy import deepcopy
import json
import math
from pathlib import Path

import jsonschema

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "schema/truth.schema.json").read_text())
PRED = deepcopy(SCHEMA)
for key in ("id", "truth_version", "annotators", "constraints", "fps"):
    PRED["required"].remove(key)


def errors(d, duration=None, fps=None, prediction=False):
    schema = PRED if prediction else SCHEMA
    issues = [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
        for e in jsonschema.Draft202012Validator(schema).iter_errors(d)
    ]
    if issues:
        return issues
    # Agreement is only measurable with two or more annotators; a solo truth is allowed and reported as such.
    if not prediction and len(d["annotators"]) > 1 and d.get("agreement", 0) < 0.8:
        issues.append("two or more annotators need agreement >= 0.8")
    if not prediction and len(d["annotators"]) == 1 and "agreement" in d:
        issues.append("agreement needs two or more annotators")
    if fps and abs(d["fps"] - fps) > 0.001:
        issues.append("fps differs from manifest")
    if duration is None:
        duration = d["shots"][-1]["t"][1]
    if not math.isfinite(duration) or not math.isfinite(d.get("fps", 1)):
        return ["invalid duration or fps"]

    def check_time(t, name):
        if isinstance(t, list):
            if not 0 <= t[0] < t[1] <= duration + 1e-6:
                issues.append(f"{name}: invalid interval {t}")
        elif not 0 <= t <= duration:
            issues.append(f"{name}: time out of range {t}")

    for name in ("shots", "events", "cuts", "speed", "texts", "lines"):
        for item in d[name]:
            check_time(item["t"], name)
    for item in d["sync_events"]:
        for key in ("audio_t", "visual_t"):
            check_time(item[key], key)
    for t in d["sfx"]:
        check_time(t, "sfx")
    for key in ("continuous", "lipsync"):
        for t in d.get("constraints", {}).get(key, []):
            check_time(t, key)
    for rows in (d["shots"], d["narrative"]["segments"]):
        end = 0
        for row in rows:
            check_time(row["t"], "timeline")
            if abs(row["t"][0] - end) > 1e-6:
                issues.append("timeline gap or overlap")
            end = row["t"][1]
        if rows and abs(end - duration) > 1e-6:
            issues.append("timeline must cover video")
    actors = {x["id"] for x in d["cast"] if x["kind"] != "scene"}
    if len({x["id"] for x in d["cast"]}) != len(d["cast"]):
        issues.append("duplicate cast id")
    for x in d["cast"]:
        if max(x["shots"]) > len(d["shots"]) or x["id"].startswith("@"):
            issues.append("invalid cast reference")
    parts = {x["id"]: x["part_of"] for x in d["cast"] if "part_of" in x}
    for start in parts:
        seen, at = set(), start
        while at in parts and at not in seen:
            seen.add(at)
            at = parts[at]
        if at in seen or at not in actors:
            issues.append(f"invalid part_of for {start}")
    events = {x["id"]: x for x in d["events"]}
    if len(events) != len(d["events"]):
        issues.append("duplicate event id")
    for x in d["events"]:
        if x["subject"] not in actors | {"@scene", "@camera"} or (
            "target" in x and x["target"] not in actors
        ):
            issues.append("invalid event participant")
        if "after" in x and (x["after"] not in events or events[x["after"]]["t"][0] >= x["t"][0]):
            issues.append("invalid event order")
    for r in d["relations"]:
        if not {r["subject"], r["target"]} <= actors:
            issues.append("invalid relation")
    if {x["who"] for x in d["lines"]} != set(d["voices"]):
        issues.append("voices and line speakers differ")
    if any(a["t"][0] > b["t"][0] for a, b in zip(d["lines"], d["lines"][1:])):
        issues.append("lines must be chronological")
    if "bpm" in d["music"] and (not d["music"]["present"] or not math.isfinite(d["music"]["bpm"])):
        issues.append("invalid bpm")
    for x in d["shots"]:
        prod = x["production"]
        if not prediction:
            for key in ("source", "generation", "processing", "real_material"):
                if prod[key] != "unknown" and key not in prod.get("evidence", {}):
                    issues.append(f"{key} requires evidence or unknown")
    return issues
