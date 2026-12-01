"""Unit economics over run memory + audience metrics."""
from collections import defaultdict

from .. import ai
from . import memory, plugins

# Stages that only run when something went wrong or was missing: money spent on them is rework.
REWORK_STAGES = ("script_repair", "follow_up_research", "direction_recut", "graphics_build")


def first_pass(run):
    """True when a run was delivered with no repeated step; None for runs recorded before rework was measured."""
    rework = run.get("rework")
    if rework is None:
        return None
    again = (rework["script_repairs"], rework["follow_up_research"], rework["template_builds"],
             max(rework["voice_takes"] - 1, 0), max(rework["renders"] - 1, 0), max(rework["direction_runs"] - 1, 0))
    return run["status"] == "delivered" and not any(again)


def cash_adjusted(rows, free_credits=0.0):
    """Vendor credits are bought at the list price but a free tier covers the first N per month: the list
    price is the unit-economics number, the cash number is what leaves the account."""
    price = ai.registry._config()["prices"].get("tavily:credits", {}).get("credit", 0.0)
    used = defaultdict(float)
    for r in rows:
        if r.get("provider") == "tavily":
            used[(r.get("ts") or "")[:7]] += r.get("credits", 0.0)
    free = sum(min(c, free_credits) for c in used.values())
    return round(free * price, 6)


def summary(runs=None):
    runs = memory.runs() if runs is None else runs
    metrics = plugins.get("metrics").all()
    total = sum(r.get("cost_usd") or 0 for r in runs)
    delivered = [r for r in runs if r["status"] == "delivered"]
    by_status, by_stage, by_arch = defaultdict(lambda: [0, 0.0]), defaultdict(float), defaultdict(lambda: [0, 0, 0.0])
    for r in runs:
        by_status[r["status"]][0] += 1
        by_status[r["status"]][1] += r.get("cost_usd") or 0
        for k, v in (r.get("cost_by_stage") or {}).items():
            by_stage[k] += v
        a = by_arch[r.get("archetype") or "-"]
        a[0] += 1
        a[1] += r["status"] == "delivered"
        a[2] += r.get("cost_usd") or 0
    views = sum(metrics[r["run_id"]].get("views", 0) for r in delivered if r["run_id"] in metrics)
    seconds = sum(r.get("duration_s") or 0 for r in delivered)
    measured = [r for r in runs if first_pass(r) is not None]
    rows = ai.registry.ledger_rows()
    owned = {r["run_id"] for r in runs}
    rows = [r for r in rows if (r.get("root_run_id") or r.get("run_id")) in owned]
    by_provider = defaultdict(float)
    for r in rows:
        by_provider[r.get("provider", "unknown")] += r.get("est_cost_usd", 0.0)
    free = ai.registry._config()["providers"].get("tavily", {}).get("free_credits_per_month", 0)
    waste = sum(r.get("cost_usd") or 0 for r in runs if r["status"] != "delivered")
    rework = sum(v for k, v in by_stage.items() if k in REWORK_STAGES)
    return {
        "runs": len(runs), "delivered": len(delivered), "total_usd": round(total, 4),
        "usd_per_delivered": round(total / len(delivered), 4) if delivered else None,
        "usd_per_video_minute": round(total / (seconds / 60), 4) if seconds else None,
        "waste_usd": round(waste, 4),
        "usd_per_1k_views": round(total / views * 1000, 4) if views else None,
        "first_pass_yield": (round(sum(first_pass(r) for r in measured) / len(measured), 4) if measured else None),
        "waste": {"undelivered_runs_usd": round(waste, 4), "rework_stages_usd": round(rework, 4),
                  "overhead_usd": round(by_stage.get("overhead", 0.0), 4)},
        "by_provider_usd": {k: round(v, 4) for k, v in sorted(by_provider.items(), key=lambda kv: -kv[1])},
        "cash_usd": round(total - cash_adjusted(rows, free), 4),
        "model_requests": sum(r.get("model_requests") or 0 for r in runs),
        "by_status": {k: {"runs": v[0], "usd": round(v[1], 4)} for k, v in by_status.items()},
        "by_stage": {k: round(v, 4) for k, v in sorted(by_stage.items(), key=lambda kv: -kv[1])},
        "by_archetype": {k: {"runs": v[0], "delivered": v[1], "usd": round(v[2], 4)} for k, v in by_arch.items()},
        "gate_failures": _count(g for r in runs for g in r.get("gates_failed") or []),
    }


def _count(items):
    out = defaultdict(int)
    for i in items:
        out[i] += 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))
