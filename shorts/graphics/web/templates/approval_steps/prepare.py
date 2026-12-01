"""Preserve explicit cue seconds when no narration phrase matches."""
import math


SAMPLE_CUES = (0, 3, 5)


def prepare(tpl):
    items = []
    for item, default in zip(tpl.items, SAMPLE_CUES):
        at = item.get("at", default)
        if not isinstance(at, (int, float)) or not math.isfinite(at):
            at = default
        items.append({**item, "at": tpl.cue(item, at)})
    return {"data": {"items": items}, "assets": {}}
