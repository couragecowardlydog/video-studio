"""The newsroom's stages, shared by both orchestrations.

`Newsroom` holds one run's state and does each job a newsroom does - commission, research, fact-check,
treatment, writing, script QA, sound, voice, picture edit, assembly, render, media QA - as one method.
The scripted crew (crew.py) calls them in a fixed order; the executive producer (autonomous mode) calls
them as tools, in any order, as often as the story needs. Each stage writes what it made to the
newsroom board and returns a compact summary.

A stage raises RunAborted when the result cannot be used as it is (no facts, a failed gate, a broken
render). The scripted crew stops there; the executive producer receives it as evidence and decides.
"""
import json
import os
import re

from ... import ai, runs, telemetry
from ...core import ROOT
from .. import craft, editions, evolve, graphics_builder, hosts, length, memory, negotiation, playbook, plugins, qa
from .. import rundown
from .. import publish as publish_mod
from .. import questions as viewer_questions
from ..team import assembler, director as director_mod, fact_desk, sound as sound_mod
from ..team import researcher as researcher_mod
from ..team.cold_viewer import check as cold_check
from ..team.designer import design
from ..team.director import Director
from ..team.fact_desk import FactDesk
from ..team.researcher import Researcher
from ..team.script import words
from ..team.showrunner import Showrunner
from ..team.sound import SoundDesigner
from ..team.story_editor import StoryEditor
from .board import Board

THUMB_USD = 0.06
RESEARCH_USD = 0.40          # 5 researcher agents (~10 searches/reads each) + fact desk + treatment
FOOTAGE_JUDGE_USD = 0.02     # ~$0.0005 per judged shot, with headroom
HARD_SCRIPT_GATES = ("script.lint", "script.factuality", "script.moderation")


class RunAborted(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def render_error(log):
    """The renderer's own error and where in our code it came from, so the producer can fix the cause."""
    lines = [x.strip() for x in (log or "").splitlines() if x.strip()]
    if not lines:
        return "no log"
    ours = [x for x in lines if x.startswith("File ") and "/shorts/" in x and "/.venv/" not in x]
    where = f" (at {ours[-1].split('/shorts/', 1)[1]})" if ours else ""
    return (lines[-1] + where)[:400]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:32] or "story"


def budget(tracer, extra=0.0, what="next stage"):
    limit = plugins.config()["run_budget_usd"]
    if limit is not None and tracer.cost_usd + extra > limit:
        raise RunAborted("over_budget", f"${tracer.cost_usd:.4f} spent + ${extra:.4f} projected for {what} "
                                        f"exceeds run budget ${limit:.2f}")


def _capture_render_usage(tracer, run_id, seen):
    rows = [row for row in ai.registry.ledger_rows(run_id) if row.get("span") == "stage.render"]
    for row in rows[seen:]:
        telemetry.record_usage(row)
    return len(rows)


def candidates(topic, region, limit):
    source = plugins.get("trends")
    page = plugins.config().get("page") or {}
    if topic:
        trends = [{"topic": topic, "traffic": "manual", "headlines": source.coverage(topic, region)}]
    else:
        # A page's own news searches come first; the regional trending list is added when it asks for it.
        trends = [{"topic": q, "traffic": "page beat", "headlines": source.coverage(q, region)}
                  for q in page.get("queries") or []]
        if page.get("include_trends", True):
            trends += [vars(t) for t in source.fetch(region, limit)]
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


def progress(dossier):
    return (len(viewer_questions.answered(dossier)), sum(1 for f in dossier["facts"] if f.get("figure")),
            len(dossier["facts"]))


def research_desks(tracer, brief, headlines, region, asked, desks, cfg, notebook=None):
    """Staff the desks: researcher agents (sharing one notebook per run), or hosted search when the
    runtime cannot execute tools. Returns (research, notebook or None)."""
    if cfg["researcher"]["mode"] == "agent":
        notebook = notebook or researcher_mod.Notebook()
        try:
            return researcher_mod.investigate(tracer, brief, headlines, region, desks, asked, notebook), notebook
        except ai.Unsupported:
            pass
    return Researcher().run(brief, headlines, region, desks=desks, questions=asked), None


