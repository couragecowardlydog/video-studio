"""CLI for the studio crew. Run `python -m shorts.studio -h`."""
import argparse
import json
import os
import sys

from ..core import load_env
from . import crew, economics, engineer, evolve, lean, memory, pages, playbook, plugins


def _cmd_run(a):
    try:
        m = crew.run(topic=a.topic, archetype=a.archetype, render=not a.no_render, region=a.region, seed=a.seed,
                     mode=a.mode, page=a.page, stop_after=a.stop_after)
    except (pages.PageError, ValueError) as e:
        print(e)
        return 1
    return 0 if m["status"] in ("delivered", "planned", "paused") else 1


def _cmd_report(a):
    path = os.path.join(memory.run_dir(a.run_id), "report.md")
    if not os.path.exists(path):
        print(f"No report for {a.run_id}")
        return 1
    with open(path) as f:
        print(f.read())
    return 0


def _cmd_runs(a):
    for r in memory.folders(a.limit, a.page):
        cost = f"${r['cost_usd']:.3f}" if r["cost_usd"] is not None else "-"
        video = os.path.relpath(r["video"], plugins.path(".")) if r["video"] else "-"
        print(f"{r['run_id']:<28} {r['status']:<17} {cost:>7}  {(r['title'] or '-')[:44]:<44}  {video}")
    return 0


def _cmd_stats(a):
    runs = [r for r in memory.runs() if r.get("page") == a.page] if a.page else None
    print(json.dumps(economics.summary(runs), indent=2))
    return 0


def _page_fields(a):
    """The page fields the command line supplied (only those, so `pages edit` changes just them)."""
    out = {k: v for k, v in {"name": a.name, "region": a.region, "beat": a.beat, "hashtag": a.hashtag}.items()
           if v is not None}
    if a.query is not None:
        out["queries"] = a.query
    if a.archetype is not None:
        out["archetypes"] = a.archetype
    if a.trends is not None:
        out["include_trends"] = a.trends == "on"
    host = {k: v for k, v in {"name": a.host, "role": a.host_role, "voice_persona": a.voice,
                              "character": a.host_character}.items() if v is not None}
    if host:
        out["host"] = host
    if a.mode:
        out["publish"] = {"mode": a.mode}
    return out


def _cmd_serve(a):
    from . import console
    console.serve(a.port)
    return 0


def _cmd_pages(a):
    try:
        if a.action == "list":
            for p in pages.all_pages():
                ready = "ready to post" if pages.credentials(p) else f"no credentials ({p['publish']['token_env']})"
                print(f"{p['slug']:<20} {p['name']:<24} {p['region'] or '-':<3} "
                      f"{', '.join(p['archetypes']) or 'all archetypes':<28} {ready}")
            return 0
        if not a.slug:
            print("page slug required")
            return 2
        if a.action == "show":
            print(json.dumps(pages.load(a.slug), indent=2, ensure_ascii=False))
        elif a.action == "rm":
            pages.remove(a.slug)
            print(f"{a.slug}: removed (its runs stay in runs/)")
        else:
            fields = _page_fields(a)
            if a.action == "add":
                p = pages.save(a.slug, fields, create=True)
            else:
                old = pages.load(a.slug)
                old.pop("slug")
                for k in ("host", "publish"):
                    fields[k] = {**old[k], **fields[k]} if k in fields else old[k]
                p = pages.save(a.slug, {**old, **fields})
            print(f"{a.slug}: saved; credentials expected in .env as "
                  f"{p['publish']['page_id_env']} / {p['publish']['token_env']}")
        return 0
    except pages.PageError as e:
        print(e)
        return 1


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


def _cmd_autopost(a):
    from . import autopost, editions
    if a.edition and a.edition not in editions.slugs():
        print(f"no edition '{a.edition}'; editions: {', '.join(editions.slugs())}")
        return 2
    out = autopost.tick(per_day=a.per_day, page=a.page or None, publish=not a.no_publish, editions=a.editions,
                        edition=a.edition or None)
    print(json.dumps(out, default=str))
    return 0 if out["action"] == "idle" or out.get("status") == "delivered" else 1


