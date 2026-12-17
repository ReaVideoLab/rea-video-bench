"""Score a whole run and aggregate it as docs/eval.md section 6 describes.

Run layout (paths are arguments, nothing is written next to the inputs):
  <run>/truth/<video>.yaml              reference
  <run>/judged/<video>/<model>.pred.yaml normalized answer
  <run>/answers/<video>/<model>.meta.json optional; status != "ok" or an empty answer scores 0

  python scripts/aggregate.py out/my-test -o out/my-test/scores.json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from itertools import combinations
from pathlib import Path
from statistics import mean

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baselines  # noqa: E402
from scoring import VERSION, WEIGHTS, diagnose, score  # noqa: E402

SEED = 20261214
MANIFEST = Path(__file__).resolve().parents[1] / "manifests/eval.yaml"


def visible(paths):
    """Skip hidden files such as macOS AppleDouble copies (._name.yaml)."""
    return sorted(p for p in paths if not p.name.startswith("."))


def load(run: Path) -> dict:
    rows = {}
    for truth in visible((run / "truth").glob("*.yaml")):
        vid = truth.stem
        g = yaml.safe_load(truth.read_text(encoding="utf-8"))
        for pred in visible((run / "judged" / vid).glob("*.pred.yaml")):
            model = pred.name.split(".")[0]
            meta_file = run / "answers" / vid / f"{model}.meta.json"
            answer = meta_file.with_name(f"{model}.md")
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {"status": "ok"}
            failed = meta["status"] != "ok" or (answer.exists() and not answer.read_text(encoding="utf-8").strip())
            if failed:
                s = {k: None if k in g.get("unscored", []) else 0.0 for k in WEIGHTS}
                d = {}
            else:
                p = yaml.safe_load(pred.read_text(encoding="utf-8"))
                s, d = score(g, p), diagnose(g, p)
            rows[(vid, model)] = {"scores": s, "diagnostics": d, "failed": failed, "status": meta["status"],
                                  "seconds": meta.get("seconds")}
    return rows


def total(means: dict, weights=WEIGHTS):
    pairs = [(means[k], w) for k, w in weights.items() if means.get(k) is not None]
    return round(sum(v * w for v, w in pairs) / sum(w for _, w in pairs), 2) if pairs else None


def summarize(rows, vids, model, weights=WEIGHTS):
    """Mean of each dimension over applicable videos, then the weighted total."""
    out = {}
    for k in WEIGHTS:
        vals = [rows[(v, model)]["scores"][k] for v in vids if rows[(v, model)]["scores"][k] is not None]
        out[k] = round(mean(vals), 2) if vals else None
        out[f"n_{k}"] = len(vals)
    out["total"] = total(out, weights)
    return out


def bootstrap(rows, vids, a, b, n=1000):
    rnd = random.Random(SEED)
    diffs = []
    for _ in range(n):
        sample = [rnd.choice(vids) for _ in vids]
        x, y = summarize(rows, sample, a)["total"], summarize(rows, sample, b)["total"]
        if x is not None and y is not None:
            diffs.append(x - y)
    diffs.sort()
    point = summarize(rows, vids, a)["total"] - summarize(rows, vids, b)["total"]
    return [round(point, 2), round(diffs[int(0.025 * len(diffs))], 2), round(diffs[int(0.975 * len(diffs)) - 1], 2)]


def reading(row, k):
    """A dimension score, a diagnostic or the answer time of one result."""
    return row["scores"][k] if k in row["scores"] else row["seconds"] if k == "seconds" else row["diagnostics"].get(k)


def gap(rows, vids, a, b, k, n=1000):
    """Mean paired difference a - b of one reading, its 95% bootstrap interval and the videos behind it."""
    pairs = [(reading(rows[(v, a)], k), reading(rows[(v, b)], k)) for v in vids]
    diffs = [x - y for x, y in pairs if x is not None and y is not None]
    if not diffs:
        return None
    rnd = random.Random(SEED)
    means = sorted(mean(rnd.choices(diffs, k=len(diffs))) for _ in range(n))
    return [round(x, 2) for x in (mean(diffs), means[int(0.025 * n)], means[int(0.975 * n) - 1])] + [len(diffs)]


def order_by_total(rows, vids, models, weights=WEIGHTS):
    return sorted(models, key=lambda m: -summarize(rows, vids, m, weights)["total"])


def rank_changes(rows, vids, models, rank):
    """Which single dimension or video the order of the models depends on."""
    orders = {
        "without_dimension": {k: order_by_total(rows, vids, models, {d: w for d, w in WEIGHTS.items() if d != k}) for k in WEIGHTS},
        "without_video": {v: order_by_total(rows, [x for x in vids if x != v], models) for v in vids} if len(vids) > 1 else {},
    }
    return {name: {k: order for k, order in found.items() if order != rank} for name, found in orders.items()}


def floor(run: Path, vids):
    """What an answer scores without looking at the video."""
    rows = {}
    for v in vids:
        g = yaml.safe_load((run / "truth" / f"{v}.yaml").read_text(encoding="utf-8"))
        for name, p in baselines.answers(g["shots"][-1]["t"][1]).items():
            rows[(v, name)] = {"scores": score(g, p)}
    return {name: summarize(rows, vids, name) for name in dict.fromkeys(n for _, n in rows)}


def diagnostic_means(rows, vids, model):
    keys = sorted({k for v in vids for k, x in rows[(v, model)]["diagnostics"].items() if not isinstance(x, dict)})
    out = {}
    for k in keys:
        vals = [rows[(v, model)]["diagnostics"].get(k) for v in vids]
        vals = [x for x in vals if x is not None]
        out[k] = round(mean(vals), 2) if vals else None
    return out


def aggregate(run: Path, calibration: dict | None = None) -> dict:
    """calibration: output of `constructed.py calibrate` for the referee that wrote the truth."""
    rows = load(run)
    models = sorted({m for _, m in rows})
    complete = {v for v, _ in rows if all((v, m) in rows for m in models)}
    # Resampling draws by position, so keep the manifest order used by every published run.
    order = [e["id"] for e in yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))["videos"]]
    vids = [v for v in order if v in complete] + sorted(complete - set(order))
    overall = {m: summarize(rows, vids, m) for m in models}
    rank = sorted(models, key=lambda m: -overall[m]["total"])
    shifted = {"equal": dict.fromkeys(WEIGHTS, 1)}
    for k in WEIGHTS:
        for s in (20, -20):
            shifted[f"{k}{s:+d}%"] = {**WEIGHTS, k: WEIGHTS[k] * (1 + s / 100)}
    changes = {}
    for name, w in shifted.items():
        order = order_by_total(rows, vids, models, w)
        if order != rank:
            changes[name] = order
    untrusted = sorted(k for k, v in (calibration or {}).items() if k in WEIGHTS and not v["trusted"])
    trusted_weights = {k: w for k, w in WEIGHTS.items() if k not in untrusted}
    return {
        "spec": VERSION,
        "referee_calibrated": calibration is not None,
        "low_confidence": untrusted,
        "total_trusted_dims": {m: total(overall[m], trusted_weights) for m in models} if untrusted else None,
        "videos": vids,
        "overall": overall,
        "rank": rank,
        "pairs": {f"{a}-{b}": bootstrap(rows, vids, a, b) for a, b in combinations(models, 2)},
        "gaps": {k: {f"{a}-{b}": gap(rows, vids, a, b, k) for a, b in combinations(models, 2)}
                 for k in (*WEIGHTS, "cuts_missed", "false_cuts_per_min", "seconds")},
        "rank_changes_under_weight_shift": changes,
        "rank_changes": rank_changes(rows, vids, models, rank),
        "baselines": floor(run, vids),
        "diagnostics": {m: diagnostic_means(rows, vids, m) for m in models},
        "per_video": {f"{v}/{m}": rows[(v, m)] for v, m in sorted(rows)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--calibration", type=Path, help="referee calibration JSON from constructed.py calibrate")
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"{args.output} exists; choose a new file")
    calibration = None
    if args.calibration:
        calibration = json.loads(args.calibration.read_text(encoding="utf-8"))
        calibration = calibration.get("calibration", calibration)
    result = aggregate(args.run, calibration)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("overall", "rank", "pairs", "rank_changes_under_weight_shift", "rank_changes",
                                               "low_confidence", "total_trusted_dims")},
                     ensure_ascii=False, indent=1))
