"""The crew run, in newsroom order: trend -> commission (brief) -> research desks -> fact dossier ->
treatment (paper edit) -> writers' room (negotiated script) -> cold-viewer test -> voice direction ->
voice track (recorded + aligned) -> picture edit cut to the track -> story -> render -> QA -> deliver.

Every stage is a traced span with its own cost; the run is aborted as early (and cheaply) as possible:
weak topics stop before writing, weak scripts stop before TTS/rendering, and the projected cost of
rendering is checked against the run budget before any audio is generated. A video is delivered only
if every blocking QA gate passes; otherwise it is renamed rejected.mp4.
Everything a run produces stays in its own folder, runs/<run_id>/ (see shorts/runs.py).

Two orchestrations share the same stages (newsroom/stages.py): "scripted" (this fixed order, the
default) and "autonomous" (an executive producer agent calls the stages as tools; newsroom/autonomous.py).
"""
import contextlib
import datetime
import json
import os
import random

from .. import ai, telemetry
from ..core import ROOT
from . import craft, editions, eval_set, lean, lessons, memory, pages, plugins, qa
from .newsroom.board import Board
from .newsroom.stages import Newsroom, RunAborted
from .team import retrospective

__all__ = ["RunAborted", "publish_run", "resume", "run"]


def run(topic=None, archetype=None, render=True, region=None, seed=None, log=print, mode=None, page=None,
        edition=None, stop_after=None):
    """mode: "scripted", "autonomous" or "lean" (default: the `orchestration` config).
    page: a page slug (pages.py); the run works under that page's channel, host, beat, region and credentials.
    edition: {"slug", "date"} of a daily edition (editions.py); its beat, searches and runtime lie over the page's.
    stop_after: a lean step id; the run pauses after it (status "paused") and `resume` carries it on."""
    with pages.activate(page), editions.activate(edition):
        return _run(topic or editions.topic(edition), archetype, render, region, seed, log, mode, stop_after)


def _check_stop(stop_after, mode):
    if stop_after and (mode != "lean" or stop_after not in lean.SLICE_POINTS):
        raise ValueError(f"stop_after needs a lean run and one of {', '.join(lean.SLICE_POINTS)}")


def _run(topic, archetype, render, region, seed, log, mode, stop_after=None):
    mode = mode or plugins.config()["orchestration"]
    _check_stop(stop_after, mode)
    region = region or plugins.config()["region"]
    from .. import runs
    run_id = runs.new_id()
    run_dir = memory.run_dir(run_id)
    exporters, skipped = plugins.exporters()
    m = {"run_id": run_id, "started": datetime.datetime.now().isoformat(timespec="seconds"), "status": "running",
         "region": region, "requested_topic": topic, "requested_archetype": archetype, "gates": [], "notes": [],
         "runtime": plugins.get("runtime").name, "exporters_skipped": skipped, "orchestration": mode,
         "render": render, "seed": seed, "page": pages.current()}
    edition = plugins.config().get("edition")
    if edition:
        m["edition"] = {"slug": edition["slug"], "date": edition["date"]}
    log(f"Studio run {run_id} [{mode}]  (trace: {os.path.relpath(run_dir, ROOT)}/trace.jsonl)")
    with _profile(mode):
        ctx = craft.begin(random.Random(seed))
        with telemetry.Tracer(run_dir, run_id, exporters, metadata={"region": region, "topic": topic or "",
                                                                   "orchestration": mode}) as tracer:
            room = Newsroom(tracer, m, topic, archetype, render, region, random.Random(seed), log)
            _conduct(room, tracer, m, mode, ctx, log, stop_after=stop_after)
        return _finish(tracer, m, run_dir, log)


def publish_run(run_id, draft=None, force=False, dry_run=False, log=print):
    """Post (or re-post, or preview with dry_run) a delivered run's video. Its cost joins the run's record."""
    m = memory.manifest(run_id)
    if not m or m["status"] != "delivered":
        raise ValueError(f"{run_id} has no delivered video to post")
    with pages.activate(m.get("page")):
        return _publish_run(m, run_id, draft, force, dry_run, log)


