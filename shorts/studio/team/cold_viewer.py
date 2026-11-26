"""Cold-viewer comprehension check: can someone with no context retell the finished script?"""
import json

from . import B, Member, S, obj


class ColdViewer(Member):
    key = "cold_viewer"
    title = "Cold viewer"
    schema_name = "cold_viewer"

    def schema(self, **_):
        return obj(understood=B, retell=S, opening_promise=S, ending_payoff=S, confusion=S)

    def instructions(self, **_):
        return """You are an ordinary viewer who has never seen the headlines, brief, or research.
Read ONLY the supplied spoken script. Do not fill gaps from outside knowledge or guess what the writer meant.
First, retell the story in one plain sentence. understood=true only if you can identify what happened,
the relevant people/thing, and why it matters from the words actually spoken. Check that the first spoken
line clearly establishes the subject and stakes, and that the ending answers the opening and leaves a
specific takeaway. If any essential link is missing, misunderstood, or jargon-heavy, set understood=false
and name the exact confusion. A clever hook that hides the subject is not clear. Return concise answers."""

    def run(self, tracer, draft):
        script = [{"kind": beat.get("kind"), "vo": beat.get("vo", "")} for beat in draft.get("beats", [])]
        return self.ask(tracer, json.dumps(script, ensure_ascii=False), attempts=1)
