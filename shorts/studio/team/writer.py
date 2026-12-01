"""Writer: turns a brief + the archetype playbook into a beat-by-beat narrated script."""
import json

from .. import length, questions as viewer_questions, rundown
from . import B, Member, S, arr, enum, obj

BEAT = obj(kind=enum(["hook", "title", "text", "stat", "headline", "end"]),
           section=enum(["hook", "context", "evidence", "rehook", "turn", "payoff", "ending"]), vo=S, text=S,
           kicker=S, value=S,
           value_cue=S, label=S, source=S, date=S, highlight=S, highlight_cue=S, cta=S, cta_cue=S, turn=B,
           queries=arr(S), emphasis=arr(S), fact_ids=arr(S))
# Keep old scripted writers valid: strict schemas need every key, so section may be null and the assembly pass
# assigns a deterministic fallback section.
BEAT["properties"]["section"] = {"type": ["string", "null"], "enum": [*BEAT["properties"]["section"]["enum"], None]}
# narration comes first in the schema: the model writes the whole take before cutting it into beats.
SCRIPT = obj(title=S, description=S, narration=S, beats=arr(BEAT))

VOICE = """How it must sound - a native English-speaking presenter talking to ONE person, not reading a report:
1. Write `narration` first: the whole voiceover as one continuous take, as you'd say it out loud to a
   friend who asked "wait, what happened?". Every sentence leads into the next; the listener never hears
   the seams between beats. Then cut that take into beats: each beat's vo is the next sentence or two of
   the narration, word for word.
2. Talk, don't report. Everyday words, contractions, sentences of different lengths - a short punch after
   a longer line. Lead with the thing, then the detail. Round where precision adds nothing ("about two and
   a half miles", "nearly double").
3. The dossier's scope notes ("reported", "estimate", "not a count of...", "unverified total") are for YOU,
   so you never overclaim. Do not read them aloud. Say the true thing plainly, within its scope: "more than
   three million people usually line the route" needs no disclaimer. Mention an unknown only when the
   viewer would otherwise believe something false - in one short clause.
4. Pick what a friend would remember, not everything you know: "where" is "Manhattan, from Central Park
   down to Herald Square", not street numbers. One idea per sentence.
5. Join facts by cause: "so", "but", "which is why", "that's because". Never stack facts with "also".
6. No newsroom-speak: "according to reports", "officials said", "in a statement", "amid", "slated",
   "it remains to be seen", "the reported...", "per".
Wire copy (never): "The parade typically draws more than three and a half million people in person and
fifty million at home. Those aren't counts of people affected by the change."
Spoken (this): "And this isn't a small street party. More than three and a half million people usually
pack the route, and fifty million more watch from home."
"""

CRAFT = """Field rules (the renderer depends on them):
- vo: the next one or two sentences of the narration, unchanged. Punctuation is breath: commas for small
  breaths, "..." for a deliberate pause, "?" for real lift, "-" for a sudden turn. No parentheses,
  abbreviations or lists the ear can't follow. Write every number in words ("twenty two percent").
- text: on-screen line for hook/title/headline/end, max ~8 words. kicker: 2-4 word label above it.
- stat beats: value = short on-screen figure ("$4.8B"); value_cue = exact words in vo that say it;
  label explains it; source = outlet. A stat beat must cite the fact its number comes from.
- fact_ids: the dossier fact ids ("F3") this beat states; [] for beats that state no fact.
- section: the treatment purpose this script beat fulfills, mapped to one of hook, context, evidence,
  rehook, turn, payoff, ending. Preserve the treatment's editorial job when splitting or combining beats.
- headline beats: source = outlet, date = "Mon D, YYYY", text = paraphrased headline,
  highlight = 1-3 words of text, highlight_cue = exact words from vo.
- end beat: answer the opening question or pay off its promise, state the viewer's takeaway, then ask
  one specific question worth answering. Never use a generic "like, follow, comment below" sign-off.
- emphasis: 0-2 short phrases copied exactly from vo (they get a visual punch-in).
- queries: 2-3 concrete stock-footage searches per beat in Pexels vocabulary; no brand or people names.
- Unused fields: "" / false / []. Exactly one beat has turn=true. First beat hook, last beat end.
- title: the video title (<= 60 chars, curiosity without clickbait lies).
- description: platform description with outlet sources and 3-6 hashtags."""


def _sign_on_rule(host):
    sign_on = (host or {}).get("sign_on") or {}
    placement = sign_on.get("placement", "off")
    if placement == "off":
        return "Do not introduce the host by name; their on-screen name card identifies them."
    where = ("immediately after the hook's first sentence (end of the hook beat or start of the next beat)"
             if placement == "after_hook" else "in the end beat, before the closing question")
    return (f'Host sign-on (creator-led news: the viewer follows a person, not a logo): say exactly '
            f'"{sign_on["line"]}" once, {where}. Never open the video with it - the first sentence is always '
            "the story. No other greeting, no \"welcome back\", no \"in today's video\".")


