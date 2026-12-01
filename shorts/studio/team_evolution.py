"""Evolution of the team itself: each agent's craft, the producer's playbook, and the specialists.

Selection follows the playbook rules (evolve.py): a challenger needs MIN_TRIALS runs and must beat the
champion by MARGIN; it is retired when it trails by MARGIN or after MAX_TRIALS. A challenger that
regresses on the offline eval set (eval_set.py) is retired before it reaches real runs; with
`eval.required_for_promotion` it is also not promoted without a passing eval.

Variation is targeted:
  - Agent craft: the retrospective blames one agent per failure; an agent blamed for blocker/major
    failures in MIN_TRIALS runs gets a challenger craft written from that evidence - that agent only.
  - Producer playbook ("executive_producer@<archetype>"): the producer's tool sequences in autonomous
    runs and their fitness and cost become a strategy for that archetype.
"""
import json
import statistics
from collections import defaultdict

from .. import ai
from . import craft, eval_set, lessons, memory, plugins, specialists
from .evolve import MARGIN, MAX_TRIALS, MIN_TRIALS, _journal, run_fitness
from .team import Member, S, arr, obj

SERIOUS = ("blocker", "major")


class CraftEvolver(Member):
    key = "evolver"
    title = "Craft evolver"
    schema_name = "craft_mutation"

    def schema(self, **_):
        return obj(hypothesis=S, craft=arr(S))

    def instructions(self, **_):
        return ("You coach one member of a short-video newsroom. Its fixed contract (role, output format,\n"
                f"truth rules) is code you cannot change; you rewrite only its \"house craft\": up to {craft.MAX_RULES} short\n"
                "working rules appended to its instructions.\n"
                "You get the current craft, the failures this agent was blamed for in recent runs (by a post-mortem),\n"
                "its lessons from past runs with how runs that used them scored, and its scores.\n"
                "Form ONE hypothesis about what this agent keeps getting wrong, then return the complete new craft list:\n"
                "keep rules that still hold, rewrite the ones the evidence contradicts, add at most 3 new ones. Each rule\n"
                "is concrete and checkable (\"name the place and the day in the first sentence\"), one sentence, never a\n"
                "generic virtue, never a fact about one story, never a rule that would weaken sourcing or accuracy.")


class StrategyEvolver(CraftEvolver):
    schema_name = "producer_strategy"

    def instructions(self, **_):
        return (f"You write the executive producer's playbook for one story archetype: up to {craft.MAX_RULES}\n"
                "short strategy rules shown to the producer at the start of every run of that archetype.\n"
                "You get its past runs: the sequence of tools it called (in order, with the failures), the outcome, a\n"
                "0-10 fitness score and the cost. Find what separates the high-fitness runs from the low ones: which\n"
                "order, which loop-backs paid for themselves, which calls were waste, when it stopped too early or too\n"
                "late. Return ONE hypothesis and the complete rule list. Rules are concrete strategies (\"breaking news:\n"
                "research, fact_check, then write_treatment; one test_script -> revise_script loop usually pays\"), never\n"
                "a rule that skips a quality gate.")


def blamed(runs):
    """{agent: [{"run_id", "failure", "severity"}]} for blocker/major blame."""
    out = defaultdict(list)
    for r in runs:
        for b in r.get("blame") or []:
            if b.get("severity") in SERIOUS:
                out[b["agent"]].append({"run_id": r["run_id"], "failure": b.get("failure", ""),
                                        "severity": b["severity"], "archetype": r.get("archetype")})
    return out


def agent_evidence(agent, runs, metrics=None):
    weights = lessons.state()
    taught = [{"lesson": x["lesson"], "runs_shown": weights.get(x["id"], {}).get("n", 0),
               "mean_fitness_when_shown": weights.get(x["id"], {}).get("mean")} for x in lessons.active(agent)][-15:]
    fits = [f for f in (run_fitness(r, metrics) for r in runs) if f is not None]
    return {"agent": agent, "current_craft": craft.load(agent).get("craft", []),
            "blamed_for": blamed(runs).get(agent, [])[-15:], "lessons": taught,
            "mean_fitness_recent": round(statistics.mean(fits[-12:]), 3) if fits else None}


def strategy_evidence(archetype, runs, metrics=None):
    out = []
    for r in runs:
        if r.get("archetype") == archetype and r.get("producer_tools"):
            out.append({"run_id": r["run_id"], "tools": r["producer_tools"], "status": r["status"],
                        "fitness": run_fitness(r, metrics), "cost_usd": r.get("cost_usd"),
                        "cold_viewer_understood": r.get("cold_viewer_understood")})
    return {"archetype": archetype, "current": craft.load(f"executive_producer@{archetype}").get("craft", []),
            "runs": out[-15:]}


def _propose(key, member, evidence, tracer):
    out = member.ask(tracer, json.dumps(evidence, ensure_ascii=False, default=str))
    try:
        spec = craft.propose(key, out.get("craft", []), out.get("hypothesis", ""),
                             evidence={k: v for k, v in evidence.items() if k != "current_craft"})
    except craft.CraftError as e:
        _journal({"type": "craft_variation", "key": key, "decision": "invalid", "error": str(e)})
        return None
    _journal({"type": "craft_variation", "key": key, "decision": "challenger", "version": spec["version"],
              "hypothesis": out.get("hypothesis"), "craft": spec["craft"]})
    return spec


