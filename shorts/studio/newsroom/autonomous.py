"""Autonomous mode: the executive producer runs the newsroom, calling each stage as a tool.

The stages are the same code the scripted crew runs (stages.py). What changes is who decides the order:
the producer can research again, rewrite, re-test, re-cut and re-render as often as the story needs,
and decides when it is done. Code still owns what must never break:
  - hard script gates (lint, unsupported claims, moderation) block a voice/render,
  - nothing is recorded or rendered from a stale input (a voice from an older script, a cut from an
    older voice),
  - "deliver" is refused until a render has passed media QA.
Quality gates (critic score, cold viewer) are evidence the producer acts on, not stop signs.

Runaway guards (bounds, not story limits): the producer's max_turns, a wall clock, and an identical
call with nothing new on the board in between is refused as "no progress". Every call is a traced span
and a line in runs/<id>/decisions.md with the producer's reason and the cost so far.
"""
import json
import os
import threading
import time

from ... import ai
from .. import memory, plugins, qa
from ..team import S, arr, obj
from ..team.executive_producer import ExecutiveProducer
from .stages import RunAborted

READ_LIMIT = 12000
MAX_RESUMES = 3
FAILED_RETRIES = 2          # an identical call that failed may be retried once (transient errors)
FATAL = ("over_budget",)    # the run budget is the owner's limit, not the producer's call
NOTES = arr(S)


