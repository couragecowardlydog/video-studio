"""Fact desk: turns raw research notes into a numbered, sourced dossier (the newsroom fact sheet).

Every later claim is traceable: the story editor plans beats on fact ids, the writer cites them per
beat, and the script lint rejects stat beats that cite nothing or cite ids that do not exist.
"""
import json
import re

from ... import ai

from .. import plugins
from .. import questions as viewer_questions
from ..ports import AgentTool
from . import Member, S, arr, enum, obj
from . import researcher as researcher_mod

KINDS = ["context", "number", "human", "counter", "consequence", "timeline"]
CONFIDENCE = ["confirmed", "reported", "estimate"]
FACT = obj(claim=S, figure=S, comparison=S, kind=enum(KINDS), source=S, url=S, date=S,
           confidence=enum(CONFIDENCE))
ANSWER = obj(id=S, answer=S, fact_ids=arr(S))
GAP = obj(desk=S, task=S)


class FactDesk(Member):
    key = "fact_desk"
    title = "Fact desk"
    schema_name = "dossier"

    def __init__(self):
        self._desk = None           # (tracer, notebook, context, region) while a run can dispatch researchers
        self.dispatched = []        # desk notes the researchers brought back during this turn
        self.owns_gaps = False      # True when this run's desk could dispatch researchers itself

    def _can_research(self):
        cfg = plugins.config()["researcher"]
        return self._desk is not None and cfg["mode"] == "agent" and cfg["fact_desk_dispatch"]

    def tools(self):
        if not self._can_research():
            return []
        tracer, notebook, context, region = self._desk

        def dispatch(args):
            desk = "fact_desk_" + "".join(c if c.isalnum() else "_" for c in (args.get("desk") or "gap").lower())[:40]
            try:
                with tracer.span("desk", desk=desk, dispatched_by="fact_desk") as span:
                    note = researcher_mod.ResearchAgent(notebook, region).investigate(tracer, context, desk,
                                                                                      args.get("task") or "")
                    span.set(findings=len(note["findings"]))
            except ai.BudgetExceeded as e:
                return {"error": f"research budget reached ({e}); finish the fact sheet with what you have"}
            except ai.AIError as e:
                return {"error": f"the researcher could not finish: {e}"}
            self.dispatched.append(note)
            return {"desk": desk, "notes": note["answer"], "sources": note["sources"]}

        return [AgentTool(name="ask_researcher", description=(
            "Send a researcher after one gap in the fact sheet. The researcher searches the web, reads "
            "sources and returns cited notes you may use like the original notes. desk: short snake_case "
            "name; task: exactly what to find and where it is likely published."),
            parameters=obj(desk=S, task=S), invoke=dispatch)]

    def max_turns(self):
        return plugins.config()["researcher"]["fact_desk_max_turns"] if self._can_research() else None

    def schema(self, **_):
        return obj(facts=arr(FACT), answers=arr(ANSWER), connections=arr(S), surprise=S, human_stake=S,
                   viewer_relevance=S, open_questions=arr(S), visual_world=arr(S), follow_up=arr(GAP))

    def instructions(self, questions=None, **_):
        dispatch = ""
        if self._can_research():
            dispatch = ("You have researchers on call (ask_researcher). Work in two passes:\n"
                        "1. Read the notes and list every gap a viewer would notice: an unanswered viewer "
                        "question, a key figure without a source or a comparison, a cause nobody explained, a "
                        "claim resting on one weak source. For EACH gap, call ask_researcher now (one call per "
                        "gap; several calls in one turn run in parallel). Do not just list gaps you could send "
                        "someone after.\n"
                        "2. When they report back, build the fact sheet from the original notes AND their notes. "
                        "follow_up may only hold gaps a researcher already tried and could not close.\n\n")
        return dispatch + f"""You are the fact desk of a documentary newsroom (think BBC Verify). From the research notes,
build the fact sheet the story team will work from. Nothing else may be stated in the video.
- facts: as many atomic facts as the story needs (rarely fewer than 8), each ONE checkable claim in plain words, taken only from the notes.
  figure: the exact number as reported ("29.1%", "$4.8 billion", "351 products"; "" if none).
  comparison: a verified comparison that makes the figure feel real ("nearly 3 in 10", "more than
  the GDP of ..."), only if the notes support it, else "". kind: context | number | human | counter |
  consequence | timeline. source: the outlet/organisation; url: its URL exactly as given in the notes'
  sources ("" if unknown); date: as reported. confidence: confirmed (primary source/official),
  reported (credible outlet), estimate (projection/survey/model). Keep scope limits in the claim
  ("in a sample of Amazon-promoted deals", "in 2024").
  Cover the story's spine, so a viewer with no context could follow it: what the subject IS and why
  it exists (background), its scale (people affected, money, size, duration - carry over EVERY relevant
  number the notes give, with its comparison), the cause, what happened, who it hit, what happens next.
  Facts about the reporting itself (which outlet updated at what time) are not story: keep at most one,
  and only when the time matters to the viewer.
- answers: one entry per viewer question below (id = the question id). answer: one plain sentence a
  viewer could repeat, built only from your facts; fact_ids: the facts it rests on, numbered by their
  position in your facts list ("F1" = first fact). If the notes do not answer it, answer "" and
  fact_ids [], and put the question in open_questions - never fill a gap. For a question asking for
  numbers, cite the 1-3 figures that together show the full size (every group affected, not just the
  first one found); the script must say or show every figure that answer cites.
  Viewer questions for this genre:
{viewer_questions.brief(questions or viewer_questions.DEFAULT)}
- connections: every "connect the dots" link between facts that the viewer would not make alone, as
  cause -> effect sentences citing fact ids ("F2 -> F5: the repaint is why netting hung under the deck").
- surprise: the single most counter-intuitive VERIFIED fact, as a sentence.
- human_stake: what concretely changes for one ordinary person (money, time, health, safety).
- viewer_relevance: why a viewer scrolling past should care today.
- open_questions: what is genuinely unknown or disputed (never fill these in).
- visual_world: 6-10 concrete, filmable things from this story's real world (objects, places,
  actions) that stock footage can show. No metaphors, brands or real people.
- follow_up: research the newsroom should still do before anyone writes - one entry per gap a viewer
  would notice: an unanswered viewer question, a key figure with no source or no comparison, a cause
  nobody explained, a claim resting on one weak source. desk: short snake_case name; task: exactly what
  to find and where it is likely published. [] when the fact sheet is complete. Never re-ask a gap the
  notes already searched and found unknown - that answer is "unknown", not a gap."""

    def run(self, tracer, brief, research, questions=None, notebook=None, region="US", headlines=()):
        """Build the dossier. With a notebook (agent research), the desk may dispatch researchers mid-turn;
        their notes are merged into `research` in place before the dossier is cleaned against its sources."""
        if notebook is not None:
            self._desk = (tracer, notebook, research.get("query") or researcher_mod._context(
                brief, list(headlines), region, questions), region)
        self.dispatched = []
        self.owns_gaps = self._can_research()
        notes = [{k: d[k] for k in ("desk", "answer", "sources") if k in d} for d in research.get("desks", [])]
        payload = {"brief": brief, "notes": notes or research.get("answer"), "sources": research.get("sources", [])}
        try:
            dossier = self.ask(tracer, json.dumps(payload, ensure_ascii=False, indent=1), questions=questions)
        finally:
            self._desk = None
        if self.dispatched:
            more = {"answer": "\n\n".join(f"### {n['desk']}\n{n['answer']}" for n in self.dispatched),
                    "desks": self.dispatched, "sources": [s for n in self.dispatched for s in n["sources"]],
                    "searches": [], "failed_desks": []}
            research.update(researcher_mod.merge(research, more))
        return clean(dossier, research, questions)


