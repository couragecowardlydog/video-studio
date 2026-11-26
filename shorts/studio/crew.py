"""The crew run: trend -> brief -> writers' room (negotiated script) -> edit plan -> sound -> story -> render -> QA -> deliver.

Every stage is a traced span with its own cost; the run is aborted as early (and cheaply) as possible:
weak topics stop before writing, weak scripts stop before TTS/rendering, and the projected cost of
rendering is checked against the run budget before any audio is generated. A video is delivered only
if every blocking QA gate passes; otherwise it is renamed rejected.mp4.
Everything a run produces stays in its own folder, runs/<run_id>/ (see shorts/runs.py).
"""
import datetime
import json
import os
import random
import re

from .. import ai, runs, telemetry
from ..core import ROOT
from . import hosts, length, memory, negotiation, playbook, plugins, qa
from .team import assembler, director as director_mod, sound as sound_mod
from .team.designer import design
from .team.director import Director
from .team.cold_viewer import ColdViewer
from .team.researcher import Researcher
from .team.script import words
from .team.showrunner import Showrunner
from .team.sound import SoundDesigner

THUMB_USD = 0.06
FOOTAGE_JUDGE_USD = 0.02     # ~$0.0005 per judged shot, with headroom


class RunAborted(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:32] or "story"


def _budget(tracer, extra=0.0, what="next stage"):
    limit = plugins.config()["run_budget_usd"]
    if limit is not None and tracer.cost_usd + extra > limit:
        raise RunAborted("over_budget", f"${tracer.cost_usd:.4f} spent + ${extra:.4f} projected for {what} "
                                        f"exceeds run budget ${limit:.2f}")


def _candidates(topic, region, limit):
    source = plugins.get("trends")
    trends = ([{"topic": topic, "traffic": "manual", "headlines": source.coverage(topic, region)}] if topic else
              [vars(t) for t in source.fetch(region, limit)])
    out, by_id, n = [], {}, 0
    for t in trends:
        hs = []
        for h in t["headlines"][:10]:
            h = {"id": n, **{k: h.get(k, "") for k in ("title", "source", "date")}}
            by_id[n] = {**h, "topic": t["topic"]}
            hs.append(h)
            n += 1
        out.append({"topic": t["topic"], "traffic": t.get("traffic", ""), "headlines": hs})
    return out, by_id


def run(topic=None, archetype=None, render=True, region=None, seed=None, log=print):
    cfg = plugins.config()
    region = region or cfg["region"]
    run_id = runs.new_id()
    run_dir = memory.run_dir(run_id)
    exporters, skipped = plugins.exporters()
    rng = random.Random(seed)
    m = {"run_id": run_id, "started": datetime.datetime.now().isoformat(timespec="seconds"), "status": "running",
         "region": region, "requested_topic": topic, "requested_archetype": archetype, "gates": [], "notes": [],
         "runtime": plugins.get("runtime").name, "exporters_skipped": skipped}
    log(f"Studio run {run_id}  (trace: {os.path.relpath(run_dir, ROOT)}/trace.jsonl)")

    with telemetry.Tracer(run_dir, run_id, exporters, metadata={"region": region, "topic": topic or ""}) as tracer:
        try:
            with tracer.span("run"):
                _stages(tracer, m, topic, archetype, render, region, rng, log)
        except RunAborted as e:
            m.update(status=e.status, reason=e.reason)
        except ai.BudgetExceeded as e:
            m.update(status="over_budget", reason=str(e))
        except Exception as e:
            m.update(status="error", reason=f"{type(e).__name__}: {e}")
    return _finish(tracer, m, run_dir, log)


