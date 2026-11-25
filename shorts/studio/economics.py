"""Unit economics over run memory + audience metrics."""
from collections import defaultdict

from . import memory, plugins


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
    return {
        "runs": len(runs), "delivered": len(delivered), "total_usd": round(total, 4),
        "usd_per_delivered": round(total / len(delivered), 4) if delivered else None,
        "usd_per_video_minute": round(total / (seconds / 60), 4) if seconds else None,
        "waste_usd": round(sum(r.get("cost_usd") or 0 for r in runs if r["status"] != "delivered"), 4),
        "usd_per_1k_views": round(total / views * 1000, 4) if views else None,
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