def _cmd_check(a):
    from . import connections
    results = connections.check(publish=not a.no_publish)
    for r in results:
        mark = "ok  " if r["ok"] else ("FAIL" if r["required"] else "warn")
        print(f"{mark}  {r['name']:<10} {r['detail']}")
    ok = connections.ready(results)
    print("ready" if ok else "NOT READY: fix the FAIL lines before a run spends anything")
    return 0 if ok else 1


def _cmd_insights(a):
    from . import audience, insights
    if a.action == "sync":
        out = insights.sync()
        reviews = audience.review_matured(out["matured"])
        print(f"{out['snapshots']} snapshot(s), {len(reviews)} review(s), {len(out['errors'])} error(s)")
        return 1 if out["errors"] and not out["snapshots"] else 0
    if not a.run_id:
        print("give the run id of a published run")
        return 2
    if a.action == "review":
        try:
            r = audience.review_traced(a.run_id, force=a.force)
        except ValueError as e:
            print(e)
            return 1
        print(r["summary"])
        for x in r["lessons"]:
            print(f"  + {x['agent']} [{x['scope']}]: {x['lesson']}")
        return 0
    snap = insights.refresh(a.run_id) if a.action == "refresh" else insights.latest(a.run_id)
    if not snap:
        print(f"no insights yet for {a.run_id}: run `insights refresh {a.run_id}`")
        return 1
    p = snap["metrics"]
    hold = f"{100 * p['hook_hold']:.0f}%" if p["hook_hold"] is not None else "-"
    print(f"{a.run_id} [{snap['label']}{', cached' if snap.get('cached') else ''}] age {snap['age_h']} h  "
          f"{p['plays']} plays  {p['avg_view_pct']}% watched  hook hold {hold}  "
          f"{'mature' if snap['mature'] else 'not mature yet (no learning weight)'}")
    return 0


def _cmd_agents(_):
    from . import craft, lessons, specialists
    st = lessons.state()
    for key, v in craft.status().items():
        n = len(craft.load(key).get("craft", []))
        print(f"{key:<36} champion v{v['champion']} ({n} rules)  challenger "
              f"{'v' + str(v['challenger']) if v['challenger'] else '-'}")
    active = lessons.active()
    print(f"\nlessons: {len(active)} active, {sum(1 for x in active if st.get(x['id'], {}).get('n'))} with evidence")
    for s in specialists.all_specs():
        print(f"specialist {s['slug']:<28} {s['status']:<8} {', '.join(s['archetypes']) or 'all'}")
    return 0


def _cmd_lessons(a):
    from . import lessons
    if a.action == "retire":
        if not a.lesson_id or not a.reason:
            print("lessons retire needs LESSON_ID and --reason")
            return 2
        lessons.retire(a.lesson_id, a.reason)
        print(f"retired {a.lesson_id}")
        return 0
    st = lessons.state()
    for x in lessons.active(a.agent):
        w = st.get(x["id"], {}).get("weight")
        print(f"{x['id']}  {x['agent']:<20} {'' if w is None else f'w={w:+.2f} '}{x['lesson']}")
    return 0


def _cmd_skills(_):
    from . import skills
    print(skills.brief())
    use = skills.usage(memory.runs())
    if use:
        print("\nused in runs: " + ", ".join(f"{k} x{v['runs']} (fitness {v['mean_fitness']})" for k, v in use.items()))
    return 0


def _cmd_eval(a):
    from . import eval_set
    try:
        r = eval_set.run_eval(a.key, a.version, a.cases)
    except ValueError as e:
        print(e)
        return 1
    print(f"{a.key}: champion v{r['champion']} {r['mean_champion']} vs challenger v{r['challenger']} "
          f"{r['mean_challenger']} on {r['cases']} cases (${r['cost_usd']:.4f})"
          + ("  REGRESSION" if r["regression"] else ""))
    return 0


