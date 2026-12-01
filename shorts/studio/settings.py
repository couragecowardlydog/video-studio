"""The few studio-wide knobs the operator changes from the dashboard, saved where the CLI and child runs read them."""
import json
import os
import re

from .. import ai
from ..core import ROOT
from . import plugins

MODES = ("scripted", "autonomous", "lean")
KEYS = ("orchestration", "approve_script", "daily_budget_usd")


def get():
    cfg = plugins.config()
    return {"orchestration": cfg["orchestration"], "approve_script": cfg["lean"]["approve_script"],
            "daily_budget_usd": ai.registry._config()["daily_budget_usd"],
            "spent_today": round(ai.registry.spent_today(), 4)}


def _ai_json():
    return os.environ.get("AI_CONFIG") or os.path.join(ROOT, "ai.json")


def save(changes):
    unknown = sorted(set(changes) - set(KEYS))
    if unknown:
        raise ValueError(f"unknown setting(s): {', '.join(unknown)}")
    studio = {}
    if "orchestration" in changes:
        if changes["orchestration"] not in MODES:
            raise ValueError(f"orchestration is one of {', '.join(MODES)}")
        studio["orchestration"] = changes["orchestration"]
    if "approve_script" in changes:
        studio["lean"] = {"approve_script": bool(changes["approve_script"])}
    budget = None
    if "daily_budget_usd" in changes:
        try:
            budget = float(changes["daily_budget_usd"])
        except (TypeError, ValueError):
            raise ValueError("daily_budget_usd is a dollar amount") from None
        if not 0.05 <= budget <= 1000:
            raise ValueError("daily_budget_usd is between 0.05 and 1000 dollars")
    if studio:
        plugins.save_local(studio)
    if budget is not None:
        _set_budget(budget)
    return get()


def _set_budget(value):
    """Change one line of ai.json (the file is hand-formatted, so it is edited, not rewritten)."""
    path = _ai_json()
    with open(path) as f:
        text = f.read()
    new, n = re.subn(r'("daily_budget_usd"\s*:\s*)[0-9.]+', lambda m: f"{m.group(1)}{value}", text, count=1)
    if not n:
        new = text.replace("{", f'{{\n  "daily_budget_usd": {value},', 1)
    json.loads(new)
    with open(path, "w") as f:
        f.write(new)
    ai.registry._config()["daily_budget_usd"] = value
