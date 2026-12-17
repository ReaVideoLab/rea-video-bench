"""v0.12 scorer for canonical labels. No online judge.

score() gives the nine weighted dimensions. diagnose() gives the separate counts and errors
that explain them and never enters the total.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from itertools import combinations
from statistics import mean

VERSION = "0.12"
WEIGHTS = dict(
    edit=15, production=15, narrative=10, identity=10, visual=15, motion=15, packaging=8, audio=7, sync=5
)


def blend(values, weights=None):
    weights = weights or [1] * len(values)
    pairs = [(x, w) for x, w in zip(values, weights, strict=True) if x is not None]
    if pairs:
        return sum(x * w for x, w in pairs) / sum(w for _, w in pairs)


def overlap(a, b):
    return max(0, min(a[1], b[1]) - max(a[0], b[0]))


def iou(a, b):
    return overlap(a, b) / (max(a[1], b[1]) - min(a[0], b[0]))


def match(left, right, similarity):
    """Maximum weight one-to-one assignment (rectangular Hungarian algorithm)."""
    if len(left) > len(right):
        return [(j, i, w) for i, j, w in match(right, left, lambda b, a: similarity(a, b))]
    n, m = len(left), len(right)
    scores = [[similarity(a, b) for b in right] for a in left]
    u, v = [0.0] * (n + 1), [0.0] * (m + 1)
    owner, prev = [0] * (m + 1), [0] * (m + 1)
    for row in range(1, n + 1):
        owner[0] = row
        j = 0
        dist = [float("inf")] * (m + 1)
        seen = set()
        while owner[j]:
            seen.add(j)
            i = owner[j]
            delta = float("inf")
            for k in range(1, m + 1):
                if k in seen:
                    continue
                cost = -scores[i - 1][k - 1] - u[i] - v[k]
                if cost < dist[k]:
                    dist[k], prev[k] = cost, j
                if dist[k] < delta:
                    delta, nxt = dist[k], k
            for k in range(m + 1):
                if k in seen:
                    u[owner[k]] += delta
                    v[k] -= delta
                else:
                    dist[k] -= delta
            j = nxt
        while j:
            owner[j] = owner[prev[j]]
            j = prev[j]
    return [
        (i - 1, j - 1, scores[i - 1][j - 1])
        for j, i in enumerate(owner)
        if j and i and scores[i - 1][j - 1] > 0
    ]


def f1(a, b, sim=None):
    if not a and not b:
        return None
    hits = sum(w for _, _, w in match(a, b, sim)) if sim else sum((Counter(a) & Counter(b)).values())
    return 2 * hits / (len(a) + len(b))


def cell_score(a, b):
    y, x = divmod(a - 1, 3)
    v, u = divmod(b - 1, 3)
    dx, dy = abs(x - u), abs(y - v)
    return 0.5 ** (dx + dy) if max(dx, dy) <= 1 else 0


def text_score(a, b):
    def tokens(s):
        return re.findall(
            r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+", unicodedata.normalize("NFKC", s).casefold()
        )

    x, y = tokens(a), tokens(b)
    if not x:
        return float(not y)
    row = list(range(len(y) + 1))
    for i, t in enumerate(x, 1):
        new = [i]
        for j, s in enumerate(y, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (t != s)))
        row = new
    return max(0.0, 1 - row[-1] / len(x))


def packaging(a, b):
    if a["type"] != b["type"] or iou(a["t"], b["t"]) < 0.5:
        return 0
    parts = [cell_score(a["cell"], b["cell"]), a["added"] == b["added"]]
    if a["type"] != "subtitle" and a.get("text"):
        parts.append(text_score(a["text"], b.get("text", "")))
    parts.extend(a[k] == b.get(k) for k in ("style", "animation") if k in a and a[k] != "unknown")
    return mean(parts)


def span(t):
    return t if isinstance(t, list) else [t, t]


def cut_distance(x, y, fps):
    """Frames between a truth and a predicted transition.

    The predicted midpoint should fall inside the truth span. A prediction may run up to five
    frames longer than the truth; beyond that the excess counts as distance, so one wide
    interval cannot cover arbitrary cuts.
    """
    start, end = span(x["t"])
    s, t = span(y["t"])
    mid = (s + t) / 2
    excess = ((t - s) - (end - start)) * fps - 5
    return max((start - mid) * fps, (mid - end) * fps, excess, 0)


def between_shots(d, fps, duration):
    """Fades at the very start or end of a clip are not transitions between shots."""
    edge = 5 / fps
    return [x for x in d["cuts"] if span(x["t"])[0] > edge and span(x["t"])[1] < duration - edge]


def edit(g, p):
    fps, duration = g["fps"], g["shots"][-1]["t"][1]
    a, b = between_shots(g, fps, duration), between_shots(p, fps, duration)

    def hit(x, y):
        return cut_distance(x, y, fps)

    if a:
        timing = mean(f1(a, b, lambda x, y: hit(x, y) <= n + 1e-8) for n in (1, 3, 5))
        kind = f1(a, b, lambda x, y: hit(x, y) <= 5 + 1e-8 and x["type"] == y["type"])
    else:
        # A one-shot clip: each invented cut costs more, but one mistake is not a zero.
        timing, kind = 1 / (1 + len(b)), None
    speed = f1(g["speed"], p["speed"], lambda x, y: (x["type"] == y["type"]) * iou(x["t"], y["t"]))
    return blend([timing, kind, speed], [10, 4, 3])  # relative weights; blend() normalizes them


def whole_subjects(d):
    """Fold subjects listed as a part of another one (part_of) into that subject.

    Listing the three pieces of a cut cucumber or only the cucumber then scores the same.
    Verified subjects the truth does not list (unlisted) leave the cast, so they cost nothing.
    """
    cast = {x["id"]: x for x in d["cast"]}

    def root(i):
        while i in cast and "part_of" in cast[i]:
            i = cast[i]["part_of"]
        return i

    wholes = {i: {**x, "shots": set(x["shots"]), "points": list(x["points"])} for i, x in cast.items()
              if "part_of" not in x and not x.get("unlisted")}
    for i, x in cast.items():
        whole = wholes.get(root(i))
        if "part_of" in x and whole:
            whole["shots"] |= set(x["shots"])
            whole["points"] += [t for t in x["points"] if t not in whole["points"]]

    def rename(x):
        return {**x, **{k: root(x[k]) for k in ("subject", "target") if k in x}}

    relations = [rename(x) for x in d["relations"]]
    return {
        **d,
        "cast": [{**x, "shots": sorted(x["shots"])} for x in wholes.values()],
        "events": [rename(x) for x in d["events"]],
        "relations": [x for x in relations if x["subject"] != x["target"]],
    }


def identity(g, p, aligned):
    def tracks(d):
        return [x for x in d["cast"] if x["kind"] != "scene"]

    a, b = tracks(g), tracks(p)
    if not a and not b:
        return None, {}
    gold = [set(x["shots"]) for x in a]
    # A prediction may split one reference shot into several segments. Each segment
    # belongs to the reference shot it overlaps most, so nobody in it goes missing.
    spans = [(i, x["t"]) for i, x in enumerate(g["shots"], 1)]
    home = {j: max(spans, key=lambda x: overlap(x[1], y["t"]))[0] for j, y in enumerate(p["shots"], 1)}
    pred = [
        {i for i, j in aligned.items() if j in x["shots"]} | {home[j] for j in x["shots"]} for x in b
    ]

    def shared(i, j):
        return len(gold[i] & pred[j]) if a[i]["kind"] == b[j]["kind"] else 0

    # Break equal-overlap ties by appearance, preserving the integer ID objective.
    def affinity(i, j):
        hits = shared(i, j)
        extra = f1(a[i]["points"], b[j]["points"]) or 0
        return hits + extra / (len(a) + 1) if hits else 0

    pairs = match(range(len(a)), range(len(b)), affinity)
    mapping = {b[j]["id"]: a[i]["id"] for i, j, _ in pairs}
    count = sum(map(len, gold)) + sum(max(1, len(x)) for x in pred)
    idf = 2 * sum(shared(i, j) for i, j, _ in pairs) / count
    instances = f1(
        [(x["kind"], s) for x in a for s in x["shots"]],
        [(x["kind"], s) for x, ss in zip(b, pred) for s in ss or {0}],
    )
    appearance = f1(
        [(x["id"], t) for x in a for t in x["points"]],
        [(mapping.get(x["id"]), t) for x in b for t in x["points"]],
    )

    def relations(d, rename):
        return [(rename(x["subject"]), x["relation"], rename(x["target"])) for x in d["relations"]]

    rel = f1(relations(g, str), relations(p, mapping.get))
    return blend([instances, idf, appearance, rel], [35, 35, 20, 10]), mapping


MOTION_GAP = 0.5  # seconds between intervals that still allows a pair; calibrate on constructed clips


def motion_pairs(g, p, mapping):
    a, b = g["events"], p["events"]
    mapping = {**mapping, "@scene": "@scene", "@camera": "@camera"}

    def sim(x, y):
        if x["action"] != y["action"] or x["subject"] != mapping.get(y["subject"]):
            return 0.0
        if max(x["t"][0], y["t"][0]) - min(x["t"][1], y["t"][1]) > MOTION_GAP:
            return 0.0
        parts = [1, iou(x["t"], y["t"])]
        if "target" in x or "target" in y:
            parts.append("target" in x and x["target"] == mapping.get(y.get("target")))
        parts.extend(
            x.get(k) == y.get(k) for k in ("direction", "from_state", "to_state") if k in x or k in y
        )
        return mean(parts)

    return match(a, b, sim)


def motion(g, p, mapping):
    a, b = g["events"], p["events"]
    if not a and not b:
        return None
    pairs = motion_pairs(g, p, mapping)
    order = [
        ((a[i]["t"][0] - a[k]["t"][0]) * (b[j]["t"][0] - b[other]["t"][0]) > 0)
        for (i, j, _), (k, other, _) in combinations(pairs, 2)
        if a[i]["t"][0] != a[k]["t"][0]
    ]
    quality = 2 * sum(w for _, _, w in pairs) / (len(a) + len(b))
    return quality * (0.75 + 0.25 * mean(order)) if order else quality


def audio(g, p):
    a, b = g["lines"], p["lines"]
    words = text_score(*[" ".join(x["text"] for x in lines) for lines in (a, b)]) if a or b else None
    speakers = None
    if a or b:
        ga, pb = list(g["voices"]), list(p["voices"])

        def duration(s, t):
            return sum(overlap(x["t"], y["t"]) for x in a if x["who"] == s for y in b if y["who"] == t)

        pairs = match(ga, pb, duration)
        names = {pb[j]: ga[i] for i, j, _ in pairs}
        attribution = f1(a, b, lambda x, y: iou(x["t"], y["t"]) * (x["who"] == names.get(y["who"])))
        sources = [
            g["voices"][ga[i]] == p["voices"][pb[j]] for i, j, _ in pairs if g["voices"][ga[i]] != "unknown"
        ]
        speakers = attribution * (0.5 + 0.5 * mean(sources)) if sources else attribution
    m, n = g["music"], p["music"]
    music = None
    if m["present"] or n["present"]:
        parts = [m["present"] == n["present"]]
        if "bpm" in m:
            parts.append(abs(n.get("bpm", 0) / m["bpm"] - 1) <= 0.03000001)
        music = mean(parts)
    sfx = f1(g["sfx"], p["sfx"], lambda x, y: abs(x - y) <= 0.20000001)
    return blend([words, speakers, music, sfx], [30, 20, 25, 25])


def sync(a, b):
    if any(a[k] != b[k] for k in ("audio_event", "visual_event")):
        return 0
    offsets = [a[k] - b[k] for k in ("audio_t", "visual_t")]
    return max(0, 1 - max(abs(offsets[0]), abs(offsets[1]), abs(offsets[0] - offsets[1])) / 0.2)


VISIBLE = ("representation", "motion", "composition")
TECH = ("source", "generation", "processing", "real_material")


def same(x, y):
    if isinstance(x, list):
        return f1(x, y if isinstance(y, list) else [y]) if x or y else 1
    return x == y


def production(a, b, keys=VISIBLE):
    """Visible form is scored; technical axes need evidence in the truth and are reported apart."""
    evidence = a.get("evidence", {})
    return blend(
        [
            same(a[k], b[k])
            for k in keys
            if a[k] != "unknown" and (k in VISIBLE or k in evidence)
        ]
    )


def visual(a, b):
    x, y = a["style"], b["style"]
    parts = [f1(a["camera"], b["camera"]), f1(a["points"], b["points"])]
    if a["shot_size"] != "unknown":
        sizes = "ELS LS FS MS MCU CU ECU".split()
        parts.append(
            max(0, 1 - abs(sizes.index(a["shot_size"]) - sizes.index(b["shot_size"])) * 0.5)
            if b["shot_size"] in sizes
            else 0
        )
    parts.extend(x[k] == y[k] for k in ("look", "grade", "composition") if x[k] != "unknown")
    parts.append(blend([gold == r for gold, r in zip(x["light"], y["light"]) if gold != "unknown"]))
    return blend(parts)


def align_shots(g, p):
    a, b = g["shots"], p["shots"]
    return {
        i: max(range(1, len(b) + 1), key=lambda j: overlap(x["t"], b[j - 1]["t"])) for i, x in enumerate(a, 1)
    }


def production_over_time(g, p, keys=VISIBLE):
    methods, durations = [], []
    for x in g["shots"]:
        for y in p["shots"]:
            t = overlap(x["t"], y["t"])
            if t:
                methods.append(production(x["production"], y["production"], keys))
                durations.append(t)
    return blend(methods, durations)


def making(g, p):
    """How the clip was made, on the axes the creator or publisher has documented.

    Percent of the documented time the answer got right, got wrong or left open.
    """
    out = {}
    for axis in TECH:
        seconds = dict(right=0.0, wrong=0.0, open=0.0)
        for x in g["shots"]:
            if axis not in x["production"].get("evidence", {}) or x["production"][axis] == "unknown":
                continue
            for y in p["shots"]:
                t, said = overlap(x["t"], y["t"]), y["production"][axis]
                # "Third-party footage" is true of a film clip, just not specific.
                vague = said == "unknown" or (x["production"][axis], said) == ("film", "third_party")
                right = 0 if vague else same(x["production"][axis], said)
                seconds["right"] += t * right
                seconds["open" if vague else "wrong"] += t * (1 - right)
        whole = sum(seconds.values())
        if whole:
            out[axis] = {k: round(100 * v / whole, 1) for k, v in seconds.items()}
    return out


def contested_rules(g):
    fps = g["fps"]
    return dict(
        cuts=lambda x, y: cut_distance(x, y, fps) <= 5 + 1e-8,
        sfx=lambda x, y: abs(x - y) <= 0.20000001,
        sync_events=lambda x, y: sync(x, y) > 0,
        texts=lambda x, y: packaging(x, y) > 0,
    )


def drop_contested(g, p):
    """Items the referees could not agree on are neither rewarded nor penalized.

    Each contested truth item removes at most one matching prediction.
    """
    contested = g.get("contested", {})
    if not contested:
        return p
    p = dict(p)
    for key, rule in contested_rules(g).items():
        items = contested.get(key, [])
        if items and p[key]:
            used = {j for _, j, _ in match(items, p[key], lambda x, y: float(rule(x, y)))}
            p[key] = [y for j, y in enumerate(p[key]) if j not in used]
    return p


def comparable(g, p):
    """Both sides after the rules that decide what counts. Use this before identity()."""
    return whole_subjects(g), whole_subjects(drop_contested(g, p))


def score(g, p):
    g, p = comparable(g, p)
    a = g["shots"]
    aligned = align_shots(g, p)
    actors, mapping = identity(g, p, aligned)
    n, m = g["narrative"], p["narrative"]
    roles = (
        sum(overlap(x["t"], y["t"]) for x in n["segments"] for y in m["segments"] if x["role"] == y["role"])
        / a[-1]["t"][1]
        if n["segments"] or m["segments"]
        else None
    )
    values = dict(
        edit=edit(g, p),
        production=production_over_time(g, p),
        narrative=blend([roles, f1(n["points"], m["points"])]),
        identity=actors,
        visual=blend([visual(a[i - 1], p["shots"][j - 1]) for i, j in aligned.items()]),
        motion=motion(g, p, mapping),
        packaging=f1(g["texts"], p["texts"], packaging),
        audio=audio(g, p),
        sync=f1(g["sync_events"], p["sync_events"], sync),
    )
    # Dimensions the truth could not verify (e.g. nobody heard the audio) are not scored either way.
    for k in g.get("unscored", []):
        values[k] = None
    values["total"] = blend([values[k] for k in WEIGHTS], list(WEIGHTS.values()))
    return {k: None if v is None else round(100 * v, 2) for k, v in values.items()}


def diagnose(g, p):
    """Counts and errors reported next to the scores. None of these change the total."""
    g, p = comparable(g, p)
    fps, duration = g["fps"], g["shots"][-1]["t"][1]
    a, b = between_shots(g, fps, duration), between_shots(p, fps, duration)
    cut_pairs = match(a, b, lambda x, y: float(cut_distance(x, y, fps) <= 5 + 1e-8))
    evidenced = sum(
        x["t"][1] - x["t"][0]
        for x in g["shots"]
        if any(k in x["production"].get("evidence", {}) and x["production"][k] != "unknown" for k in TECH)
    )
    _, mapping = identity(g, p, align_shots(g, p))
    pairs = motion_pairs(g, p, mapping)
    names = {**mapping, "@scene": "@scene", "@camera": "@camera"}
    events, guessed = g["events"], p["events"]
    sync_pairs = match(g["sync_events"], p["sync_events"], sync)

    def ms(values):
        return round(1000 * mean(values), 1) if values else None

    out = dict(
        cuts_truth=len(a),
        cuts_predicted=len(b),
        cuts_missed=len(a) - len(cut_pairs),
        false_cuts_per_min=round(60 * (len(b) - len(cut_pairs)) / duration, 2),
        production_tech=production_over_time(g, p, TECH),
        production_tech_coverage=evidenced / duration,
        making=making(g, p),
        # What was done by whom, ignoring when. Localization is the IoU of the timed pairs.
        motion_recognition=f1(
            [(x["subject"], x["action"]) for x in events],
            [(names.get(y["subject"]), y["action"]) for y in guessed],
        ),
        motion_localization=mean(iou(events[i]["t"], guessed[j]["t"]) for i, j, _ in pairs) if pairs else None,
        sync_matched=len(sync_pairs),
        sync_missed=len(g["sync_events"]) - len(sync_pairs),
        sync_extra=len(p["sync_events"]) - len(sync_pairs),
        sync_audio_error_ms=ms([abs(g["sync_events"][i]["audio_t"] - p["sync_events"][j]["audio_t"]) for i, j, _ in sync_pairs]),
        sync_visual_error_ms=ms([abs(g["sync_events"][i]["visual_t"] - p["sync_events"][j]["visual_t"]) for i, j, _ in sync_pairs]),
        contested={k: len(v) for k, v in g.get("contested", {}).items()},
    )
    for k in ("production_tech", "production_tech_coverage", "motion_recognition", "motion_localization"):
        if out[k] is not None:
            out[k] = round(100 * out[k], 2)
    return out
