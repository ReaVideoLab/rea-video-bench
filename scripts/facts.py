"""Structured facts: the fixed-format part of an answer that is scored without a judge.

A contestant ends its Markdown answer with one ```json block (see docs/prompts/facts.md).
The fields reuse the truth schema, so the same scorer reads them:

  duration     clip length in seconds
  cuts         transitions between shots; a hard cut is a point, other types an interval
  speed        speed-change intervals
  texts        on-screen text and graphics
  sfx          sound-effect onsets in seconds
  music        {"present": bool, "bpm": number (optional)}
  sync_events  linked sound and picture events
  segments     [{"t": [start, end], "generation": ...}] covering the clip without gaps

For a wild clip, merge() copies these fields into the judge's prediction so the judge only
handles meaning. For a constructed clip they are the whole answer.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

import jsonschema

TRUTH = json.loads((Path(__file__).resolve().parents[1] / "schema/truth.schema.json").read_text(encoding="utf-8"))
COPIED = ("cuts", "speed", "texts", "sfx", "music", "sync_events")
GENERATION = TRUTH["properties"]["shots"]["items"]["properties"]["production"]["properties"]["generation"]

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["duration", *COPIED, "segments"],
    "properties": {
        "duration": {"type": "number", "exclusiveMinimum": 0},
        **{k: deepcopy(TRUTH["properties"][k]) for k in COPIED},
        "segments": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["t", "generation"],
                "properties": {
                    "t": {"type": "array", "items": {"type": "number", "minimum": 0}, "minItems": 2, "maxItems": 2},
                    "generation": GENERATION,
                },
            },
        },
    },
}
BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.S)


def errors(facts: dict, duration: float | None = None) -> list[str]:
    issues = [
        f"{'/'.join(map(str, e.absolute_path)) or 'facts'}: {e.message}"
        for e in jsonschema.Draft202012Validator(SCHEMA).iter_errors(facts)
    ]
    if issues:
        return issues
    end = duration or facts["duration"]

    def inside(t):
        a, b = t if isinstance(t, list) else (t, t)
        return 0 <= a <= b <= end + 1e-6 and (a < b or not isinstance(t, list))

    for key in ("cuts", "speed", "texts"):
        issues += [f"{key}: invalid time {x['t']}" for x in facts[key] if not inside(x["t"])]
    issues += [f"cuts: a hard cut is one point, got {x['t']}" for x in facts["cuts"]
               if x["type"] == "hard" and isinstance(x["t"], list)]
    issues += [f"sfx: invalid time {t}" for t in facts["sfx"] if not inside(t)]
    for x in facts["sync_events"]:
        issues += [f"sync_events: invalid {k} {x[k]}" for k in ("audio_t", "visual_t") if not inside(x[k])]
    at = 0
    for s in facts["segments"]:
        if abs(s["t"][0] - at) > 1e-6 or s["t"][1] <= s["t"][0]:
            issues.append(f"segments: gap or overlap at {s['t']}")
        at = s["t"][1]
    if abs(at - end) > 0.05:
        issues.append(f"segments end at {at}, clip ends at {end}")
    if "bpm" in facts["music"] and not facts["music"]["present"]:
        issues.append("music: bpm without music")
    return issues


def extract(markdown: str) -> dict:
    """The last ```json block of an answer. Raises ValueError when there is none or it is invalid."""
    blocks = BLOCK.findall(markdown)
    if not blocks:
        raise ValueError("no ```json facts block")
    try:
        return json.loads(blocks[-1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"facts block is not JSON: {exc}") from exc


def merge(facts: dict, prediction: dict) -> dict:
    """Replace the judge's transcription of the fixed-format fields with the contestant's own facts."""
    out = deepcopy(prediction)
    worded = out["texts"]
    for key in COPIED:
        out[key] = deepcopy(facts[key])
    # Style names are free text, so the judge words them like the truth, one entry per fact.
    if len(worded) == len(out["texts"]):
        for x, y in zip(out["texts"], worded):
            x.update({k: y[k] for k in ("style", "animation") if k in y})
    return out
