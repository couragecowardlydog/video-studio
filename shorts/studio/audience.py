"""What each page's audience did, as plain data: the layer the agent tools, the analyst and the dashboard read.

Everything here is computed by code from the snapshot store (insights.py), the metrics store and the run folders;
nothing calls the platform except `insights.refresh`. A page scope of "" means the page the current run works
for, "*" every page. The AI part is the analyst (team/analyst.py): `review` hands it one mature post's evidence,
stores its lessons scoped to that page, and keeps its plain-language audience brief for the next runs.
"""
import datetime
import json
import os
import statistics

from . import insights, leaks, memory, pages, plugins

FPS = 30
ALL = "*"


def _scope(page):
    return ALL if page == ALL else (page or pages.current())


def _in(post_page, scope):
    return scope == ALL or (post_page or None) == (scope or None)


def _read(path):
    try:
        return plugins.read_json(path)
    except (OSError, ValueError):
        return None


def _beats(run_id):
    d = memory.run_dir(run_id)
    timeline = _read(os.path.join(d, "build", "timeline.json"))
    story = _read(os.path.join(d, "story.json")) or {}
    if isinstance(timeline, dict):
        timeline = timeline.get("beats")
    return leaks.beats(timeline or [], story.get("beats") or [], FPS) if timeline else []


def _median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 4) if values else None


def posts(page=""):
    """Published posts in scope, newest first, with their latest numbers (None until first read)."""
    scope, metrics = _scope(page), plugins.get("metrics").all()
    runs = {r["run_id"]: r for r in memory.runs()}
    out = []
    for post in reversed(insights.published()):
        if not _in(post["page"], scope):
            continue
        m, r = memory.manifest(post["run_id"]) or {}, runs.get(post["run_id"], {})
        snap = insights.latest(post["run_id"]) or {}
        p, rec = snap.get("metrics") or {}, metrics.get(post["run_id"]) or {}
        beats = (m.get("script") or {}).get("beats") or []
        pub = m.get("publish") or {}
        out.append({"run_id": post["run_id"], "page": post["page"], "title": pub.get("title") or "",
                    "topic": r.get("topic") or (m.get("brief") or {}).get("topic"),
                    "archetype": r.get("archetype") or (m.get("brief") or {}).get("archetype"),
                    "host": r.get("host"), "posted_at": post["posted_at"].isoformat(timespec="minutes"),
                    "duration_s": round(post["duration_s"], 1), "hook": (beats[0].get("vo") if beats else "") or "",
                    "hashtags": pub.get("hashtags") or [], "plays": p.get("plays"),
                    "avg_view_pct": p.get("avg_view_pct"), "hook_hold": p.get("hook_hold"),
                    "score": snap.get("score"), "mature": bool(snap.get("mature")),
                    "lift": rec.get("lift") if rec.get("mature") else None,
                    "read": snap.get("label"), "age_h": snap.get("age_h")})
    return out


def top_leaks(run_id, k=3):
    snap = insights.latest(run_id)
    if not snap:
        return {"run_id": run_id, "error": "no insights read yet for this post"}
    p, rows = snap["metrics"], _beats(run_id)
    if len(p.get("retention") or []) < 2 or not rows:
        return {"run_id": run_id, "error": "no retention curve or timeline for this post"}
    attributed = leaks.attribute(p["retention"], p["retention_step"], rows)
    return {"run_id": run_id, "mature": snap["mature"], "plays": p["plays"], "hook_hold": p["hook_hold"],
            "avg_view_pct": p["avg_view_pct"],
            "axis": {"basis": p["retention_basis"], "calibration_error": p["retention_error"]},
            "leaks": [{"beat": r["i"], "kind": r["kind"], "from_s": round(r["start"], 1), "to_s": round(r["end"], 1),
                       "viewers_lost_pct": round(100 * r["lost"], 1), "narration": r["vo"][:300]}
                      for r in leaks.top(attributed, k)]}


def stats(page=""):
    """Code-computed audience summary for a page: medians and which formats lift it."""
    rows = posts(page)
    mature = [r for r in rows if r["mature"]]
    groups = {}
    for key in ("archetype", "host"):
        by = {}
        for r in mature:
            if r["lift"] is not None:
                by.setdefault(r[key] or "-", []).append(r["lift"])
        groups[key] = sorted(({"value": v, "posts": len(ls), "median_lift": _median(ls)} for v, ls in by.items()),
                             key=lambda g: -(g["median_lift"] or 0))
    return {"page": _scope(page), "posts": len(rows), "mature": len(mature),
            "median_avg_view_pct": _median([r["avg_view_pct"] for r in mature]),
            "median_hook_hold": _median([r["hook_hold"] for r in mature]), "by": groups}


def _brief_path(page):
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "audience", f"{page or '_default'}.json")