def _stages(tracer, m, topic, archetype, render, region, rng, log):
    cfg = plugins.config()
    catalog = playbook.catalog()

    log("1/9 Scout: trends + coverage")
    with tracer.span("stage.scout", region=region) as s:
        candidates, by_id = _candidates(topic, region, 8)
        s.set(candidates=len(candidates), headlines=len(by_id))
    if not by_id:
        raise RunAborted("no_topic", "no headlines found")

    log("2/9 Showrunner: pick + frame the story")
    with tracer.span("stage.showrunner") as s:
        brief = Showrunner().run(tracer, candidates, catalog, memory.recent_topics())
        if archetype:
            if archetype not in catalog:
                raise RunAborted("error", f"unknown archetype {archetype}")
            brief["archetype"] = archetype
        s.set(topic=brief["topic"], archetype=brief["archetype"], suitability=brief["suitability"])
    m["brief"] = brief
    log(f"    {brief['topic']} -> {brief['archetype']} ({brief['emotion']}), suitability {brief['suitability']}/10")
    if (brief.get("skip") or brief["suitability"] < 5) and not topic:
        raise RunAborted("no_suitable_topic", f"suitability {brief['suitability']}: {brief.get('risks')}")
    m["notes"] += [f"showrunner risk: {r}" for r in brief.get("risks", [])]
    headlines = [by_id[i] for i in brief["headline_ids"] if i in by_id] or \
                [h for h in by_id.values() if h["topic"] == brief["topic"]] or list(by_id.values())[:8]
    m["headlines"] = headlines

    pb, slot = playbook.select(brief["archetype"], rng)
    host = hosts.for_playbook(brief["archetype"])
    m["host"] = host
    m["playbook"] = {"archetype": pb["archetype"], "version": pb["version"], "slot": slot}
    log(f"    host {host['name']} — {host['role']} ({host['voice_persona']})")
    seconds = length.target(pb, brief.get("target_duration_s"))
    budget_words = length.word_range(pb, seconds)
    m["target_duration_s"] = seconds
    log(f"    playbook {pb['archetype']} v{pb['version']} ({slot}); target ~{seconds}s = {budget_words[0]}-"
        f"{budget_words[1]} words (platform max {length.platform_bounds()[1]}s)")
    _budget(tracer)

    log("3/9 Researcher: source-backed context")
    _budget(tracer, 0.04, "research + cold-viewer QA")
    with tracer.span("stage.research") as s:
        research = Researcher().run(brief, headlines, region)
        m["research"] = research
        s.set(sources=len(research["sources"]), queries=len(research["searches"]))
    log(f"    {len(research['sources'])} cited sources")

    log("4/9 Writers' room: writer <-> critic (bounded), producer breaks deadlocks")
    with tracer.span("stage.writing", archetype=pb["archetype"]) as s:
        room = negotiation.negotiate(tracer, pb, brief, headlines, seconds, budget_words, cfg,
                                     before_turn=lambda what: _budget(tracer, what=what), log=log,
                                     host=host, research=research)
        draft, review = room.draft, room.review
        if room.arbitration:
            review = {**review, "arbitration": room.arbitration}
        s.set(attempts=len(room.attempts), weighted=review["weighted"], result=room.result,
              arbitration=(room.arbitration or {}).get("decision"))
    with tracer.span("stage.script_qa") as s:
        cold = ColdViewer().run(tracer, draft)
        if not qa.cold_viewer_passes(cold) or review.get("lint"):
            _budget(tracer, 0.04, "one bounded story-quality repair")
            with tracer.span("stage.script_repair"):
                draft, review, cold, revision = negotiation.repair_script_quality(
                    tracer, pb, brief, headlines, draft, review, cold, seconds, budget_words,
                    host=host, research=research)
                room.draft, room.review = draft, review
                room.attempts.append({"attempt": len(room.attempts) + 1, "weighted": review["weighted"],
                                      "lint": len(review["lint"]),
                                      "unsupported": len(review.get("unsupported_claims", [])),
                                      "scores": review["scores"], "notes": len(review.get("issues", [])),
                                      "quality_repair": True})
                room.transcript.append({"round": len(room.transcript) + 1, "gain": 0,
                                        "angle": revision.get("angle", ""),
                                        "quality_repair": True,
                                        "responses": revision["responses"], "rulings": review.get("rulings", [])})
                m["notes"].append("script received one bounded quality repair before the final comprehension check")
        m["cold_viewer"] = cold
        m.update(script=draft, review=review, writing_attempts=room.attempts, negotiation=room.summary)
        gates = qa.script_gates(draft, review, pb, cfg["min_critic_score"], budget_words, cfg["arbitration_band"],
                                cold_viewer=cold)
        m["gates"] += gates
        s.set(failed=[g["gate"] for g in qa.failures(gates)])
    if not qa.passed(gates):
        raise RunAborted("rejected_script", "; ".join(f"{g['gate']}={g['value']}" for g in qa.failures(gates)))

    log("5/9 Director: edit plan")
    data = assembler.chart_data(brief.get("ticker"))
    with tracer.span("stage.direction", chart=bool(data)) as s:
        plan = Director().run(tracer, pb, draft["beats"], has_chart=bool(data), lessons=memory.footage_lessons())
        beats, notes = director_mod.apply(assembler.clean_beats(draft["beats"]), plan, pb, has_chart=bool(data))
        s.set(dropped=len(notes), shots=sum(len(b.get("shots", [])) for b in beats))
    m["notes"] += notes
    m["edit_plan"] = plan

    log("6/9 Sound designer")
    with tracer.span("stage.sound") as s:
        sound_plan = sound_mod.clamp(SoundDesigner().run(tracer, pb, beats, brief, host), pb, beats, host)
        s.set(voice=sound_plan["voice_persona"], music=sound_plan["music_query"],
              directed_lines=len(sound_plan["delivery"]))
    sound_plan["host"] = host
    m["sound_plan"] = sound_plan

    log("7/9 Assemble story")
    with tracer.span("stage.assemble") as s:
        meta = {"run_id": m["run_id"], "playbook_version": pb["version"], "playbook_slot": slot}
        story = assembler.build(draft, beats, sound_plan, brief, meta, data, research)
        name = _slug(draft["title"])
        files = runs.paths(memory.run_dir(m["run_id"]))
        story_path = files["story"]
        with open(story_path, "w") as f:
            json.dump(story, f, indent=2)
        s.set(story=os.path.relpath(story_path, ROOT), beats=len(beats))
    m.update(story_path=story_path, name=name)
    log(f"    {os.path.relpath(story_path, ROOT)}")
    if not render:
        m["status"] = "planned"
        return

    minutes = words(beats) / length.wpm(pb)
    tts = minutes * ai.registry.speech_cost_per_minute() * 1.5     # headroom for a retake / pickups
    _budget(tracer, tts + FOOTAGE_JUDGE_USD + (THUMB_USD if cfg["thumbnail"] else 0), "render + thumbnail")

    log("8/9 Render (narration, footage, graphics, mix)")
    with tracer.span("stage.render") as s:
        result = plugins.get("renderer").render(story_path, memory.run_dir(m["run_id"]))
        for row in ai.registry.ledger_rows(m["run_id"]):
            if row.get("span") == "stage.render":
                telemetry.record_usage(row)
        s.set(ok=result.ok)
        if not result.ok:
            s.status, s.error = "error", result.log[-600:]
    m.update(video=result.video_path, build_dir=result.build_dir, render_log_tail=result.log[-3000:])
    if not result.ok:
        m["gates"].append(qa.gate("render.ok", False, detail=result.log[-400:]))
        raise RunAborted("failed_render", "renderer failed; see render_log_tail")

    log("9/9 QA gates")
    with tracer.span("stage.media_qa") as s:
        report = plugins.get("probe").inspect(result.video_path)
        gates = qa.media_gates(report, result.build_dir)
        m["footage"] = qa.footage(result.build_dir)
        gates.append(qa.footage_gate(m["footage"]))
        m["gates"] += gates
        m["media"] = vars(report)
        s.set(failed=[g["gate"] for g in qa.failures(gates)])
    for g in gates:
        log(f"    {'PASS' if g['ok'] else 'FAIL'}  {g['gate']:<28} {g['value']}")
    if not qa.passed(gates):
        if os.path.exists(result.video_path):
            os.replace(result.video_path, files["rejected"])
        m["video"] = files["rejected"]
        raise RunAborted("failed_qa", "; ".join(f"{g['gate']}={g['value']}" for g in qa.failures(gates)))

    if cfg["thumbnail"] and plan.get("thumbnail_prompt"):
        with tracer.span("stage.thumbnail"):
            try:
                m["thumbnail"] = design(tracer, plan["thumbnail_prompt"], files["thumbnail"])
            except ai.AIError as e:
                m["notes"].append(f"thumbnail failed: {e}")
    m["status"] = "delivered"


