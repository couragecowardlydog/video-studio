"""CLI for the studio crew. Run `python -m shorts.studio -h`."""
import argparse
import json
import os
import sys

from ..core import load_env
from . import crew, economics, engineer, evolve, memory, playbook, plugins


def _cmd_run(a):
    m = crew.run(topic=a.topic, archetype=a.archetype, render=not a.no_render, region=a.region, seed=a.seed)
    return 0 if m["status"] in ("delivered", "planned") else 1


def _cmd_report(a):
    path = os.path.join(memory.run_dir(a.run_id), "report.md")
    if not os.path.exists(path):
        print(f"No report for {a.run_id}")
        return 1
    with open(path) as f:
        print(f.read())
    return 0


def _cmd_runs(a):
    for r in memory.folders(a.limit):
        cost = f"${r['cost_usd']:.3f}" if r["cost_usd"] is not None else "-"
        video = os.path.relpath(r["video"], plugins.path(".")) if r["video"] else "-"
        print(f"{r['run_id']:<28} {r['status']:<17} {cost:>7}  {(r['title'] or '-')[:44]:<44}  {video}")
    return 0


def _cmd_stats(_):
    print(json.dumps(economics.summary(), indent=2))
    return 0


def _cmd_evolve(a):
    r = evolve.evolve(propose=not a.no_propose, code=a.code)
    print(f"evolution cost ${r['cost_usd']:.4f}")
    return 0


def _cmd_fix(a):
    rec = engineer.fix(a.proposal)
    print(f"{rec['id']}: {rec['status']} (${rec['cost_usd']:.4f}) -> "
          f"{os.path.relpath(os.path.join(engineer._patches_dir(), rec['id'], 'README.md'), plugins.path('.'))}")
    return 0 if rec["status"] == "validated" else 1


def _cmd_patch(a):
    try:
        if a.action == "list":
            for rec in engineer.patches():
                print(f"{rec['id']}  {rec['status']:<11} {rec.get('proposal_key') or '-':<28} {rec.get('summary') or ''}"[:160])
            return 0
        if not a.patch_id:
            print("patch id required")
            return 2
        if a.action == "show":
            with open(os.path.join(engineer._patches_dir(), a.patch_id, "README.md")) as f:
                print(f.read())
            return 0
        if a.action == "apply":
            return 0 if engineer.apply(a.patch_id)["status"] == "applied" else 1
        engineer.reject(a.patch_id, a.reason or "")
        print(f"{a.patch_id}: rejected")
        return 0
    except (engineer.PatchError, FileNotFoundError) as e:
        print(e)
        return 1


def _cmd_playbooks(_):
    for arch, st in playbook.status().items():
        fit = evolve.fitness(arch)
        show = lambda v: f"v{v} (n={len(fit.get(v, []))})" if v else "-"
        print(f"{arch:<16} champion {show(st['champion']):<12} challenger {show(st['challenger'])}")
    return 0


def _cmd_metrics(a):
    data = {k: v for k, v in {"views": a.views, "avg_view_pct": a.avg_view_pct, "likes": a.likes,
                              "comments": a.comments, "shares": a.shares, "platform": a.platform}.items()
            if v is not None}
    plugins.get("metrics").record(a.run_id, data)
    print(f"recorded {data} for {a.run_id}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m shorts.studio", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="one crew run: trend -> video")
    r.add_argument("--topic", help="skip trend discovery and cover this topic")
    r.add_argument("--archetype", choices=playbook.archetypes(), help="force a storytelling archetype")
    r.add_argument("--no-render", action="store_true", help="stop after the story JSON (no TTS/render spend)")
    r.add_argument("--region")
    r.add_argument("--seed", type=int)
    r.set_defaults(fn=_cmd_run)
    sub.add_parser("report", help="print a run report").add_argument("run_id")
    sub.choices["report"].set_defaults(fn=_cmd_report)
    rs = sub.add_parser("runs", help="list run folders (runs/<run_id>/), newest first")
    rs.add_argument("--limit", type=int)
    rs.set_defaults(fn=_cmd_runs)
    sub.add_parser("stats", help="unit economics across runs").set_defaults(fn=_cmd_stats)
    e = sub.add_parser("evolve", help="judge challengers, propose new ones, write code proposals")
    e.add_argument("--no-propose", action="store_true", help="selection + code proposals only (no LLM spend)")
    e.add_argument("--code", action="store_true", help="also let the engineer draft test-proven patches for proposals")
    e.set_defaults(fn=_cmd_evolve)
    fx = sub.add_parser("fix", help="engineer agent: proposal -> sandbox-validated patch + regression test")
    fx.add_argument("proposal", help="path to an evolution/proposals/*.md file")
    fx.set_defaults(fn=_cmd_fix)
    pt = sub.add_parser("patch", help="review engineer patches: list | show | apply | reject")
    pt.add_argument("action", choices=["list", "show", "apply", "reject"])
    pt.add_argument("patch_id", nargs="?")
    pt.add_argument("--reason")
    pt.set_defaults(fn=_cmd_patch)
    sub.add_parser("playbooks", help="champion/challenger status").set_defaults(fn=_cmd_playbooks)
    mt = sub.add_parser("metrics", help="record audience metrics for a delivered run")
    mt.add_argument("run_id")
    mt.add_argument("--views", type=int)
    mt.add_argument("--avg-view-pct", type=float, help="average percentage viewed, 0-100")
    mt.add_argument("--likes", type=int)
    mt.add_argument("--comments", type=int)
    mt.add_argument("--shares", type=int)
    mt.add_argument("--platform")
    mt.set_defaults(fn=_cmd_metrics)
    a = p.parse_args(argv)
    load_env()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