class ProducerDesk:
    """The producer's tool belt over one Newsroom, with the guards and the decision log."""

    def __init__(self, room, clock=time.monotonic):
        self.room, self.board, self.clock = room, room.board, clock
        opts = plugins.config()["executive_producer"]
        self.wall_clock_s, self.repeat_limit = opts.get("wall_clock_s"), opts.get("repeat_limit", 1)
        self.started, self.calls, self.lock = clock(), 0, threading.Lock()
        self.done, self.failed = {}, {}     # call -> (board right after it last succeeded, repeats); failures

    # -- guards -------------------------------------------------------------------------------------------
    def _fingerprint(self):
        """The board's versions: a call is 'no progress' when the board is exactly as that same call left it."""
        return tuple(sorted((k, len(v)) for k, v in self.board.items.items()))

    def _over_time(self):
        return self.wall_clock_s is not None and self.clock() - self.started > self.wall_clock_s

    def _fresh(self, kind, *needs):
        """Refuse to build `kind` on stale inputs, naming the step that refreshes them."""
        for need in needs:
            if self.board.get(need) is None:
                raise RunAborted("missing_input", f"{need} is missing; run the step that makes it first")
            stale = self.board.stale(need)
            if stale:
                raise RunAborted("stale_input", f"{need} was made from {', '.join(f'{k} {u}' for k, (u, _) in stale.items())}"
                                                f" but there is a newer version ({', '.join(c for _, c in stale.values())});"
                                                f" redo {need} first")

    def _script_ready(self):
        check = self.board.get("script_check")
        if check is None or "gates" not in check or self.board.stale("script_check"):
            raise RunAborted("untested_script", "test_script on the current script first")
        hard = self.room.hard_script_failures()
        if hard:
            raise RunAborted("script_invariant", "the script breaks hard rules that must be fixed by revise_script: "
                             + "; ".join(f"{g['gate']}: {g.get('detail') or g['value']}" for g in hard))

    # -- the belt -----------------------------------------------------------------------------------------
    def tools(self):
        from ..ports import AgentTool
        why = {"why": S}
        spec = [
            ("commission", "Pick and frame the story: brief, archetype, host, the viewer's questions.", {}),
            ("research", "Send researcher desks. desks: [] for the full line-up, or named desks each with one task "
                         "(e.g. a fact the dossier lacks). Merges into the research so far.",
             {"desks": arr(obj(desk=S, task=S))}),
            ("fact_check", "The fact desk builds the numbered, sourced dossier from all research (it may dispatch "
                           "researchers itself). Reports unanswered viewer questions and open gaps.", {}),
            ("write_treatment", "The story editor structures the piece (beats, order, runtime). notes: what the "
                                "structure must change.", {"notes": NOTES}),
            ("write_script", "The writers' room (writer <-> critic) drafts a new script from the treatment and "
                             "dossier. notes: what this draft must do.", {"notes": NOTES}),
            ("revise_script", "Rewrite the current script against the cold viewer's last reading, the critic's "
                              "notes and your notes (be concrete: what, where, which fact).", {"notes": NOTES}),
            ("test_script", "Cold viewer test (would a stranger follow and care?) plus the script gates.", {}),
            ("plan_sound", "Voice direction, music and sound effects for the current script.", {"notes": NOTES}),
            ("record_voice", "Record and align the narration of the current, tested script.", {}),
            ("direct_visuals", "The picture editor cuts footage, maps, charts and graphics to the voice track; the "
                               "engineer builds graphics it lacks. notes: what the next cut must change.",
             {"notes": NOTES}),
            ("render_video", "Assemble, render and check the media of the current cut.", {}),
            ("read_artifact", "Read the full content of a board artifact by id (e.g. script@2, research, cut).",
             {"id": S}),
        ]
        if plugins.config()["specialists"]["enabled"]:
            spec += [
                ("propose_specialist", "Add expertise the standing desks lack (e.g. a weather-data desk, a local "
                                       "transit reporter): a research agent defined by its purpose and working "
                                       "instructions. tools: extra toolkit tools it may use ([] for web search "
                                       "only). Reuses an existing specialist of the same name.",
                 {"name": S, "purpose": S, "instructions": S, "tools": arr(S)}),
                ("consult_specialist", "Send a specialist (yours or from the catalog) on one task; its cited "
                                       "findings join the research. Run fact_check afterwards.",
                 {"name": S, "task": S}),
            ]
        if plugins.config()["toolkit"]["enabled"]:
            spec += [
                ("request_tool", "Ask for a tool the toolkit lacks (a data source, a calculator, a converter). "
                                 "The capability scout looks for an existing tool or open-source package first; "
                                 "otherwise the engineer builds and tests it now. Slow and costly: only when the "
                                 "story truly needs it.", {"name": S, "purpose": S, "inputs": S}),
                ("use_tool", "Call a toolkit tool. args_json: its arguments as a JSON object string.",
                 {"name": S, "args_json": S}),
            ]
        return [AgentTool(name, desc, obj(**why, **params), self._wrap(name))
                for name, desc, params in spec]

    def _wrap(self, name):
        def invoke(args):
            with self.lock:         # one desk at a time: stages share the run's state
                return self.call(name, dict(args))
        return invoke

    def call(self, name, args):
        why = args.pop("why", "")
        room, tracer = self.room, self.room.tracer
        self.calls += 1
        call, now = (name, json.dumps(args, sort_keys=True)), self._fingerprint()
        cost0, t0 = tracer.cost_usd, time.time()
        ok, out = False, {}
        prev = self.done.get(call)
        repeats = prev[1] if prev and prev[0] == now else 0
        failed = self.failed.get((call, now), 0)
        if self._over_time():
            out = {"error": "wall clock exceeded: finish now (deliver if a render passed media QA, else kill)"}
        elif name != "read_artifact" and (repeats >= self.repeat_limit or failed >= FAILED_RETRIES):
            out = {"error": f"no progress: {name} was already run with these inputs and nothing on the board has "
                            "changed since; choose a different step or different notes"}
        else:
            with tracer.span(f"tool.{name}", why=why[:300]) as span:
                try:
                    out, ok = getattr(self, f"_{name}")(**args), True
                except RunAborted as e:
                    if e.status in FATAL:
                        raise
                    out = {"problem": e.reason, "status": e.status}
                    span.set(problem=e.reason[:300])
                except ai.BudgetExceeded:
                    raise
                except Exception as e:  # noqa: BLE001 - a broken tool is evidence for the producer, not a crash
                    out = {"error": f"{type(e).__name__}: {e}"}
                    span.status, span.error = "error", str(e)[:600]
            if ok:
                self.done[call] = (self._fingerprint(), repeats + 1)
            else:
                self.failed[(call, now)] = failed + 1
        step = {"step": self.calls, "tool": name, "why": why, "args": args, "ok": ok,
                "result": {k: v for k, v in out.items() if k != "content"}, "cost_usd": round(tracer.cost_usd - cost0, 4),
                "run_cost_usd": round(tracer.cost_usd, 4), "seconds": round(time.time() - t0, 1)}
        self.board.note(step)
        room.log(f"  EP {self.calls}: {name} - {why[:110]}" + ("" if ok else f"  [{(out.get('problem') or out.get('error') or '')[:120]}]"))
        return {"ok": ok, **out, "run_cost_usd": round(tracer.cost_usd, 4),
                "board": [f"{b['id']}{' (stale)' if b['stale_inputs'] else ''}" for b in self.board.summary()]}

    def _commission(self):
        return self.room.commission()

    def _research(self, desks):
        named = {d["desk"]: d["task"] for d in desks if d.get("desk") and d.get("task")}
        return self.room.research(named or None)

    def _fact_check(self):
        return self.room.fact_check(chase_gaps=False)

    def _with_notes(self, stage, notes, fn):
        if notes:
            self.room.notes_for[stage] = list(notes)
        return fn()

    def _write_treatment(self, notes):
        return self._with_notes("treatment", notes, self.room.treatment)

    def _write_script(self, notes):
        self._fresh("script", "treatment")
        return self._with_notes("write", notes, self.room.write)

    def _revise_script(self, notes):
        return self.room.revise(notes)

    def _test_script(self):
        try:
            return self.room.script_qa(repair=False)
        except RunAborted as e:
            if e.status != "rejected_script":
                raise
            cold = self.room.m.get("cold_viewer") or {}
            gates = (self.board.get("script_check") or {}).get("gates") or []
            return {"passed": False, "failed_gates": [f"{g['gate']}={g['value']}" for g in qa.failures(gates)],
                    "hard_failures": [g["gate"] for g in self.room.hard_script_failures()],
                    "cold_viewer": self.room._cold_summary(cold)}

    def _plan_sound(self, notes):
        return self._with_notes("sound", notes, self.room.sound)

    def _record_voice(self):
        self._script_ready()
        self._fresh("voice", "sound")
        return self.room.voice()

    def _direct_visuals(self, notes):
        self._script_ready()
        if self.room.render_on:
            self._fresh("cut", "voice")
        return self._with_notes("direct", notes, self.room.direct)

    def _render_video(self):
        self._script_ready()
        self._fresh("story", "cut", "sound")
        out = {"assembled": self.room.assemble()}
        if not self.room.render_on:
            return {**out, "note": "rendering is off for this run; finish when the cut is right"}
        out["render"] = self.room.render()
        out["media_qa"] = self.room.media_qa()
        return out

    def _propose_specialist(self, name, purpose, instructions, tools):
        from .. import specialists
        brief = self.board.get("brief") or {}
        try:
            spec = specialists.define(name, purpose, instructions, tools, brief.get("archetype"), self.room.m["run_id"])
        except specialists.SpecialistError as e:
            raise RunAborted("invalid_specialist", str(e)) from None
        return {"specialist": spec["slug"], "status": spec["status"], "tools": spec["tools"],
                "next": "consult_specialist with a concrete task"}

    def _consult_specialist(self, name, task):
        from .. import specialists
        from ..team import researcher as researcher_mod
        room = self.room
        room.need("brief")
        spec = specialists.load(name)
        if not spec or spec["status"] == "dropped":
            raise RunAborted("unknown_specialist", f"no usable specialist {name!r}; catalog: "
                                                   f"{[s['slug'] for s in specialists.available()]}")
        # A private notebook when the room has none: installing one would switch the fact desk into agent mode.
        notebook = room.notebook if room.notebook is not None else researcher_mod.Notebook()
        with room.tracer.span("stage.specialist", specialist=spec["slug"]):
            found, note = specialists.consult(room.tracer, spec, task, room._brief("research"),
                                              self.board.get("headlines"), room.region, room.asked, notebook)
        before = self.board.get("research")
        research = researcher_mod.merge(before, found) if before else found
        consulted = room.m.setdefault("specialists_consulted", [])
        if spec["slug"] not in consulted:
            consulted.append(spec["slug"])
        self.board.put("research", research, f"{len(research['desks'])} desks (+ specialist {spec['slug']}), "
                                             f"{len(research['sources'])} sources", made_from=("brief",))
        return {"specialist": spec["slug"], "findings": len(note["findings"]),
                "dropped_uncited": note["dropped_uncited"], "summary": note["answer"][:1500],
                "next": "fact_check folds these findings into the dossier"}

    def _request_tool(self, name, purpose, inputs):
        from .. import tool_builder
        out = tool_builder.build(self.room.tracer, self.room.m["run_id"], name, purpose, inputs, log=self.room.log)
        self.room.m.setdefault("tool_builds", []).append(out)
        return out

    def _use_tool(self, name, args_json):
        from .. import toolkit
        try:
            args = json.loads(args_json or "{}")
        except ValueError as e:
            raise RunAborted("bad_arguments", f"args_json is not JSON: {e}") from None
        out = toolkit.call(name, args if isinstance(args, dict) else {})
        return {"tool": name, "result": out}

    def _read_artifact(self, id):
        entry = self.board.find(id)
        if entry is None:
            raise RunAborted("unknown_artifact", f"no artifact {id!r}; the board has {[b['id'] for b in self.board.summary()]}")
        text = json.dumps(entry["value"], ensure_ascii=False, default=str)
        return {"id": entry["id"], "summary": entry["summary"], "content": text[:READ_LIMIT],
                "truncated": len(text) > READ_LIMIT}

    # -- finishing ---------------------------------------------------------------------------------------
    def refuse_delivery(self):
        """Why "deliver" cannot be accepted yet ("" when it can)."""
        if not self.room.render_on:
            if not self.board.get("story") or self.board.stale("story") or self.board.stale("cut"):
                return "the run is planning only: render_video (it assembles the story) on the current cut first"
            try:
                self._script_ready()
            except RunAborted as e:
                return e.reason
            return ""
        media = self.board.get("media_qa")
        if media is None:
            return "no render has passed media QA yet: render_video first"
        if any(self.board.stale(k) for k in ("media_qa", "render", "story", "cut")):
            return "the render is older than the current cut/script: render_video again"
        if not qa.passed(media["gates"]):
            return "the last render failed media QA: fix the cause and render_video again"
        try:
            self._script_ready()
        except RunAborted as e:
            return e.reason
        return ""


