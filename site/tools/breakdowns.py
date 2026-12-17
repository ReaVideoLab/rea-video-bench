"""Export what each model actually wrote, shot by shot, for the public site.

Reads the judged records of a run and writes site/data/breakdowns.json. Keeps the
visual description of each shot, the story beats and the subject list. Speech,
on-screen text and the raw answers stay out, as in studio.py --public-data.
"""

import argparse
import json
from pathlib import Path

from replays import ROOT, MODELS, read



def make(production):
    """How the shot was made, as codes: generation first, then AI processing."""
    gen = production.get("generation")
    processing = production.get("processing")
    extra = processing if isinstance(processing, list) else []
    return [c for c in [gen, *extra] if c and c != "unknown"]


def doc(record):
    return dict(
        shots=[
            [
                s["t"][0],
                s["t"][1],
                s.get("shot_size") if s.get("shot_size") != "unknown" else None,
                [c for c in s.get("camera") or [] if c != "unknown"],
                make(s["production"]),
                s.get("points") or [],
            ]
            for s in record.get("shots") or []
        ],
        story=record["narrative"]["points"],
        cast=[
            [c["kind"], (c.get("points") or [])[:3]]
            for c in record.get("cast") or []
            if c.get("points")
        ],
        cuts=len(record.get("cuts") or []),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=Path, default=ROOT / "out/run_2026-12-15-v0.11")
    args = p.parse_args()
    data = {}
    for v in read(ROOT / "manifests/eval.yaml")["videos"]:
        vid = v["id"]
        if not (args.run / "truth" / f"{vid}.yaml").exists():
            continue  # not part of this run
        records = [read(args.run / "truth" / f"{vid}.yaml")] + [
            read(args.run / "judged" / vid / f"{m}.pred.yaml") for m in MODELS
        ]
        data[vid] = [doc(r) for r in records]
    path = ROOT / "site/data/breakdowns.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=0) + "\n")
    print(path)


if __name__ == "__main__":
    main()
