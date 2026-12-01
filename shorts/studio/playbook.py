"""Playbooks are the crew's evolvable genes: one per storytelling archetype.

Seeds ship in shorts/studio/playbooks/*.json (version 1, read-only). Evolved versions live in
<evolution_dir>/playbooks/<archetype>/v<N>.json with <evolution_dir>/state.json tracking which
version is the champion and which (at most one) is the challenger being A/B tested.
Mutations may only touch MUTABLE paths and must pass `validate`, so evolution cannot break the
renderer contract.
"""
import copy
import datetime
import glob
import json
import os
import random

from . import length, plugins, questions

KINDS = ["hook", "title", "text", "stat", "chart", "graphic", "headline", "end"]
SFX_ROLES = ["whoosh", "hit", "riser", "drop"]
MUTABLE = {
    "story.framework", "story.structure", "story.hook_patterns", "story.tone", "story.values", "story.rules",
    "story.avoid", "story.duration_s", "story.wpm", "story.questions",
    "edit.rhythm", "edit.avg_shot_s", "edit.max_shots_per_beat", "edit.preferred_kinds", "edit.montage_beats",
    "edit.captions", "edit.graphics",
    "sound.voice_persona", "sound.voice_direction", "sound.music_query", "sound.music_gain_db",
    "sound.drop_at_turn", "sound.max_pause", "sound.sfx", "sound.by_kind", "sound.ambience",
    "rubric_weights",
}
RUBRIC = ["hook", "clarity", "emotional_arc", "value", "novelty", "factuality", "pacing", "cta"]


class PlaybookError(ValueError):
    pass


def _seeds_dir():
    return plugins.path(plugins.config()["playbooks_dir"])


def _evo_dir():
    return plugins.path(plugins.config()["evolution_dir"])


def _state_path():
    return os.path.join(_evo_dir(), "state.json")


def _state():
    p = _state_path()
    return plugins.read_json(p) if os.path.exists(p) else {}


def _save_state(state):
    os.makedirs(_evo_dir(), exist_ok=True)
    with open(_state_path(), "w") as f:
        json.dump(state, f, indent=2)


def _version_path(archetype, version):
    return os.path.join(_evo_dir(), "playbooks", archetype, f"v{version}.json")


def archetypes():
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(_seeds_dir(), "*.json")))


def load(archetype, version=None):
    state = _state().get(archetype, {})
    version = version or state.get("champion", 1)
    path = _version_path(archetype, version)
    if version == 1 or not os.path.exists(path):
        path = os.path.join(_seeds_dir(), f"{archetype}.json")
    if not os.path.exists(path):
        raise PlaybookError(f"Unknown archetype '{archetype}'; available: {archetypes()}")
    pb = length.migrate(plugins.read_json(path))
    if "questions" not in pb["story"]:
        seed = os.path.join(_seeds_dir(), f"{archetype}.json")
        seeded = plugins.read_json(seed)["story"].get("questions") if os.path.exists(seed) else None
        pb["story"]["questions"] = seeded or questions.DEFAULT
    return pb


def catalog():
    """{archetype: description + signals} for the showrunner."""
    out = {}
    for a in archetypes():
        pb = load(a)
        out[a] = {"description": pb["description"], "signals": pb["signals"],
                  "duration_s": list(length.story_bounds(pb))}
    return out


def select(archetype, rng=None):
    """Champion by default; the challenger with probability explore_rate. Returns (playbook, slot)."""
    rng = rng or random.Random()
    state = _state().get(archetype, {})
    if state.get("challenger") and rng.random() < plugins.config()["explore_rate"]:
        return load(archetype, state["challenger"]), "challenger"
    return load(archetype), "champion"


def _get(d, path):
    for k in path.split("."):
        d = d[k]
    return d


def _set(d, path, value):
    keys = path.split(".")
    for k in keys[:-1]:
        d = d[k]
    d[keys[-1]] = value