def _context(room):
    m = room.m
    lines = [f"Topic requested: {room.topic or '(none: pick from trends)'}",
             f"Archetype requested: {room.archetype or '(showrunner decides)'}",
             f"Rendering: {'on' if room.render_on else 'off (plan only: finish after render_video assembles the story)'}",
             f"Run id: {m['run_id']}"]
    from .. import skills, specialists, toolkit
    cfg = plugins.config()
    if cfg["specialists"]["enabled"]:
        cat = specialists.catalog(room.archetype)
        lines.append("Specialists you can consult (or define a new one): "
                     + (json.dumps(cat, ensure_ascii=False) if cat else "none yet"))
    if cfg["toolkit"]["enabled"]:
        lines.append("Toolkit tools (use_tool): " + (json.dumps(toolkit.catalog()) if toolkit.TOOLS else "none yet"))
    lines.append("Capabilities the picture editor can already draw:\n" + skills.brief())
    return "\n".join(lines)


def _prompt(desk, refusal=None):
    if not desk.board.items:
        return "Produce today's video. Start with commission."
    state = json.dumps(desk.board.summary(), ensure_ascii=False, indent=1)
    recent = json.dumps(desk.board.log[-12:], ensure_ascii=False, default=str)[:6000]
    lead = (f"{refusal}. Continue from the board." if refusal else "Continue producing this video from the board.")
    return f"{lead}\n\nBoard:\n{state}\n\nYour last steps:\n{recent}"