def _publish_run(m, run_id, draft, force, dry_run, log):
    run_dir = memory.run_dir(run_id)
    exporters, _ = plugins.exporters()
    with telemetry.Tracer(run_dir, run_id, exporters, metadata={"kind": "publish"}) as tracer:
        room = Newsroom(tracer, m, m.get("requested_topic"), m.get("requested_archetype"), True, m["region"],
                        random.Random(m.get("seed")), log, board=Board.load(os.path.join(run_dir, "board.json")))
        craft.begin(random.Random(m.get("seed")))
        record = room.publish(draft=draft, force=force, dry_run=dry_run)
    if not dry_run or tracer.cost_usd:
        m["cost_usd"] = round(m.get("cost_usd", 0.0) + tracer.cost_usd, 6)
        stages_cost = m.setdefault("cost_by_stage", {})
        stages_cost["publish"] = round(stages_cost.get("publish", 0.0) + tracer.cost_usd, 6)
    if not dry_run:
        with open(os.path.join(run_dir, "run.json"), "w") as f:
            json.dump(m, f, indent=2, default=str)
    return record


def _profile(mode):
    """A mode's own settings laid over the config for the whole run (the lean line has its own standards)."""
    return plugins.overlay(lean.overrides()) if mode == "lean" else contextlib.nullcontext()


# a lean run paused on purpose (or stopped by its job's time limit), not finished: `resume` carries it on
WAITING = ("awaiting_approval", "andon_cost", "paused", "interrupted")


def _conduct(room, tracer, m, mode, ctx, log, before=None, stop_after=None):
    """Run the orchestration against the room, then learn from the outcome. `before(room)` runs inside the run span."""
    try:
        with tracer.span("run"):
            if before:
                before(room)
            if mode == "autonomous":
                from .newsroom import autonomous
                autonomous.produce(room)
            elif mode == "lean":
                lean.Line(room, log, stop_after).run()
            else:
                _stages(room)
    except RunAborted as e:
        m.update(status=e.status, reason=e.reason)
    except ai.BudgetExceeded as e:
        m.update(status="over_budget", reason=str(e))
    except KeyboardInterrupt:
        m.update(status="interrupted", reason="the process was interrupted; finished steps are kept on the board")
    except Exception as e:
        m.update(status="error", reason=f"{type(e).__name__}: {e}")
    if m["status"] == "running":
        m["status"] = "error"
    if m["status"] in WAITING:
        log(f"\n{m['status'].upper()}: {m.get('reason')}")
        return
    learn(tracer, m, log)
    m.update(ctx.record())
    if plugins.config()["eval"]["autofreeze"]:
        try:
            m["eval_case"] = eval_set.freeze(m, room.board) and m["run_id"]
        except Exception as e:  # noqa: BLE001 - freezing a case never changes the run's outcome
            m["notes"].append(f"eval case not frozen: {str(e)[:160]}")


def resume(run_id, approve=False, reject=None, acknowledge=False, log=print, stop_after=None):
    """Carry a lean run on from its saved board: after the script is approved (or rejected with a note), after a
    technical failure, or after the owner reviewed a cost andon. Finished steps are not redone; a recorded
    narration take comes back from the run's cache."""
    m = memory.manifest(run_id)
    if not m or m.get("orchestration") != "lean":
        raise ValueError(f"{run_id} is not a lean run that can be resumed")
    if m["status"] in ("delivered", "planned"):
        raise ValueError(f"{run_id} is already {m['status']}")
    _check_stop(stop_after, "lean")
    with pages.activate(m.get("page")), editions.activate(m.get("edition")):
        return _resume(m, run_id, approve, reject, acknowledge, log, stop_after)


