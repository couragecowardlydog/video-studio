"""Lessons memory: what each agent learned from past runs, retrieved for the next similar story.

The retrospective (team/retrospective.py) writes lessons at the end of every run, each tagged with the
agent it is for, the archetype and topic, the evidence, and an embedding of its text. When an agent
is asked to work, `relevant()` picks its top-k lessons for the current story (same archetype or
general, nearest topic) and the run records which lessons it was shown. `judge()` then weighs every
lesson by the fitness of the runs that saw it against runs of the same archetype that did not:
lessons next to good scores rank higher, lessons next to bad scores are retired.

Files: <evolution_dir>/lessons.jsonl (append-only) and lessons_state.json (weights, retirements).
"""
import datetime
import hashlib
import json
import math
import os
import re
import statistics
from collections import defaultdict

from .. import ai
from . import plugins

STOP = set("a an the of to in on for and or but with at by from as is are was were be it its this that their they them "
           "we our you your not no".split())


def _evo():
    return plugins.path(plugins.config()["evolution_dir"])


def _path():
    return os.path.join(_evo(), "lessons.jsonl")


def _state_path():
    return os.path.join(_evo(), "lessons_state.json")


def state():
    p = _state_path()
    return plugins.read_json(p) if os.path.exists(p) else {}


def _save_state(st):
    os.makedirs(_evo(), exist_ok=True)
    with open(_state_path(), "w") as f:
        json.dump(st, f, indent=1)


def all_lessons():
    if not os.path.exists(_path()):
        return []
    with open(_path()) as f:
        return [json.loads(line) for line in f if line.strip()]


def active(agent=None):
    st = state()
    return [x for x in all_lessons() if (agent is None or x["agent"] == agent)
            and st.get(x["id"], {}).get("status") != "retired"]


def retire(lesson_id, reason):
    """Retire a lesson by hand (e.g. it contradicts a house rule); it is no longer shown to any agent."""
    from .evolve import _journal
    if lesson_id not in {x["id"] for x in all_lessons()}:
        raise KeyError(f"no lesson {lesson_id}")
    st = state()
    entry = {"status": "retired", "reason": reason, "at": datetime.datetime.now().isoformat(timespec="seconds")}
    st[lesson_id] = {**st.get(lesson_id, {}), **entry}
    _save_state(st)
    _journal({"type": "lesson_retired", "lesson": lesson_id, **entry})
    return st[lesson_id]


def _embed(texts):
    """Vectors for texts, or None when no embedding model is configured/available."""
    try:
        return ai.embedder().embed(texts).vectors
    except Exception:
        return None


def _tokens(text):
    return {w for w in re.findall(r"[a-z0-9']+", (text or "").lower()) if w not in STOP and len(w) > 2}


def _cosine(a, b):
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0


def add(entries, run_id, archetype, topic, page=None):
    """Append lessons [{agent, lesson, evidence, scope}]; duplicates of an active lesson are skipped.
    scope "page" ties a lesson to `page` (what one audience taught); it is shown only on that page's runs."""
    known = {(x["agent"], x["lesson"].strip().lower()) for x in active()}
    fresh = [e for e in entries if e.get("lesson", "").strip() and (e["agent"], e["lesson"].strip().lower()) not in known]
    if not fresh:
        return []
    vectors = _embed([f"{topic}. {e['lesson']}" for e in fresh]) or [None] * len(fresh)
    at = datetime.datetime.now().isoformat(timespec="seconds")
    out = []
    for e, vec in zip(fresh, vectors):
        lid = "L-" + hashlib.sha1(f"{e['agent']}|{e['lesson']}|{run_id}".encode()).hexdigest()[:10]
        scope = e.get("scope", "archetype")
        out.append({"id": lid, "agent": e["agent"], "lesson": e["lesson"].strip(), "evidence": e.get("evidence", ""),
                    "scope": scope, "archetype": archetype, "topic": topic, "run_id": run_id,
                    "page": page if scope == "page" else None, "source": e.get("source", "retrospective"),
                    "at": at, "vector": vec})
    os.makedirs(_evo(), exist_ok=True)
    with open(_path(), "a") as f:
        for x in out:
            f.write(json.dumps(x) + "\n")
    return out


def relevant(agent, ctx, k=None):
    """Top-k lessons for `agent` in the run `ctx` (archetype + topic). A page lesson is shown only on its own
    page's runs, ranked above shared ones (it is what this audience did); other pages never see it."""
    k = k or plugins.config()["learning"]["lessons_per_agent"]
    page = (plugins.config().get("page") or {}).get("slug")
    pool = [x for x in active(agent) if (x.get("page") or None) in (None, page)
            and (x["archetype"] == ctx.archetype or x.get("scope") in ("all", "page"))]
    if not pool:
        return []
    if ctx.topic_vector is None and ctx.topic and any(x.get("vector") for x in pool):
        ctx.topic_vector = (_embed([ctx.topic]) or [False])[0]
    weights, topic_words = state(), _tokens(ctx.topic)

    def score(x):
        if ctx.topic_vector and x.get("vector"):
            sim = _cosine(ctx.topic_vector, x["vector"])
        else:
            words = _tokens(f"{x['topic']} {x['lesson']}")
            sim = len(words & topic_words) / max(1, len(words | topic_words))
        return (x["archetype"] == ctx.archetype) + sim + weights.get(x["id"], {}).get("weight", 0.0) + 0.5 * bool(x.get("page"))

    seen, out = set(), []
    for x in sorted(pool, key=lambda x: (score(x), x["at"]), reverse=True):
        if x["lesson"].lower() in seen:
            continue
        seen.add(x["lesson"].lower())
        out.append({k_: x[k_] for k_ in ("id", "lesson", "evidence")})
        if len(out) >= k:
            break
    return out


def judge(runs, metrics=None, log=print):
    """Weigh every shown lesson by the fitness of the runs that saw it. Returns {id: decision}."""
    from .evolve import MARGIN, MIN_TRIALS, _journal, run_fitness
    by_arch, shown = defaultdict(list), defaultdict(list)
    for r in runs:
        f = run_fitness(r, metrics)
        if f is None:
            continue
        by_arch[r.get("archetype")].append((r, f))
        for ids in (r.get("lessons_shown") or {}).values():
            for lid in set(ids):
                shown[lid].append((r, f))
    st, out = state(), {}
    for lid, seen in shown.items():
        if st.get(lid, {}).get("status") == "retired":
            continue
        arch = seen[-1][0].get("archetype")
        ids = {r["run_id"] for r, _ in seen}
        rest = [f for r, f in by_arch[arch] if r["run_id"] not in ids]
        mean = statistics.mean(f for _, f in seen)
        entry = {"n": len(seen), "mean": round(mean, 3), "baseline": round(statistics.mean(rest), 3) if rest else None}
        if entry["baseline"] is not None and len(seen) >= MIN_TRIALS:
            lift = mean - entry["baseline"]
            entry["weight"] = round(max(-0.5, min(0.5, lift / 5)), 3)
            if lift <= -MARGIN:
                entry.update(status="retired", at=datetime.datetime.now().isoformat(timespec="seconds"))
                _journal({"type": "lesson_retired", "lesson": lid, **entry})
                log(f"  lesson {lid} retired (mean {entry['mean']} vs {entry['baseline']} without it)")
        st[lid] = {**st.get(lid, {}), **entry}
        out[lid] = entry
    if out:
        _save_state(st)
    return out