def produce(room, runner=None):
    """Run the newsroom under the executive producer until it delivers or kills the story.

    The producer's context is rebuilt from the board whenever its session ends without an accepted
    verdict (finish refused, max turns, provider error), so long productions stay within context."""
    opts = plugins.config()["executive_producer"]
    desk = ProducerDesk(room)
    ep = runner or ExecutiveProducer(desk.tools(), max_turns=opts.get("max_turns"))
    m, refusal, verdict = room.m, None, None
    try:
        for attempt in range(MAX_RESUMES + 1):
            with room.tracer.span("agent_loop.executive_producer", attempt=attempt + 1) as span:
                try:
                    verdict = ep.run(room.tracer, _prompt(desk, refusal), context=_context(room))
                except ai.BudgetExceeded:
                    raise
                except ai.AIError as e:
                    verdict, refusal = None, f"Your previous session ended early ({str(e)[:300]})"
                    span.set(ended=str(e)[:300])
                    room.log(f"  EP session ended: {str(e)[:160]}")
                    if desk._over_time():
                        break
                    continue
            m["producer"] = {**verdict, "tool_calls": desk.calls, "sessions": attempt + 1}
            if verdict["verdict"] == "kill":
                if m.get("video"):
                    room.reject_video()
                raise RunAborted("killed", f"executive producer killed the story: {verdict['reason']}")
            refusal = desk.refuse_delivery()
            if not refusal:
                break
            refusal = f"Your finish was refused: {refusal}"
            room.log(f"  EP {refusal}")
            if desk._over_time():
                break
        if refusal or verdict is None:
            if m.get("video"):
                room.reject_video()
            raise RunAborted("unfinished", f"the producer stopped without a deliverable video: {refusal}")
        if room.render_on:
            room.thumbnail()
            m["status"] = "delivered"
            room.publish()
        else:
            m["status"] = "planned"
    finally:
        m["producer_log"] = desk.board.log
        write_decisions(room, verdict)


def write_decisions(room, verdict=None):
    path = os.path.join(memory.run_dir(room.m["run_id"]), "decisions.md")
    lines = ["# Executive producer decisions", ""]
    for s in room.board.log:
        flag = "" if s["ok"] else " **(refused/failed)**"
        detail = s["result"].get("problem") or s["result"].get("error") or ""
        lines.append(f"{s['step']}. `{s['tool']}`{flag} - {s['why']}  ")
        lines.append(f"   ${s['cost_usd']:.4f} (run ${s['run_cost_usd']:.4f}), {s['seconds']}s"
                     + (f" - {detail}" if detail else ""))
    if verdict:
        lines += ["", f"**Verdict: {verdict['verdict']}** - {verdict['reason']}"]
        for k in ("what_made_it_work", "what_to_do_differently"):
            if verdict.get(k):
                lines.append(f"- {k.replace('_', ' ')}: {verdict[k]}")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path
