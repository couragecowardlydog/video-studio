"""Trend -> story JSON -> video, end to end, with multi-layer composition.

    .venv/bin/python -m shorts.auto            # pick today's US trend, write runs/<run_id>/story.json, render there

Discovery is free (Google Trends RSS + Google News RSS); the `smart` AI role chooses the topic and
writes the story from the fetched headlines only. All 5 layers (narrative, visual, audio, text, pacing)
are built dynamically from beats and embedded in the story.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from . import ai, runs
from .core import ROOT, load_env, log
from .layers import LayerOrchestrator

UA = "ShortsPipeline/0.1 (research)"
HT = "{https://trends.google.com/trending/rss}"
TEMPLATE = os.path.join(ROOT, "stories", "sandisk.json")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def trends(geo="US"):
    root = ET.fromstring(_get(f"https://trends.google.com/trending/rss?geo={geo}"))
    out = []
    for item in root.iter("item"):
        out.append({"topic": item.findtext("title"), "traffic": item.findtext(f"{HT}approx_traffic"),
                    "news": [n.findtext(f"{HT}news_item_title") for n in item.iter(f"{HT}news_item")]})
    return out


def news(topic, limit=12):
    q = urllib.parse.quote(f"{topic} when:2d")
    root = ET.fromstring(_get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"))
    return [{"title": i.findtext("title"), "source": i.findtext("source"), "date": i.findtext("pubDate")}
            for i in list(root.iter("item"))[:limit]]


S = {"type": "string"}
BEAT = {"type": "object", "additionalProperties": False, "properties": {
    "kind": {"type": "string", "enum": ["hook", "title", "text", "stat", "headline", "end"]},
    "vo": S, "text": S, "kicker": S, "value": S, "value_cue": S, "label": S, "source": S, "date": S,
    "highlight": S, "highlight_cue": S, "cta": S, "cta_cue": S, "turn": {"type": "boolean"},
    "queries": {"type": "array", "items": S}, "emphasis": {"type": "array", "items": S}}}
BEAT["required"] = list(BEAT["properties"])
STORY = {"type": "object", "additionalProperties": False,
         "required": ["topic", "reason", "slug", "title", "description", "voice_instructions", "beats"],
         "properties": {"topic": S, "reason": S, "slug": S, "title": S, "description": S,
                        "voice_instructions": S, "beats": {"type": "array", "items": BEAT}}}

SYSTEM = """You are the head writer of a DW-Documentary-style YouTube Shorts channel for a US audience.
Pick ONE trending topic that suits an explanatory visual story of 30-80 seconds (prefer business, tech,
science, policy, culture; avoid sports scores, deaths of private people, and unverifiable gossip).
Use ONLY facts present in the supplied headlines; attribute claims to the outlet ("Reuters reports...").
Never invent numbers. Structure: hook (curiosity, no topic name yet) -> title -> 3-6 context/stat/headline
beats with one 'turn' (the twist) -> end beat with a question and the exact phrase "Tell me below".
Rules for fields:
- vo: one or two short spoken sentences, written for the ear; total script 75-200 words, sized to what the
  story needs (about 150 words per minute), never padded. Write every number in words
  ("twenty two percent", "four point eight billion dollars"). Use "..." for dramatic pauses.
- text: on-screen line (hook/title/headline/end), max ~8 words. kicker: 2-4 word label above it.
- stat beats: value is short on-screen figure ("$4.8B", "22%"); value_cue is the exact words in vo
  that say that number. label explains it. source is the outlet.
- headline beats: source = outlet, date = "Mon D, YYYY", text = paraphrased headline,
  highlight = 1-3 words of text, highlight_cue = exact words from vo.
- end beat: cta = "What do you think? Comment below.", cta_cue = "Tell me below".
- emphasis: 0-2 short phrases copied exactly from vo.
- queries: 2-3 Pexels stock-footage searches per beat, concrete and visual, in Pexels vocabulary
  ("stock market screen", "server room", "senate building") - no brand names or people's names.
