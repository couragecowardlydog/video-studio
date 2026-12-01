"""Audience insights: read every published post back from the platform and keep what it said, over time.

Each post is read at the ages in config insights.snapshots (24h, 72h, 7d); every read is an immutable line in
the snapshot store, so a later read never rewrites history. Once a post is mature (performance.py) its numbers
go into the metrics store with its lift over the page's own baseline; that is what fitness, lesson judging and
craft promotion learn from. `refresh` is the on-demand read (the dashboard or an agent tool), rate-limited.
Credentials stay in the adapter: a snapshot holds numbers only.
"""
import contextlib
import contextvars
import datetime
import json
import os

from . import memory, pages, performance, plugins


def _cfg():
    return plugins.config()["insights"]


def _path():
    store = _cfg().get("store")
    return plugins.path(store) if store else os.path.join(plugins.path(plugins.config()["runs_dir"]), "insights.jsonl")


def _parse(at):
    try:
        return datetime.datetime.fromisoformat(str(at)) if at else None
    except ValueError:
        return None


def snapshots(run_id=None):
    if not os.path.exists(_path()):
        return []
    with open(_path()) as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [r for r in rows if run_id is None or r["run_id"] == run_id]


def latest(run_id, mature_only=False):
    rows = [r for r in snapshots(run_id) if r["mature"] or not mature_only]
    return rows[-1] if rows else None


def due(posted_at, taken, now):
    """The snapshot label to take now: the latest age reached, unless it (or a later one) is already taken."""
    ages = sorted(_cfg()["snapshots"].items(), key=lambda kv: kv[1])
    age_h = (now - posted_at).total_seconds() / 3600
    reached = [label for label, h in ages if age_h >= h]
    if not reached:
        return None
    later = [label for label, _ in ages[[label for label, _ in ages].index(reached[-1]):]]
    return None if taken & set(later) else reached[-1]


def published():
    """Every posted run we can read back: [{run_id, page, post_id, posted_at, duration_s, edition}] oldest first
    (edition: the daily edition's slug, editions.py, or None for a regular reel)."""
    durations = {r["run_id"]: r.get("duration_s") for r in memory.runs()}
    out = []
    for row in memory.folders():
        if row.get("posted") != "published":
            continue
        m = memory.manifest(row["run_id"]) or {}
        pub = m.get("publish") or {}
        posted = _parse(pub.get("at"))
        duration = (m.get("media") or {}).get("duration_s") or durations.get(row["run_id"])
        if pub.get("post_id") and posted and duration:
            out.append({"run_id": row["run_id"], "page": m.get("page"), "post_id": str(pub["post_id"]),
                        "posted_at": posted, "duration_s": float(duration),
                        "edition": (m.get("edition") or {}).get("slug")})
    return sorted(out, key=lambda p: p["posted_at"])


def _scores(exclude):
    """{run_id: (page, watch score)} from each other run's latest mature snapshot."""
    out = {}
    for s in snapshots():
        if s["mature"] and s["run_id"] != exclude and s.get("score") is not None:
            out[s["run_id"]] = (s.get("page") or "", s["score"])
    return out


def _learn_from(post, snap):
    """A mature post's numbers -> the metrics store, with lift over its page's baseline."""
    others = _scores(post["run_id"])
    page = post["page"] or ""
    page_scores = [v for p, v in others.values() if p == page]
    base = performance.baseline(page_scores, [v for _, v in others.values()])
    lift = performance.lift(snap["score"], base)
    audience = max(0.0, min(10.0, 5 * (1 + lift))) if lift is not None else min(10.0, snap["score"] / 10)
    p = snap["metrics"]
    plugins.get("metrics").record(post["run_id"], {
        "views": p["plays"], "avg_view_pct": p["avg_view_pct"], "hook_hold": p["hook_hold"],
        "likes": p["reactions"], "comments": p["comments"], "shares": p["shares"], "platform": "facebook_reels",
        "mature": True, "lift": lift, "baseline": round(base, 2) if base is not None else None,
        "audience_score": round(audience, 3), "confidence": performance.confidence(p["plays"], len(page_scores)),
        "source": "insights", "snapshot": snap["label"]})


def collect(post, label, now):
    """Read one post now and store the snapshot. Raises what the platform raised."""
    with pages.activate(post["page"]):
        raw = plugins.get("insights").fetch(post["post_id"])
    p = performance.normalise(raw, post["duration_s"])
    snap = {"run_id": post["run_id"], "page": post["page"], "post_id": post["post_id"], "label": label,
            "at": now.isoformat(timespec="seconds"),
            "age_h": round((now - post["posted_at"]).total_seconds() / 3600, 1),
            "mature": performance.mature(p, post["posted_at"], now), "score": performance.watch_score(p),
            "metrics": p}
    os.makedirs(os.path.dirname(_path()), exist_ok=True)
    with open(_path(), "a") as f:
        f.write(json.dumps(snap) + "\n")
    if snap["mature"]:
        _learn_from(post, snap)
    return snap


def sync(now=None, log=print):
    """Take every snapshot that is due. Idempotent: a label is taken once per post. Returns a summary."""
    now = now or datetime.datetime.now()
    taken = {}
    for s in snapshots():
        taken.setdefault(s["run_id"], set()).add(s["label"])
    done, errors, matured = 0, [], []
    for post in published():
        label = due(post["posted_at"], taken.get(post["run_id"], set()), now)
        if not label:
            continue
        try:
            snap = collect(post, label, now)
        except Exception as e:  # noqa: BLE001 - one post failing never stops the others
            errors.append({"run_id": post["run_id"], "error": str(e)[:200]})
            log(f"  insights {post['run_id']}: {str(e)[:200]}")
            continue
        done += 1
        if snap["mature"]:
            matured.append(post["run_id"])
        log(f"  insights {post['run_id']} {label}: {snap['metrics']['plays']} plays, "
            f"{snap['metrics']['avg_view_pct']}% watched{' (mature)' if snap['mature'] else ''}")
    return {"snapshots": done, "errors": errors, "matured": matured}


def refresh(run_id, now=None):
    """A live read of one published post, at most insights.live_per_hour times an hour; otherwise the last read.
    Inside `live_budget(n)` (one analysis) at most n live reads happen in total."""
    now = now or datetime.datetime.now()
    post = next((p for p in published() if p["run_id"] == run_id), None)
    if not post:
        raise KeyError(f"{run_id} is not a published post")
    last = latest(run_id)
    gap_h = 1 / max(1e-9, _cfg()["live_per_hour"])
    if last and (now - _parse(last["at"])).total_seconds() < gap_h * 3600:
        return {**last, "cached": True}
    budget = _LIVE.get()
    if budget is not None:
        if budget[0] <= 0:
            if last:
                return {**last, "cached": True, "note": "live read budget for this analysis is used up"}
            raise RuntimeError("live read budget for this analysis is used up")
        budget[0] -= 1
    return {**collect(post, "live", now), "cached": False}


_LIVE = contextvars.ContextVar("insights_live_budget", default=None)


@contextlib.contextmanager
def live_budget(n):
    """At most n live platform reads inside the block (the analyst's tool calls in one review)."""
    token = _LIVE.set([n])
    try:
        yield
    finally:
        _LIVE.reset(token)