def propose_crafts(tracer, runs, metrics=None, log=print):
    """Challenger craft for each agent blamed in MIN_TRIALS runs, and producer strategies per archetype."""
    made, st = [], craft.status()
    for agent, items in blamed(runs).items():
        key = agent
        if len({i["run_id"] for i in items}) < MIN_TRIALS or (st.get(key) or {}).get("challenger"):
            continue
        with tracer.span("evolve.craft", key=key):
            spec = _propose(key, CraftEvolver(), agent_evidence(agent, runs, metrics), tracer)
        if not spec:
            continue
        made.append({"key": key, "version": spec["version"], "hypothesis": spec["evolution"]["rationale"]})
        log(f"  craft {key}: challenger v{spec['version']}: {spec['evolution']['rationale']}")
    by_arch = defaultdict(int)
    for r in runs:
        if r.get("producer_tools") and run_fitness(r, metrics) is not None:
            by_arch[r.get("archetype")] += 1
    for arch, n in by_arch.items():
        key = f"executive_producer@{arch}"
        if not arch or n < MIN_TRIALS or (st.get(key) or {}).get("challenger"):
            continue
        with tracer.span("evolve.producer_playbook", archetype=arch):
            spec = _propose(key, StrategyEvolver(), strategy_evidence(arch, runs, metrics), tracer)
        if not spec:
            continue
        made.append({"key": key, "version": spec["version"], "hypothesis": spec["evolution"]["rationale"]})
        log(f"  producer playbook {arch}: challenger v{spec['version']}: {spec['evolution']['rationale']}")
    return made


def craft_fitness(key, runs, metrics=None):
    """{version: [fitness]} for runs that used `key`."""
    out = defaultdict(list)
    for r in runs:
        used = (r.get("agent_versions") or {}).get(key)
        f = run_fitness(r, metrics) if used else None
        if f is None:
            continue
        out[used["version"]].append(f)
    return dict(out)


def judge_craft(key, runs, metrics=None):
    st = craft.status().get(key) or {}
    champ, chall = st.get("champion", 1), st.get("challenger")
    if not chall:
        return {"key": key, "decision": "no_challenger"}
    fit = craft_fitness(key, runs, metrics)
    a, b = fit.get(champ, []), fit.get(chall, [])
    d = {"key": key, "champion": champ, "challenger": chall, "n_champion": len(a), "n_challenger": len(b),
         "mean_champion": round(statistics.mean(a), 3) if a else None,
         "mean_challenger": round(statistics.mean(b), 3) if b else None}
    ev = eval_set.verdict(key, chall)
    d["eval"] = ev
    opts = plugins.config()["eval"]
    if ev and ev["regression"]:
        craft.retire(key)
        d["decision"] = "retired"
    elif len(b) < MIN_TRIALS or not a:
        d["decision"] = "collecting"
    elif d["mean_challenger"] >= d["mean_champion"] + MARGIN and (ev or not opts["required_for_promotion"]):
        craft.promote(key)
        d["decision"] = "promoted"
    elif d["mean_challenger"] <= d["mean_champion"] - MARGIN or len(b) >= MAX_TRIALS:
        craft.retire(key)
        d["decision"] = "retired"
    else:
        d["decision"] = "collecting"
    if d["decision"] in ("promoted", "retired"):
        _journal({"type": "craft_selection", **d})
    return d


def evolve_team(tracer, propose=True, runs=None, metrics=None, log=print):
    """One cycle over the team: judge craft challengers, lessons and specialists; propose new crafts."""
    runs = memory.runs() if runs is None else runs
    metrics = plugins.get("metrics").all() if metrics is None else metrics
    out = {"craft": [], "craft_challengers": [], "lessons": {}, "specialists": []}
    for key in craft.keys():
        d = judge_craft(key, runs, metrics)
        if d["decision"] != "no_challenger":
            out["craft"].append(d)
            log(f"  craft {key}: {d['decision']} (champion {d.get('mean_champion')} n={d.get('n_champion')} "
                f"vs challenger {d.get('mean_challenger')} n={d.get('n_challenger')})")
    out["lessons"] = lessons.judge(runs, metrics, log=log)
    out["specialists"] = specialists.judge(runs, metrics, log=log)
    if propose:
        try:
            out["craft_challengers"] = propose_crafts(tracer, runs, metrics, log)
        except ai.AIError as e:
            log(f"  craft evolver failed: {e}")
    out["evals"] = screen(out["craft_challengers"], log)
    return out


def screen(challengers, log=print):
    """Run each new evaluable challenger on `eval.on_propose` frozen cases right away (0 = off), so a
regression is retired before any real video uses it."""
    n, out = plugins.config()["eval"]["on_propose"], []
    for c in challengers:
        if not (n and eval_set.evaluable(c["key"]) and eval_set.cases(limit=1)):
            continue
        try:
            r = eval_set.run_eval(c["key"], c["version"], limit=n, log=log)
        except (ValueError, ai.AIError) as e:
            log(f"  eval {c['key']} v{c['version']}: skipped ({e})")
            continue
        out.append({k: r[k] for k in ("key", "challenger", "mean_champion", "mean_challenger", "regression",
                                      "cost_usd")})
        if r["regression"]:
            craft.retire(c["key"])
            _journal({"type": "craft_selection", "key": c["key"], "decision": "retired_by_eval", **out[-1]})
        log(f"  eval {c['key']} v{c['version']}: champion {r['mean_champion']} vs challenger {r['mean_challenger']}"
            + (" -> retired (regression)" if r["regression"] else ""))
    return out
