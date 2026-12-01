"""Critic: an editor-in-chief that scores a script against the archetype rubric and gives notes.

The LLM gives per-criterion scores and at most a few prioritised notes; the weighted score and the
ship decision are computed in code (playbook rubric_weights). Deterministic lint problems, unsupported
claims and blocker notes always force a revision. In the writers' room (negotiation.py) the critic
also rules on the writer's push-backs and re-scores against its own previous review, so scores move
because the draft changed, not because of sampling noise.
"""
import json

from .. import questions
from ..playbook import RUBRIC
from . import I, Member, S, arr, enum, obj
from .fact_desk import ids as fact_ids
from .script import lint
from .story_editor import REEL_CRAFT

SEVERITIES = ["blocker", "major", "minor"]
NOTE = obj(id=S, beat=I, criterion=enum(RUBRIC), severity=enum(SEVERITIES), problem=S, fix=S)
RULING = obj(id=S, decision=enum(["concede", "hold"]), reason=S)


class Critic(Member):
    key = "critic"
    title = "Critic"
    schema_name = "review"

    def schema(self, **_):
        return obj(scores=obj(**{k: I for k in RUBRIC}), issues=arr(NOTE), rulings=arr(RULING),
                   unsupported_claims=arr(S), strongest_moment=S, ship_condition=S, summary=S)

    def instructions(self, playbook=None, research=None, host=None, treatment=None, **_):
        return f"""You are a demanding editor-in-chief for short-form documentary video. You have watched millions of
Shorts and know exactly where viewers swipe away - and what makes them follow a channel.
{REEL_CRAFT}
Agreed treatment: {json.dumps(treatment or {}, ensure_ascii=False)}
Score this {playbook['archetype']} script 0-10 per criterion against these anchors: 3 = viewers swipe away;
5 = a competent headline summary or a list of tips, nothing the headline didn't already say; 7 =
publishable - a viewer who stops watches to the end, learns facts they didn't know and would consider
following; 9 = the best you have seen this year. Score what is on the page; don't default to the middle.
- hook: would a scrolling viewer stop in the first 2 seconds? Does it lead with the surprise and name
  the subject?
- clarity: could a 15-year-old retell the event and what it means for them, without the headlines?
  Score 4 or less if it reads like a wire log (sentence after sentence opening with "X reported" /
  "according to Y"), narrates the reporting process (report timestamps, "as of its update"), or uses
  a term before explaining what it is. A viewer of this genre arrives with these questions:
{questions.brief(questions.for_playbook(playbook))}
  Score clarity 5 or less if a required question the dossier answers (see dossier.answers) is never
  answered in the spoken script, or if facts sit side by side without the link between them (the
  dossier's connections) being said.
  Also score clarity 5 or less if it doesn't sound like a person talking: stiff wire copy, disclaimers read
  aloud ("those aren't counts of..."), stacked facts with no flow, or detail a listener can't hold
  (street numbers, a string of figures). Read it aloud in your head.
- emotional_arc: does it build the intended feeling ({playbook['story']['tone']}), escalate, and land the turn?
- value: {playbook['story']['values']}. Plus the groundwork: specific, sourced numbers with a sense of
  scale, and facts the viewer didn't know. A list of generic tips scores 5 or less.
- novelty: a fresh angle, not a headline summary.
- factuality: every claim traceable to the dossier/research/headlines, scoped, no invented numbers;
  sources named where it matters (on-screen labels count as attribution). The fact desk has already
  checked the sources: judge the script against the dossier, never demand outside or "independent"
  confirmation, and never ask the writer to read scope caveats aloud - a plain statement within the
  fact's scope is accurate. A "reported" fact may be stated as what the source says.
- pacing: a figure list that slows the voice belongs on a stat card (its value/label), not cut. No dead beats; every beat adds new information and causes or complicates the next ("but",
  "so"), not "and also"; a re-hook mid-way when the story is long. Length fits the material - flag
  padding or a missing beat, never a word count.
- cta: the closing question invites genuine comments and pays off the opening.
Notes (issues): at most 3 blocker/major notes plus up to 2 minor ones, ordered by impact on the audience.
Each note has a short id ("n1", "n2"...; reuse the id when the same problem persists), the beat index,
the criterion it lifts, and an exact rewrite suggestion. "blocker" is ONLY for a factual, legal or
comprehension failure; a weak line is "major". Too many notes make rewrites worse - prioritise.
ship_condition: the single change that would make you ship this script ("" if it ships as is).
Facts are permitted only when supported by the supplied research or headlines; list unsupported claims
verbatim in unsupported_claims. Research context: {json.dumps(research or {}, ensure_ascii=False)}
Host: {json.dumps(host or {})}. Keep their voice distinctive, but reject invented personal experience.
If previous_script, previous_review and writer_responses are supplied, you are re-reviewing a revision:
- rule on every note the writer pushed back on: "concede" if the reason is sound (accuracy and
  attribution beat punchiness; a fix that would need facts not in the headlines is not a fix), else "hold".
- start from your previous scores and change a criterion only where the script changed it.
Otherwise return rulings as []."""

    def run(self, tracer, playbook, brief, headlines, draft, word_range=None, previous=None, responses=None,
            host=None, research=None, treatment=None):
        payload = {"brief": brief, "headlines": headlines, "script": draft}
        if previous:
            draft_before, review_before = previous
            payload.update(previous_script=draft_before,
                           previous_review={k: review_before.get(k) for k in ("scores", "issues", "ship_condition")},
                           writer_responses=responses or [])
        review = self.ask(tracer, json.dumps(payload, indent=1), playbook=playbook,
                          host=host, research=research, treatment=treatment)
        return score(review, playbook, draft, word_range, facts=fact_ids(research), host=host)


def blockers(review):
    return [i for i in review.get("issues", []) if i.get("severity") == "blocker"]


def score(review, playbook, draft, word_range=None, facts=None, host=None):
    """Add weighted score, lint problems and a ship/revise verdict to a raw review."""
    weights = playbook["rubric_weights"]
    scores = {k: max(0, min(10, int(review["scores"].get(k, 0)))) for k in RUBRIC}
    total = sum(weights.values()) or 1
    weighted = sum(scores[k] * weights[k] for k in RUBRIC) / total
    problems = lint(draft.get("beats", []), word_range, facts, host)
    review = {**review, "scores": scores, "weighted": round(weighted, 2), "lint": problems}
    review["verdict"] = "revise" if problems or review.get("unsupported_claims") or blockers(review) else "ok"
    return review


def notes(review):
    """The notes the writer must answer, hard failures first. Each has an id the critic can rule on."""
    out = [{"id": f"lint{i + 1}", "severity": "blocker", "problem": p, "fix": "fix it (renderer contract)"}
           for i, p in enumerate(review["lint"])]
    out += [{"id": f"fact{i + 1}", "severity": "blocker", "problem": f"unsupported claim: {c}",
             "fix": "remove it, or restate it exactly as a dossier fact and cite its id"}
            for i, c in enumerate(review.get("unsupported_claims", []))]
    rank = {s: n for n, s in enumerate(SEVERITIES)}
    out += sorted(review.get("issues", []), key=lambda i: rank.get(i.get("severity"), 3))
    return out


def feedback(review):
    """Compact, human-readable notes (reports and the evolver)."""
    items = [f"[{n['id']} {n.get('severity', '')}] {n['problem']} -> {n['fix']}" for n in notes(review)]
    low = [k for k, v in review["scores"].items() if v < 7]
    if low:
        items.append(f"Weak criteria to lift: {', '.join(low)}. Keep: {review.get('strongest_moment', '')}")
    return items
