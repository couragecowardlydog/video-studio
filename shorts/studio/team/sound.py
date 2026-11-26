"""Sound designer: voice persona and delivery, music bed, SFX palette, mapped to the playbook."""
import json
import re

from ..playbook import SFX_ROLES
from . import B, I, Member, N, S, arr, enum, obj
from ... import ai
from .. import plugins

SFX_KINDS = ["title", "text", "stat", "headline", "end"]
PACES = ["slow", "measured", "conversational", "brisk"]
DIRECTION = ["character", "affect", "tone", "pacing", "emotional_arc", "emphasis", "breath_and_pauses"]


class SoundDesigner(Member):
    key = "sound"
    title = "Sound designer"
    schema_name = "sound_plan"

    def schema(self, personas=(), **_):
        role_or_none = enum(SFX_ROLES + ["none"])
        return obj(voice_persona=enum(personas), direction=obj(**{k: S for k in DIRECTION}),
                   delivery=arr(obj(beat=I, emotion=S, pace=enum(PACES), stress=arr(S), note=S)),
                   music_query=S, music_gain_db=N,
                   drop_at_turn=B, max_pause=N, sfx=obj(**{r: S for r in SFX_ROLES}),
                   by_kind=obj(**{k: role_or_none for k in SFX_KINDS}))

    def instructions(self, playbook=None, host=None, **_):
        snd = playbook["sound"]
        return f"""You are a sound designer and voice director for short-form documentaries.
Archetype: {playbook['archetype']}. Starting point from the playbook (adapt it to THIS script):
{json.dumps(snd, indent=1)}
Recurring host: {json.dumps(host or {})}. Keep their voice persona consistent across every episode;
adapt energy to the subject without turning the host into a generic announcer.
You direct a voice actor, not a text-to-speech engine. Flat, evenly paced, "announcer" reading is the
failure to avoid: a great narrator sounds like one person talking to one viewer, with real thought and
feeling behind each line, changing energy as the story turns.
- direction: the overall performance brief. character (who is speaking, to whom, e.g. "a curious friend
  who just found this out"), affect, tone, pacing (base speed and where it moves), emotional_arc
  (hook -> turn -> end), emphasis (how stress is used), breath_and_pauses (where to breathe, hold, land).
- delivery: one entry per script beat (beat = its index). emotion: the feeling behind THIS line
  (e.g. "quiet disbelief", "warm reassurance"); pace: slow|measured|conversational|brisk; stress: 0-2 words
  copied exactly from that line that carry the meaning; note: one short acting note (e.g. "smile on the
  last clause", "hold a beat before the number", "drop to almost a whisper"). Lines must contrast.
- music_query: 2-4 plain keywords for a sound-library tag search, e.g. "upbeat pop groove".
  No sentences, BPM, punctuation or artist names (long phrases return nothing).
- music_gain_db: -24..-8 relative to the voice (quieter for dense facts).
- drop_at_turn: cut the music for impact at the twist?
- max_pause: longest natural pause to keep (0.2-1.0s); natural speech needs room to breathe.
- sfx: one 1-3 keyword search per role (whoosh, hit, riser, drop) matching the tone.
- by_kind: which sfx role plays when a beat of that kind appears ("none" for silence). Restraint beats noise."""

    def run(self, tracer, playbook, beats, brief, host=None):
        personas = [host["voice_persona"]] if host else sorted(voices())
        prompt = json.dumps({"brief": brief, "script": [{"kind": b["kind"], "vo": b["vo"], "turn": b.get("turn", False)}
                                                        for b in beats], "host": host}, indent=1)
        return self.ask(tracer, prompt, playbook=playbook, personas=personas, host=host)


def voices():
    """Persona -> voice id for the configured speech provider."""
    provider = ai.role_settings("speech")["provider"]
    return plugins.config()["voices"].get(provider, {})


def keywords(query, limit):
    """Library searches are keyword matches: keep the first `limit` plain words."""
    return " ".join(re.findall(r"[A-Za-z]+", query or "")[:limit]).lower()


def compose_direction(direction, fallback=""):
    """Structured direction -> one instruction block any speech vendor can read."""
    lines = [f"{k.replace('_', ' ').capitalize()}: {v.strip()}" for k, v in (direction or {}).items()
             if k in DIRECTION and isinstance(v, str) and v.strip()]
    return "\n".join(lines) or fallback


def clean_delivery(delivery, beats):
    """{beat index: {emotion, pace, stress, note}}, keeping only stress words actually spoken in that line."""
    out = {}
    for d in delivery or []:
        i = d.get("beat")
        if not isinstance(i, int) or not 0 <= i < len(beats) or i in out:
            continue
        vo = beats[i].get("vo", "").lower()
        entry = {"emotion": str(d.get("emotion", "")).strip()[:80],
                 "pace": d.get("pace") if d.get("pace") in PACES else "",
                 "stress": [w for w in d.get("stress", [])[:2] if w and w.lower() in vo],
                 "note": str(d.get("note", "")).strip()[:160]}
        out[i] = {k: v for k, v in entry.items() if v}
    return out


def clamp(plan, playbook, beats=(), host=None):
    snd = playbook["sound"]
    v = voices()
    plan = dict(plan)
    if host:
        plan["voice_persona"] = host["voice_persona"]
    elif plan.get("voice_persona") not in v:
        plan["voice_persona"] = snd["voice_persona"] if snd["voice_persona"] in v else next(iter(v), "")
    plan["music_gain_db"] = max(-24.0, min(-8.0, float(plan.get("music_gain_db", snd["music_gain_db"]))))
    plan["max_pause"] = max(0.2, min(1.0, float(plan.get("max_pause", snd["max_pause"]))))
    plan["music_query"] = keywords(plan.get("music_query"), 4) or snd["music_query"]
    plan["sfx"] = {r: keywords(q, 3) for r, q in (plan.get("sfx") or snd["sfx"]).items() if r in SFX_ROLES and keywords(q, 3)}
    plan["by_kind"] = {k: r for k, r in (plan.get("by_kind") or {}).items() if r in plan["sfx"]}
    plan["voice_id"] = v.get(plan["voice_persona"], "")
    plan["voice_instructions"] = compose_direction(plan.get("direction"), plan.get("voice_instructions")
                                                   or snd["voice_direction"])
    plan["delivery"] = clean_delivery(plan.get("delivery"), list(beats))
    return plan
