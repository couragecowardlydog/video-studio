"""Story loading: defaults, backwards compatibility, validation.

Story schema (v2), all keys optional except beats:
  title, description, exclude: [pexels ids], loop: bool
  flexible_cues: bool (agent stories) - drop shot cues that end up too tight instead of failing
  narration: {provider, model, voice, instructions, max_pause, file}
             provider must match ai.json roles.speech; model overrides that role's model
  music:     {id | query, gain_db, start, end_at: "auto" | seconds | null,
              loop: bool, fade_out: seconds, drop_at_turn: bool}
  sound:     {roles: {role: [ {id|query, gain_db}, ... ]}, by_kind: {kind: role}, ambience_gain_db}
  data:      {name: {provider: "yahoo", symbol, range, prefix, decimals, note}}
  beats:     [{kind, section, vo, queries, shots, montage, emphasis, turn, pause_before, captions,
               ambience, sfx, value_cue, highlight_cue, cta_cue, ...kind-specific fields}]
Explicit cue phrases must exist in the VO. Number counters land at the end of value_cue.
Narration timing is measured from the generated waveform, then remapped after pause editing.
Unmatched speech is reported; generated TTS gets at most one line pickup, then must pass
alignment again. Supplied audio is never repaired. Missing phrases/invalid intervals stop rendering.
Music gain is relative to processed VO; start is an editorial in-point, not an energy guess.
Beat kinds: hook | title | text | stat | chart | graphic | headline | end
  graphic beats: {"graphic": {"template": ..., ...}} - a code-generated graphic (shorts/graphics/generated)
  beats[].delivery (optional): {emotion, pace, stress: [words], note} line-level voice direction
"""
import json
import sys

from .design import SECTIONS, section_for

KINDS = {"hook", "title", "text", "stat", "chart", "graphic", "headline", "end"}
CAPTIONS_DEFAULT = {"hook": False, "title": False, "end": False}
REQUIRED = {"hook": ["text"], "title": ["text"], "stat": ["value"], "chart": ["series"], "graphic": ["graphic"],
            "headline": ["source", "text"], "end": ["text"]}


def load(path):
    with open(path, encoding="utf-8") as f:
        story = json.load(f)
    beats = story.get("beats") or sys.exit("Story has no beats")

    # v1 "sfx": {"sounds": {name: spec}, "by_kind": {...}} -> v2 "sound".
    if "sfx" in story and "sound" not in story:
        old = story.pop("sfx")
        story["sound"] = {"roles": {k: [v] for k, v in old.get("sounds", {}).items()},
                          "by_kind": old.get("by_kind", {})}
    sound = story.setdefault("sound", {})
    sound.setdefault("roles", {})
    sound.setdefault("by_kind", {})
    sound.setdefault("ambience_gain_db", -22)
    for role, specs in sound["roles"].items():
        if not isinstance(specs, list):
            sound["roles"][role] = [specs]

    if story.get("music"):
        story["music"].setdefault("gain_db", -13)
        story["music"].setdefault("end_at", None)
        story["music"].setdefault("loop", False)
        story["music"].setdefault("drop_at_turn", True)
    if story.get("narration"):
        story["narration"].setdefault("max_pause", 0.45)

    narrated = bool(story.get("narration"))
    for i, b in enumerate(beats):
        where = f"Beat {i + 1} ({b.get('kind')})"
        if "section" in b and b["section"] not in SECTIONS:
            sys.exit(f"{where}: unknown section {b['section']!r}; use one of {list(SECTIONS)}")
        b.setdefault("section", section_for(beat=b, index=i, total=len(beats)))
        if b.get("kind") not in KINDS:
            sys.exit(f"{where}: unknown kind; use one of {sorted(KINDS)}")
        for field in REQUIRED.get(b["kind"], []):
            if field not in b:
                sys.exit(f"{where}: missing '{field}'")
        if narrated and not b.get("vo"):
            sys.exit(f"{where}: narrated stories need a 'vo' line on every beat")
        if b["kind"] == "chart":
            if b["series"] not in story.get("data", {}):
                sys.exit(f"{where}: series '{b['series']}' is not defined in story.data")
        elif b["kind"] == "graphic":
            from .graphics import generated
            problems = generated.problems(b["graphic"], b.get("vo", ""))
            if problems:
                sys.exit(f"{where}: graphic cannot be drawn: {'; '.join(problems)}")
        elif not (b.get("queries") or isinstance(b.get("shots"), list)):
            sys.exit(f"{where}: needs 'queries' (or per-shot queries in 'shots')")
        b.setdefault("captions", narrated and CAPTIONS_DEFAULT.get(b["kind"], True))
        b.setdefault("emphasis", [])
        b["index"] = i
    if sum(1 for b in beats if b.get("turn")) > 1:
        sys.exit("Only one beat can be the 'turn'")
    return story
