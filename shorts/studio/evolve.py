"""Self-evolution, in three safe loops:

1. Selection:  champion vs challenger playbooks per archetype, judged on fitness from run memory
               (audience metrics when available, else critic score, with QA failures penalised).
2. Variation:  an LLM evolver studies recent runs (weak rubric criteria, critic issues, gate failures)
               and proposes a challenger playbook. Changes are restricted to playbook.MUTABLE and
               must pass playbook.validate, so evolution can never break the renderer contract.
3. Repair:     recurring gate failures and span errors are clustered into code-change proposals
               (evolution/proposals/*.md). With `code=True` the engineer agent (engineer.py) turns
               each code-owned proposal into a bounded patch + new regression test, proven red -> green
               in a sandbox. Patches wait in evolution/patches/ for review; nothing touches the
               working tree until `patch apply`, which re-tests and rolls back on failure.
Everything is appended to evolution/journal.jsonl.
"""
import datetime
import json
import os
import re
import statistics
import uuid
from collections import defaultdict

from .. import ai, telemetry
from . import memory, playbook, plugins
from .team import Member, S, arr, enum, obj

MIN_TRIALS, MAX_TRIALS, MARGIN = 3, 10, 0.3

HINTS = {
    "media.has_audio": "Narration/mix produced no audio stream. Check shorts/cli.py narrate() and compose.py mixing.",
    "media.audio_level": "Mix too quiet. Check narration loudness and music/sfx gains in shorts/sound.py.",
    "media.silence": "Long silent stretches. Check sound.max_pause, TTS output and alignment gaps.",
    "media.duration": "Advisory: the file is outside some target platforms' upload window. Length is the story's "
                      "call; only change target_platforms in studio.json if those platforms matter.",
    "media.narration_alignment": "Script words missing from audio. Check TTS pronunciation (digits, acronyms) "
                                 "and shorts/align.py matching.",
    "media.black_frames": "Near-black video. Usually dark stock picks (night sky, space) - steer the director prompt (shorts/studio/team/director.py) toward bright, high-contrast shot queries; if a shot is truly missing, check fallbacks in shorts/footage.py.",
    "footage.relevance": "Stock clips judged off-topic for their line. Read footage_misses in runs/memory.jsonl: "
                         "if queries are long or literalise a metaphor, tighten the query rules in "
                         "shorts/studio/team/director.py; if good clips exist but lose, tune relevance() in "
                         "shorts/footage.py.",
    "media.resolution": "Wrong output size. Check compose/export settings.",
    "render.ok": "Renderer crashed. See render_log_tail in run.json.",
    "script.lint": "Writer keeps violating the contract. Tighten CRAFT rules in shorts/studio/team/writer.py "
                   "or add a deterministic repair in assembler.clean_beats.",
    "script.factuality": "Unsupported claims. Strengthen grounding in the writer prompt or headline coverage.",
    "script.moderation": "Flagged content. Strengthen showrunner risk screening.",
    "script.critic_score": "Scripts below the bar. Usually a playbook issue; the evolver should handle it.",
}


GRAPHIC_HINT = (
    "The picture editor asked for a code-generated graphic no template draws. Build it as a new module in "
    "shorts/graphics/generated/: a @register'ed subclass of base.Template with name, purpose, use_when, "
    "item_fields, min_items/max_items, numeric and an example spec; draw it in setup()/draw(canvas, f), "
    "time each item with self.cue(item, default), set settled() and self.events. Reuse the flat spec "
    "(title, note, highlight, route, items of label/value/display/when/place/cue) so the director's schema "
    "needs no change. Add tests/test_evolved_<name>.py that builds the template from its example spec and draws a "
    "few frames offline (no network): it must fail before the module exists and pass after.")


def _graphic_requests_path():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "graphic_requests.jsonl")


def record_graphic_requests(run_id, requests):
    """Remember graphics the director wanted but no template draws; code_proposals clusters them."""
    if not requests:
        return
    path = _graphic_requests_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        for r in requests:
            f.write(json.dumps({"run_id": run_id, **r}) + "\n")


