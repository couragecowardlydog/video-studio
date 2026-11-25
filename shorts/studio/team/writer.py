"""Writer: turns a brief + the archetype playbook into a beat-by-beat narrated script."""
import json

from .. import length
from . import B, Member, S, arr, enum, obj

BEAT = obj(kind=enum(["hook", "title", "text", "stat", "headline", "end"]), vo=S, text=S, kicker=S, value=S,
           value_cue=S, label=S, source=S, date=S, highlight=S, highlight_cue=S, cta=S, cta_cue=S, turn=B,
           queries=arr(S), emphasis=arr(S))
SCRIPT = obj(title=S, description=S, beats=arr(BEAT))

CRAFT = """Field rules (the renderer depends on them):
- vo: one or two short spoken sentences per beat, written for the EAR, not the page: contractions
  (it's, they're), short clauses, the stressed idea at the end of the sentence, rhetorical questions,
  natural spoken rhythm. Punctuation is breath: commas for small breaths, "..." for a deliberate pause,
  "?" for real lift, "-" for a sudden turn. No parentheses, abbreviations or lists the ear can't follow.
  Write every number in words ("twenty two percent").
- text: on-screen line for hook/title/headline/end, max ~8 words. kicker: 2-4 word label above it.
- stat beats: value = short on-screen figure ("$4.8B"); value_cue = exact words in vo that say it;
  label explains it; source = outlet.
- headline beats: source = outlet, date = "Mon D, YYYY", text = paraphrased headline,
  highlight = 1-3 words of text, highlight_cue = exact words from vo.
- end beat: cta = "What do you think? Comment below.", cta_cue = "Tell me below", and the vo ends with
  the exact phrase "Tell me below".
- emphasis: 0-2 short phrases copied exactly from vo (they get a visual punch-in).
- queries: 2-3 concrete stock-footage searches per beat in Pexels vocabulary; no brand or people names.
- Unused fields: "" / false / []. Exactly one beat has turn=true. First beat hook, last beat end.
- title: the video title (<= 60 chars, curiosity without clickbait lies).
- description: platform description with outlet sources and 3-6 hashtags."""


class Writer(Member):
    key = "writer"
    title = "Writer"
    schema_name = "script"

    def schema(self, **_):
        return SCRIPT

    def instructions(self, playbook=None, seconds=None, word_range=None, **_):
        s = playbook["story"]
        seconds = seconds or length.target(playbook)
        word_range = word_range or length.word_range(playbook, seconds)
        return f"""You are a top short-form documentary writer. Your scripts are specific, surprising and honest.
Archetype: {playbook['archetype']} - {playbook['description']}
Storytelling framework: {s['framework']}
Structure: {json.dumps(s['structure'])}
Hook patterns to adapt (never copy blindly): {json.dumps(s['hook_patterns'])}
Tone: {s['tone']}
Viewer value: {s['values']}
Rules: {json.dumps(s['rules'])}
Avoid: {json.dumps(s['avoid'])}
Length: about {seconds} seconds of narration = {word_range[0]}-{word_range[1]} spoken words in total
(spoken at ~{length.wpm(playbook)} wpm). The story sets the length; use the time for substance, never padding.
Use ONLY facts in the supplied headlines and attribute them. Never invent numbers, quotes or dates.
Every beat must earn the next one: open loops, pay them off, land the turn, end on a real question.
{CRAFT}"""

    def run(self, tracer, playbook, brief, headlines, seconds=None, word_range=None):
        return self.ask(tracer, json.dumps({"brief": brief, "headlines": headlines}, indent=1), playbook=playbook,
                        seconds=seconds, word_range=word_range)


REVISION = """You are now in the edit room with your editor. Answer EVERY note by id:
- "accept": fix it in the script.
- "push_back": keep your version and give a concrete reason the editor can rule on - e.g. the fix needs
  a fact not in the headlines, drops a required attribution, or breaks a beat that works. Never push
  back on lint or unsupported-claim notes; those are hard failures.
Revise surgically: change only the beats the accepted notes touch and keep the strongest moment.
If a note says the angle is a headline summary, you may sharpen the brief's angle - only with facts in
the headlines. Return the angle you used."""


class Rewrite(Writer):
    """The writer's turn in the negotiation: responses to the critic's notes plus the revised script."""
    schema_name = "revision"

    def schema(self, **_):
        return obj(responses=arr(obj(id=S, decision=enum(["accept", "push_back"]), reason=S)), angle=S,
                   script=SCRIPT)

    def instructions(self, **ctx):
        return f"{super().instructions(**ctx)}\n\n{REVISION}"

    def run(self, tracer, playbook, brief, headlines, draft, notes, seconds=None, word_range=None):
        payload = {"brief": brief, "headlines": headlines, "your_draft": draft, "editor_notes": notes}
        return self.ask(tracer, json.dumps(payload, indent=1), playbook=playbook, seconds=seconds,
                        word_range=word_range)
