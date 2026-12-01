"""Read-only audience tool: this page's past post titles and hashtags with how they did."""
from .. import audience

TOOL = {"name": "past_post_copy",
        "description": ("This page's recent post titles and hashtags with plays and % watched: the page's voice and "
                        "which wording drew viewers. Use when writing a new post's title and caption. Read-only."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["page"],
                       "properties": {"page": {"type": "string",
                                               "description": "page slug; \"\" = the page this run works for"}}}}


def run(args):
    return {"posts": [{"title": r["title"], "hashtags": r["hashtags"], "plays": r["plays"],
                       "avg_view_pct": r["avg_view_pct"], "mature": r["mature"]}
                      for r in audience.posts(args.get("page") or "")[:10]]}