def _cmd_adopt(a):
    from . import adopt
    try:
        if a.action == "list":
            for (eco, name), e in adopt.adopted().items():
                print(f"{eco}:{name}=={e['version']}  {e['license']}  {e.get('why', '')}")
            return 0
        if a.action == "check":
            meta = adopt.lookup(a.ecosystem, a.name)
            print(json.dumps({**meta, "problems": adopt.vet(meta)}, indent=1))
            return 0
        if a.action == "rollback":
            adopt.rollback(a.ecosystem, a.name, a.why or "")
            return 0
        e = adopt.adopt(a.ecosystem, a.name, why=a.why or "", module=a.module)
        print(f"{e['status']}: " + "; ".join(e.get("problems", [])))
        return 0 if e["status"] in ("adopted", "available") else 1
    except adopt.AdoptionError as e:
        print(e)
        return 1


def _cmd_resume(a):
    try:
        m = crew.resume(a.run_id, approve=a.cmd == "approve", reject=getattr(a, "note", None) if a.cmd == "reject" else None,
                        acknowledge=getattr(a, "cont", False), stop_after=getattr(a, "stop_after", None))
    except ValueError as e:
        print(e)
        return 1
    return 0 if m["status"] in ("delivered", "planned", "awaiting_approval", "paused") else 1


def _cmd_lab(a):
    from . import lab
    if a.action == "history":
        lab.import_runs()
        for e in lab.history():
            print(f"{e['at']}  {e['name']:<36} {e.get('status') or '-':<12} ${e.get('cost_usd', 0):.3f}  "
                  f"{e.get('failure') or ''}  {(e.get('reason') or '')[:90]}")
        return 0
    if a.action == "backlog":
        for e in lab.backlog():
            why = lab.blocked(e["name"])
            print(f"{e['name']:<40} asked by {e['runs']} run(s)" + (f"  [blocked: {why}]" if why else ""))
        return 0
    if a.action == "review":
        for r in lab.review(a.limit):
            print(f"{r['run_id']}: {r['lessons']} lesson(s), ${r['cost_usd']:.4f}")
        return 0
    for e in lab.build(a.limit, retry=a.retry):
        print(f"{e['name']:<40} {e.get('status'):<12} {(e.get('reason') or '')[:100]}")
    return 0


def _cmd_publish(a):
    try:
        r = crew.publish_run(a.run_id, draft=True if a.draft else None, force=a.force, dry_run=a.dry_run)
    except ValueError as e:
        print(e)
        return 1
    if r["status"] == "dry_run":
        print(f"TITLE: {r['title']}\nPLACE: {r['place_name'] or '-'} ({r['place'] or 'no place id configured'})\n\n"
              f"{r['description']}")
        return 0
    print(f"{r['status']}: {r.get('url') or r.get('detail') or ''}" + (f"  ({r['detail']})" if r.get("url") and r.get("detail") else ""))
    return 0 if r["status"] in ("published", "draft") else 1