def _finish(tracer, m, run_dir, log):
    spans = tracer.spans
    by_stage = {}
    for sp in spans:
        if sp["name"].startswith("stage."):
            by_stage[sp["name"][6:]] = round(by_stage.get(sp["name"][6:], 0) + sp["cost_usd"], 6)
    m.update(finished=datetime.datetime.now().isoformat(timespec="seconds"), cost_usd=round(tracer.cost_usd, 6),
             cost_by_stage=by_stage, ai_calls=tracer.calls, export_errors=tracer.export_errors,
             errors=[{"span": sp["name"], "error": sp["error"]} for sp in spans
                     if sp["status"] == "error" and not (sp["error"] or "").startswith("RunAborted")])
    if m["status"] == "running":
        m["status"] = "error"
    with open(os.path.join(run_dir, "run.json"), "w") as f:
        json.dump(m, f, indent=2, default=str)
    from .report import write_report
    write_report(m, run_dir)
    review = m.get("review") or {}
    memory.append({
        "run_id": m["run_id"], "at": m["started"], "status": m["status"], "reason": m.get("reason"),
        "topic": (m.get("brief") or {}).get("topic"), "archetype": (m.get("playbook") or {}).get("archetype"),
        "host": (m.get("host") or {}).get("name"),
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
        "cost_usd": m["cost_usd"], "cost_by_stage": by_stage, "duration_s": (m.get("media") or {}).get("duration_s"),
        "video": m.get("video"), "story_path": m.get("story_path"), "errors": m["errors"]})
    log(f"\n{m['status'].upper()}  cost ${m['cost_usd']:.4f}  {m.get('reason') or ''}")
    log(f"report: {os.path.relpath(os.path.join(run_dir, 'report.md'), ROOT)}")
    return m