def graphic_requests():
    path = _graphic_requests_path()
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


# Failures the playbook evolver owns; the engineer is not asked to fix these in code.
PLAYBOOK_OWNED = {"script.critic_score"}


def _journal(entry):
    path = os.path.join(plugins.path(plugins.config()["evolution_dir"]), "journal.jsonl")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps({"at": datetime.datetime.now().isoformat(timespec="seconds"), **entry}, default=str) + "\n")


def run_fitness(run, metrics=None):
    """0-10 fitness for one run. None when the run never reached a judgeable stage.
    Real viewers outrank the critic once a post is mature (performance.py): the audience score (lift over the
    page's baseline, 5 = par) carries 70%, rising to 90% as plays grow; an immature post is judged by the critic."""
    from .performance import MIN_PLAYS
    critic = run.get("critic_weighted")
    if run["status"] in ("failed_qa", "failed_render"):
        return 0.0
    if run["status"] == "rejected_script":
        return round((critic or 0) * 0.5, 3)
    if run["status"] not in ("delivered", "planned") or critic is None:
        return None
    m = (metrics or {}).get(run["run_id"]) or {}
    views = m.get("views")
    if "avg_view_pct" not in m or m.get("mature") is False or (views is not None and views < MIN_PLAYS):
        return critic
    audience = m["audience_score"] if m.get("audience_score") is not None else min(10.0, m["avg_view_pct"] / 10)
    w = 0.3 if views is None else max(0.1, 0.3 * min(1.0, MIN_PLAYS / views))
    return round((1 - w) * audience + w * critic, 3)


def fitness(archetype, runs=None, metrics=None):
    """{version: [fitness, ...]} for an archetype."""
    runs = memory.runs() if runs is None else runs
    metrics = plugins.get("metrics").all() if metrics is None else metrics
    out = defaultdict(list)
    for r in runs:
        if r.get("archetype") == archetype and r.get("playbook_version") is not None:
            f = run_fitness(r, metrics)
            if f is not None:
                out[r["playbook_version"]].append(f)
    return dict(out)


def judge(archetype, runs=None, metrics=None):
    """Promote/retire the challenger when there is enough evidence. Returns the decision dict."""
    st = playbook.status()[archetype]
    champ, chall = st["champion"], st["challenger"]
    if not chall:
        return {"archetype": archetype, "decision": "no_challenger"}
    fit = fitness(archetype, runs, metrics)
    a, b = fit.get(champ, []), fit.get(chall, [])
    d = {"archetype": archetype, "champion": champ, "challenger": chall, "n_champion": len(a), "n_challenger": len(b),
         "mean_champion": round(statistics.mean(a), 3) if a else None,
         "mean_challenger": round(statistics.mean(b), 3) if b else None}
    if len(b) < MIN_TRIALS or not a:
        return {**d, "decision": "collecting"}
    if d["mean_challenger"] >= d["mean_champion"] + MARGIN:
        playbook.promote(archetype)
        d["decision"] = "promoted"
    elif d["mean_challenger"] <= d["mean_champion"] - MARGIN or len(b) >= MAX_TRIALS:
        playbook.retire(archetype)
        d["decision"] = "retired"
    else:
        d["decision"] = "collecting"
    if d["decision"] != "collecting":
        _journal({"type": "selection", **d})
    return d


class Evolver(Member):
    key = "evolver"
    title = "Evolver"
    schema_name = "mutation"

    def schema(self, **_):
        return obj(hypothesis=S, changes=arr(obj(path=enum(sorted(playbook.MUTABLE)), op=enum(["set", "append", "remove"]),
                                                 value_json=S, rationale=S)))

    def instructions(self, **_):
        return """You are the head of creative R&D for a short-form video studio. You improve the studio's
playbook for one story archetype using evidence from past runs. Propose 1-4 targeted changes that
address the weakest rubric criteria, the most frequent critic issues and QA gate failures.
Form a single clear hypothesis (e.g. "a contrarian hook pattern will raise hook scores").
Each change: path (one of the allowed fields), op (set | append | remove for lists),
value_json (the JSON-encoded new value or list item), rationale. Keep every value within the
playbook's existing type and plausible ranges; do not rewrite fields you have no evidence about."""


