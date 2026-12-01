"""Read-only audience tool: where viewers left one of our posts, beat by beat."""
from .. import audience

TOOL = {"name": "top_leaks",
        "description": ("Where viewers left one of our published posts: the beats that lost the most viewers, with the "
                        "time range, the share lost and the narration there, plus hook hold and average % watched. "
                        "Read-only; run_id comes from page_performance or search_past_runs."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["run_id"],
                       "properties": {"run_id": {"type": "string", "description": "a published run's id"}}}}


def run(args):
    return audience.top_leaks(str(args.get("run_id") or ""), 3)
