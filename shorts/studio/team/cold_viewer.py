"""Cold-viewer comprehension check: can someone with no context retell the finished script?"""
import json

from .. import questions as viewer_questions
from . import B, Member, S, arr, obj


class ColdViewer(Member):
    key = "cold_viewer"
    title = "Cold viewer"
    schema_name = "cold_viewer"

    def schema(self, **_):
        return obj(understood=B, retell=S, opening_promise=S, ending_payoff=S, confusion=S, learned=S,
                   number=S, answers=arr(obj(id=S, heard=S)), presenter=S, worth_following=B, why=S)

    def instructions(self, questions=None, **_):
        return f"""You are an ordinary viewer who has never seen the headlines, brief, or research.
Read ONLY the supplied spoken script. Do not fill gaps from outside knowledge or guess what the writer meant.
First, retell the story in one plain sentence. understood=true only if you can identify what happened,
the relevant people/thing, and why it matters from the words actually spoken. Check that the first spoken
line clearly establishes the subject and stakes, and that the ending answers the opening and leaves a
specific takeaway. If any essential link is missing, misunderstood, or jargon-heavy, set understood=false
and name the exact confusion. A clever hook that hides the subject is not clear. Also confused: a term
used before it is explained ("the netting" - what netting?), events you must reorder yourself, or a
string of "X reported... according to Y..." that tells you who said things instead of what happened.
confusion is a veto, so use it only for a gap that stops you retelling what happened, why, or who it
hits, and quote the spoken words where it occurs. Before naming a gap, re-read the script: if any line
says it, it is not missing. Minor polish (a missing year, a clunky phrase) goes in why, not confusion.
Then judge it as a viewer deciding whether to follow the channel:
- learned: the most specific new thing you learned (a number, a fact, a consequence), or "" if nothing.
- number: the one number you remember that shows the story's scale (how many, how much, how big, how
  long), with what it measures - or "" if none. A clock time or a date is not scale.
- worth_following: true only if the video gave you something a headline or a generic tip list would
  not - concrete numbers, real evidence, a surprising link - so you'd want more from this channel.
  False when number is "".
- answers: for EACH question below, what the spoken script told you, in your own words (id = the
  question id), or "" if the script never said it. Only what was spoken counts - no guessing:
{chr(10).join(f"- {q['id']}: {q['ask']}" for q in viewer_questions.asks(questions or viewer_questions.DEFAULT))}
- presenter: who presented it and for which channel, exactly as you heard it, or "" if never said.
- why: one sentence explaining that verdict. Return concise answers."""

    def run(self, tracer, draft, questions=None):
        script = [{"kind": beat.get("kind"), "vo": beat.get("vo", "")} for beat in draft.get("beats", [])]
        return self.ask(tracer, json.dumps(script, ensure_ascii=False), attempts=1, questions=questions)


READINGS = 3


def clear(result):
    """One reading's comprehension verdict (the gate also checks the questions and figures)."""
    r = result or {}
    return bool(r.get("understood") and r.get("retell") and r.get("opening_promise") and r.get("ending_payoff")
                and not r.get("confusion") and r.get("worth_following", True) and r.get("number") != "")


def check(tracer, draft, playbook, research=None, readings=READINGS):
    """Run the cold viewer on the genre's questions; record answerable ones left unanswered, and figure
    questions whose researched numbers the viewer never hears or sees (a partial "how many" is not an answer).

    One reading can misread a line that is plainly there, so a failed reading is re-read (up to
    `readings` in total) and the script passes when a majority of readings understood it.
    """
    questions = viewer_questions.for_playbook(playbook)
    viewer = ColdViewer()
    results = [viewer.run(tracer, draft, questions)]
    if not clear(results[0]):
        for _ in range(readings - 1):
            results.append(viewer.run(tracer, draft, questions))
            if sum(map(clear, results)) * 2 > readings or sum(not clear(r) for r in results) * 2 > readings:
                break
    passing = [r for r in results if clear(r)]
    result = passing[0] if len(passing) * 2 > len(results) else next(r for r in results if not clear(r))
    dossier = (research or {}).get("dossier")
    return {**result, "readings": f"{len(passing)}/{len(results)} clear",
            "unanswered": viewer_questions.unanswered(questions, dossier, result.get("answers")),
            "unspoken_figures": viewer_questions.unspoken_figures(questions, dossier, draft)}
