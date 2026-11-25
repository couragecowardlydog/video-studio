"""Audience metrics entered manually (or by any future fetcher) into an append-only JSONL file.

Swap for a YouTube/TikTok/Instagram analytics adapter without touching the evolver.
Recognised keys (all optional): views, avg_view_pct, likes, comments, shares, subs_gained, platform.
"""
import datetime
import json
import os

from .. import plugins
from ..ports import MetricsStore


class JsonlMetrics(MetricsStore):
    name = "jsonl"

    def _path(self):
        return plugins.path(self.options.get("path", "build/studio/metrics.jsonl"))

    def record(self, run_id, metrics):
        path = self._path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as f:
            f.write(json.dumps({"run_id": run_id, "ts": datetime.datetime.now().isoformat(timespec="seconds"),
                                **metrics}) + "\n")

    def all(self):
        out, path = {}, self._path()
        if os.path.exists(path):
            for line in open(path):
                if line.strip():
                    row = json.loads(line)
                    out[row["run_id"]] = {**out.get(row["run_id"], {}), **row}
        return out