def follow_up(tracer, research, brief, headlines, region, asked, cfg, log, notebook=None):
    """Research the fact desk's named gaps and rebuild the dossier; stop when there are none, when a
    round adds nothing, or at the configured ceiling. Returns (research, rounds run)."""
    ceiling, rounds = cfg["research_follow_ups"], 0
    while research["dossier"].get("follow_up") and (ceiling is None or rounds < ceiling):
        gaps = {f"follow_up_{rounds + 1}_{g.get('desk') or i}": g["task"]
                for i, g in enumerate(research["dossier"]["follow_up"]) if g.get("task")}
        if not gaps:
            break
        rounds += 1
        before = progress(research["dossier"])
        log(f"    follow-up research {rounds}: {', '.join(gaps)}")
        with tracer.span("stage.follow_up_research", round=rounds, desks=sorted(gaps)) as s:
            try:
                more, notebook = research_desks(tracer, brief, headlines, region, asked, gaps, cfg, notebook)
            except ai.AIError as e:
                s.set(error=str(e)[:200])
                log(f"    follow-up research stopped: {e}")
                break
            s.set(sources=len(more["sources"]))
        research = researcher_mod.merge(research, more)
        with tracer.span("stage.fact_desk", round=rounds):
            research["dossier"] = FactDesk().run(tracer, brief, research, questions=asked, notebook=notebook,
                                                 region=region)
        if all(a <= b for a, b in zip(progress(research["dossier"]), before)):
            log("    follow-up research added nothing new; moving on")
            break
    return research, rounds


