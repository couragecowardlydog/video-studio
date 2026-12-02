"""The lean production line: standard work, stop-the-line on defects, nothing built mid-video.

One pass per step, in a fixed order. Every step has a named owner (the model role that does it), a
standard cost measured from real runs (docs/LEAN.md), the board artifact it produces, and the defect that
stops the line. The line never loops:
  - a defect (no facts, a failed script gate, a broken render) stops the line at that step with the reason;
  - at most ONE targeted repair per step (the single script repair inside the script step);
  - a step that costs more than `andon_ratio` x its standard stops the line for review (andon), because a
    pattern of overruns is the signal to improve the standard work, not to keep paying;
  - the script waits for a human OK before any voice or render money is spent.
Steps are skipped when their artifact is already on the board and not stale, so the same line resumes a run
after an approval, a technical failure or an acknowledged andon without redoing finished work.
Improving the process (new templates, lessons, model routing) is the lab's job, never a video's.
"""
import os
from dataclasses import dataclass

from . import plugins, qa
from . import questions as viewer_questions
from .. import ai
from .newsroom.stages import RunAborted

SPEECH_USD_PER_MINUTE = 0.03        # measured narration cost (Nov 30 ledger: ~$0.026/min + headroom)
WRITING_ROLES = ("fast", "research", "creative", "judge", "editorial", "craft")
SPEECH_ROLES = ("speech",)


@dataclass(frozen=True)
class Step:
    id: str
    title: str
    owner: str                       # the crew role / mechanism that does the work
    produces: str                    # the board artifact that marks the step done
    standard_usd: float              # first-pass cost target; per_minute steps add to it
    defect: str                      # what stops the line here
    per_minute_usd: float = 0.0


STEPS = (
    Step("pick", "Pick the story", "showrunner", "brief", 0.02,
         "no suitable or only already-covered topic"),
    Step("evidence", "Evidence pack", "researchers + fact desk", "dossier", 0.30,
         "no verifiable facts (a required viewer question left open after the one follow-up is noted, not guessed)"),
    Step("spine", "Story spine (treatment)", "story editor", "treatment", 0.04,
         "the editor finds no story to tell (no beats), a beat resting on no fact, or no number that gives the story scale"),
    Step("script", "Script, verified", "writer + critic + cold viewer", "script_check", 0.15,
         "a hard script gate (lint, unsupported claim, moderation) or a cold viewer who is still lost after one repair"),
    Step("approval", "Script approval", "human", "", 0.0, "the script is not approved"),
    Step("sound", "Voice direction", "sound designer", "sound", 0.015, "-"),
    Step("voice", "Voice track", "narrator", "voice", 0.0, "narration could not be recorded or aligned",
         per_minute_usd=SPEECH_USD_PER_MINUTE),
    Step("visuals", "Picture edit", "director", "cut", 0.05, "-"),
    Step("render", "Assemble and render", "renderer", "render", 0.03, "the renderer failed"),
    Step("qa", "Media QA and thumbnail", "qa gates", "media_qa", 0.07, "a blocking media gate failed"),
    Step("publish", "Publish", "publicist + Facebook", "publish", 0.01,
         "never stops the line: a failed post is recorded and retried with `publish <run_id>`"),
)
BY_ID = {s.id: s for s in STEPS}
# where a run may pause on purpose so another process (a CI job) resumes it from the board
SLICE_POINTS = tuple(s.id for s in STEPS if s.id not in ("approval", "publish"))


def settings():
    return plugins.config()["lean"]


def overrides():
    return settings()["overrides"]


def state(m):
    """The run manifest's lean ledger: per step the standard vs actual spend, and the andon stops."""
    return m.setdefault("lean", {"steps": {}, "andon": [], "acknowledged": []})


def standard_usd(step, minutes=0.0):
    return round(step.standard_usd + step.per_minute_usd * minutes, 4)


def report(m):
    """Standard vs actual per step for one run, in line order (docs/LEAN.md, `lean-report`)."""
    steps = (m.get("lean") or {}).get("steps", {})
    return [{"step": s.id, "title": s.title, "owner": s.owner, **steps[s.id],
             "ratio": round(steps[s.id]["actual_usd"] / steps[s.id]["standard_usd"], 2)
             if steps[s.id]["standard_usd"] else None} for s in STEPS if s.id in steps]


