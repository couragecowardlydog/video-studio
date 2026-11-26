"""Writers' room: a bounded negotiation between the writer and the critic, with the producer as tie-breaker.

The agents never decide how long they talk; this module does. Each step is one agent turn:
  1. draft      writer drafts from the brief
  2. review     critic scores against the rubric: at most 3 prioritised notes with ids, plus the one
                change that would make it ship
  3. respond    writer answers every note - accept (and fix surgically) or push back with a reason -
                and returns the revised script (from the best draft so far, never from a weaker one)
  4. rule       critic sees its previous review and the responses, concedes or holds each push-back,
                and re-scores from its previous scores
  Steps 3-4 repeat at most `max_revisions` times and stop early on consensus, or on stalemate: a round
  that gains less than `min_revision_gain` (more rounds would just oscillate and spend).
  5. arbitrate  only when there is no consensus but the best draft is a near miss with no hard
                failures: the producer makes one ship/kill call on audience impact.
Worst case: 2 + 2 * max_revisions + 1 turns; every turn is traced and costed like any other agent call.
"""
from dataclasses import dataclass, field

from .team.critic import Critic, blockers, notes
from .team.producer import Producer
from .team.script import words
from .team.writer import Rewrite, Writer


@dataclass
class Outcome:
    draft: dict
    review: dict
    result: str                                   # consensus | stalemate | exhausted
    attempts: list = field(default_factory=list)
    transcript: list = field(default_factory=list)
    arbitration: dict = None

    @property
    def summary(self):
        return {"result": self.result, "revisions": len(self.transcript), "arbitration": self.arbitration,
                "transcript": self.transcript}


def clean(review):
    """No hard failure: no lint problem, unsupported claim or blocker note."""
    return review["verdict"] == "ok"


def rank(review):
    """Clean drafts always outrank drafts with a hard failure, whatever their score."""
    return clean(review), review["weighted"]


def agreed(review, bar):
    return review["verdict"] == "ok" and review["weighted"] >= bar


def arbitrable(review, bar, band):
    """A near miss the producer may ship: clean, factual, and within `band` of the bar."""
    return (not review["lint"] and not review.get("unsupported_claims") and not blockers(review)
            and review["scores"].get("factuality", 0) >= 7 and bar - band <= review["weighted"] < bar)


def negotiate(tracer, pb, brief, headlines, seconds, word_range, policy, before_turn=lambda what: None,
              log=lambda *_: None, host=None, research=None):
    bar = policy["min_critic_score"]
    critic, attempts, transcript = Critic(), [], []

    def judged(draft, previous=None, responses=None):
        review = critic.run(tracer, pb, brief, headlines, draft, word_range=word_range, previous=previous,
                            responses=responses, host=host, research=research)
        attempts.append({"attempt": len(attempts) + 1, "weighted": review["weighted"], "lint": len(review["lint"]),
                         "unsupported": len(review.get("unsupported_claims", [])), "scores": review["scores"],
                         "notes": len(review.get("issues", []))})
        log(f"    draft {len(attempts)}: {review['weighted']:.2f}/10, {len(review['lint'])} lint, "
            f"{len(review.get('unsupported_claims', []))} unsupported, {words(draft['beats'])} words")
        return review

    draft = Writer().run(tracer, pb, brief, headlines, seconds=seconds, word_range=word_range,
                         host=host, research=research)
    best = (draft, judged(draft))
    result = "consensus" if agreed(best[1], bar) else None
    while result is None:
        if len(transcript) >= policy["max_revisions"]:
            result = "exhausted"
            break
        before_turn("revision")
        rev = Rewrite().run(tracer, pb, brief, headlines, best[0], notes(best[1]), seconds=seconds,
                            word_range=word_range, host=host, research=research)
        review = judged(rev["script"], previous=best, responses=rev["responses"])
        gain = round(review["weighted"] - best[1]["weighted"], 2)
        fixed, broke = clean(review) and not clean(best[1]), clean(best[1]) and not clean(review)
        transcript.append({"round": len(transcript) + 1, "angle": rev.get("angle", ""), "gain": gain,
                           "fixed_hard_failures": fixed, "responses": rev["responses"],
                           "rulings": review.get("rulings", [])})
        pushed = sum(r["decision"] == "push_back" for r in rev["responses"])
        conceded = sum(r["decision"] == "concede" for r in review.get("rulings", []))
        log(f"      writer accepted {len(rev['responses']) - pushed}, pushed back {pushed}; critic conceded {conceded}")
        if rank(review) > rank(best[1]) or agreed(review, bar):
            best = (rev["script"], review)
        if agreed(review, bar):
            result = "consensus"
        elif broke or not (fixed or gain >= policy["min_revision_gain"]):
            result = "stalemate"

    outcome = Outcome(best[0], best[1], result, attempts, transcript)
    if result != "consensus" and arbitrable(best[1], bar, policy["arbitration_band"]):
        before_turn("arbitration")
        pushbacks = [r for t in transcript for r in t["responses"] if r["decision"] == "push_back"]
        outcome.arbitration = Producer().run(tracer, pb, brief, best[0], best[1], pushbacks, bar)
        log(f"    producer: {outcome.arbitration['decision']} - {outcome.arbitration['reason']}")
    return outcome


def repair_script_quality(tracer, pb, brief, headlines, draft, review, cold_viewer, seconds, word_range,
                          host=None, research=None):
    """One bounded writer/critic repair for lint or cold-viewer failures; there is never a repair loop."""
    from .team.cold_viewer import ColdViewer
    from .team.script import words as count_words

    feedback = notes(review)
    if review.get("lint"):
        count = count_words(draft["beats"])
        if count > word_range[1]:
            delta = count - word_range[1]
            fix = f"Cut at least {delta} spoken words to fit {word_range[0]}-{word_range[1]}; preserve the verified facts."
        else:
            fix = f"Expand the spoken script to at least {word_range[0]} words without padding or adding facts."
        feedback.append({"id": "word-budget", "severity": "blocker",
                         "problem": "; ".join(review["lint"]), "fix": fix})
    if not cold_viewer.get("understood") or cold_viewer.get("confusion"):
        problem = cold_viewer.get("confusion") or "The spoken story needs a clearer opening and resolved ending."
        feedback.append({
            "id": "cold-viewer",
            "severity": "blocker",
            "problem": problem,
            "fix": "Rewrite the first spoken sentence so it names the real subject and stakes; make the ending answer "
                   "that opening. Keep the facts, but do not rely on the title card or outside context.",
        })
    if not feedback:
        raise ValueError("Script repair requested without a lint or comprehension issue")
    revision = Rewrite().run(tracer, pb, brief, headlines, draft, feedback, seconds=seconds,
                             word_range=word_range, host=host, research=research)
    revised = revision["script"]
    reviewed = Critic().run(tracer, pb, brief, headlines, revised, word_range=word_range,
                            previous=(draft, review), responses=revision["responses"],
                            host=host, research=research)
    checked = ColdViewer().run(tracer, revised)
    return revised, reviewed, checked, revision
