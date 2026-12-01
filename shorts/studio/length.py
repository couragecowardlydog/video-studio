"""Runtime policy: the story decides its length. There is no floor, ceiling or quota.

The story editor's treatment sums the seconds each beat needs (53 s, 67 s, 81 s, 140 s, whatever the
material earns) and that number is used as-is. A playbook's `story.duration_s` is only the typical
range shown to the story editor. Word counts are derived from seconds as guidance for the writer.

Publishing platforms do have upload limits (e.g. Facebook's Reels API stops at 90 s). Those are
reported as advice (`platform_fit`) so the run can say where the finished video can go. They never
shorten, block or reject a story.
"""
from . import plugins

DEFAULT_WPM = 155
WORD_MARGIN = 0.15


def platform_fit(seconds, cfg=None):
    """Which target platforms accept a video of `seconds`: {"fits": [...], "too_long": [...], "too_short": [...]}."""
    cfg = cfg or plugins.config()
    out = {"fits": [], "too_long": [], "too_short": []}
    for name in cfg["target_platforms"]:
        spec = cfg["platforms"].get(name)
        if spec is None:
            raise KeyError(f"target platform '{name}' not in platforms {sorted(cfg['platforms'])}")
        if seconds > spec["max_s"]:
            out["too_long"].append(f"{name} (max {spec['max_s']}s)")
        elif seconds < spec.get("min_s", 0):
            out["too_short"].append(f"{name} (min {spec['min_s']}s)")
        else:
            out["fits"].append(name)
    return out


def fit_note(seconds, cfg=None):
    """One line for logs/reports: where a video of this length can be published as-is."""
    fit = platform_fit(seconds, cfg)
    misses = fit["too_long"] + fit["too_short"]
    if not misses:
        return f"{seconds:.0f}s: publishable on {', '.join(fit['fits'])}"
    return (f"{seconds:.0f}s: publishable on {', '.join(fit['fits']) or 'no target platform via API'}; "
            f"outside the upload window for {', '.join(misses)} (publish manually or trim in a later edit)")


def story_bounds(playbook):
    """The playbook's typical runtime range: shown to the story editor as context, never enforced."""
    lo, hi = playbook["story"]["duration_s"]
    return (min(lo, hi), max(lo, hi))


def target(playbook, requested=None):
    """The treatment's runtime, unchanged. The playbook midpoint is used only when the treatment gave none."""
    if not requested:
        return round(sum(story_bounds(playbook)) / 2)
    return round(float(requested))


def wpm(playbook):
    return playbook["story"].get("wpm", DEFAULT_WPM)


def word_range(playbook, seconds=None):
    """About how many words `seconds` of narration takes at the playbook's rate (writer guidance)."""
    seconds = seconds or target(playbook)
    center = seconds * wpm(playbook) / 60
    return [round(center * (1 - WORD_MARGIN)), round(center * (1 + WORD_MARGIN))]


def migrate(pb):
    """Playbooks written before duration_s used story.word_range; convert in place."""
    s = pb["story"]
    if "duration_s" not in s and "word_range" in s:
        rate = s.get("wpm", DEFAULT_WPM)
        s["duration_s"] = [round(w * 60 / rate) for w in s.pop("word_range")]
    s.pop("word_range", None)
    s.setdefault("wpm", DEFAULT_WPM)
    return pb