class Newsroom:
    """One run's working state plus every stage. Stages read their inputs from earlier stages and
    record what they made on the board; `need()` names the missing step instead of failing obscurely."""

    def __init__(self, tracer, m, topic=None, archetype=None, render=True, region=None, rng=None, log=print,
                 board=None):
        self.tracer, self.m, self.log = tracer, m, log
        self.topic, self.archetype, self.render_on, self.region, self.rng = topic, archetype, render, region, rng
        self.cfg = plugins.config()
        self.board = board or Board(os.path.join(memory.run_dir(m["run_id"]), "board.json"))
        self.files = runs.paths(memory.run_dir(m["run_id"]))
        self.by_id, self.candidates = {}, []
        self.notes_for = {}         # stage -> the executive producer's notes for its next run
        self.notebook = None
        self.track = None
        self.data = None
        self._render_usage_rows_seen = 0

    # -- helpers -----------------------------------------------------------------------------------------
    def need(self, *kinds):
        missing = [k for k in kinds if self.board.get(k) is None]
        if missing:
            raise RunAborted("missing_input", f"needs {', '.join(missing)} first")

    def _brief(self, stage):
        """The brief as the members see it, with the producer's notes for this stage when there are any."""
        brief = self.board.get("brief")
        notes = self.notes_for.pop(stage, None)
        return {**brief, "producer_notes": notes} if notes else brief

    @property
    def pb(self):
        return self.board.get("playbook")["pb"]

    @property
    def host(self):
        return self.m["host"]

    @property
    def asked(self):
        return viewer_questions.for_playbook(self.pb)

    def restore(self):
        """State a resumed run does not keep on the board: the chart data the cut was planned with."""
        if self.data is None and self.board.get("cut") is not None:
            self.data = assembler.chart_data((self.board.get("brief") or {}).get("ticker"))

    def dossier_view(self):
        research = self.board.get("research")
        return {"dossier": research["dossier"], "sources": research["sources"]}

    # -- stages ------------------------------------------------------------------------------------------
    def scout(self):
        with self.tracer.span("stage.scout", region=self.region) as s:
            self.candidates, self.by_id = candidates(self.topic, self.region, 8)
            s.set(candidates=len(self.candidates), headlines=len(self.by_id))
        if not self.by_id:
            raise RunAborted("no_topic", "no headlines found")
        return {"candidates": [c["topic"] for c in self.candidates], "headlines": len(self.by_id)}

    def commission(self):
        if not self.by_id:
            self.scout()
        catalog = playbook.catalog()
        allowed = (plugins.config().get("page") or {}).get("archetypes")
        if allowed:
            catalog = {a: v for a, v in catalog.items() if a in allowed}
        with self.tracer.span("stage.showrunner") as s:
            brief = Showrunner().run(self.tracer, self.candidates, catalog, memory.recent_topics())
            if self.archetype:
                if self.archetype not in catalog:
                    raise RunAborted("error", f"unknown archetype {self.archetype}")
                brief["archetype"] = self.archetype
            s.set(topic=brief["topic"], archetype=brief["archetype"], suitability=brief["suitability"])
        edition = self.cfg.get("edition")
        if edition:
            brief["edition"] = {k: edition[k] for k in ("name", "format", "runtime_s")}
            if edition.get("rundown"):
                brief["edition"]["close"] = edition["rundown"].get("close", "")
                brief["rundown"] = rundown.pick(self.candidates, self.by_id, brief,
                                                edition["rundown"].get("quick_hits", 3),
                                                edition["rundown"].get("kicker"))
        self.m["brief"] = brief
        if craft.current():
            craft.current().story(brief["archetype"], brief["topic"])
        self.log(f"    {brief['topic']} -> {brief['archetype']} ({brief['emotion']}), suitability {brief['suitability']}/10")
        if (brief.get("skip") or brief["suitability"] < 5) and not self.topic:
            raise RunAborted("no_suitable_topic", f"suitability {brief['suitability']}: {brief.get('risks')}")
        self.m["notes"] += [f"showrunner risk: {r}" for r in brief.get("risks", [])]
        by_id = self.by_id
        headlines = [by_id[i] for i in brief["headline_ids"] if i in by_id] or \
                    [h for h in by_id.values() if h["topic"] == brief["topic"]] or list(by_id.values())[:8]
        self.m["headlines"] = headlines
        pb, slot = playbook.select(brief["archetype"], self.rng)
        host = hosts.for_playbook(brief["archetype"])
        self.m["host"] = host
        self.m["playbook"] = {"archetype": pb["archetype"], "version": pb["version"], "slot": slot}
        self.log(f"    host {host['name']} — {host['role']} ({host['voice_persona']}); playbook {pb['archetype']} "
                 f"v{pb['version']} ({slot})")
        self.board.put("brief", brief, f"{brief['topic']} as {brief['archetype']}: {brief.get('angle', '')}")
        self.board.put("headlines", headlines, f"{len(headlines)} headlines")
        self.board.put("playbook", {"pb": pb, "slot": slot}, f"{pb['archetype']} v{pb['version']} ({slot})")
        budget(self.tracer)
        return {"topic": brief["topic"], "archetype": brief["archetype"], "angle": brief.get("angle", ""),
                "why_now": brief.get("why_now", ""), "suitability": brief["suitability"], "host": host["name"],
                "risks": brief.get("risks", []), "viewer_questions": [q["ask"] for q in self.asked]}

    def research(self, desks=None):
        """desks None: the full desk line-up; {name: task}: extra desks merged into the research so far."""
        self.need("brief")
        brief, headlines = self._brief("research"), self.board.get("headlines")
        if desks is None:
            budget(self.tracer, RESEARCH_USD, "research desks + fact desk + treatment")
        with self.tracer.span("stage.research" if desks is None else "stage.follow_up_research") as s:
            found, self.notebook = research_desks(self.tracer, brief, headlines, self.region, self.asked, desks,
                                                  self.cfg, self.notebook)
            s.set(sources=len(found["sources"]), queries=len(found["searches"]), desks=len(found["desks"]),
                  mode="agent" if self.notebook else "hosted", pages_read=len(found.get("pages_read", [])))
        before = self.board.get("research")
        research = researcher_mod.merge(before, found) if before and desks is not None else found
        self.m["notes"] += [f"research desk failed: {f}" for f in found.get("failed_desks", [])]
        self.log(f"    {len(found['desks'])} desks ({'researcher agents' if self.notebook else 'hosted search'}), "
                 f"{len(found['searches'])} searches, {len(found.get('pages_read', []))} pages read, "
                 f"{len(found['sources'])} cited sources")
        self.board.put("research", research, f"{len(research['desks'])} desks, {len(research['sources'])} sources",
                       made_from=("brief",))
        return {"desks": [d.get("desk", d) if isinstance(d, dict) else d for d in found["desks"]],
                "searches": len(found["searches"]), "pages_read": len(found.get("pages_read", [])),
                "sources": len(research["sources"]), "failed_desks": found.get("failed_desks", [])}

    def fact_check(self, chase_gaps=True):
        """chase_gaps: True = research every gap the fact desk names; "required" = only when a required viewer
        question is still unanswered; False = never (the producer decides)."""
        self.need("brief", "research")
        research, brief = dict(self.board.get("research")), self._brief("fact_check")
        with self.tracer.span("stage.fact_desk") as s:
            desk = FactDesk()
            research["dossier"] = desk.run(self.tracer, brief, research, questions=self.asked,
                                           notebook=self.notebook, region=self.region)
            s.set(facts=len(research["dossier"]["facts"]),
                  answered=sorted(viewer_questions.answered(research["dossier"])),
                  researchers_dispatched=[n["desk"] for n in desk.dispatched])
        if desk.dispatched:
            self.log(f"    fact desk sent researchers after: {', '.join(n['desk'] for n in desk.dispatched)}")
        rounds = 0
        answered = viewer_questions.answered(research["dossier"])
        required_open = [q for q in self.asked if q.get("required") and q["id"] not in answered]
        if desk.owns_gaps:          # its researchers already chased every gap; what is left is genuinely open
            self.m["notes"] += [f"open after research: {g.get('task')}" for g in research["dossier"].get("follow_up", [])]
        elif chase_gaps is True or (chase_gaps == "required" and required_open):
            research, rounds = follow_up(self.tracer, research, brief, self.board.get("headlines"), self.region,
                                         self.asked, self.cfg, self.log, self.notebook)
        if brief.get("rundown"):
            research["dossier"] = rundown.add_facts(research["dossier"], brief["rundown"])
        facts = research["dossier"]["facts"]
        known = viewer_questions.answered(research["dossier"])
        self.m["research"] = research
        self.m["research_rounds"] = self.m.get("research_rounds", 0) + rounds
        self.board.put("research", research, f"{len(facts)} facts, answers {len(known)}/{len(self.asked)} viewer "
                                              f"questions", made_from=("brief",))
        self.board.put("dossier", self.dossier_view(), f"{len(facts)} facts", made_from=("research",))
        self.log(f"    {len(facts)} facts ({sum(1 for f in facts if f.get('figure'))} with figures); answers "
                 f"{len(known)}/{len(self.asked)} viewer questions"
                 + (f" (unknown: {', '.join(q['id'] for q in self.asked if q['id'] not in known)})"
                    if len(known) < len(self.asked) else ""))
        if not facts:
            raise RunAborted("no_facts", "the fact desk could not verify any fact from the research")
        return {"facts": len(facts), "with_figures": sum(1 for f in facts if f.get("figure")),
                "answered_questions": sorted(known),
                "unanswered_questions": [q["ask"] for q in self.asked if q["id"] not in known],
                "open_gaps": [g.get("task") for g in research["dossier"].get("follow_up", [])],
                "researchers_dispatched": [n["desk"] for n in desk.dispatched]}

    def treatment(self):
        self.need("brief", "dossier")
        with self.tracer.span("stage.treatment") as s:
            treatment = StoryEditor().run(self.tracer, self.pb, self._brief("treatment"), self.dossier_view(),
                                          self.host)
            s.set(beats=len(treatment["beats"]), runtime_s=treatment["runtime_s"])
        self.m["treatment"] = treatment
        self.m["notes"] += treatment["notes"]
        if not treatment["beats"]:      # the editor held the story (e.g. it was already told): nothing to write
            raise RunAborted("no_story", f"the story editor found no story to tell: {treatment.get('logline', '')}"[:400])
        seconds = length.target(self.pb, treatment["runtime_s"])
        if self.cfg.get("edition"):
            seconds = editions.fit(seconds, self.cfg["edition"])
        self.m["target_duration_s"] = seconds
        self.board.put("treatment", treatment, f"{len(treatment['beats'])} beats, ~{seconds}s: {treatment['logline']}",
                       made_from=("dossier",))
        words_range = length.word_range(self.pb, seconds)
        self.log(f"    {treatment['logline']}")
        self.log(f"    {len(treatment['beats'])} beats, ~{seconds}s (~{words_range[0]}-{words_range[1]} words); "
                 f"{length.fit_note(seconds)}")
        return {"logline": treatment["logline"], "central_question": treatment.get("central_question", ""),
                "beats": [f"{b['purpose']}: {b['point']}" for b in treatment["beats"]], "seconds": seconds,
                "notes": treatment["notes"]}

    def _writing_args(self):
        seconds = self.m["target_duration_s"]
        return seconds, length.word_range(self.pb, seconds)

    def _store_script(self, draft, review, how):
        self.board.put("script", {"draft": draft, "review": review},
                       f"{how}: {draft['title']} - critic {review['weighted']:.2f}/10, {words(draft['beats'])} words",
                       made_from=("treatment", "dossier"))
        self.board.items.pop("script_check", None)

    def write(self):
        self.need("treatment")
        seconds, writer_words = self._writing_args()
        brief = self._brief("write")
        with self.tracer.span("stage.writing", archetype=self.pb["archetype"]) as s:
            room = negotiation.negotiate(self.tracer, self.pb, brief, self.board.get("headlines"), seconds,
                                         writer_words, self.cfg,
                                         before_turn=lambda what: budget(self.tracer, what=what), log=self.log,
                                         host=self.host, research=self.dossier_view(),
                                         treatment=self.board.get("treatment"), lint_range=None)
            review = room.review
            if room.arbitration:
                review = {**review, "arbitration": room.arbitration}
            s.set(attempts=len(room.attempts), weighted=review["weighted"], result=room.result,
                  arbitration=(room.arbitration or {}).get("decision"))
        self.room = room
        self.m.update(script=room.draft, review=review, writing_attempts=room.attempts, negotiation=room.summary)
        self._store_script(room.draft, review, f"writers' room ({room.result})")
        return self._script_summary(room.draft, review)

    def _script_summary(self, draft, review):
        return {"title": draft["title"], "critic_score": review["weighted"], "verdict": review.get("verdict"),
                "critic_notes": [f"{n.get('severity', '')}: {n.get('problem', '')}" for n in
                                 negotiation.notes(review)][:6],
                "words": words(draft["beats"]), "narration": " ".join(b.get("vo", "") for b in draft["beats"])}

    def revise(self, notes=()):
        """Rewrite the current script against the cold viewer's reading and the given notes."""
        self.need("script")
        seconds, writer_words = self._writing_args()
        cur, cold = self.board.get("script"), self.m.get("cold_viewer") or {"understood": True}
        draft, review = cur["draft"], cur["review"]
        extra = [{"id": f"producer{i + 1}", "severity": "blocker", "problem": n, "fix": "address this note"}
                 for i, n in enumerate(notes)]
        with self.tracer.span("stage.script_repair"):
            draft, review, cold, revision = negotiation.repair_script_quality(
                self.tracer, self.pb, self._brief("write"), self.board.get("headlines"), draft, review, cold,
                seconds, writer_words, host=self.host, research=self.dossier_view(),
                treatment=self.board.get("treatment"), lint_range=None, extra_notes=extra)
        attempts = self.m.setdefault("writing_attempts", [])
        attempts.append({"attempt": len(attempts) + 1, "weighted": review["weighted"], "lint": len(review["lint"]),
                         "unsupported": len(review.get("unsupported_claims", [])), "scores": review["scores"],
                         "notes": len(review.get("issues", [])), "quality_repair": True})
        neg = self.m.setdefault("negotiation", {"result": "repair", "revisions": 0, "transcript": []})
        neg.setdefault("transcript", []).append({"round": len(neg["transcript"]) + 1, "gain": 0,
                                                 "angle": revision.get("angle", ""), "quality_repair": True,
                                                 "responses": revision["responses"],
                                                 "rulings": review.get("rulings", [])})
        self.m.update(script=draft, review=review, cold_viewer=cold)
        self._store_script(draft, review, "revision")
        self.board.put("script_check", {"cold": cold}, self._cold_line(cold), made_from=("script",))
        return {**self._script_summary(draft, review), "cold_viewer": self._cold_summary(cold)}

    @staticmethod
    def _cold_line(cold):
        return f"cold viewer {'understood' if qa.cold_viewer_passes(cold) else 'lost'}: {cold.get('retell', '')}"

    @staticmethod
    def _cold_summary(cold):
        return {k: cold.get(k) for k in ("understood", "retell", "confusion", "number", "unanswered",
                                         "unspoken_figures", "worth_following", "why") if cold.get(k) is not None}

    def script_qa(self, repair=True, repair_unsound=False):
        """Cold-viewer test and script gates. repair: one bounded rewrite when the viewer is lost (scripted).
        repair_unsound: also repair when the critic's verdict is 'revise' (unsupported claim or blocker note)."""
        self.need("script")
        cur = self.board.get("script")
        draft, review = cur["draft"], cur["review"]
        with self.tracer.span("stage.script_qa") as s:
            cold = cold_check(self.tracer, draft, self.pb, self.dossier_view())
            if repair and (not qa.cold_viewer_passes(cold) or review.get("lint")
                           or (repair_unsound and review["verdict"] != "ok")):
                budget(self.tracer, 0.04, "one bounded story-quality repair")
                self.m["cold_viewer"] = cold
                out = self.revise()
                cur = self.board.get("script")
                draft, review, cold = cur["draft"], cur["review"], self.m["cold_viewer"]
                self.m["notes"].append("script received one bounded quality repair before the final comprehension check")
                del out
            self.m["cold_viewer"] = cold
            self.m.update(script=draft, review=review)
            dossier = self.dossier_view()
            gates = qa.script_gates(draft, review, self.pb, self.cfg["min_critic_score"], None,
                                    self.cfg["arbitration_band"], cold_viewer=cold, facts=fact_desk.ids(dossier),
                                    host=self.host)
            self.m["gates"] = [g for g in self.m["gates"] if not g["gate"].startswith("script.")] + gates
            s.set(failed=[g["gate"] for g in qa.failures(gates)])
        self.board.put("script_check", {"cold": cold, "gates": gates}, self._cold_line(cold), made_from=("script",))
        failed = qa.failures(gates)
        if failed:
            raise RunAborted("rejected_script", "; ".join(f"{g['gate']}={g['value']}" for g in failed))
        return {"passed": True, "cold_viewer": self._cold_summary(cold)}

    def hard_script_failures(self):
        gates = (self.board.get("script_check") or {}).get("gates") or []
        return [g for g in qa.failures(gates) if g["gate"] in HARD_SCRIPT_GATES]

    def beats(self):
        return assembler.clean_beats(self.board.get("script")["draft"]["beats"])

    def sound(self):
        self.need("script")
        beats = self.beats()
        with self.tracer.span("stage.sound") as s:
            plan = sound_mod.clamp(SoundDesigner().run(self.tracer, self.pb, beats, self._brief("sound"), self.host),
                                   self.pb, beats, self.host)
            s.set(voice=plan["voice_persona"], music=plan["music_query"], directed_lines=len(plan["delivery"]))
        plan["host"] = self.host
        self.m["sound_plan"] = plan
        self.board.put("sound", plan, f"{plan['voice_persona']} voice, music: {plan['music_query']}",
                       made_from=("script",))
        return {"voice": plan["voice_persona"], "music": plan["music_query"], "directed_lines": len(plan["delivery"])}

    def voice(self):
        self.need("script", "sound")
        if not self.render_on:
            raise RunAborted("no_render", "rendering is off for this run; the picture edit uses estimated durations")
        beats = self.beats()
        minutes = words(beats) / length.wpm(self.pb)
        budget(self.tracer, minutes * ai.registry.speech_cost_per_minute() * 1.5, "voice track")
        with self.tracer.span("stage.voice_track") as s:
            track = plugins.get("narrator").record(assembler.track_story(beats, self.board.get("sound")),
                                                   self.files["build"])
            s.set(ok=track.ok, seconds=track.speech_end)
            if not track.ok:
                s.status, s.error = "error", track.log[-600:]
        if not track.ok:
            self.m["gates"].append(qa.gate("track.ok", False, detail=track.log[-400:]))
            raise RunAborted("failed_voice", "the voice track could not be recorded/aligned; see notes")
        self.track = track
        self.m["voice_track"] = {"seconds": track.speech_end, "beat_seconds": track.beat_seconds()}
        # Advisory only: the narration is never cut or rejected for length.
        est = track.speech_end + self.cfg["duration_headroom_s"]
        fit = length.platform_fit(est)
        self.m["gates"] = [g for g in self.m["gates"] if g["gate"] != "track.duration"]
        self.m["gates"].append(qa.gate("track.duration", not (fit["too_long"] or fit["too_short"]),
                                       round(track.speech_end, 2), fit["fits"], severity="warn",
                                       detail=length.fit_note(est)))
        current = self.board.get("voice")
        if not (current and current["seconds"] == track.speech_end and not self.board.stale("voice")):
            # the same take coming back from the run's cache (a resumed run) must not invalidate the cut made to it
            self.board.put("voice", {"seconds": track.speech_end}, f"{track.speech_end:.1f}s narration",
                           made_from=("script", "sound"))
        self.log(f"    {track.speech_end:.1f}s of narration (treatment estimated {self.m['target_duration_s']}s); "
                 f"{length.fit_note(est)}")
        return {"seconds": round(track.speech_end, 1), "fit": length.fit_note(est)}

    def _direct(self, span_name, beats, notes):
        track, treatment = self.track, self.board.get("treatment")
        research = self.board.get("research")
        figures = [f["figure"] for f in research["dossier"]["facts"] if f.get("figure")]
        places = json.dumps(research["dossier"], ensure_ascii=False)
        with self.tracer.span(span_name, chart=bool(self.data), measured=bool(track)) as s:
            plan = Director().run(self.tracer, self.pb, beats, has_chart=bool(self.data),
                                  lessons=memory.footage_lessons(), track=track,
                                  visuals=[b.get("visual", "") for b in treatment["beats"]], figures=figures,
                                  places=places, notes=notes)
            cut, dropped = director_mod.apply(beats, plan, self.pb, has_chart=bool(self.data),
                                              seconds=track.beat_seconds() if track else None, figures=figures,
                                              research=places)
            used = [b["graphic"]["template"] for b in cut if b["kind"] == "graphic"]
            s.set(dropped=len(dropped), shots=sum(len(b.get("shots", [])) for b in cut), graphics=used)
        return plan, cut, dropped, used

    def direct(self):
        self.need("script", "treatment")
        beats, notes = self.beats(), self.notes_for.pop("direct", None)
        self.data = assembler.chart_data(self.board.get("brief").get("ticker"))
        plan, cut, dropped, used = self._direct("stage.direction", beats, notes)
        requests = plan.get("graphic_requests", [])
        evolve.record_graphic_requests(self.m["run_id"], requests)
        self.m["graphic_requests"] = self.m.get("graphic_requests", []) + requests
        self.m.setdefault("template_builds", [])
        new = []
        if requests and self.cfg["graphics_builder"]["enabled"] and graphics_builder.wanted(requests):
            self.log("    engineer: building the graphics the picture editor asked for")
            with self.tracer.span("stage.graphics_build", requested=len(requests)) as s:
                builds = graphics_builder.build(self.m["run_id"], requests, log=self.log, tracer=self.tracer)
                self.m["template_builds"] += builds
                new = [t for b in builds for t in b["templates"]]
                advice = [b["advice"] for b in builds if b.get("advice")]
                s.set(built=new, decisions={b["name"]: b.get("decision") for b in builds},
                      cost_usd_engineer=round(sum(b["cost_usd"] or 0 for b in builds), 4))
            if new or advice:
                self.log(f"    picture editor: re-cut with {', '.join(new) or 'the scout advice'}")
                self.m["notes"] += [f"first cut (before new templates): {n}" for n in dropped]
                notes = ([notes] if isinstance(notes, str) else list(notes or [])) \
                    + (["Capability scout: " + " ".join(advice)] if advice else [])
                notes = notes or None
                plan, cut, dropped, used = self._direct("stage.direction_recut", beats, notes)
                self.m["graphic_requests"] += plan.get("graphic_requests", [])
        self.m["notes"] += dropped
        self.m["edit_plan"], self.m["graphics"] = plan, used
        if used:
            self.log(f"    graphics: {', '.join(used)}")
        self.board.put("cut", {"plan": plan, "beats": cut},
                       f"{len(cut)} beats, {sum(len(b.get('shots', [])) for b in cut)} shots, graphics: "
                       f"{', '.join(used) or 'none'}", made_from=("script", "voice", "treatment"))
        return {"beats": len(cut), "shots": sum(len(b.get("shots", [])) for b in cut), "graphics": used,
                "new_templates": new, "dropped": dropped[:8],
                "unmet_graphic_requests": [r.get("need", r) for r in plan.get("graphic_requests", [])][:5]}

    def assemble(self):
        self.need("cut", "sound")
        cur, pb_entry = self.board.get("script"), self.board.get("playbook")
        with self.tracer.span("stage.assemble") as s:
            meta = {"run_id": self.m["run_id"], "playbook_version": pb_entry["pb"]["version"],
                    "playbook_slot": pb_entry["slot"]}
            beats, brief, extra = self.board.get("cut")["beats"], self.board.get("brief"), None
            edition = self.cfg.get("edition")
            if edition:
                if edition.get("rundown"):
                    beats = rundown.assign(beats, self.board.get("research")["dossier"]["facts"])
                beats, extra = rundown.finish(edition, beats, self.board.get("treatment"), brief)
            story = assembler.build(cur["draft"], beats, self.board.get("sound"), brief, meta,
                                    self.data, self.board.get("research"), self.board.get("treatment"), extra)
            path = self.files["story"]
            with open(path, "w") as f:
                json.dump(story, f, indent=2)
            s.set(story=os.path.relpath(path, ROOT), beats=len(beats))
        self.m.update(story_path=path, name=slug(cur["draft"]["title"]))
        self.board.put("story", {"path": path}, os.path.relpath(path, ROOT), made_from=("cut", "sound", "script"))
        self.log(f"    {os.path.relpath(path, ROOT)}")
        return {"story": os.path.relpath(path, ROOT), "beats": len(beats)}

    def render(self):
        self.need("story")
        budget(self.tracer, FOOTAGE_JUDGE_USD + (THUMB_USD if self.cfg["thumbnail"] else 0), "render + thumbnail")
        with self.tracer.span("stage.render") as s:
            result = plugins.get("renderer").render(self.m["story_path"], memory.run_dir(self.m["run_id"]))
            self._render_usage_rows_seen = _capture_render_usage(
                self.tracer, self.m["run_id"], self._render_usage_rows_seen)
            s.set(ok=result.ok)
            if not result.ok:
                s.status, s.error = "error", result.log[-600:]
        self.m.update(video=result.video_path, build_dir=result.build_dir, render_log_tail=result.log[-3000:])
        if not result.ok:
            self.m["gates"].append(qa.gate("render.ok", False, detail=result.log[-400:]))
            raise RunAborted("failed_render", "renderer failed: " + render_error(result.log))
        self.board.put("render", {"video": result.video_path, "build_dir": result.build_dir},
                       os.path.relpath(result.video_path, ROOT), made_from=("story",))
        return {"video": os.path.relpath(result.video_path, ROOT)}

    def media_qa(self):
        self.need("render")
        result = self.board.get("render")
        with self.tracer.span("stage.media_qa") as s:
            report = plugins.get("probe").inspect(result["video"])
            gates = qa.media_gates(report, result["build_dir"])
            self.m["footage"] = qa.footage(result["build_dir"])
            gates.append(qa.footage_gate(self.m["footage"]))
            self.m["gates"] = [g for g in self.m["gates"] if g["gate"].startswith(("script.", "track."))] + gates
            self.m["media"] = vars(report)
            s.set(failed=[g["gate"] for g in qa.failures(gates)])
        for g in gates:
            self.log(f"    {'PASS' if g['ok'] else 'FAIL'}  {g['gate']:<28} {g['value']}")
        self.board.put("media_qa", {"gates": gates}, f"{len(qa.failures(gates))} failed gates", made_from=("render",))
        if not qa.passed(gates):
            raise RunAborted("failed_qa", "; ".join(f"{g['gate']}={g['value']}" for g in qa.failures(gates)))
        return {"passed": True, "duration_s": self.m["media"].get("duration_s"),
                "warnings": [g["gate"] for g in qa.warnings(gates)],
                "footage_misses": (self.m["footage"] or {}).get("misses", [])[:5]}

    def reject_video(self):
        video = self.m.get("video")
        if video and os.path.exists(video) and video != self.files["rejected"]:
            os.replace(video, self.files["rejected"])
        self.m["video"] = self.files["rejected"]

    def thumbnail(self):
        plan = self.m.get("edit_plan") or {}
        if self.cfg["thumbnail"] and plan.get("thumbnail_prompt"):
            with self.tracer.span("stage.thumbnail"):
                try:
                    self.m["thumbnail"] = design(self.tracer, plan["thumbnail_prompt"], self.files["thumbnail"])
                except ai.AIError as e:
                    self.m["notes"].append(f"thumbnail failed: {e}")

    def publish(self, **kw):
        """Post the delivered video to the configured platform; the outcome is recorded, never raised."""
        return publish_mod.run(self, **kw)