def _cmd_lean_report(a):
    from . import lean
    m = memory.manifest(a.run_id)
    if not m or not m.get("lean"):
        print(f"No lean record for {a.run_id}")
        return 1
    print(f"{'step':<10}{'owner':<30}{'standard':>9}{'actual':>9}{'x':>6}{'runs':>5}")
    for r in lean.report(m):
        print(f"{r['step']:<10}{r['owner']:<30}{r['standard_usd']:>9.3f}{r['actual_usd']:>9.3f}"
              f"{'' if r['ratio'] is None else r['ratio']:>6}{r['runs']:>5}")
    print(f"\ntotal ${m['cost_usd']:.3f}  ({m.get('model_requests', 0)} model requests)  "
          f"andon: {[x['step'] for x in m['lean']['andon']] or 'none'}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m shorts.studio", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="one crew run: trend -> video")
    r.add_argument("--topic", help="skip trend discovery and cover this topic")
    r.add_argument("--archetype", choices=playbook.archetypes(), help="force a storytelling archetype")
    r.add_argument("--no-render", action="store_true", help="stop after the story JSON (no TTS/render spend)")
    r.add_argument("--region")
    r.add_argument("--page", help="run for this page (python -m shorts.studio pages list): its channel, host, beat, "
                                  "region and credentials")
    r.add_argument("--seed", type=int)
    r.add_argument("--mode", choices=["scripted", "autonomous", "lean"],
                   help="scripted: fixed stage order; autonomous: an executive producer agent runs the newsroom; "
                        "lean: the standard-work line (one pass per step, script approval, no mid-video building) "
                        "(default: the `orchestration` config)")
    stop = dict(choices=lean.SLICE_POINTS, help="lean: pause after this step so another process (a CI job) resumes "
                                                "the run from its board")
    r.add_argument("--stop-after", **stop)
    r.set_defaults(fn=_cmd_run)
    ap = sub.add_parser("approve", help="approve a lean run's script: record the voice, cut, render and QA it")
    ap.add_argument("run_id")
    ap.set_defaults(fn=_cmd_resume)
    rj = sub.add_parser("reject", help="send a lean run's script back with a note; it comes back for approval again")
    rj.add_argument("run_id")
    rj.add_argument("--note", required=True, help="what the rewrite must change")
    rj.set_defaults(fn=_cmd_resume)
    rm = sub.add_parser("resume", help="carry a lean run on after a failure or a cost andon (finished steps are kept)")
    rm.add_argument("run_id")
    rm.add_argument("--continue", dest="cont", action="store_true", help="acknowledge a cost andon")
    rm.add_argument("--stop-after", **stop)
    rm.set_defaults(fn=_cmd_resume)
    pb = sub.add_parser("publish", help="post a delivered run's video (title, description, hashtags, place) or preview it")
    pb.add_argument("run_id")
    pb.add_argument("--dry-run", action="store_true", help="write the post and print it; post nothing")
    pb.add_argument("--draft", action="store_true", help="leave it in the Page's drafts instead of publishing")
    pb.add_argument("--force", action="store_true", help="post again even though this run was already posted")
    pb.set_defaults(fn=_cmd_publish)
    lr = sub.add_parser("lean-report", help="a lean run's standard vs actual cost per step")
    lr.add_argument("run_id")
    lr.set_defaults(fn=_cmd_lean_report)
    lb = sub.add_parser("lab", help="the lab (separate from production): build queued graphics, batch-review runs")
    lb.add_argument("action", choices=["build", "review", "backlog", "history"])
    lb.add_argument("--limit", type=int, help="build: templates to try; review: recent runs to look at")
    lb.add_argument("--retry", action="store_true", help="build: try templates that already failed repeatedly")
    lb.set_defaults(fn=_cmd_lab)
    sub.add_parser("report", help="print a run report").add_argument("run_id")
    sub.choices["report"].set_defaults(fn=_cmd_report)
    rs = sub.add_parser("runs", help="list run folders (runs/<run_id>/), newest first")
    rs.add_argument("--limit", type=int)
    rs.add_argument("--page", help="only this page's runs")
    rs.set_defaults(fn=_cmd_runs)
    st = sub.add_parser("stats", help="unit economics across runs")
    st.add_argument("--page", help="only this page's runs")
    st.set_defaults(fn=_cmd_stats)
    sv = sub.add_parser("serve", help="the console: manage pages, start runs, review videos in a browser")
    sv.add_argument("--port", type=int, default=8765)
    sv.set_defaults(fn=_cmd_serve)
    pg = sub.add_parser("pages", help="channels run by this studio: list | show | add | edit | rm")
    pg.add_argument("action", choices=["list", "show", "add", "edit", "rm"])
    pg.add_argument("slug", nargs="?", help="short id: lowercase letters, digits, dashes")
    pg.add_argument("--name", help="the channel's name, as the host says it")
    pg.add_argument("--region", help="trend region, e.g. GB")
    pg.add_argument("--beat", help="what the channel covers; the showrunner picks only stories that fit")
    pg.add_argument("--query", action="append", help="news search that feeds the scout (repeat; replaces the list)")
    pg.add_argument("--trends", choices=["on", "off"], help="also scout the regional trending list")
    pg.add_argument("--archetype", action="append", choices=playbook.archetypes(),
                    help="storytelling playbook the page may use (repeat; default: all)")
    pg.add_argument("--host", help="the page's host name (one host presents every video)")
    pg.add_argument("--host-role")
    pg.add_argument("--host-character")
    pg.add_argument("--voice", choices=pages.PERSONAS, help="the host's voice persona")
    pg.add_argument("--hashtag", help="the channel hashtag always added to posts")
    pg.add_argument("--mode", choices=["PUBLISHED", "DRAFT"], help="post straight away or leave drafts for review")
    pg.set_defaults(fn=_cmd_pages)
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
    sub.add_parser("agents", help="agent craft versions, lessons and specialists").set_defaults(fn=_cmd_agents)
    ls = sub.add_parser("lessons", help="active lessons per agent, or retire one by hand")
    ls.add_argument("action", choices=["list", "retire"])
    ls.add_argument("lesson_id", nargs="?")
    ls.add_argument("--agent", help="only this agent's lessons (list)")
    ls.add_argument("--reason", help="why the lesson is retired (retire)")
    ls.set_defaults(fn=_cmd_lessons)
    sub.add_parser("skills", help="the capability library and how often runs use it").set_defaults(fn=_cmd_skills)
    ev = sub.add_parser("eval", help="champion vs challenger craft on the frozen eval cases")
    ev.add_argument("--key", required=True, help="agent craft key, e.g. writer or writer@breaking_news")
    ev.add_argument("--version", type=int, help="version to test (default: the current challenger)")
    ev.add_argument("--cases", type=int, help="how many cases (default: eval.max_cases)")
    ev.set_defaults(fn=_cmd_eval)
    ad = sub.add_parser("adopt", help="vet + sandbox-test + install an open-source package (or list/check/rollback)")
    ad.add_argument("action", choices=["install", "check", "list", "rollback"])
    ad.add_argument("ecosystem", nargs="?", choices=["pypi", "npm"])
    ad.add_argument("name", nargs="?")
    ad.add_argument("--why")
    ad.add_argument("--module", help="import name when it differs from the package name")
    ad.set_defaults(fn=_cmd_adopt)
    mt = sub.add_parser("metrics", help="record audience metrics for a delivered run")
    mt.add_argument("run_id")
    mt.add_argument("--views", type=int)
    mt.add_argument("--avg-view-pct", type=float, help="average percentage viewed, 0-100")
    mt.add_argument("--likes", type=int)
    mt.add_argument("--comments", type=int)
    mt.add_argument("--shares", type=int)
    mt.add_argument("--platform")
    mt.set_defaults(fn=_cmd_metrics)
    ins = sub.add_parser("insights", help="read published posts' audience analytics back from the platform")
    ins.add_argument("action", choices=["sync", "refresh", "show", "review"])
    ins.add_argument("run_id", nargs="?", help="refresh/show/review: the published run")
    ins.add_argument("--force", action="store_true", help="review: even if not mature, or already reviewed")
    ins.set_defaults(fn=_cmd_insights)
    ap = sub.add_parser("autopost", help="one scheduled pass (CI): learn from posted reels, then make + post "
                                         "one reel if the day's pace, budget and Facebook's cap allow")
    ap.add_argument("--per-day", type=int, default=6, help="reels per day, spread evenly (Facebook caps 30/24 h)")
    ap.add_argument("--page", help="the page to post for (default: the default credentials)")
    ap.add_argument("--no-publish", action="store_true", help="make the reel but post nothing")
    ap.add_argument("--editions", action="store_true",
                    help="also make the daily US editions at their times (morning briefing, weather, evening "
                         "briefing; editions.py), keeping room for them under Facebook's cap")
    ap.add_argument("--edition", help="make this edition now, whatever the time (a manual run): us-morning, "
                                      "us-weather or us-evening")
    ap.set_defaults(fn=_cmd_autopost)
    ck = sub.add_parser("check", help="test every integration's key with one free call (and ffmpeg, fonts) "
                                      "before a run spends anything")
    ck.add_argument("--no-publish", action="store_true", help="Facebook is not needed (nothing will be posted)")
    ck.set_defaults(fn=_cmd_check)
    a = p.parse_args(argv)
    load_env()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
