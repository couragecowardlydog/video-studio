"""Critic: an editor-in-chief that scores a script against the archetype rubric and lists fixes.

The LLM gives per-criterion scores; the weighted score and the ship decision are computed in code
(playbook rubric_weights), and deterministic lint problems always force a revision.
"""
import json

from .. import length
from ..playbook import RUBRIC
from . import I, Member, S, arr, enum, obj
from .script import lint


class Critic(Member):
    key = "critic"
    title = "Critic"
    schema_name = "review"

    def schema(self, **_):
        return obj(scores=obj(**{k: I for k in RUBRIC}),
                   issues=arr(obj(beat=I, problem=S, fix=S)),
                   unsupported_claims=arr(S), strongest_moment=S, summary=S)

    def instructions(self, playbook=None, **_):
        return f"""You are a demanding editor-in-chief for short-form video. You have watched millions of Shorts and
know exactly where viewers swipe away. Score this {playbook['archetype']} script 0-10 per criterion
(10 = best you have seen this year; 7 = publishable; be strict, most drafts are 5-6):
- hook: would a scrolling viewer stop in the first 2 seconds?
- clarity: could a 15-year-old retell it?
- emotional_arc: does it build the intended feeling ({playbook['story']['tone']}) and land the turn?
- value: {playbook['story']['values']}
- novelty: a fresh angle, not a headline summary.
- factuality: every claim traceable to the supplied headlines, attributed, no invented numbers.
- pacing: no dead beats; each line earns the next.
- cta: the closing question invites genuine comments.
List concrete issues with the beat index and an exact rewrite suggestion. List any claims not
supported by the headlines in unsupported_claims (exact text)."""

    def run(self, tracer, playbook, brief, headlines, draft, word_range=None):
        prompt = json.dumps({"brief": brief, "headlines": headlines, "script": draft}, indent=1)
        review = self.ask(tracer, prompt, playbook=playbook)
        return score(review, playbook, draft, word_range)


def score(review, playbook, draft, word_range=None):
    """Add weighted score, lint problems and a ship/revise verdict to a raw review."""
    weights = playbook["rubric_weights"]
    scores = {k: max(0, min(10, int(review["scores"].get(k, 0)))) for k in RUBRIC}
    total = sum(weights.values()) or 1
    weighted = sum(scores[k] * weights[k] for k in RUBRIC) / total
    problems = lint(draft.get("beats", []), word_range or length.word_range(playbook))
    review = {**review, "scores": scores, "weighted": round(weighted, 2), "lint": problems}
    review["verdict"] = "revise" if problems or review.get("unsupported_claims") else "ok"
    return review


def feedback(review):
    """Compact, actionable feedback for the writer."""
    items = [f"[lint] {p}" for p in review["lint"]]
    items += [f"[unsupported claim - remove or attribute] {c}" for c in review.get("unsupported_claims", [])]
    items += [f"[beat {i['beat']}] {i['problem']} -> {i['fix']}" for i in review.get("issues", [])]
    low = [k for k, v in review["scores"].items() if v < 7]
    if low:
        items.append(f"Weak criteria to lift: {', '.join(low)}. Keep: {review.get('strongest_moment', '')}")
    return items
