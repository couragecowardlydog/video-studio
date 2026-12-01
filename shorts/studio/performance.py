"""How a published video did with real viewers, on one comparable scale.

The objective is watch-through: `watch_score` = 0.7 x average % watched + 0.3 x hook hold (% still there
at HOOK_S). A post only teaches the studio once it is `mature` (MATURE_HOURS old with MIN_PLAYS plays);
before that the numbers are shown but carry no weight. `lift` compares a post to its own page's median,
shrunk toward the studio median while the page is young, so a niche page is not judged against a big one.
"""
import statistics

from . import leaks

HOOK_S = 3.0
MATURE_HOURS = 72
MIN_PLAYS = 100
SHRINK = 5              # a page's own median counts fully from this many mature posts

# Graph renames metrics now and then; each field takes the first name present.
ALIASES = {
    "plays": ("blue_reels_play_count", "fb_reels_initial_plays", "post_video_views", "total_video_views"),
    "total_plays": ("fb_reels_total_plays",),
    "replays": ("fb_reels_replay_count",),
    "avg_watch_ms": ("post_video_avg_time_watched", "total_video_avg_time_watched"),
    "view_time_ms": ("post_video_view_time", "total_video_view_total_time"),
    "retention": ("post_video_retention_graph", "total_video_retention_graph"),
    "reactions": ("post_video_likes_by_reaction_type", "total_video_reactions_by_type_total"),
    "social": ("post_video_social_actions", "total_video_stories_by_action_type"),
    "follows": ("post_video_followers", "post_video_follows"),
}


def _values(payload):
    rows = payload.get("data", []) if isinstance(payload, dict) else payload
    out = {}
    for row in rows or []:
        vals = row.get("values") or [{}]
        out[row.get("name")] = vals[-1].get("value")
    return out


def _pick(raw, field):
    for name in ALIASES[field]:
        if raw.get(name) is not None:
            return raw[name]
    return None


def _num(v):
    return v if isinstance(v, (int, float)) else 0


def normalise(payload, duration_s):
    """The Graph `video_insights` payload -> plain numbers (no ids, tokens or raw payload kept)."""
    raw = _values(payload)
    plays = _num(_pick(raw, "plays"))
    avg_ms = _pick(raw, "avg_watch_ms")
    avg_s = avg_ms / 1000 if isinstance(avg_ms, (int, float)) else None
    graph = _pick(raw, "retention")
    retention = [float(graph[k]) for k in sorted(graph, key=int)] if isinstance(graph, dict) and graph else []
    social = _pick(raw, "social") if isinstance(_pick(raw, "social"), dict) else {}
    reactions = _pick(raw, "reactions") if isinstance(_pick(raw, "reactions"), dict) else {}
    p = {"plays": plays, "total_plays": _num(_pick(raw, "total_plays")) or plays,
         "replays": _num(_pick(raw, "replays")),
         "avg_watch_s": round(avg_s, 2) if avg_s is not None else None,
         "avg_view_pct": round(min(100.0, 100 * avg_s / duration_s), 1) if avg_s is not None and duration_s else None,
         "view_time_s": round(_num(_pick(raw, "view_time_ms")) / 1000, 1),
         "reactions": sum(_num(v) for v in reactions.values()),
         "comments": _num(social.get("COMMENT")), "shares": _num(social.get("SHARE")),
         "follows": _num(_pick(raw, "follows")), "retention": retention, "duration_s": duration_s,
         "hook_hold": None, "retention_step": None, "retention_basis": None, "retention_error": None}
    if len(retention) >= 2 and duration_s:
        ax = leaks.axis(retention, duration_s, avg_s)
        p.update(retention_step=round(ax["step"], 4), retention_basis=ax["basis"], retention_error=ax["error"],
                 hook_hold=round(leaks.at(retention, ax["step"], HOOK_S), 4))
    return p


def watch_score(p):
    """0-100: the watch-through objective."""
    if p.get("avg_view_pct") is None:
        return None
    if p.get("hook_hold") is None:
        return p["avg_view_pct"]
    return 0.7 * p["avg_view_pct"] + 0.3 * 100 * p["hook_hold"]


def mature(p, posted_at, now):
    return bool(posted_at) and p.get("plays", 0) >= MIN_PLAYS and (now - posted_at).total_seconds() >= MATURE_HOURS * 3600


def baseline(page_scores, studio_scores):
    """The page's median, shrunk toward the studio's while the page has fewer than SHRINK mature posts."""
    studio = statistics.median(studio_scores) if studio_scores else None
    if not page_scores:
        return studio
    own = statistics.median(page_scores)
    if studio is None or len(page_scores) >= SHRINK:
        return own
    n = len(page_scores)
    return (n * own + (SHRINK - n) * studio) / SHRINK


def lift(score, base):
    if score is None or not base:
        return None
    return round(score / base - 1, 4)


def confidence(plays, page_posts):
    """0-1: how much one post's lift can be trusted (more plays and a longer page history -> more)."""
    return round(min(1.0, plays / (MIN_PLAYS * 5)) * (page_posts / (page_posts + SHRINK)), 3)
