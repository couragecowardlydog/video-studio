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
    """One record per run, the latest: a resumed run appends again with its cumulative cost."""
    path = _path()
    if not os.path.exists(path):
        return []
    with open(path) as f:
        latest = {}
        for line in f:
            if line.strip():
                record = json.loads(line)
                key = record.get("run_id") or len(latest)
                latest.pop(key, None)      # a resumed run moves to the end, in run order
                latest[key] = record
    return list(latest.values())


def recent_topics(limit=20, page=None):
    """Recently covered topics; with a page, only what that page covered (pages do not block each other's stories)."""
    page = page or (plugins.config().get("page") or {}).get("slug")
    mine = [r for r in runs() if r.get("page") == page] if page else runs()
    return [r["topic"] for r in mine[-limit:] if r.get("topic")]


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


def folders(limit=None, page=None):
    """Every run folder, newest first: id, status, title, cost and the video it holds (if any).
    With a page slug, only that page's runs (the limit then counts those)."""
    root = plugins.path(plugins.config()["runs_dir"])
    out = []
    for rid in sorted(os.listdir(root) if os.path.isdir(root) else [], reverse=True):
        d = os.path.join(root, rid)
        if limit is not None and len(out) >= limit:
            break
        if not os.path.isdir(d) or rid.startswith("."):
            continue
        m = manifest(rid) or {}
        if page and m.get("page") != page:
            continue
        story = os.path.join(d, "story.json")
        title = ((m.get("script") or {}).get("title") or (m.get("brief") or {}).get("topic")
                 or (plugins.read_json(story).get("title") if os.path.exists(story) else None))
        video = next((f for f in ("video.mp4", "rejected.mp4") if os.path.exists(os.path.join(d, f))), None)
        publish = m.get("publish") or {}
        out.append({"run_id": rid, "page": m.get("page"), "posted": publish.get("status"),
                    "post_detail": publish.get("detail"), "reason": m.get("reason"),
                    "orchestration": m.get("orchestration"), "status": m.get("status") or ("rendered" if video else "-"), "title": title,
                    "cost_usd": m.get("cost_usd"), "video": os.path.join(d, video) if video else None})
    return out


def manifest(run_id):
    path = os.path.join(run_dir(run_id), "run.json")
    return plugins.read_json(path) if os.path.exists(path) else None