def clean(dossier, research, questions=None):
    """Number facts F1..Fn, drop empty ones, blank URLs that were not in the research sources, and keep
    only question answers that rest on surviving facts (ids renumbered to match)."""
    urls = {s["url"] for s in research.get("sources", [])}
    facts, renumber = [], {}
    for position, f in enumerate(dossier.get("facts", []), 1):
        claim = str(f.get("claim", "")).strip()
        if not claim:
            continue
        fact = {**f, "id": f"F{len(facts) + 1}", "claim": claim}
        renumber[f"F{position}"] = fact["id"]
        if fact.get("url") not in urls:
            fact["url"] = ""
        facts.append(fact)
    asked = {q["id"] for q in questions or viewer_questions.DEFAULT}
    answers, seen = [], set()
    for a in dossier.get("answers", []):
        qid = a.get("id")
        if qid not in asked or qid in seen:
            continue
        seen.add(qid)
        cited = [renumber[i] for i in a.get("fact_ids", []) if i in renumber]
        answer = str(a.get("answer", "")).strip() if cited else ""
        answers.append({"id": qid, "answer": answer, "fact_ids": cited if answer else []})
    connections = [re.sub(r"\bF\d+\b", lambda m: renumber.get(m.group(0), m.group(0)), str(c).strip())
                   for c in dossier.get("connections", []) if str(c).strip()]
    return {**dossier, "facts": facts, "answers": answers, "connections": connections}


def ids(research):
    """Fact ids available to the writer, or None when no dossier exists (legacy research)."""
    facts = (research or {}).get("dossier", {}).get("facts")
    return None if facts is None else {f["id"] for f in facts}
