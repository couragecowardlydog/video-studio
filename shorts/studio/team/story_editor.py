"""Story editor: the treatment / paper edit. Decides the story's shape and length BEFORE the script.

Documentary and news teams never go from research straight to script: a story producer first agrees
the logline, the central question, and a beat outline where every beat has a job and the facts that
earn it. Runtime is the sum of what those beats need - there is no target length.
"""
import json

from .. import plugins, rundown
from .. import questions as viewer_questions
from . import Member, N, S, arr, enum, obj

PURPOSES = ["hook", "setup", "stakes", "evidence", "escalation", "rehook", "turn", "payoff", "takeaway",
            "question"]
SPOKEN_WPS = 2.5            # ~150 words per minute
MAX_BEAT_S = 20

REEL_CRAFT = """How a reel that people finish (and follow) is built:
1. HOOK (first 1-3 s): lead with the most surprising verified fact, number or concrete image, and the
   tension it creates. Name the real subject. No greeting, no throat-clearing, no riddle that hides
   the topic.
2. SETUP (1-2 lines): only the context needed to follow the story.
3. STAKES: why THIS viewer should care - their money, time, health, safety or worldview.
4. EVIDENCE -> ESCALATION: each beat adds ONE new fact, ideally a number with a comparison that makes
   its scale felt ("that's nearly three in ten"). Beats connect with "but" / "so" / "which means",
   never "and also" - each beat must cause or complicate the next.
5. RE-HOOK: in anything over ~35 s, renew the promise near the middle ("but that's not the strange
   part").
6. TURN: the counter-intuitive reveal or complication, backed by a verified fact.
7. PAYOFF: answer the question the hook opened.
8. TAKEAWAY: what the viewer can now do, explain or watch for.
9. QUESTION: one specific question worth answering in the comments; if natural, loop back to the hook.
The groundwork is the product: concrete numbers, named sources, and facts a viewer did not know make
them think "this channel did the homework - I'll follow for more". Never pad: a beat that adds no new
information is cut, whatever it does to the runtime.
Comprehension - the viewer has zero context, hears it once and cannot rewind:
- Tell it like you'd explain it to a smart friend: a story with a cause and an effect, not a log of
  who reported what and when. The viewer must be able to retell it in one breath.
- Explain before you use: say what the thing is and why it exists before any detail about it (say
  "crews are repainting the bridge, with safety netting hung under it" before "the netting fell").
- Give scale early: within the first two beats, a number that shows why this matters (how many people,
  how much money, how big, how long). A story without scale feels like a local notice.
- Tell events in causal order (cause -> what happened -> who it hit -> what now) unless the hook
  deliberately flashes forward; never make the viewer reassemble the chronology.
- The reporting process is not the story: no beats about which outlet updated when, report timestamps
  or "as of its morning update". State what is known, with when it happened in the real world.
- Attribution: name a source in the voice once, where it matters (an official explanation, a disputed
  or surprising claim); everything else is sourced on screen. Never open consecutive sentences with an
  outlet, and prefer the primary source ("the port authority says") over the outlet relaying it."""


def _edition():
    """A daily edition's slot (editions.py): its format and runtime window, which the treatment must keep."""
    e = plugins.config().get("edition")
    if not e:
        return ""
    lo, hi = e["runtime_s"]
    out = (f"\n- This is the channel's daily {e['name']} (brief.edition): {e['format']}. The runtime is this "
           f"slot's format - plan beats summing to {lo}-{hi} s, choosing what to keep rather than padding.")
    if e.get("rundown"):
        out += f"""
- It is a news rundown, not one documentary story. In order:
  1. the open (2-4 s): the hook - the lead's news in one line, said like a newsreader opening the bulletin;
  2. the LEAD (about half the runtime): what happened, what it means for the viewer, the one number that
     gives it scale - the full treatment of the brief's topic;
  3. the quick hits, brief.rundown in order: one beat each (6-10 s), told only as its outlet reported it,
     attributed once (vary where the attribution sits, never the same opening twice) - cite the dossier fact
     whose claim is that headline in fact_ids; never add a detail the headline does not give;
  4. the close (5-8 s): {e['rundown'].get('close') or 'what to watch next'}, from the dossier, then the sign-off.
- straps: the on-screen headline strap for each story, the way a news channel labels it - up to
  {rundown.STRAP_WORDS} words, plain, no full stop: straps[0] for the lead, then one for EVERY quick hit in
  brief.rundown, in that order - even one you leave out (the strap list stays aligned with brief.rundown)."""
    return out


