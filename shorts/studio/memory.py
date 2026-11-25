"""Run memory: one JSON line per crew run. The evolver, economics and showrunner all read it."""
import json
import os

from . import plugins


def _path():
    return plugins.path(plugins.config()["memory"])


def append(record):
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(record, default=str) + "\n")


def runs():
    path = _path()
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def recent_topics(limit=20):
    return [r["topic"] for r in runs()[-limit:] if r.get("topic")]


def footage_lessons(limit=8, runs_back=20):
    """Recent stock-footage queries the footage judge found off-topic, newest first (director learns from them)."""
    out, seen = [], set()
    for r in reversed(runs()[-runs_back:]):
        for x in r.get("footage_misses") or []:
            if x.get("query") and x["query"] not in seen:
                seen.add(x["query"])
                out.append(x)
    return out[:limit]


def run_dir(run_id):
    return os.path.join(plugins.path(plugins.config()["runs_dir"]), run_id)


def folders(limit=None):
    """Every run folder, newest first: id, status, title, cost and the video it holds (if any)."""
    root = plugins.path(plugins.config()["runs_dir"])
    out = []
    for rid in sorted(os.listdir(root) if os.path.isdir(root) else [], reverse=True)[:limit]:
        d = os.path.join(root, rid)
        if not os.path.isdir(d):
            continue
        m = manifest(rid) or {}
        story = os.path.join(d, "story.json")
        title = ((m.get("script") or {}).get("title") or (m.get("brief") or {}).get("topic")
                 or (plugins.read_json(story).get("title") if os.path.exists(story) else None))
        video = next((f for f in ("video.mp4", "rejected.mp4") if os.path.exists(os.path.join(d, f))), None)
        out.append({"run_id": rid, "status": m.get("status") or ("rendered" if video else "-"), "title": title,
                    "cost_usd": m.get("cost_usd"), "video": os.path.join(d, video) if video else None})
    return out


def manifest(run_id):
    path = os.path.join(run_dir(run_id), "run.json")
    return plugins.read_json(path) if os.path.exists(path) else None
