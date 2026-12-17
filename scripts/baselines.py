"""Answers that never look at the video. Their scores show what a number on this scale is worth.

  blank          the emptiest valid form: one fixed shot, nothing else filled in
  every_3s       a hard cut every three seconds, every shot guessed as an ordinary live-action shot
"""

from __future__ import annotations


def form(duration: float, step: float, production: dict, shot: dict) -> dict:
    times = [0.0]
    while duration - times[-1] > step + 0.5:  # no sliver at the end
        times.append(times[-1] + step)
    spans = list(zip(times, [*times[1:], duration]))
    return {
        "cuts": [{"t": t, "type": "hard"} for t in times[1:]],
        "shots": [{"t": [a, b], "points": [], "production": production, **shot} for a, b in spans],
        "speed": [], "cast": [], "relations": [], "events": [], "texts": [], "lines": [], "voices": {},
        "narrative": {"segments": [], "points": []}, "music": {"present": False}, "sfx": [], "sync_events": [],
    }


UNKNOWN = dict.fromkeys(("source", "generation", "processing", "real_material"), "unknown")


def answers(duration: float) -> dict[str, dict]:
    return {
        "blank": form(duration, duration, {**UNKNOWN, "representation": "unknown", "motion": "unknown", "composition": []},
                      {"shot_size": "unknown", "camera": ["static"], "style": {
                          "look": "unknown", "grade": "unknown", "light": ["unknown", "unknown"], "composition": "unknown"}}),
        "every_3s": form(duration, 3.0, {**UNKNOWN, "generation": "live_action", "representation": "realistic",
                                         "motion": "continuous", "composition": []},
                         {"shot_size": "MS", "camera": ["static"], "style": {
                             "look": "photoreal", "grade": "natural", "light": ["soft", "neutral"], "composition": "centered"}}),
    }
