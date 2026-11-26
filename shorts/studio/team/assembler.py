"""Assembler: deterministic merge of script + edit plan + sound plan into a renderer-valid story JSON."""
import datetime
import json
import os
import tempfile

from ... import story as story_mod
from ...auto import _cue_ok
from ...core import ROOT
from ...layers import LayerOrchestrator
from ...providers import market

SFX_GAIN = {"whoosh": -12, "hit": -14, "riser": -12, "drop": -10}


class AssemblyError(ValueError):
    pass


def clean_beats(draft_beats):
    """Drop empty fields and cues that are not spoken verbatim; downgrade malformed special beats."""
    beats = []
    for b in draft_beats:
        beat = {k: v for k, v in b.items() if v not in ("", False, [], None)}
        vo = beat.get("vo", "")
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
    if beats:
        beats[-1].setdefault("pause_before", 0.8)
    return beats


def chart_data(ticker, log=lambda *_: None):
    """Story `data` block for a ticker, or None when no real series can be fetched."""
    if not ticker:
        return None
    try:
        pts = market.series(ticker.upper(), os.path.join(ROOT, "media", "market"), "1y", log)
    except Exception:
        return None
    if len(pts) < 20:
        return None
    return {"main": {"provider": "yahoo", "symbol": ticker.upper(), "range": "1y", "prefix": "$", "decimals": 2,
                     "title": f"{ticker.upper()} share price (USD)", "note": "Source: Yahoo Finance"}}


def build(draft, beats, sound_plan, brief, meta, data=None, research=None):
    beats = [{**b, "delivery": sound_plan["delivery"][i]} if sound_plan.get("delivery", {}).get(i) else b
             for i, b in enumerate(beats)]
    host = sound_plan.get("host") or {}
    source_list = (research or {}).get("sources", [])
    description = draft["description"]
    if host:
        description += f"\n\nPresented by {host['name']} for {host['channel']}."
    if source_list:
        description += "\n\nSources:\n" + "\n".join(f"{s['title']}: {s['url']}" for s in source_list[:6])
    story = {
        "title": draft["title"], "description": description, "loop": True,
        "flexible_cues": True,      # cue words were chosen before narration timing was known
        "host": host,
        "research": research or {},
        "generated": {**meta, "topic": brief["topic"], "archetype": brief["archetype"], "angle": brief["angle"],
                      "at": datetime.datetime.now().isoformat(timespec="seconds")},
        "narration": {"voice": sound_plan["voice_id"], "instructions": sound_plan["voice_instructions"],
                      "max_pause": sound_plan["max_pause"]},
        "music": {"query": sound_plan["music_query"], "gain_db": sound_plan["music_gain_db"], "start": 0,
                  "end_at": None, "loop": False, "fade_out": 2.2, "drop_at_turn": sound_plan["drop_at_turn"]},
        "sound": {"roles": {r: [{"query": q, "gain_db": SFX_GAIN.get(r, -14)}] for r, q in sound_plan["sfx"].items()},
                  "by_kind": sound_plan["by_kind"], "ambience_gain_db": -24},
        "beats": beats,
    }
    if data and any(b["kind"] == "chart" for b in beats):
        story["data"] = data
    layers = LayerOrchestrator().build_all_layers(beats)
    story["layers"] = {k: layers[k] for k in ("narrative", "visual", "audio", "text", "pacing")}
    story["unified_timeline"] = layers["unified_timeline"]
    story["creative_brief"] = layers["creative_brief"]
    validate(story)
    return story


def validate(story):
    """Run the renderer's own loader on the story; convert its exits into AssemblyError."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(story, f)
    try:
        story_mod.load(f.name)
    except SystemExit as e:
        raise AssemblyError(str(e)) from None
    finally:
        os.unlink(f.name)
