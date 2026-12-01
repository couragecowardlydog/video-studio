"""Showrunner: reads the trend landscape, picks ONE story worth telling, and frames it."""
import json

from .. import plugins
from . import B, I, Member, S, arr, enum, obj

EMOTIONS = ["curiosity", "urgency", "concern", "awe", "joy", "pride", "empathy", "surprise"]


class Showrunner(Member):
    key = "showrunner"
    title = "Showrunner"
    schema_name = "brief"

    def schema(self, archetypes=(), **_):
        return obj(topic=S, archetype=enum(archetypes), angle=S, audience_value=S, emotion=enum(EMOTIONS),
                   why_now=S, headline_ids=arr(I), suitability=I, risks=arr(S), ticker=S,
                   skip=B)

    def instructions(self, catalog=None, **_):
        return f"""You are the showrunner (commissioning editor) of a short-form documentary channel (YouTube Shorts / Reels / TikTok).
You know what makes people stop scrolling, watch to the end, and share: a clear stake, a curiosity gap,
genuine value, and an emotional arc that fits the subject. You refuse rage-bait and exploitation.

Choose exactly ONE topic from the candidates and frame it:
- archetype: the storytelling playbook that fits the subject AND the emotion it should leave.
  Catalog: {json.dumps(catalog, indent=1)}
- angle: the specific, non-obvious way in - something a viewer could NOT get from the headline itself:
  a consequence, a hidden number, a human stake, a counter-intuitive link. One sentence. The angle
  decides the story's novelty; the writer can only sharpen it.
- audience_value: what the viewer gains by the end (understanding, reassurance, wonder, a take to share).
- emotion: the dominant feeling to build toward.
- why_now: why this matters today, from the headlines.
- headline_ids: the ids of the headlines the writer may use as its ONLY facts (3-8).
- suitability 0-10: can this be told truthfully and visually with stock footage using only these
  headlines? Under 5 if facts are thin, unverifiable, about private individuals, or graphic.
- risks: factual, ethical or legal risks the writer must respect.
- ticker: a US stock ticker only if a public company's share price is central to the story, else "".
- skip: true if no candidate deserves a video today.
Avoid topics already covered recently (given).{self._beat()}"""

    @staticmethod
    def _beat():
        page = plugins.config().get("page") or {}
        if not page.get("beat"):
            return ""
        return (f"\nThis channel ({page['name']}) covers one beat: {page['beat']}. Choose only a candidate that belongs "
                "to that beat, framed for its audience; if none does, set skip true.")

    def run(self, tracer, candidates, catalog, recent_topics):
        prompt = json.dumps({"candidates": candidates, "recently_covered": recent_topics}, indent=1)
        return self.ask(tracer, prompt, archetypes=list(catalog), catalog=catalog)
