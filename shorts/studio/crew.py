"""The crew run: trend -> brief -> script <-> critique -> edit plan -> sound -> story -> render -> QA -> deliver.

Every stage is a traced span with its own cost; the run is aborted as early (and cheaply) as possible:
weak topics stop before writing, weak scripts stop before TTS/rendering, and the projected cost of
rendering is checked against the run budget before any audio is generated. A video is delivered only
if every blocking QA gate passes; otherwise it is moved to output/rejected/.
"""
import datetime
import json
import os
import random
import re
import shutil
import uuid

from .. import ai, telemetry
from ..core import ROOT
from . import length, memory, playbook, plugins, qa
from .team import assembler, critic as critic_mod, director as director_mod, sound as sound_mod
from .team.critic import Critic
from .team.designer import design
from .team.director import Director
from .team.script import words
from .team.showrunner import Showrunner
from .team.sound import SoundDesigner
from .team.writer import Writer

THUMB_USD = 0.06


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
    run_id = f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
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

    log("1/8 Scout: trends + coverage")
    with tracer.span("stage.scout", region=region) as s:
        candidates, by_id = _candidates(topic, region, 8)
        s.set(candidates=len(candidates), headlines=len(by_id))
    if not by_id:
        raise RunAborted("no_topic", "no headlines found")

    log("2/8 Showrunner: pick + frame the story")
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
    m["playbook"] = {"archetype": pb["archetype"], "version": pb["version"], "slot": slot}
    seconds = length.target(pb, brief.get("target_duration_s"))
    budget_words = length.word_range(pb, seconds)
    m["target_duration_s"] = seconds
    log(f"    playbook {pb['archetype']} v{pb['version']} ({slot}); target ~{seconds}s = {budget_words[0]}-"
        f"{budget_words[1]} words (platform max {length.platform_bounds()[1]}s)")
    _budget(tracer)

    log("3/8 Writer <-> Critic")
    with tracer.span("stage.writing", archetype=pb["archetype"]) as s:
        best, feedback, attempts = None, None, []
        for attempt in range(cfg["max_revisions"] + 1):
            # Always revise the best draft so far, so a weaker rewrite can never become the base.
            draft = Writer().run(tracer, pb, brief, headlines, previous=best and best[1], feedback=feedback,
                                 seconds=seconds, word_range=budget_words)
            review = Critic().run(tracer, pb, brief, headlines, draft, word_range=budget_words)
            attempts.append({"attempt": attempt + 1, "weighted": review["weighted"], "lint": len(review["lint"]),
                             "unsupported": len(review.get("unsupported_claims", [])), "scores": review["scores"]})
            log(f"    draft {attempt + 1}: {review['weighted']:.2f}/10, {len(review['lint'])} lint, "
                f"{len(review.get('unsupported_claims', []))} unsupported, {words(draft['beats'])} words")
            rank = review["weighted"] - 2 * (review["verdict"] == "revise")
            if best is None or rank > best[0]:
                best = (rank, draft, review)
            if review["verdict"] == "ok" and review["weighted"] >= cfg["min_critic_score"]:
                break
            feedback = critic_mod.feedback(best[2])
            _budget(tracer, what="revision")
        _, draft, review = best
        s.set(attempts=len(attempts), weighted=review["weighted"])
    m.update(script=draft, review=review, writing_attempts=attempts)

    with tracer.span("stage.script_qa") as s:
        gates = qa.script_gates(draft, review, pb, cfg["min_critic_score"], budget_words)
        m["gates"] += gates
        s.set(failed=[g["gate"] for g in qa.failures(gates)])
    if not qa.passed(gates):
        raise RunAborted("rejected_script", "; ".join(f"{g['gate']}={g['value']}" for g in qa.failures(gates)))

    log("4/8 Director: edit plan")
    data = assembler.chart_data(brief.get("ticker"))
    with tracer.span("stage.direction", chart=bool(data)) as s:
        plan = Director().run(tracer, pb, draft["beats"], has_chart=bool(data))
        beats, notes = director_mod.apply(assembler.clean_beats(draft["beats"]), plan, pb, has_chart=bool(data))
        s.set(dropped=len(notes), shots=sum(len(b.get("shots", [])) for b in beats))
    m["notes"] += notes
    m["edit_plan"] = plan

    log("5/8 Sound designer")
    with tracer.span("stage.sound") as s:
        sound_plan = sound_mod.clamp(SoundDesigner().run(tracer, pb, beats, brief), pb, beats)
        s.set(voice=sound_plan["voice_persona"], music=sound_plan["music_query"],
              directed_lines=len(sound_plan["delivery"]))
    m["sound_plan"] = sound_plan

    log("6/8 Assemble story")
    with tracer.span("stage.assemble") as s:
        meta = {"run_id": m["run_id"], "playbook_version": pb["version"], "playbook_slot": slot}
        story = assembler.build(draft, beats, sound_plan, brief, meta, data)
        name = f"studio_{_slug(draft['title'])}_{m['run_id'][-4:]}"
        story_path = os.path.join(plugins.path(cfg["stories_dir"]), f"{name}.json")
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
    _budget(tracer, tts + (THUMB_USD if cfg["thumbnail"] else 0), "render + thumbnail")

    log("7/8 Render (narration, footage, graphics, mix)")
    out_dir = plugins.path(cfg["output_dir"])
    with tracer.span("stage.render") as s:
        result = plugins.get("renderer").render(story_path, out_dir)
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

    log("8/8 QA gates")
    with tracer.span("stage.media_qa") as s:
        report = plugins.get("probe").inspect(result.video_path)
        gates = qa.media_gates(report, result.build_dir)
        m["gates"] += gates
        m["media"] = vars(report)
        s.set(failed=[g["gate"] for g in qa.failures(gates)])
    for g in gates:
        log(f"    {'PASS' if g['ok'] else 'FAIL'}  {g['gate']:<28} {g['value']}")
    if not qa.passed(gates):
        rejected = os.path.join(out_dir, "rejected")
        os.makedirs(rejected, exist_ok=True)
        dest = os.path.join(rejected, os.path.basename(result.video_path))
        if os.path.exists(result.video_path):
            shutil.move(result.video_path, dest)
        m["video"] = dest
        raise RunAborted("failed_qa", "; ".join(f"{g['gate']}={g['value']}" for g in qa.failures(gates)))

    if cfg["thumbnail"] and plan.get("thumbnail_prompt"):
        with tracer.span("stage.thumbnail"):
            try:
                m["thumbnail"] = design(tracer, plan["thumbnail_prompt"], os.path.join(out_dir, f"{name}_thumb.png"))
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
        "playbook_version": (m.get("playbook") or {}).get("version"), "slot": (m.get("playbook") or {}).get("slot"),
        "critic_weighted": review.get("weighted"), "critic_scores": review.get("scores"),
        "revisions": len(m.get("writing_attempts", [])), "gates_failed": [g["gate"] for g in qa.failures(m["gates"])],
        "cost_usd": m["cost_usd"], "cost_by_stage": by_stage, "duration_s": (m.get("media") or {}).get("duration_s"),
        "video": m.get("video"), "story_path": m.get("story_path"), "errors": m["errors"]})
    log(f"\n{m['status'].upper()}  cost ${m['cost_usd']:.4f}  {m.get('reason') or ''}")
    log(f"report: {os.path.relpath(os.path.join(run_dir, 'report.md'), ROOT)}")
    return m