def validate(pb):
    """Raise PlaybookError when a playbook would break the crew or renderer contract."""
    def need(cond, msg):
        if not cond:
            raise PlaybookError(f"{pb.get('archetype')}: {msg}")

    s, e, snd = pb["story"], pb["edit"], pb["sound"]
    for key in ("framework", "tone", "values"):
        need(isinstance(s[key], str) and 0 < len(s[key]) <= 600, f"story.{key} must be a 1-600 char string")
    for key in ("structure", "hook_patterns", "rules", "avoid"):
        need(isinstance(s[key], list) and len(s[key]) <= 12 and all(isinstance(x, str) and len(x) <= 300 for x in s[key]),
             f"story.{key} must be a list of <=12 short strings")
    d = s["duration_s"]
    need(isinstance(d, list) and len(d) == 2 and all(isinstance(x, (int, float)) for x in d) and 10 <= d[0] < d[1] <= 600,
         "story.duration_s must be [lo, hi] seconds in 10..600 (a typical-range hint, never enforced on runs)")
    problem = questions.validate(s.get("questions", questions.DEFAULT))
    need(not problem, problem)
    need(isinstance(s["wpm"], (int, float)) and 110 <= s["wpm"] <= 200, "story.wpm must be 110..200")
    need(0.8 <= float(e["avg_shot_s"]) <= 5.0, "edit.avg_shot_s must be 0.8..5.0")
    need(isinstance(e["max_shots_per_beat"], int) and 1 <= e["max_shots_per_beat"] <= 4, "edit.max_shots_per_beat must be 1..4")
    need(set(e["preferred_kinds"]) <= set(KINDS), f"edit.preferred_kinds must be within {KINDS}")
    need(isinstance(e["montage_beats"], list), "edit.montage_beats must be a list")
    need(isinstance(e["captions"], bool), "edit.captions must be a bool")
    personas = set().union(*[set(v) for v in plugins.config()["voices"].values()])
    need(snd["voice_persona"] in personas, f"sound.voice_persona must be one of {sorted(personas)}")
    need(-24 <= float(snd["music_gain_db"]) <= -8, "sound.music_gain_db must be -24..-8")
    need(0.2 <= float(snd["max_pause"]) <= 1.0, "sound.max_pause must be 0.2..1.0")
    need(isinstance(snd["drop_at_turn"], bool), "sound.drop_at_turn must be a bool")
    need(set(snd["sfx"]) <= set(SFX_ROLES), f"sound.sfx keys must be within {SFX_ROLES}")
    need(all(k in KINDS and v in snd["sfx"] for k, v in snd["by_kind"].items()),
         "sound.by_kind must map beat kinds to defined sfx roles")
    w = pb["rubric_weights"]
    need(set(w) == set(RUBRIC) and all(0 <= float(v) <= 5 for v in w.values()), f"rubric_weights needs {RUBRIC} in 0..5")
    return pb


def mutate(base, changes):
    """Apply [{path, op: set|append|remove, value}] to a copy of `base`, validate, and return it."""
    pb = length.migrate(copy.deepcopy(base))
    for c in changes:
        path, op, value = c["path"], c.get("op", "set"), c.get("value")
        if path not in MUTABLE:
            raise PlaybookError(f"'{path}' is not an evolvable field")
        current = _get(pb, path)
        if op == "set":
            _set(pb, path, value)
        elif op == "append" and isinstance(current, list):
            current.append(value)
        elif op == "remove" and isinstance(current, list):
            if value not in current:
                raise PlaybookError(f"cannot remove {value!r}: not in {path}")
            current.remove(value)
        else:
            raise PlaybookError(f"op '{op}' not valid for {path}")
    return validate(pb)


def propose(archetype, changes, rationale, author="evolver"):
    """Create a challenger version from the current champion. Replaces any existing challenger."""
    state = _state()
    entry = state.setdefault(archetype, {"champion": 1, "challenger": None})
    champion = load(archetype)
    pb = mutate(champion, changes)
    versions = [int(os.path.basename(p)[1:-5]) for p in glob.glob(os.path.join(_evo_dir(), "playbooks", archetype, "v*.json"))]
    pb.update(version=max(versions + [1]) + 1, parent=champion["version"],
              evolution={"rationale": rationale, "changes": changes, "author": author,
                         "at": datetime.datetime.now().isoformat(timespec="seconds")})
    path = _version_path(archetype, pb["version"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(pb, f, indent=2)
    entry["challenger"] = pb["version"]
    _save_state(state)
    return pb


def promote(archetype):
    state = _state()
    entry = state.get(archetype) or {}
    if not entry.get("challenger"):
        raise PlaybookError(f"{archetype} has no challenger")
    entry["champion"], entry["challenger"] = entry["challenger"], None
    _save_state(state)
    return entry["champion"]


def retire(archetype):
    state = _state()
    if (state.get(archetype) or {}).get("challenger"):
        state[archetype]["challenger"] = None
        _save_state(state)


def status():
    state = _state()
    return {a: {"champion": state.get(a, {}).get("champion", 1), "challenger": state.get(a, {}).get("challenger")}
            for a in archetypes()}