class StoryEditor(Member):
    key = "story_editor"
    title = "Story editor"
    schema_name = "treatment"

    def schema(self, rundown=False, **_):
        beat = obj(purpose=enum(PURPOSES), point=S, fact_ids=arr(S), answers=arr(S), seconds=N, visual=S)
        fields = dict(logline=S, central_question=S, surprise=S, viewer_stakes=S, subscribe_promise=S,
                      beats=arr(beat), runtime_reason=S)
        if rundown:
            fields["straps"] = arr(S)
        return obj(**fields)

    def instructions(self, playbook=None, host=None, **_):
        s = playbook["story"]
        return f"""You are the story editor (story producer) of a documentary channel making vertical short videos.
You write the treatment - the paper edit - the writer will script from. You do not write narration.
Archetype: {playbook['archetype']} - {playbook['description']}
Framework: {s['framework']}
Tone: {s['tone']}. Viewer value: {s['values']}
Host: {json.dumps(host or {})}
{REEL_CRAFT}
Build the treatment from the fact dossier ONLY:
- logline: one sentence - who/what, the tension, why it matters now.
- central_question: the question the hook opens and the payoff answers.
- surprise: the fact that makes this worth watching (from the dossier).
- viewer_stakes: what this means for the viewer personally.
- subscribe_promise: what the viewer gets here that a headline does not (the groundwork).
- beats: in order, each with a purpose, the point it makes (one sentence), the dossier fact ids it
  rests on (every evidence, escalation, turn and payoff beat needs at least one), the seconds it needs
  when spoken (~{SPOKEN_WPS:g} words per second; a hook is 2-4 s), and what the viewer SEES (a concrete,
  filmable picture from the story's world, or "stat card" / "headline card").
- Length: the runtime is the sum of the beats. Let the material decide - e.g. 53 s, 67 s, 81 s - with
  no round-number target. Typical {playbook['archetype']} stories run {s['duration_s'][0]}-{s['duration_s'][1]} s,
  but include every beat the story needs to land and cut every beat that does not add something new.
- runtime_reason: one sentence on why the story needs this length.{_edition()}
The viewer's questions - a {playbook['archetype']} viewer arrives wondering:
{viewer_questions.brief(viewer_questions.for_playbook(playbook))}
- Every question the dossier answers (dossier.answers) must be answered by a beat: list its id in
  that beat's answers. Place each answer before the viewer needs it - what/where/who early, so the
  rest makes sense; "what it means for me" is said plainly, not left for the viewer to infer.
- A question the dossier cannot answer is said briefly as unknown when it matters, never guessed.
- Connect the dots: use dossier.connections - a beat should SAY the link ("which is why...", "so..."),
  not leave two facts side by side for the viewer to join.
- Host sign-on: unless host.sign_on.placement is "off", the host says host.sign_on.line once at that
  placement (~2 s). Count it in the beat it lands in; never let it replace the hook."""

    def run(self, tracer, playbook, brief, research, host=None):
        payload = {"brief": brief, "dossier": research.get("dossier", {}), "sources": research.get("sources", [])}
        return clean(self.ask(tracer, json.dumps(payload, ensure_ascii=False, indent=1), playbook=playbook,
                              host=host, rundown=bool(brief.get("rundown"))), research,
                     viewer_questions.for_playbook(playbook))


def clean(treatment, research, questions=None):
    """Keep only real fact ids, bound per-beat seconds, and compute the runtime from the beats."""
    known = {f["id"] for f in research.get("dossier", {}).get("facts", [])}
    asked = {q["id"] for q in questions or []}
    beats, notes = [], []
    for i, b in enumerate(treatment.get("beats", [])):
        cited = [f for f in b.get("fact_ids", []) if f in known]
        if len(cited) < len(b.get("fact_ids", [])):
            notes.append(f"treatment beat {i}: dropped unknown fact ids")
        seconds = float(b.get("seconds") or 0) or len(str(b.get("point", "")).split()) / SPOKEN_WPS
        beats.append({**b, "fact_ids": cited, "answers": [a for a in b.get("answers", []) if a in asked],
                      "seconds": round(max(1.0, min(MAX_BEAT_S, seconds)), 1)})
        if b.get("purpose") in ("evidence", "escalation", "turn", "payoff") and not cited:
            notes.append(f"treatment beat {i} ({b.get('purpose')}) cites no dossier fact")
    numbers = {f["id"] for f in research.get("dossier", {}).get("facts", []) if f.get("kind") == "number"}
    if numbers and not numbers & {f for b in beats for f in b["fact_ids"]}:
        notes.append(f"treatment uses none of the dossier's numbers {sorted(numbers)}: the story has no scale")
    answerable = viewer_questions.answered(research.get("dossier"))
    covered = {a for b in beats for a in b["answers"]}
    missing = [q["id"] for q in questions or [] if q.get("required") and q["id"] in answerable
               and q["id"] not in covered]
    if missing:
        notes.append(f"treatment leaves the viewer's questions {missing} unanswered although the dossier answers them")
    return {**treatment, "beats": beats, "runtime_s": round(sum(b["seconds"] for b in beats)), "notes": notes}
