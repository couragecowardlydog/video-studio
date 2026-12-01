"""Autopilot: keeps every page fed on its own schedule, within the daily budget.

Each page lists the times of day it wants a video. `tick` (called every half minute by the console) starts a run for
a page whose slot has come, using the next topic the operator queued for it. Bookkeeping lives in
runs/.console.json: the autopilot switch, which slots have been handled today, the runs the operator dismissed and a
short activity log. A slot is handled once; one that was missed (the console was off) is skipped, never run late
in a burst; a page already working waits for its slot; a spent budget skips it.
"""
import datetime
import json
import os

from . import pages, plugins

GRACE_MIN = 120
LOG_LIMIT = 40


def _path():
    return os.path.join(plugins.path(plugins.config()["runs_dir"]), ".console.json")


def state():
    path = _path()
    saved = plugins.read_json(path) if os.path.exists(path) else {}
    return {"autopilot": False, "fired": {}, "dismissed": [], "log": [], **saved}


def _save(st):
    os.makedirs(os.path.dirname(_path()), exist_ok=True)
    with open(f"{_path()}.tmp", "w") as f:
        json.dump(st, f, indent=1)
    os.replace(f"{_path()}.tmp", _path())


def set_autopilot(on):
    st = state()
    st["autopilot"] = bool(on)
    _save(st)


def dismiss(run_id):
    st = state()
    if run_id not in st["dismissed"]:
        st["dismissed"] = [*st["dismissed"], run_id][-500:]
    _save(st)


def _slot_time(day, hhmm):
    return datetime.datetime.combine(day, datetime.time(int(hhmm[:2]), int(hhmm[3:])))


def next_slot(page, now):
    """The next time today (or tomorrow's first) this page is scheduled to make a video, as HH:MM; None if never."""
    schedule = page["schedule"]
    if page["paused"] or not schedule["enabled"] or not schedule["times"]:
        return None
    later = [t for t in schedule["times"] if _slot_time(now.date(), t) > now]
    return later[0] if later else f"{schedule['times'][0]} tomorrow"


def tick(now, start_run, running=(), spent=0.0, budget=None):
    """Handle every page's due slot. `start_run(slug, topic)` starts the run. Returns this tick's log entries."""
    st = state()
    if not st["autopilot"]:
        return []
    today = now.date().isoformat()
    st["fired"] = {slug: {today: days[today]} for slug, days in st["fired"].items() if today in days}
    entries = []

    def note(page, slot, action, topic=None):
        entries.append({"at": now.isoformat(timespec="minutes"), "page": page["slug"], "slot": slot,
                        "action": action, "topic": topic})

    for page in pages.all_pages():
        schedule = page["schedule"]
        if page["paused"] or not schedule["enabled"]:
            continue
        done = st["fired"].setdefault(page["slug"], {}).setdefault(today, [])
        due = [t for t in schedule["times"] if t not in done and _slot_time(now.date(), t) <= now]
        if not due:
            continue
        latest = due[-1]
        live = now <= _slot_time(now.date(), latest) + datetime.timedelta(minutes=GRACE_MIN)
        if live and page["slug"] in running:
            continue                                        # busy: the slot stays open until its grace runs out
        done += due
        if not live:
            note(page, latest, "missed")
        elif budget is not None and spent >= budget:
            note(page, latest, "budget")
        else:
            topic = page["queue"][0] if page["queue"] else None
            if topic:
                stored = {k: v for k, v in page.items() if k not in ("slug", "facebook_page")}
                pages.save(page["slug"], {**stored, "queue": page["queue"][1:]})
            start_run(page["slug"], topic)
            note(page, latest, "started", topic)
    st["log"] = [*st["log"], *entries][-LOG_LIMIT:]
    _save(st)
    return entries
