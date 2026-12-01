"""Agent definitions as data: every crew member's evolvable craft, plus the run context that records
which version of each agent a run used and which lessons it was shown.

An agent's prompt has two parts:
  - the contract, in code (team/*.py): role, schema, truth rules, output format. It never evolves.
  - the craft, as data: a short list of house rules ("say where it happened in the first sentence")
    appended to the instructions under "House craft". Seeds ship in shorts/studio/agents/<key>.json
    (version 1); evolved versions live in <evolution_dir>/agents/<key>/v<N>.json and
    <evolution_dir>/agents/state.json tracks the champion and the (at most one) challenger - the same
    rules as playbooks.
A craft key is an agent key, optionally scoped to an archetype: "executive_producer@breaking_news" is
the producer playbook for breaking news. An agent is shown both scopes when they exist.

`begin()` opens a run context: each agent's version is drawn once per run (the challenger with
probability explore_rate), so evolution can later group runs by the version that made them.
"""
import contextvars
import datetime
import glob
import json
import os
import random
import threading

from . import plugins

MAX_RULES = 12
RULE_CHARS = (8, 400)
SEEDS = os.path.join(os.path.dirname(__file__), "agents")
RUN = contextvars.ContextVar("studio_run", default=None)


class CraftError(ValueError):
    # Raised for an invalid craft proposal or a promotion without a challenger.
    pass


def _dir():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "agents")


def _state_path():
    return os.path.join(_dir(), "state.json")


def _state():
    p = _state_path()
    return plugins.read_json(p) if os.path.exists(p) else {}


def _save_state(state):
    os.makedirs(_dir(), exist_ok=True)
    with open(_state_path(), "w") as f:
        json.dump(state, f, indent=2)


def _version_path(key, version):
    return os.path.join(_dir(), key, f"v{version}.json")


def seed(key):
    path = os.path.join(SEEDS, f"{key}.json")
    if os.path.exists(path):
        return {"agent": key, "version": 1, "craft": [], **plugins.read_json(path)}
    return {"agent": key, "version": 1, "craft": []}


def load(key, version=None):
    version = version or _state().get(key, {}).get("champion", 1)
    path = _version_path(key, version)
    return plugins.read_json(path) if version != 1 and os.path.exists(path) else seed(key)


def validate(craft):
    if not isinstance(craft, list) or len(craft) > MAX_RULES:
        raise CraftError(f"craft must be a list of at most {MAX_RULES} rules")
    for rule in craft:
        if not isinstance(rule, str) or not RULE_CHARS[0] <= len(rule.strip()) <= RULE_CHARS[1]:
            raise CraftError(f"each rule must be a {RULE_CHARS[0]}-{RULE_CHARS[1]} character string: {rule!r}")
    return [r.strip() for r in craft]


def keys():
    """Every craft key with a seed or an evolved version."""
    found = {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(SEEDS, "*.json"))}
    return sorted(found | set(_state()))


def propose(key, craft, rationale, author="evolver", evidence=None):
    """Register a challenger version of `key` built from the champion. Replaces any existing challenger."""
    craft = validate(craft)
    state = _state()
    entry = state.setdefault(key, {"champion": 1, "challenger": None})
    champion = load(key)
    versions = [int(os.path.basename(p)[1:-5]) for p in glob.glob(os.path.join(_dir(), key, "v*.json"))]
    spec = {**champion, "agent": key, "craft": craft, "version": max(versions + [1]) + 1,
            "parent": champion["version"],
            "evolution": {"rationale": rationale, "author": author, "evidence": evidence,
                          "at": datetime.datetime.now().isoformat(timespec="seconds")}}
    path = _version_path(key, spec["version"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(spec, f, indent=2)
    entry["challenger"] = spec["version"]
    _save_state(state)
    return spec


def promote(key):
    state = _state()
    entry = state.get(key) or {}
    if not entry.get("challenger"):
        raise CraftError(f"{key} has no challenger")
    entry["champion"], entry["challenger"] = entry["challenger"], None
    _save_state(state)
    return entry["champion"]


def retire(key):
    state = _state()
    if (state.get(key) or {}).get("challenger"):
        state[key]["challenger"] = None
        _save_state(state)


def status():
    state = _state()
    return {k: {"champion": state.get(k, {}).get("champion", 1), "challenger": state.get(k, {}).get("challenger")}
            for k in keys()}


# One context per run, carried by a ContextVar so every agent call in the run (and its threads) sees it.
class RunContext:
    """Which craft version each agent uses in this run, and which lessons each one was shown."""

    def __init__(self, rng=None, forced=None, lessons=True):
        self.rng = rng or random.Random()
        self.forced = dict(forced or {})
        self.lessons_on = lessons
        self.archetype = self.topic = None
        self.versions, self.shown, self.topic_vector = {}, {}, None
        self.lock = threading.Lock()

    def story(self, archetype, topic):
        self.archetype, self.topic, self.topic_vector = archetype, topic, None

    def pick(self, key):
        with self.lock:
            if key not in self.versions:
                st = _state().get(key, {})
                if key in self.forced:
                    self.versions[key] = (self.forced[key], "eval")
                elif st.get("challenger") and self.rng.random() < plugins.config()["explore_rate"]:
                    self.versions[key] = (st["challenger"], "challenger")
                else:
                    self.versions[key] = (st.get("champion", 1), "champion")
            return self.versions[key]

    def record(self):
        return {"agent_versions": {k: {"version": v, "slot": s} for k, (v, s) in sorted(self.versions.items())},
                "lessons_shown": {k: sorted(set(v)) for k, v in sorted(self.shown.items())}}


def begin(rng=None, forced=None, lessons=True):
    ctx = RunContext(rng, forced, lessons)
    RUN.set(ctx)
    return ctx


def current():
    return RUN.get()


def scoped(key, archetype=None):
    return [key] + ([f"{key}@{archetype}"] if archetype else [])


def section(key):
    """The data-defined part of an agent's instructions: house craft and lessons from past runs."""
    from . import lessons as lessons_mod
    ctx = RUN.get()
    rules, versions = [], []
    for k in scoped(key, ctx.archetype if ctx else None):
        if ctx:
            version, _ = ctx.pick(k)
        else:
            version = _state().get(k, {}).get("champion", 1)
        spec = load(k, version)
        if not spec.get("craft"):
            continue
        rules += spec["craft"]
        versions.append(f"{k} v{spec['version']}")
    out = ""
    if rules:
        out += f"\n\nHouse craft ({', '.join(versions)}; learned from past videos):\n" + "\n".join(f"- {r}" for r in rules)
    if ctx and ctx.lessons_on and plugins.config()["learning"]["lessons"]:
        picked = lessons_mod.relevant(key, ctx)
        if picked:
            with ctx.lock:
                ctx.shown.setdefault(key, []).extend(x["id"] for x in picked)
            out += ("\n\nLessons from past runs (evidence, not orders - apply them when this story has the same problem):\n"
                    + "\n".join(f"- {x['lesson']} ({x['evidence'][:160]})" for x in picked))
    return out
