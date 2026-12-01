"""Read-only audience tool: two to four of our posts side by side."""
from .. import audience

TOOL = {"name": "compare_posts",
        "description": ("Two to four of our published posts side by side: opening line, length, archetype, host, plays, "
                        "% watched, hook hold, lift and each one's biggest leak, to find what the better one did "
                        "differently. Read-only."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["run_ids"],
                       "properties": {"run_ids": {"type": "array", "items": {"type": "string"},
                                                  "description": "2-4 published run ids"}}}}

FIELDS = ("run_id", "title", "hook", "archetype", "host", "duration_s", "plays", "avg_view_pct", "hook_hold", "lift",
          "mature")


def run(args):
    ids = [str(i) for i in (args.get("run_ids") or [])][:4]
    rows = {r["run_id"]: r for r in audience.posts(audience.ALL)}
    out = []
    for rid in ids:
        if rid not in rows:
            out.append({"run_id": rid, "error": "not a published post"})
            continue
        leak = (audience.top_leaks(rid, 1).get("leaks") or [None])[0]
        out.append({**{k: rows[rid][k] for k in FIELDS}, "biggest_leak": leak})
    return {"posts": out}
