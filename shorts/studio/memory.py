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


def run_dir(run_id):
    return os.path.join(plugins.path(plugins.config()["runs_dir"]), run_id)


def manifest(run_id):
    path = os.path.join(run_dir(run_id), "run.json")
    return plugins.read_json(path) if os.path.exists(path) else None