def review_text(room):
    """What the approver reads: the spoken script with the facts behind each beat, and the checks it passed."""
    draft, review = room.board.get("script")["draft"], room.board.get("script")["review"]
    check = room.board.get("script_check") or {}
    cold = check.get("cold") or {}
    facts = {f["id"]: f for f in (room.board.get("research") or {}).get("dossier", {}).get("facts", [])}
    lines = [f"# {draft['title']}", "",
             f"Run `{room.m['run_id']}` - script `{room.board.id('script')}` - critic {review['weighted']:.1f}/10 - "
             f"cold viewer {'followed it' if qa.cold_viewer_passes(cold) else 'was lost'}"
             f" - spent so far ${room.tracer.cost_usd:.3f}", ""]
    if cold.get("retell"):
        lines += ["A cold viewer retold it as: " + cold["retell"], ""]
    for i, b in enumerate(draft["beats"]):
        lines += [f"{i + 1}. {b.get('vo') or '(no narration)'}"]
        for fid in b.get("facts") or b.get("fact_ids") or []:
            f = facts.get(fid)
            if f:
                lines.append(f"   - {fid}: {f['claim']}" + (f" [{f['figure']}]" if f.get("figure") else "")
                             + (f" ({f.get('source') or f.get('url') or 'source n/a'})"))
    unknown = (room.board.get("research") or {}).get("dossier", {}).get("open_questions") or []
    if unknown:
        lines += ["", "Not found (the script must not claim these):"] + [f"- {u}" for u in unknown]
    lines += ["", f"Approve:  python -m shorts.studio approve {room.m['run_id']}",
              f"Reject:   python -m shorts.studio reject {room.m['run_id']} --note \"what to change\""]
    return "\n".join(lines) + "\n"


