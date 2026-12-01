"""What needs the operator right now, across every page: one list, most urgent first.

Pure: it reads page records and run rows (memory.folders) and decides; the dashboard turns each item into the
buttons that deal with it. Quiet things (a video already posted, a page that never posts, old failures) never appear.
"""
import datetime

from . import pages

ORDER = ("approve", "cost", "post", "stopped", "connect", "draft")
RECENT_DAYS = {"post": 7, "stopped": 3, "draft": 7}
QUIET = ("delivered", "planned", "running", "awaiting_approval", "andon_cost")


def _when(run_id):
    try:
        return datetime.datetime.strptime(run_id[:15], "%Y%m%d-%H%M%S")
    except ValueError:
        return None


def _recent(run_id, kind, now):
    when = _when(run_id)
    return bool(when) and now - when <= datetime.timedelta(days=RECENT_DAYS[kind])


def build(page_list, runs, now, dismissed=()):
    by_slug = {p["slug"]: p for p in page_list}
    items = []
    for r in runs:
        page = by_slug.get(r["page"]) if r["page"] else None
        posts = page["publish"]["enabled"] if page else True
        base = {"page": r["page"], "run_id": r["run_id"], "title": r["title"] or "Run with no story yet", "at": _when(r["run_id"])}
        if r["status"] == "awaiting_approval":
            items.append({**base, "kind": "approve", "detail": "Read the script, then approve or send it back"})
        elif r["status"] == "andon_cost":
            items.append({**base, "kind": "cost", "detail": r["reason"] or "A step cost far more than its standard"})
        elif r["run_id"] in dismissed:
            continue
        elif r["status"] == "delivered":
            if r["posted"] == "draft" and _recent(r["run_id"], "draft", now):
                items.append({**base, "kind": "draft", "detail": "Saved as a draft on Facebook"})
            elif posts and r["posted"] not in ("published", "draft") and _recent(r["run_id"], "post", now):
                items.append({**base, "kind": "post", "detail": r["post_detail"] or "Finished, not posted yet"})
        elif r["status"] not in QUIET and _recent(r["run_id"], "stopped", now):
            items.append({**base, "kind": "stopped", "detail": (r["reason"] or r["status"])[:200]})
    for p in page_list:
        if p["publish"]["enabled"] and not p["paused"] and not p["facebook_page"]["connected"]:
            items.append({"kind": "connect", "page": p["slug"], "run_id": None, "title": p["name"], "at": None,
                          "detail": "Connect a Facebook Page so finished videos can be posted"})
    items.sort(key=lambda i: (ORDER.index(i["kind"]), -(i["at"].timestamp() if i["at"] else 0)))
    return [{**i, "at": i["at"].isoformat(timespec="minutes") if i["at"] else None} for i in items]
