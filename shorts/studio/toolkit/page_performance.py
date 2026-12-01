"""Read-only audience tool: how this page's published posts did with real viewers."""
from .. import audience

TOOL = {"name": "page_performance",
        "description": ("How this page's published posts did with real viewers: per post the plays, average % watched, "
                        "hook hold (share still watching at 3 s), lift over the page median and whether the numbers "
                        "are mature, plus which archetypes and hosts lift the page. Read-only."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["page", "limit"],
                       "properties": {"page": {"type": "string",
                                               "description": "page slug; \"\" = the page this run works for"},
                                      "limit": {"type": "integer", "description": "newest posts to list, 1-20"}}}}

FIELDS = ("run_id", "title", "archetype", "host", "posted_at", "duration_s", "plays", "avg_view_pct", "hook_hold",
          "lift", "mature")


def run(args):
    limit = max(1, min(20, int(args.get("limit") or 10)))
    page = args.get("page") or ""
    rows = audience.posts(page)[:limit]
    return {"posts": [{k: r[k] for k in FIELDS} for r in rows], "summary": audience.stats(page)}
