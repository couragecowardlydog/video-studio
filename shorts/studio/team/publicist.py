"""Publicist: writes the post that carries a finished reel to the viewers it is for.

Discovery on a short-video feed is decided by what the platform can read about the video: the title and the
first lines of the description (what it is about and who it is for), the hashtags (which interest and place
groups it belongs to), and the place tag. The publicist writes exactly those, from the same verified facts the
script used, so the post never promises something the video does not deliver.
"""
import json

from . import Member, S, arr, obj


class Publicist(Member):
    key = "publicist"
    title = "Publicist"
    schema_name = "publication"

    def schema(self, **_):
        return obj(title=S, lines=arr(S), question=S, hashtags=arr(S), place=S)

    def instructions(self, channel="", **_):
        return f"""You are the publicist of {channel or 'a news explainer channel'}. You write the post that goes with a finished
vertical video on Facebook Reels, so the right viewers find it and the ones who click are not disappointed.
Use ONLY the facts supplied (the script and the dossier). Never add a number, name or claim that is not there.
Never describe how the video was made.
- title: under 90 characters. The subject first, then the surprise or the stake, in plain words. A real number from
  the facts is better than an adjective. No clickbait the video does not pay off, no ALL CAPS, no emoji.
- lines: 2 to 4 short description lines, in order of importance (the first ~125 characters are all most people
  see): 1) what the story is and the single most striking verified fact, 2) why it matters to the viewer's money,
  time, health or daily life, 3) one more thing they will learn, and where it applies (the place or country) if the
  story is tied to one. Plain sentences, no hashtags in them.
- question: one specific question that people who care will want to answer in the comments (not "what do you think").
- hashtags: 3 to 5, no '#'. One broad topic tag (News, Money, Health, Science...), one or two specific to this story,
  and a place tag when the story is tied to a place (a city, state or country). Never reach-bait (fyp, viral,
  follow, trending) and never a tag the story is not about.
- place: the one real city, venue or landmark the story is about, exactly as it is commonly named ("" when the story
  has no single place, e.g. a national or global trend)."""

    def run(self, tracer, context):
        return self.ask(tracer, json.dumps(context, ensure_ascii=False, indent=1), channel=context.get("channel", ""))
