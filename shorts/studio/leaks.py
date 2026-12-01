"""Where viewers left: the platform's retention curve mapped onto the video's beats.

The retention graph is a list of fractions still watching. Its time axis is not documented reliably, so
`axis()` calibrates it: of the two readings in use (the points span the whole video, or one point per
second with the last value held to the end) it keeps the one whose area under the curve matches the
platform's own average watch time. `error` says how well it matched (None when nothing to check against).
"""

TOLERANCE = 0.25        # beyond this relative error neither reading is trusted


def _area(points, step, duration, hold_tail):
    if len(points) < 2:
        return (points[0] if points else 0.0) * duration
    area = sum((points[i] + points[i + 1]) / 2 for i in range(len(points) - 1)) * step
    covered = step * (len(points) - 1)
    if hold_tail and duration > covered:
        area += points[-1] * (duration - covered)
    return area


def axis(points, duration, avg_watch_s=None):
    """{"step": seconds per point, "basis": "full_span"|"per_second", "error": relative error or None}."""
    span = {"step": duration / max(1, len(points) - 1), "basis": "full_span"}
    if not avg_watch_s or len(points) < 2:
        return {**span, "error": None}
    candidates = [(span, _area(points, span["step"], duration, False))]
    if len(points) - 1 < duration:
        candidates.append(({"step": 1.0, "basis": "per_second"}, _area(points, 1.0, duration, True)))
    best, area = min(candidates, key=lambda c: abs(c[1] - avg_watch_s))
    return {**best, "error": round(abs(area - avg_watch_s) / avg_watch_s, 3)}


def at(points, step, t):
    """Fraction still watching at t seconds (linear between points, the last value held after the curve)."""
    if not points:
        return None
    x = max(0.0, t / step)
    i = int(x)
    if i >= len(points) - 1:
        return points[-1]
    return points[i] + (points[i + 1] - points[i]) * (x - i)


def beats(timeline, story_beats, fps):
    """[{i, kind, start, end, vo}] in seconds from the rendered timeline, with each beat's narration."""
    out = []
    for i, b in enumerate(timeline):
        vo = (story_beats[i].get("vo") if i < len(story_beats) else "") or ""
        out.append({"i": i, "kind": b.get("kind", ""), "start": b["start"] / fps,
                    "end": (b["start"] + b["frames"]) / fps, "vo": vo})
    return out


def attribute(points, step, beat_rows):
    """Each beat with the share of the audience present when it started and when it ended."""
    out = []
    for b in beat_rows:
        enter, leave = at(points, step, b["start"]), at(points, step, b["end"])
        lost = max(0.0, enter - leave)
        out.append({**b, "enter": round(enter, 4), "exit": round(leave, 4), "lost": round(lost, 4),
                    "lost_per_s": round(lost / max(1e-6, b["end"] - b["start"]), 4)})
    return out


def top(rows, k=3):
    """The k beats that lost the most viewers (ties: the earlier beat)."""
    return sorted((r for r in rows if r["lost"] > 0), key=lambda r: (-r["lost"], r["i"]))[:k]
