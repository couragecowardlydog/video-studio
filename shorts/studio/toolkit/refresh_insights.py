"""Audience tool with a live read: one of our posts' current numbers from the platform (rate-limited)."""
from .. import insights

TOOL = {"name": "refresh_insights",
        "description": ("Re-read one of our published posts' numbers live from the platform (plays, % watched, hook "
                        "hold). Rate-limited: a post read within the last hour, or a used-up budget, returns the last "
                        "read instead (cached: true). Read-only; never posts or edits."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["run_id"],
                       "properties": {"run_id": {"type": "string", "description": "a published run's id"}}}}

FIELDS = ("plays", "total_plays", "replays", "avg_watch_s", "avg_view_pct", "hook_hold", "reactions", "comments",
          "shares", "follows")


def run(args):
    try:
        snap = insights.refresh(str(args.get("run_id") or ""))
    except KeyError as e:
        return {"error": str(e).strip("'\"")}
    except Exception as e:  # noqa: BLE001 - the platform's refusal, reported without credentials
        return {"error": f"could not read the platform: {type(e).__name__}"}
    out = {"run_id": snap["run_id"], "read_at": snap["at"], "age_h": snap["age_h"], "mature": snap["mature"],
           "cached": snap["cached"], **{k: snap["metrics"].get(k) for k in FIELDS}}
    if snap.get("note"):
        out["note"] = snap["note"]
    return out