def _resume(m, run_id, approve, reject, acknowledge, log, stop_after=None):
    state = lean.state(m)
    if m["status"] == "andon_cost":
        if not acknowledge:
            raise ValueError(f"{run_id} stopped on a cost andon ({m.get('reason')}); review it, then resume with --continue")
        state["acknowledged"] = sorted({a["step"] for a in state["andon"]})
    run_dir = memory.run_dir(run_id)
    board = Board.load(os.path.join(run_dir, "board.json"))
    if approve or reject:
        if m["status"] != "awaiting_approval":
            raise ValueError(f"{run_id} is not waiting for a script decision (status {m['status']})")
        if approve:
            m["approved_script"] = board.id("script")
    exporters, _ = plugins.exporters()
    m.update(status="running", resumes=m.get("resumes", 0) + 1, cost_before_resume=m.get("cost_usd", 0.0),
             ai_calls_before=m.get("ai_calls", 0), requests_before=m.get("model_requests", 0))
    m.pop("reason", None)
    m["notes"] = list(m.get("notes", [])) + ([f"script rejected: {reject}"] if reject else [])
    log(f"Studio run {run_id} [lean] resumed ({m['resumes']})")
    with _profile("lean"):
        ctx = craft.begin(random.Random(m.get("seed")))
        brief = board.get("brief") or {}
        if craft.current() and brief:
            craft.current().story(brief["archetype"], brief["topic"])
        with telemetry.Tracer(run_dir, run_id, exporters, metadata={"region": m["region"], "resumed": True}) as tracer:
            room = Newsroom(tracer, m, m.get("requested_topic"), m.get("requested_archetype"), m.get("render", True),
                            m["region"], random.Random(m.get("seed")), log, board=board)
            before = (lambda r: (r.revise([reject]), r.script_qa(repair=False))) if reject else None
            _conduct(room, tracer, m, "lean", ctx, log, before=before, stop_after=stop_after)
        return _finish(tracer, m, run_dir, log)


def learn(tracer, m, log=print):
    """The post-mortem: per-agent lessons into the lessons memory, and which agent caused each failure."""
    brief = m.get("brief") or {}
    if not plugins.config()["learning"]["retrospective"] or not brief.get("topic"):
        return None
    try:
        with tracer.span("stage.retrospective") as span:
            out = retrospective.Retrospective().ask(tracer, retrospective.evidence(m), attempts=1)
            span.set(lessons=len(out["lessons"]), blame=len(out["blame"]))
    except Exception as e:  # noqa: BLE001 - a failed post-mortem never changes the run's outcome
        m["notes"].append(f"retrospective failed: {str(e)[:200]}")
        return None
    added = lessons.add(out["lessons"], m["run_id"], brief.get("archetype"), brief.get("topic"))
    m["retrospective"] = {"summary": out["summary"], "blame": out["blame"],
                          "lessons": [{k: x[k] for k in ("id", "agent", "lesson", "evidence")} for x in added]}
    if added:
        log(f"  retrospective: {len(added)} lesson(s) for {', '.join(sorted({x['agent'] for x in added}))}")
    return m["retrospective"]


def _stages(room):
    """The scripted newsroom: every stage once, in order, stopping at the first unusable result."""
    step = _steps(room.log, 14)
    step("Scout: trends + coverage")
    room.scout()
    step("Showrunner (commissioning editor): pick + frame the story")
    room.commission()
    step("Research desk: story, context, numbers, people, counter-evidence")
    room.research()
    step("Fact desk: numbered, sourced dossier (asks for follow-up research until the gaps close)")
    room.fact_check()
    step("Story editor: treatment (paper edit) - the story sets its own length")
    room.treatment()
    step("Writers' room: writer <-> critic (bounded), producer breaks deadlocks")
    room.write()
    step("Script QA: cold viewer (would they follow?) + gates")
    room.script_qa(repair=True)
    step("Voice director: performance, music, sfx")
    room.sound()
    if room.render_on:
        step("Voice track: record + align the narration before the picture edit")
        room.voice()
    else:
        step("Voice track: skipped (--no-render); the picture edit uses estimated durations")
    step("Picture editor: cut the pictures to the track")
    room.direct()
    step("Assemble story")
    room.assemble()
    if not room.render_on:
        room.m["status"] = "planned"
        return
    step("Render (reuses the voice track; footage, graphics, mix)")
    room.render()
    step("QA gates")
    try:
        room.media_qa()
    except RunAborted as e:
        if e.status == "failed_qa":
            room.reject_video()
        raise
    room.thumbnail()
    room.m["status"] = "delivered"
    step("Publish: title, description, hashtags and place written for the audience, then posted")
    room.publish()


def _steps(log, total):
    count = [0]

    def step(text):
        count[0] += 1
        log(f"{count[0]}/{total} {text}")
    return step


