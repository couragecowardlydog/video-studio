"""Unattended posting for a scheduled job (the GitHub Actions workflow): each tick learns from what is already
posted, then makes and posts at most one reel if one is due.

A reel is due when the page has posted fewer than its share of `per_day` so far today (spread evenly over the
day, so a late or missed tick just catches up one reel at a time), Facebook's 30-reels-per-24h API cap leaves
room, and today's AI budget still has HEADROOM_USD left (one reel can cost that much).

A lean run that broke or stopped on a cost andon is resumed first (its finished, paid-for steps are kept), up to
MAX_RESUMES times, instead of paying for a new reel from scratch."""
import datetime
import math

from .. import ai
from . import audience, crew, insights, memory, plugins

FB_CAP_24H = 30
HEADROOM_USD = 1.0
MAX_RESUMES = 2
RESUMABLE = ("error", "andon_cost")


def due(now, per_day, today, last24):
    """(ok, reason): may one more reel go out at `now`, given `today` posts since midnight and `last24`?"""
    if last24 >= FB_CAP_24H:
        return False, f"Facebook allows {FB_CAP_24H} API reels per 24 h; {last24} already"
    target = min(per_day, FB_CAP_24H)
    day_frac = (now - now.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds() / 86400
    allowed = min(target, math.floor(target * day_frac) + 1)
    if today >= allowed:
        return False, f"{today}/{target} posted today; the next is due at {_next_slot(now, target, today)}"
    return True, f"{today}/{target} posted today"


def _next_slot(now, target, today):
    if today >= target:
        return "tomorrow"
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return (midnight + datetime.timedelta(days=today / target)).strftime("%H:%M")


def _posted(page, now):
    times = [p["posted_at"] for p in insights.published() if (p["page"] or None) == (page or None)]
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return sum(t >= midnight for t in times), sum(t > now - datetime.timedelta(hours=24) for t in times)


def unfinished(page):
    """The page's latest run if it is a lean run worth carrying on, else None."""
    latest = next(iter(memory.folders(limit=1, page=page)), None)
    m = memory.manifest(latest["run_id"]) if latest else None
    if m and m.get("orchestration") == "lean" and m.get("status") in RESUMABLE and m.get("resumes", 0) < MAX_RESUMES:
        return m["run_id"]
    return None


def learn(now, log=print):
    """Read posted reels back and let the analyst review the ones that just matured (never stops a tick)."""
    try:
        out = insights.sync(now=now, log=log)
        out["reviews"] = len(audience.review_matured(out.get("matured") or [], log=log))
        return out
    except Exception as e:  # noqa: BLE001 - learning is best-effort; posting goes on
        log(f"insights: {type(e).__name__}: {e}")
        return {"error": str(e)[:300]}


def tick(now=None, per_day=6, page=None, publish=True, log=print):
    """One scheduled pass. Returns {action: idle|ran, reason|run_id+status, insights}."""
    now = now or datetime.datetime.now()
    out = {"insights": learn(now, log)}
    spent, budget = ai.registry.spent_today(), ai.registry._config()["daily_budget_usd"]
    if budget - spent < HEADROOM_USD:
        return {**out, "action": "idle", "reason": f"today's AI budget: ${spent:.2f} of ${budget:.2f} spent"}
    ok, reason = due(now, per_day, *_posted(page, now))
    if not ok:
        return {**out, "action": "idle", "reason": reason}
    rid = unfinished(page)
    with plugins.overlay({} if publish else {"publish": {"enabled": False}}):
        if rid:
            log(f"autopost: {reason}; resuming {rid}")
            m, action = crew.resume(rid, acknowledge=True, log=log), "resumed"
        else:
            log(f"autopost: {reason}; making a reel{' for ' + page if page else ''}")
            m, action = crew.run(**({"page": page} if page else {})), "ran"
    return {**out, "action": action, "run_id": m["run_id"], "status": m["status"],
            "posted": (m.get("publish") or {}).get("status"), "cost_usd": m.get("cost_usd")}
