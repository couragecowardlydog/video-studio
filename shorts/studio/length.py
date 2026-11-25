"""Runtime policy: the story decides its length, bounded by the publishing platforms.

Each playbook suggests a `story.duration_s` range and a speaking rate (`story.wpm`); the showrunner
picks a target inside it; the hard ceiling is the shortest `max_s` across `target_platforms`, minus
headroom for the intro/outro tail. Word budgets are derived from seconds, never hard-coded.
"""
from . import plugins

DEFAULT_WPM = 155
WORD_MARGIN = 0.15


def platform_bounds(cfg=None):
    """(min_s, max_s) a video must satisfy to be publishable on every target platform."""
    cfg = cfg or plugins.config()
    targets = cfg["target_platforms"]
    unknown = [p for p in targets if p not in cfg["platforms"]]
    if unknown or not targets:
        raise KeyError(f"target_platforms {unknown or targets} not in platforms {sorted(cfg['platforms'])}")
    specs = [cfg["platforms"][p] for p in targets]
    return max(s.get("min_s", 0) for s in specs), min(s["max_s"] for s in specs)


def story_bounds(playbook, cfg=None):
    """Allowed narration seconds for this playbook: its range intersected with the platform window."""
    cfg = cfg or plugins.config()
    pmin, pmax = platform_bounds(cfg)
    ceiling = pmax - cfg["duration_headroom_s"]
    lo, hi = playbook["story"]["duration_s"]
    lo = max(lo, pmin, cfg["gates"]["min_duration_s"])
    hi = min(hi, ceiling)
    return (min(lo, hi), hi)


def target(playbook, requested=None, cfg=None):
    """Clamp the showrunner's requested seconds into the allowed window (midpoint when unset)."""
    lo, hi = story_bounds(playbook, cfg)
    if not requested:
        return round((lo + hi) / 2)
    return round(max(lo, min(hi, float(requested))))


def wpm(playbook):
    return playbook["story"].get("wpm", DEFAULT_WPM)


def word_range(playbook, seconds=None):
    """[lo, hi] spoken words for `seconds` of narration at the playbook's speaking rate."""
    seconds = seconds or target(playbook)
    center = seconds * wpm(playbook) / 60
    return [round(center * (1 - WORD_MARGIN)), round(center * (1 + WORD_MARGIN))]


def gate_word_range(cfg=None):
    """Words any publishable script may have, from the platform window at a broad 110-190 wpm."""
    cfg = cfg or plugins.config()
    pmin, pmax = platform_bounds(cfg)
    lo_s = max(pmin, cfg["gates"]["min_duration_s"])
    return [round(lo_s * 110 / 60), round((pmax - cfg["duration_headroom_s"]) * 190 / 60)]


def migrate(pb):
    """Playbooks written before duration_s used story.word_range; convert in place."""
    s = pb["story"]
    if "duration_s" not in s and "word_range" in s:
        rate = s.get("wpm", DEFAULT_WPM)
        s["duration_s"] = [round(w * 60 / rate) for w in s.pop("word_range")]
    s.pop("word_range", None)
    s.setdefault("wpm", DEFAULT_WPM)
    return pb
