"""The lab: improving the process, kept apart from producing videos.

Producing a video never builds a tool, trains an agent or reviews itself (lean.py). That work happens here, on
its own budget and schedule, over many runs at once:
  - `build`   turns the graphic requests that production queued into templates (capability scout -> engineer),
              under a lab budget, and does not retry a template that keeps failing for the same reason;
  - `review`  runs the retrospective over finished runs in a batch, feeding the lessons the next runs read;
  - `history` / `backlog` show what was tried, why it failed, and what production is still asking for.
Every attempt is appended to evolution/lab_log.jsonl so a failure is learned from once, not paid for again.
"""
import datetime
import glob
import json
import os
import re

from .. import telemetry
from ..graphics import generated
from . import evolve, memory, plugins


def settings():
    return plugins.config()["lab"]


def _log_path():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "lab_log.jsonl")


def history():
    path = _log_path()
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def record(entry):
    path = _log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    entry = {"at": datetime.datetime.now().isoformat(timespec="seconds"), **entry}
    with open(path, "a") as f:
        f.write(json.dumps(entry, default=str) + "\n")
    return entry


FAILURE_KINDS = (
    (r"baseline test suite is red", "baseline_red"),
    (r"outside allowed_paths|boundar", "needs_shared_code_change"),
    (r"full suite|scout|existing test|failing (studio )?test", "full_suite_failure"),
    (r"lint|render|hyperframes", "web_gate_failure"),
)


def classify(reason):
    """A short, stable name for why a build failed, so the same failure is recognised next time."""
    for pattern, kind in FAILURE_KINDS:
        if re.search(pattern, reason or "", re.I):
            return kind
    return "unknown" if reason else "no_reason_recorded"


def _patches_dir():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "patches")


def patch_failure(patch_id, patches_dir=None):
    """What the engineer recorded about a patch that did not ship: its root cause and summary, and the
    boundary rejection when it needed files it may not touch."""
    folder = os.path.join(patches_dir or _patches_dir(), patch_id)
    text = ""
    if os.path.exists(os.path.join(folder, "patch.json")):
        with open(os.path.join(folder, "patch.json")) as f:
            patch = json.load(f)
        text = " ".join(str(patch.get(k) or "") for k in ("root_cause", "summary")).strip()
    if os.path.exists(os.path.join(folder, "README.md")):
        with open(os.path.join(folder, "README.md")) as f:
            rejected = re.findall(r"rejected by boundaries[^\n]*", f.read())
        text += (" " + rejected[-1]) if rejected else ""
    return text[:500]


def import_runs(runs_dir=None, patches_dir=None):
    """Backfill the log from the template builds recorded in run manifests (idempotent, keyed by patch id)."""
    runs_dir = runs_dir or plugins.path(plugins.config()["runs_dir"])
    seen = {e.get("patch") for e in history() if e.get("patch")}
    added = []
    for path in sorted(glob.glob(os.path.join(runs_dir, "*", "run.json"))):
        with open(path) as f:
            m = json.load(f)
        for b in m.get("template_builds") or []:
            if not b.get("patch") or b["patch"] in seen:
                continue
            failed = b.get("status") == "failed"
            reason = (patch_failure(b["patch"], patches_dir) if failed else "") or b.get("reason") or ""
            seen.add(b["patch"])
            added.append(record({"name": b["name"], "patch": b["patch"], "status": b.get("status"),
                                 "decision": b.get("decision"), "cost_usd": b.get("cost_usd") or 0.0,
                                 "reason": reason[:500], "failure": classify(reason) if failed else None,
                                 "source_run": m["run_id"]}))
    return added


def backlog():
    """Graphics production asked for and no template draws, most-requested first: [{name, runs, last_purpose}]."""
    wanted = {}
    for r in evolve.graphic_requests():
        name = evolve.graphic_slug(r.get("name"))
        if not name or name in generated.TEMPLATES:
            continue
        entry = wanted.setdefault(name, {"name": name, "runs": set(), "requests": []})
        entry["runs"].add(r["run_id"])
        entry["requests"].append(r)
    out = [{"name": n, "runs": len(e["runs"]), "requests": e["requests"],
            "last_purpose": e["requests"][-1].get("purpose", "")} for n, e in wanted.items()]
    return sorted(out, key=lambda e: -e["runs"])


def blocked(name, retry=False):
    """Why a template is not tried again: it already failed `max_failed_attempts` times."""
    failed = [e for e in history() if e["name"] == name and e.get("status") == "failed"]
    if not retry and len(failed) >= settings()["max_failed_attempts"]:
        kinds = sorted({e.get("failure") or "unknown" for e in failed})
        return f"failed {len(failed)} times ({', '.join(kinds)}); fix the cause or build with --retry"
    return None


def build(limit=None, retry=False, log=print, builder=None):
    """Build queued graphics under the lab budget. Returns what happened per template."""
    from . import graphics_builder
    builder = builder or graphics_builder.build
    lab_id = f"lab-{datetime.datetime.now():%Y%m%d-%H%M%S}"
    budget = settings()["build_budget_usd"]
    out = []
    with telemetry.Tracer(os.path.join(plugins.path(plugins.config()["evolution_dir"]), "lab", lab_id), lab_id) as tracer:
        for item in backlog()[:limit]:
            if budget is not None and tracer.cost_usd >= budget:
                out.append({"name": item["name"], "status": "skipped", "reason": f"lab budget ${budget:.2f} spent"})
                continue
            why = blocked(item["name"], retry)
            if why:
                out.append({"name": item["name"], "status": "skipped", "reason": why})
                continue
            log(f"lab: building '{item['name']}' (asked for by {item['runs']} run(s))")
            with tracer.span("lab.build", template=item["name"]):
                results = builder(lab_id, item["requests"], log=log, tracer=tracer)
            for r in results:
                failed = r["status"] == "failed"
                reason = (r.get("patch") and failed and patch_failure(r["patch"])) or r.get("reason") or ""
                rec = record({"name": r["name"], "patch": r.get("patch"), "status": r["status"],
                              "decision": r.get("decision"), "cost_usd": r.get("cost_usd") or 0.0,
                              "reason": reason[:500], "failure": classify(reason) if failed else None,
                              "source_run": lab_id})
                out.append(rec)
    return out


def review(limit=10, log=print):
    """Batch retrospective: lessons from finished runs that were not reviewed during production."""
    from . import crew
    done = []
    with plugins.overlay({"learning": {"retrospective": True}}):
        for run in reversed(memory.runs()[-limit:]):
            m = memory.manifest(run["run_id"])
            if not m or m.get("retrospective") or not (m.get("brief") or {}).get("topic") or m["status"] in crew.WAITING:
                continue
            with telemetry.Tracer(os.path.join(plugins.path(plugins.config()["evolution_dir"]), "lab", m["run_id"]),
                                  f"lab-review-{m['run_id']}") as tracer:
                got = crew.learn(tracer, m, log)
            if got:
                with open(os.path.join(memory.run_dir(m["run_id"]), "run.json"), "w") as f:
                    json.dump(m, f, indent=2, default=str)
                done.append({"run_id": m["run_id"], "lessons": len(got["lessons"]), "cost_usd": round(tracer.cost_usd, 6)})
    return done