def rework(spans):
    """How often a step ran more than once: the waste a first-pass-yield metric needs."""
    count = lambda name: sum(1 for s in spans if s["name"] == name)  # noqa: E731
    return {"script_repairs": count("stage.script_repair"), "voice_takes": count("stage.voice_track"),
            "renders": count("stage.render"), "direction_runs": count("stage.direction") + count("stage.direction_recut"),
            "follow_up_research": count("stage.follow_up_research"),
            "template_builds": count("stage.graphics_build"),
            "writer_runs": count("agent.writer"), "critic_runs": count("agent.critic")}


def _finish(tracer, m, run_dir, log):
    resumed = bool(m.get("resumes"))            # a resumed run's cost and trace cover every phase
    spans = telemetry.load_trace(run_dir) if resumed else tracer.spans
    cost = (m.get("cost_before_resume", 0.0) if resumed else 0.0) + tracer.cost_usd
    by_stage = telemetry.cost_by_stage(spans, cost)
    m.update(finished=datetime.datetime.now().isoformat(timespec="seconds"), cost_usd=round(cost, 6),
             cost_by_stage=by_stage, ai_calls=(m.get("ai_calls_before", 0) if resumed else 0) + tracer.calls,
             model_requests=(m.get("requests_before", 0) if resumed else 0) + tracer.requests,
             rework=rework(spans), export_errors=tracer.export_errors,
             errors=[{"span": sp["name"], "error": sp["error"]} for sp in spans
                     if sp["status"] == "error" and not (sp["error"] or "").startswith("RunAborted")])
    if m["status"] == "running":
        m["status"] = "error"
    with open(os.path.join(run_dir, "run.json"), "w") as f:
        json.dump(m, f, indent=2, default=str)
    from .report import write_report
    write_report(m, run_dir)
    if m["status"] in WAITING:      # paused, not finished: the run joins memory (with its full cost) when it ends
        log(f"\n{m['status'].upper()}  cost so far ${m['cost_usd']:.4f}  {m.get('reason') or ''}")
        return m
    review = m.get("review") or {}
    memory.append({
        "run_id": m["run_id"], "at": m["started"], "status": m["status"], "reason": m.get("reason"),
        "orchestration": m.get("orchestration"), "producer_tool_calls": len(m.get("producer_log") or []) or None,
        "topic": (m.get("brief") or {}).get("topic"), "archetype": (m.get("playbook") or {}).get("archetype"),
        "host": (m.get("host") or {}).get("name"), "page": m.get("page"),
        "cold_viewer_understood": (m.get("cold_viewer") or {}).get("understood"),
        "cold_viewer_retell": (m.get("cold_viewer") or {}).get("retell"),
        "playbook_version": (m.get("playbook") or {}).get("version"), "slot": (m.get("playbook") or {}).get("slot"),
        "critic_weighted": review.get("weighted"), "critic_scores": review.get("scores"),
        "revisions": len(m.get("writing_attempts", [])),
        "negotiation": (m.get("negotiation") or {}).get("result"),
        "arbitration": ((m.get("negotiation") or {}).get("arbitration") or {}).get("decision"), "gates_failed": [g["gate"] for g in qa.failures(m["gates"])],
        "gates_warned": [g["gate"] for g in qa.warnings(m["gates"])],
        "footage_misses": (m.get("footage") or {}).get("misses", []),
        "footage_mean_fit": (m.get("footage") or {}).get("mean_fit"),
        "agent_versions": m.get("agent_versions"), "lessons_shown": m.get("lessons_shown"),
        "blame": [{"agent": b["agent"], "severity": b["severity"], "failure": b["failure"][:200]}
                  for b in (m.get("retrospective") or {}).get("blame", [])],
        "producer_tools": [s["tool"] for s in m.get("producer_log") or []] or None,
        "specialists": m.get("specialists_consulted"), "graphics_used": m.get("graphics"),
        "cost_usd": m["cost_usd"], "cost_by_stage": by_stage, "model_requests": m["model_requests"],
        "rework": m["rework"], "lean": m.get("lean"), "duration_s": (m.get("media") or {}).get("duration_s"),
        "video": m.get("video"), "story_path": m.get("story_path"), "errors": m["errors"]})
    log(f"\n{m['status'].upper()}  cost ${m['cost_usd']:.4f}  {m.get('reason') or ''}")
    log(f"report: {os.path.relpath(os.path.join(run_dir, 'report.md'), ROOT)}")
    return m