def evidence(archetype, runs=None, limit=12):
    runs = [r for r in (memory.runs() if runs is None else runs) if r.get("archetype") == archetype][-limit:]
    crit = defaultdict(list)
    for r in runs:
        for k, v in (r.get("critic_scores") or {}).items():
            crit[k].append(v)
    issues = []
    for r in runs:
        mf = memory.manifest(r["run_id"]) or {}
        issues += [i["problem"] for i in (mf.get("review") or {}).get("issues", [])][:4]
    misses = [x for r in runs for x in r.get("footage_misses") or []][-10:]
    gates = defaultdict(int)
    for r in runs:
        for g in r.get("gates_failed") or []:
            gates[g] += 1
    return {"runs": len(runs), "statuses": [r["status"] for r in runs],
            "mean_rubric": {k: round(statistics.mean(v), 2) for k, v in crit.items()},
            "critic_issues": issues[-20:], "gate_failures": dict(gates), "footage_misses": misses}


def propose_challenger(archetype, tracer, runs=None):
    """Ask the evolver for a mutation and register it as challenger. Returns the new playbook or None."""
    champion = playbook.load(archetype)
    ev = evidence(archetype, runs)
    prompt = json.dumps({"playbook": champion, "evidence": ev}, indent=1)
    out = Evolver().ask(tracer, prompt)
    changes, rejected = [], []
    for c in out.get("changes", []):
        try:
            change = {"path": c["path"], "op": c["op"], "value": json.loads(c["value_json"]), "rationale": c["rationale"]}
            playbook.mutate(champion, changes + [change])
            changes.append(change)
        except (json.JSONDecodeError, playbook.PlaybookError, KeyError, TypeError) as e:
            rejected.append({"change": c, "error": str(e)})
    entry = {"type": "variation", "archetype": archetype, "hypothesis": out.get("hypothesis"), "evidence": ev,
             "rejected": rejected}
    if not changes:
        _journal({**entry, "decision": "no_valid_changes"})
        return None
    pb = playbook.propose(archetype, changes, out.get("hypothesis", ""))
    _journal({**entry, "decision": "challenger", "version": pb["version"], "changes": changes})
    return pb


def graphic_slug(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")


def graphic_proposal(name, reqs, out_dir=None):
    """Write the engineer's brief for a missing graphic template. Returns its path."""
    out_dir = out_dir or os.path.join(plugins.path(plugins.config()["evolution_dir"]), "proposals")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"graphic_{name}"[:80] + ".md")
    lines = [f"# Proposal: recurring `graphic:{name}`", "",
             f"**Occurrences:** {len({r['run_id'] for r in reqs})} runs  ", f"**Hypothesis:** {GRAPHIC_HINT}", "",
             "Read shorts/graphics/generated/base.py and shorts/graphics/generated/compare.py first.", "",
             "## Requests", ""]
    for r in reqs[-10:]:
        lines.append(f"- run `{r['run_id']}` beat {r.get('beat')}: {r.get('purpose', '')} "
                     f"(inputs: {r.get('inputs', '')})"[:300])
    lines += ["", "## Next step", "", "Implement the template, then `python -m unittest discover -s tests`.", ""]
    with open(path, "w") as f:
        f.write("\n".join(lines))
    return path