class Line:
    """Runs the steps in order against one Newsroom, skipping what is already done."""

    def __init__(self, room, log=print, stop_after=None):
        self.room, self.log = room, log
        self.cfg = settings()
        self.stop_after = stop_after

    # -- step bookkeeping ---------------------------------------------------------------------------------
    def pending(self, step):
        board = self.room.board
        if step.id == "script":
            check = board.get("script_check")
            return (board.get("script") is None or check is None or "gates" not in check
                    or bool(board.stale("script_check")) or bool(qa.failures(check["gates"])))
        if step.id == "voice":
            # the VoiceTrack object is not persisted; on resume the take comes back from the run's cache for free
            return board.get("voice") is None or bool(board.stale("voice")) or self.room.track is None
        if step.id == "spine":      # a treatment that held the story (no beats) is not a finished step
            treatment = board.get("treatment")
            return not (treatment and treatment.get("beats")) or bool(board.stale("treatment"))
        return board.get(step.produces) is None or bool(board.stale(step.produces))

    def measure(self, step, actual, minutes=0.0, check=True):
        record = state(self.room.m)["steps"].setdefault(step.id, {"standard_usd": 0.0, "actual_usd": 0.0, "runs": 0})
        standard = standard_usd(step, minutes)
        record["standard_usd"] = round(record["standard_usd"] + standard, 6)
        record["actual_usd"] = round(record["actual_usd"] + actual, 6)
        record["runs"] += 1
        over = actual - standard
        if (check and standard and actual > self.cfg["andon_ratio"] * standard and over > self.cfg["andon_min_usd"]
                and step.id not in state(self.room.m)["acknowledged"]):
            entry = {"step": step.id, "actual_usd": round(actual, 4), "standard_usd": standard}
            state(self.room.m)["andon"].append(entry)
            raise RunAborted("andon_cost", f"{step.title} cost ${actual:.3f} against a standard of ${standard:.3f}; "
                                           "review the run, then `resume --continue` to carry on")

    # -- the steps ----------------------------------------------------------------------------------------
    def act(self, step):
        room = self.room
        if step.id == "pick":
            room.commission()
        elif step.id == "evidence":
            self._evidence()
        elif step.id == "spine":
            room.treatment()
        elif step.id == "script":
            if room.board.get("script") is None:
                room.write()
            room.script_qa(repair=True, repair_unsound=True)
        elif step.id == "sound":
            room.sound()
        elif step.id == "voice":
            room.voice()
        elif step.id == "visuals":
            room.direct()
        elif step.id == "render":
            if room.board.get("story") is None or room.board.stale("story"):
                room.assemble()
            if room.render_on:
                self._check_story()
                room.render()
        elif step.id == "qa":
            self._qa()
        elif step.id == "publish":
            room.m["status"] = "delivered"          # it is delivered once QA passed; the post comes after
            room.publish()

    def _evidence(self):
        room = self.room
        if room.board.get("research") is None or room.board.stale("research"):
            room.research()
        room.fact_check(chase_gaps="required")     # one follow-up round, only for a required question left open
        known = viewer_questions.answered(room.board.get("research")["dossier"])
        unanswered = [q["ask"] for q in room.asked if q.get("required") and q["id"] not in known]
        if unanswered:
            room.m["notes"].append("open after the one follow-up: " + "; ".join(unanswered))

    def _check_story(self):
        """The renderer's own loader reads the story before the (long) render starts."""
        from .. import story as story_mod
        try:
            story_mod.load(self.room.m["story_path"])
        except (SystemExit, ValueError, KeyError, OSError) as e:
            raise RunAborted("preflight", f"the story file cannot be rendered: {e}") from None

    def _qa(self):
        room = self.room
        try:
            room.media_qa()
        except RunAborted as e:
            if e.status == "failed_qa":
                room.reject_video()
            raise
        room.thumbnail()

    def _approved(self):
        room = self.room
        if not self.cfg["approve_script"]:
            return True
        script_id = room.board.id("script")
        if room.m.get("approved_script") == script_id:
            return True
        path = os.path.join(os.path.dirname(room.files["story"]), "script.md")
        with open(path, "w") as f:
            f.write(review_text(room))
        raise RunAborted("awaiting_approval", f"script {script_id} waits for your OK: "
                                              f"{os.path.relpath(path, plugins.path('.'))}")

    # -- the line -----------------------------------------------------------------------------------------
    def preflight(self):
        """Poka-yoke: find what would fail later, before a cent is spent on it."""
        room = self.room
        problems = [f"{k} missing (.env)" for k in ai.registry.missing_keys(WRITING_ROLES + SPEECH_ROLES)]
        warnings = [f"{k} missing (.env): research falls back to hosted search"
                    for k in ai.registry.missing_keys(("search",))]
        if room.render_on:
            checked = plugins.get("renderer").preflight()
            problems += checked["problems"]
            warnings += checked["warnings"]
            if plugins.config()["publish"]["enabled"]:       # a post that cannot go out never blocks the video
                posting = plugins.get("publisher").preflight()
                warnings += [f"publishing: {p}" for p in posting["problems"] + posting["warnings"]]
        if problems:
            raise RunAborted("preflight", "; ".join(problems))
        room.m["notes"] += [w for w in warnings if w not in room.m["notes"]]

    def run(self):
        room = self.room
        self.preflight()
        room.restore()
        total = len(STEPS)
        for n, step in enumerate(STEPS, 1):
            if step.id == "approval":
                self._approved()
                continue
            if step.id == "voice" and not room.render_on:
                continue
            if not self.pending(step):
                self._pause_at(step)
                continue
            self.log(f"{n}/{total} {step.title} ({step.owner})")
            before = room.tracer.cost_usd
            try:
                self.act(step)
            except BaseException:
                # a failed step still spent money: it is rework when the line is resumed, so it is recorded
                self.measure(step, room.tracer.cost_usd - before, check=False)
                raise
            spent = room.tracer.cost_usd - before
            minutes = (room.m.get("voice_track") or {}).get("seconds", 0) / 60 if step.id == "voice" else 0.0
            self.measure(step, spent, minutes)
            if step.id == "render" and not room.render_on:
                room.m["status"] = "planned"
                return
            self._pause_at(step)
        room.m["status"] = "delivered"

    def _pause_at(self, step):
        if step.id == self.stop_after:
            raise RunAborted("paused", f"stopped after {step.title}; `resume {self.room.m['run_id']}` carries on")
