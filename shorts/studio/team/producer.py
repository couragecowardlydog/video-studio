"""Producer: breaks a writer/critic deadlock with a single ship-or-kill call on audience impact.

Only consulted when the negotiation ends without consensus but the best draft is a near miss with no
hard failures (see negotiation.arbitrable). The producer cannot ask for another rewrite.
"""
import json

from . import Member, S, enum, obj


class Producer(Member):
    key = "producer"
    title = "Producer"
    schema_name = "ruling"

    def schema(self, **_):
        return obj(decision=enum(["ship", "kill"]), reason=S, expected_impact=S)

    def instructions(self, bar=7.0, **_):
        return f"""You are the executive producer of a short-form documentary channel. Your writer and your editor
could not fully agree on this script. The editor's bar is {bar}/10; this draft is just under it, with no
factual, legal or format problems. Read the brief, the script, the editor's open notes and the writer's
push-backs, then make ONE call - there are no more rewrites:
- "ship" if a viewer who stops scrolling would watch to the end, learn or feel something real, and
  nothing is misleading. The open notes are polish, not reasons to kill.
- "kill" if the story is a headline summary with no reason to watch, or the open notes are about the
  hook, the truth or the point of the story.
reason: one or two sentences that name the deciding note(s). expected_impact: what the viewer takes away."""

    def run(self, tracer, playbook, brief, draft, review, pushbacks, bar):
        payload = {"brief": brief, "script": draft,
                   "editor": {k: review.get(k) for k in ("weighted", "scores", "issues", "ship_condition", "summary")},
                   "writer_pushbacks": pushbacks}
        return self.ask(tracer, json.dumps(payload, indent=1), playbook=playbook, bar=bar)