def _rundown_rule():
    """A daily edition's rundown (rundown.py): each quick hit's beat must cite its headline fact."""
    if not rundown.config():
        return ""
    return ("\nRundown: this is a news bulletin in the treatment's running order - the lead (with its labelled "
            "segments: say \"By the numbers\" / \"Why it matters\" aloud where the treatment has them), then the "
            "quick hits (brief.rundown), then the kicker if there is one, then the close. "
            "Keep each quick hit and the kicker to its own beat or two, cite its headline fact (the dossier fact "
            "whose claim is that headline) in that beat's fact_ids, and say no more than the headline did. Hand "
            "over between stories the way a newsreader does (\"Also today...\", \"Elsewhere...\", \"And "
            "finally...\" for the kicker), never the same phrase twice.")


class Writer(Member):
    key = "writer"
    title = "Writer"
    schema_name = "script"

    def schema(self, **_):
        return SCRIPT

    def instructions(self, playbook=None, seconds=None, word_range=None, host=None, research=None,
                     treatment=None, **_):
        s = playbook["story"]
        seconds = seconds or length.target(playbook)
        word_range = word_range or length.word_range(playbook, seconds)
        return f"""You are the lead writer of a creator-led news channel making vertical short videos. You write the way
the best presenters talk: clear, warm, specific, and impossible to swipe away from - a story with a cause
and an effect that a viewer with zero context can retell after hearing it once.
{VOICE}
The story to tell - the treatment agreed with the story editor. It is the plan, not a form to fill:
keep its central question, surprise and payoff, but merge, split or reorder adjacent beats whenever the
spoken take flows better.
{json.dumps(treatment or {}, ensure_ascii=False, indent=1)}
Genre: {playbook['archetype']} - {playbook['description']}. Tone: {s['tone']}. Viewer value: {s['values']}
Hook ideas to adapt, never copy: {json.dumps(s['hook_patterns'])}. Genre rules: {json.dumps(s['rules'])}
Avoid: {json.dumps(s['avoid'])}
The facts - the numbered dossier is the ONLY factual basis. Never invent numbers, quotes, dates, stakes
or anyone's thoughts; if no fact supports a line, cut it. Keep each fact's scope (place, year, sample).
{json.dumps(research or {}, ensure_ascii=False, indent=1)}
What the viewer must leave with:
- an answer to each question the dossier answers (dossier.answers), in plain words, where it fits the
  flow (the treatment suggests where):
{viewer_questions.brief(viewer_questions.for_playbook(playbook))}
- the links between facts said out loud (dossier.connections), and at least one number with its scale.
- a figure that needs to be seen more than heard (a long list of numbers, a comparison) may sit on a stat
  card: its value/label show it, and the voice says the one number that matters.
Sources: name one in the voice only where it matters (an official reason, a surprising claim), the way a
listener hears it ("the city says"), never as spelled-out call letters; on-screen labels carry the rest.
Host: {json.dumps(host or {})}. A fictional studio presenter, not a witness: keep their point of view and
warmth, never invent first-hand experience. {_sign_on_rule(host)}
Length: about {seconds} seconds (~{word_range[0]}-{word_range[1]} spoken words at ~{length.wpm(playbook)} wpm), an
estimate from the material, not a quota - no padding, nothing essential cut.{_rundown_rule()}
{CRAFT}"""

    def run(self, tracer, playbook, brief, headlines, seconds=None, word_range=None, host=None, research=None,
            treatment=None):
        return self.ask(tracer, json.dumps({"brief": brief, "headlines": headlines}, indent=1), playbook=playbook,
                        seconds=seconds, word_range=word_range, host=host, research=research, treatment=treatment)


REVISION = """You are now in the edit room with your editor. Answer EVERY note by id:
- "accept": fix it in the script.
- "push_back": keep your version and give a concrete reason the editor can rule on - e.g. the fix needs
  a fact not in the supplied research, drops a required attribution, or breaks a beat that works. Never push
  back on lint or unsupported-claim notes; those are hard failures.
Revise surgically: change only the lines the accepted notes touch and keep the strongest moment. Fix
the narration as one take (read it aloud in your head - does it still flow?), then re-cut the beats from it.
If a note says the angle is a headline summary, you may sharpen the brief's angle - only with facts in
the supplied research or headlines. Return the angle you used."""


class Rewrite(Writer):
    """The writer's turn in the negotiation: responses to the critic's notes plus the revised script."""
    schema_name = "revision"

    def schema(self, **_):
        return obj(responses=arr(obj(id=S, decision=enum(["accept", "push_back"]), reason=S)), angle=S,
                   script=SCRIPT)

    def instructions(self, **ctx):
        return f"{super().instructions(**ctx)}\n\n{REVISION}"

    def run(self, tracer, playbook, brief, headlines, draft, notes, seconds=None, word_range=None,
            host=None, research=None, treatment=None):
        payload = {"brief": brief, "headlines": headlines, "your_draft": draft, "editor_notes": notes}
        return self.ask(tracer, json.dumps(payload, indent=1), playbook=playbook, seconds=seconds,
                        word_range=word_range, host=host, research=research, treatment=treatment)
