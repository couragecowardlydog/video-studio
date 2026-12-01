"""Read-only audience tool: the openings that held this page's viewers, and the ones that lost them."""
from .. import audience

TOOL = {"name": "best_hooks",
        "description": ("The opening lines of this page's posts that held viewers best and worst at 3 seconds, with hook "
                        "hold and % watched: real examples of what this audience stays for. Optionally only one "
                        "archetype. Read-only."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["page", "archetype"],
                       "properties": {"page": {"type": "string",
                                               "description": "page slug; \"\" = the page this run works for"},
                                      "archetype": {"type": "string", "description": "\"\" = every archetype"}}}}


def run(args):
    rows = [r for r in audience.posts(args.get("page") or "") if r["hook_hold"] is not None and r["hook"]
            and (not args.get("archetype") or r["archetype"] == args["archetype"])]
    rows.sort(key=lambda r: -r["hook_hold"])
    pick = lambda r: {"hook": r["hook"][:300], "hook_hold": r["hook_hold"], "avg_view_pct": r["avg_view_pct"],
                      "archetype": r["archetype"], "plays": r["plays"], "mature": r["mature"]}
    best = rows[:3]
    worst = [r for r in rows[::-1][:3] if r not in best]
    return {"best": [pick(r) for r in best], "worst": [pick(r) for r in worst], "posts_with_numbers": len(rows),
            "note": "few posts: treat as examples, not proof" if len(rows) < 5 else ""}