- Unused fields: empty string / false. Exactly one beat has turn=true.
- voice_instructions: TTS direction, restrained investigative documentary tone.
- slug: short lowercase_underscore name. description: YouTube description with sources and hashtags."""


def _cue_ok(phrase, vo):
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " "))
    return phrase and norm(phrase) in norm(vo)


def to_story(draft):
    """Convert AI draft to story.json and add multi-layer composition metadata."""
    template = json.load(open(TEMPLATE))
    beats = []
    for b in draft["beats"]:
        beat = {k: v for k, v in b.items() if v not in ("", False, [])}
        vo = beat["vo"]
        for cue in ("value_cue", "highlight_cue", "cta_cue"):
            if cue in beat and not _cue_ok(beat[cue], vo):
                beat.pop(cue)
        beat["emphasis"] = [e for e in beat.get("emphasis", []) if _cue_ok(e, vo)]
        if beat["kind"] == "stat" and "value" not in beat:
            beat["kind"] = "text"
        if beat["kind"] == "headline" and not ("source" in beat and "text" in beat):
            beat["kind"] = "text"
        beat.setdefault("queries", ["city skyline"])
        if beat["kind"] in ("hook", "title", "end"):
            beat.setdefault("text", vo)
        beats.append(beat)
    beats[-1]["pause_before"] = 0.8
    
    story = {"title": draft["title"], "description": draft["description"], "loop": True,
            "generated": {"topic": draft["topic"], "reason": draft["reason"],
                          "at": datetime.datetime.now().isoformat(timespec="seconds")},
            "narration": {**template["narration"], "instructions": draft["voice_instructions"]},
            "music": template["music"], "sound": template["sound"], "beats": beats}
    
    # Build all 5 layers
    log("    Building multi-layer composition...")
    orchestrator = LayerOrchestrator()
    layers_result = orchestrator.build_all_layers(beats)
    
    # Add layers to story
    story["layers"] = {
        "narrative": layers_result["narrative"],
        "visual": layers_result["visual"],
        "audio": layers_result["audio"],
        "text": layers_result["text"],
        "pacing": layers_result["pacing"]
    }
    story["unified_timeline"] = layers_result["unified_timeline"]
    story["creative_brief"] = layers_result["creative_brief"]
    
    return story


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--geo", default="US")
    p.add_argument("--no-render", action="store_true")
    args = p.parse_args()
    load_env()

    log("A/3 Discover: Google Trends RSS")
    items = trends(args.geo)
    for t in items:
        log(f"    {t['traffic']:>6}  {t['topic']}")
    for t in items[:10]:
        t["coverage"] = news(t["topic"])
    log("B/3 Write: smart role picks a topic and drafts the story")
    today = datetime.date.today().strftime("%b %d, %Y")
    result = ai.text("smart").generate(
        f"Today is {today}. Trending in {args.geo} with recent coverage:\n{json.dumps(items, indent=1)}",
        system=SYSTEM, schema=STORY, schema_name="story")
    draft = result.data
    log(f"    chose: {draft['topic']} -- {draft['reason']}")
    story = to_story(draft)
    run_dir = os.path.join(runs.RUNS_DIR, runs.new_id())
    os.makedirs(run_dir, exist_ok=True)
    path = runs.paths(run_dir)["story"]
    with open(path, "w") as f:
        json.dump(story, f, indent=2)
    log(f"    wrote {os.path.relpath(path, ROOT)} ({len(story['beats'])} beats, with multi-layer composition)")
    
    # Print creative brief
    if "creative_brief" in story:
        print("\n" + story["creative_brief"]["brief"])
    
    if args.no_render:
        return
    log("C/3 Render")
    sys.exit(subprocess.call([sys.executable, "-m", "shorts", path, "--run-dir", run_dir], cwd=ROOT))


if __name__ == "__main__":
    main()
