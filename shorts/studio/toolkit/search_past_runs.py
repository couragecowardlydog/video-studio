"""Read-only memory tool: did we already cover this, and how did it do?"""
import re

from .. import audience, memory, pages

TOOL = {"name": "search_past_runs",
        "description": ("Search this page's past videos by topic words: whether we already covered an angle, when, its "
                        "archetype and outcome, and for posted ones how real viewers responded (% watched, hook hold, "
                        "lift). Use before commissioning a story. Read-only."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["query", "page"],
                       "properties": {"query": {"type": "string", "description": "topic words to look for"},
                                      "page": {"type": "string",
                                               "description": "page slug; \"\" = the page this run works for"}}}}

STOP = set("the a an of to in on for and or with at by from is are was be it this that".split())


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP and len(w) > 2}


def run(args):
    q = _words(args.get("query"))
    if not q:
        return {"error": "give a few topic words"}
    page = args.get("page") or pages.current()
    perf = {r["run_id"]: r for r in audience.posts(page or "")}
    hits = []
    for r in memory.runs():
        if (r.get("page") or None) != (page or None):
            continue
        overlap = len(q & _words(r.get("topic")))
        if overlap:
            p = perf.get(r["run_id"]) or {}
            hits.append((overlap, r.get("at") or "", {
                "run_id": r["run_id"], "topic": r.get("topic"), "archetype": r.get("archetype"),
                "at": (r.get("at") or "")[:16], "status": r.get("status"), "posted": r["run_id"] in perf,
                "avg_view_pct": p.get("avg_view_pct"), "hook_hold": p.get("hook_hold"), "lift": p.get("lift"),
                "mature": p.get("mature")}))
    hits.sort(key=lambda h: (h[0], h[1]), reverse=True)
    return {"matches": [h[2] for h in hits[:8]]}