def brief(page=""):
    """The page's audience brief: the analyst's last plain-language summary plus fresh code stats."""
    scope = _scope(page)
    saved = _read(_brief_path(scope)) or {}
    return {"summary": saved.get("summary", ""), "updated": saved.get("at"), "stats": stats(scope)}


def brief_section(page=""):
    """The brief as an instruction section for the showrunner and writer ("" when there is nothing yet)."""
    b = brief(page)
    s = b["stats"]
    if not b["summary"] and not s["mature"]:
        return ""
    lines = [f"\n\nThis page's audience (from {s['mature']} mature post(s); evidence, not orders):"]
    if b["summary"]:
        lines.append(b["summary"])
    if s["median_avg_view_pct"] is not None:
        hold = f"{100 * s['median_hook_hold']:.0f}%" if s["median_hook_hold"] is not None else "-"
        lines.append(f"Median watched {s['median_avg_view_pct']}%, still there at 3 s {hold}.")
    return "\n".join(lines)


def evidence(run_id):
    """Everything the analyst needs about one post, built by code (it can dig further with its tools)."""
    m = memory.manifest(run_id) or {}
    post = next((p for p in posts(ALL) if p["run_id"] == run_id), None)
    if not post:
        raise KeyError(f"{run_id} is not a published post")
    page_rows = [p for p in posts(post["page"] or "") if p["run_id"] != run_id and p["mature"]]
    beats = _beats(run_id)
    return {"post": post, "leaks": top_leaks(run_id, 4),
            "script": [{"beat": b["i"], "kind": b["kind"], "from_s": round(b["start"], 1), "to_s": round(b["end"], 1),
                        "narration": b["vo"][:400]} for b in beats],
            "brief": {k: (m.get("brief") or {}).get(k) for k in ("topic", "archetype", "angle", "audience_value")},
            "page_median": {"avg_view_pct": _median([p["avg_view_pct"] for p in page_rows]),
                            "hook_hold": _median([p["hook_hold"] for p in page_rows]), "posts": len(page_rows)},
            "brief_so_far": brief(post["page"] or "")["summary"]}


def _reviews_path():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "audience", "reviews.jsonl")


def reviewed():
    if not os.path.exists(_reviews_path()):
        return {}
    with open(_reviews_path()) as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return {r["run_id"]: r for r in rows}


def review(run_id, tracer, force=False):
    """The analyst's post-mortem of one mature post: page-scoped lessons plus an updated audience brief."""
    from . import lessons
    from .team.analyst import Analyst
    done = reviewed()
    if run_id in done and not force:
        return done[run_id]
    ev = evidence(run_id)
    if not ev["post"]["mature"] and not force:
        raise ValueError(f"{run_id} is not mature yet: its numbers carry no learning weight")
    page = ev["post"]["page"]
    with pages.activate(page), insights.live_budget(plugins.config()["insights"]["live_per_review"]):
        out = Analyst().ask(tracer, json.dumps(ev, ensure_ascii=False, default=str), attempts=1)
    added = lessons.add([{**x, "source": "analyst"} for x in out["lessons"]], run_id, ev["post"]["archetype"], ev["post"]["topic"], page=page)
    at = datetime.datetime.now().isoformat(timespec="seconds")
    os.makedirs(os.path.dirname(_brief_path(page)), exist_ok=True)
    if out.get("audience_brief"):
        with open(_brief_path(page or ""), "w") as f:
            json.dump({"summary": out["audience_brief"][:1200], "at": at, "from": run_id}, f, indent=1)
    record = {"run_id": run_id, "page": page, "at": at, "summary": out["summary"], "diagnosis": out["diagnosis"],
              "lessons": [{k: x[k] for k in ("id", "agent", "lesson", "scope")} for x in added]}
    with open(_reviews_path(), "a") as f:
        f.write(json.dumps(record) + "\n")
    return record


def review_traced(run_id, force=False):
    """review() under its own trace (evolution/audience/traces/<run_id>), so its model cost is metered."""
    from .. import telemetry
    exporters, _ = plugins.exporters()
    trace_dir = os.path.join(os.path.dirname(_reviews_path()), "traces", run_id)
    with telemetry.Tracer(trace_dir, f"review-{run_id}", exporters, metadata={"kind": "audience_review"}) as tracer:
        return review(run_id, tracer, force)


def review_matured(run_ids, log=print):
    """The analyst reviews posts that just matured (insights.review on); one failure never stops the rest."""
    if not plugins.config()["insights"]["review"]:
        return []
    out = []
    for run_id in run_ids:
        try:
            out.append(review_traced(run_id))
        except Exception as e:  # noqa: BLE001 - a review is best-effort; the numbers are already stored
            log(f"  review {run_id}: {str(e)[:200]}")
    return out