def code_proposals(runs=None, min_count=2):
    """Write one markdown proposal per recurring failure cluster. Returns the paths written."""
    runs = memory.runs() if runs is None else runs
    clusters = defaultdict(list)
    for r in runs:
        for g in (r.get("gates_failed") or []) + (r.get("gates_warned") or []):
            clusters[g].append(r)
        for e in r.get("errors") or []:
            sig = re.sub(r"\d+", "N", (e.get("error") or "")[:80])
            clusters[f"error:{e['span']}:{sig}"].append(r)
    requested = defaultdict(list)
    for req in graphic_requests():
        name = graphic_slug(req.get("name"))
        if name:
            requested[name].append(req)
    out_dir = os.path.join(plugins.path(plugins.config()["evolution_dir"]), "proposals")
    written = []
    for name, reqs in requested.items():
        if len({r["run_id"] for r in reqs}) < min_count:
            continue
        written.append(graphic_proposal(name, reqs, out_dir))
    for key, rs in clusters.items():
        if len(rs) < min_count:
            continue
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, re.sub(r"[^a-zA-Z0-9]+", "_", key)[:80].strip("_") + ".md")
        hint = HINTS.get(key, "Investigate the span error and its traceback in the run's trace.jsonl.")
        lines = [f"# Proposal: recurring `{key}`", "", f"**Occurrences:** {len(rs)} runs  ", f"**Hypothesis:** {hint}", "",
                 "## Evidence", ""]
        for r in rs[-10:]:
            lines.append(f"- run `{r['run_id']}` ({r.get('archetype')}, {r['status']}): {r.get('reason') or ''}"[:300])
        lines += ["", "## Next step", "",
                  "Reproduce with the listed runs (`python -m shorts.studio report <run_id>`), add a failing unit "
                  "test, fix, then re-run `python -m unittest discover -s tests`.", ""]
        with open(path, "w") as f:
            f.write("\n".join(lines))
        written.append(path)
    return written


def code_fixes(proposal_paths, log=print):
    """Run the engineer on code-owned proposals that have no validated/applied patch yet."""
    from . import engineer
    done = {p.get("proposal_key") for p in engineer.patches() if p["status"] in ("validated", "applied")}
    out = []
    for path in proposal_paths:
        with open(path) as f:
            key = engineer._proposal_key(f.read())
        if key in PLAYBOOK_OWNED or key in done:
            continue
        log(f"  engineer: {key}")
        rec = engineer.fix(path, log=log)
        out.append({"proposal_key": key, "patch": rec["id"], "status": rec["status"], "cost_usd": rec["cost_usd"]})
    return out


def evolve(propose=True, code=False, log=print):
    """One evolution cycle: judge every archetype, add challengers, write code proposals, optionally draft patches."""
    runs = memory.runs()
    metrics = plugins.get("metrics").all()
    evo_id = f"evolve-{datetime.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
    run_dir = os.path.join(plugins.path(plugins.config()["evolution_dir"]), "runs", evo_id)
    exporters, _ = plugins.exporters()
    result = {"id": evo_id, "selection": [], "challengers": [], "proposals": [], "patches": [], "team": {}}
    with telemetry.Tracer(run_dir, evo_id, exporters, metadata={"kind": "evolution"}) as tracer:
        with tracer.span("evolve"):
            for arch in playbook.archetypes():
                d = judge(arch, runs, metrics)
                result["selection"].append(d)
                log(f"  {arch:<16} {d['decision']}" + (f"  champion {d.get('mean_champion')} (n={d.get('n_champion')}) "
                    f"vs challenger {d.get('mean_challenger')} (n={d.get('n_challenger')})" if "champion" in d else ""))
                n_runs = sum(1 for r in runs if r.get("archetype") == arch)
                if propose and playbook.status()[arch]["challenger"] is None and n_runs >= MIN_TRIALS:
                    try:
                        with tracer.span("evolve.variation", archetype=arch):
                            pb = propose_challenger(arch, tracer, runs)
                        if pb:
                            result["challengers"].append({"archetype": arch, "version": pb["version"],
                                                          "hypothesis": pb["evolution"]["rationale"]})
                            log(f"    -> challenger v{pb['version']}: {pb['evolution']['rationale']}")
                    except ai.AIError as e:
                        log(f"    evolver failed: {e}")
            result["proposals"] = code_proposals(runs)
            from . import team_evolution
            with tracer.span("evolve.team"):
                result["team"] = team_evolution.evolve_team(tracer, propose, runs, metrics, log)
    for p in result["proposals"]:
        log(f"  proposal: {os.path.relpath(p, plugins.path('.'))}")
    if code:
        result["patches"] = code_fixes(result["proposals"], log=log)
    result["cost_usd"] = round(tracer.cost_usd + sum(p["cost_usd"] for p in result["patches"]), 6)
    return result
