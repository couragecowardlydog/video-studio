"""Unattended posting for a scheduled job (the GitHub Actions workflow): each tick learns from what is already
posted, then makes and posts at most one reel if one is due.

A reel is due when the page has posted fewer than its share of `per_day` so far today (spread evenly over the
day, so a late or missed tick just catches up one reel at a time), Facebook's 30-reels-per-24h API cap leaves
room, and today's AI budget still has HEADROOM_USD left (one reel can cost that much).

A lean run that broke or stopped on a cost andon is resumed first (its finished, paid-for steps are kept), up to
MAX_RESUMES times, instead of paying for a new reel from scratch.

With editions on, the daily editions (editions.py: morning briefing, weather, evening briefing at fixed US
times) come first: a due edition is made before any regular reel. Regular reels then keep room for them - at
most 30 minus (editions + 1) in any 24 h; the extra slot absorbs yesterday's edition still inside the rolling 24 h
when today's runs a little earlier - and leave budget for the editions still to come today."""
import datetime
import math

from .. import ai
from . import audience, crew, editions as editions_mod, insights, memory, plugins

FB_CAP_24H = 30
HEADROOM_USD = 1.0
MAX_RESUMES = 2
RESUMABLE = ("error", "andon_cost")


def due(now, per_day, today, last24, reserved=0, regular24=None):
    """(ok, reason): may one more regular reel go out at `now`, given `today` regular posts since midnight and
    `last24` posts in 24 h, of which `regular24` regular? `reserved` reels per 24 h are kept for the editions."""
    if last24 >= FB_CAP_24H:
        return False, f"Facebook allows {FB_CAP_24H} API reels per 24 h; {last24} already"
    cap = FB_CAP_24H - reserved
    if reserved and (last24 if regular24 is None else regular24) >= cap:
        return False, f"{cap} regular reels in 24 h; {reserved} kept for the daily editions"
    target = min(per_day, cap)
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


def _posted(page, now, editions=False):
    """(regular posts since midnight, posts in 24 h, regular posts in 24 h); without editions all are regular."""
    posts = [p for p in insights.published() if (p["page"] or None) == (page or None)]
    midnight, day_ago = now.replace(hour=0, minute=0, second=0, microsecond=0), now - datetime.timedelta(hours=24)
    regular = [p["posted_at"] for p in posts if not (editions and p.get("edition"))]
    return (sum(t >= midnight for t in regular), sum(p["posted_at"] > day_ago for p in posts),
            sum(t > day_ago for t in regular))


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


def tick(now=None, per_day=6, page=None, publish=True, log=print, editions=False, edition=None):
    """One scheduled pass. Returns {action: idle|ran|resumed, reason|run_id+status, insights}.
    editions: make the daily editions when due (editions.py). edition: make this edition now (a manual run)."""
    now = now or datetime.datetime.now()
    out = {"insights": learn(now, log)}
    spent, budget = ai.registry.spent_today(), ai.registry._config()["daily_budget_usd"]
    if budget - spent < HEADROOM_USD:
        return {**out, "action": "idle", "reason": f"today's AI budget: ${spent:.2f} of ${budget:.2f} spent"}
    today, last24, regular24 = _posted(page, now, editions or bool(edition))
    if edition:
        ed, day = editions_mod.find(edition), editions_mod.local(now).date()
    else:
        ed, day = editions_mod.due(now, page) if editions else (None, None)
    if ed:
        if last24 >= FB_CAP_24H:
            return {**out, "action": "idle", "reason": f"{ed['name']} is due but Facebook allows {FB_CAP_24H} "
                                                       f"API reels per 24 h; {last24} already"}
        return {**out, **_make(editions_mod.record(ed, day), page, publish, log, f"{ed['name']} ({ed['slug']})")}
    if editions:
        held = editions_mod.pending(now, page)
        if held and budget - spent < HEADROOM_USD * (1 + held):
            return {**out, "action": "idle", "reason": f"today's AI budget: ${spent:.2f} of ${budget:.2f} spent; "
                                                       f"the rest is kept for {held} edition(s) still to come"}
    reserved = len(editions_mod.scheduled()) + 1 if editions else 0
    ok, reason = due(now, per_day, today, last24, reserved, regular24)
    if not ok:
        return {**out, "action": "idle", "reason": reason}
    return {**out, **_make(None, page, publish, log, reason)}


def _make(edition, page, publish, log, reason):
    """Resume this slot's broken run if there is one, else make a new reel (an edition's or a regular one)."""
    rid = unfinished(page)
    if rid and (memory.manifest(rid) or {}).get("edition") != edition:
        rid = None      # an edition's broken run is carried on only for that edition, and never as a regular reel
    with plugins.overlay({} if publish else {"publish": {"enabled": False}}):
        if rid:
            log(f"autopost: {reason}; resuming {rid}")
            m, action = crew.resume(rid, acknowledge=True, log=log), "resumed"
        else:
            log(f"autopost: {reason}; making a reel{' for ' + page if page else ''}")
            kw = {**({"page": page} if page else {}), **({"edition": edition} if edition else {})}
            m, action = crew.run(**kw), "ran"
    out = {"action": action, "run_id": m["run_id"], "status": m["status"],
           "posted": (m.get("publish") or {}).get("status"), "cost_usd": m.get("cost_usd")}
    return {**out, "edition": edition} if edition else out
