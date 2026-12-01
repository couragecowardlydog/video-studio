"""Daily editions: fixed-time videos for a US audience, made alongside the regular autopost reels.

    us-morning  07:00 America/New_York  Morning Briefing (75-90 s): what affects your day - money, work,
                                        travel, safety, the developments people will talk about today.
    us-weather  07:30 America/New_York  Weather Briefing (45-60 s): a national overview with clearly labeled
                                        regional impacts, timing and precautions, from official forecasts.
                                        PAUSED: made only on request (`--edition us-weather`).
    us-evening  20:00 America/New_York  Evening Briefing (75-90 s): what changed today, why it matters, and
                                        what to watch tomorrow.

Times are in the edition's own time zone (daylight saving handled), whatever zone the job runs in. A run takes
about half an hour, so an edition's run starts `lead_min` before its time; one that could not start within
`grace_min` after its time is skipped for the day (a morning briefing at noon is stale). Each edition is made at
most once a day: a posted run ends it, and after `max_attempts` runs that were not posted it waits for tomorrow.

An edition lays its own beat, news searches and playbooks over the page for that run (like pages.py), and its
runtime window over the story editor's estimate. The news editions are rundowns (see rundown.py) drawn in their own
design theme with the news chrome (shorts/graphics/news.py), each with its own segments:
    morning  open - lead (what happened, what it means for your day, BY THE NUMBERS) - quick hits - what to watch today
    evening  open - lead (WHAT CHANGED TODAY, WHY IT MATTERS) - quick hits - human-interest kicker - what to watch tomorrow
The `editions` config key overrides any of the settings below, e.g. {"editions": {"lead_min": 30, "list": [...]}}."""
import contextlib
import datetime
from zoneinfo import ZoneInfo

from . import memory, plugins

TIMEZONE = "America/New_York"
LEAD_MIN = 40
GRACE_MIN = 90
MAX_ATTEMPTS = 2

EDITIONS = (
    {"slug": "us-morning", "name": "Morning Briefing", "at": "07:00", "runtime_s": [75, 90],
     "label": "Morning Brief", "theme": "news_morning",
     # Morning (NPR Up First / Axios AM / NYT The Morning): brisk and forward-looking.
     "rundown": {"quick_hits": 3, "close": "what to watch today",
                 "lead": ["what happened and what it means for the viewer's day ahead",
                          "BY THE NUMBERS: one beat (5-8 s, visual \"stat card\") the voice opens with \"By the "
                          "numbers\" - the one or two dossier figures that give the lead its scale, each with its "
                          "comparison"]},
     "format": "the morning briefing, a news rundown: the lead is the one development that most affects an "
               "American's day ahead - money, prices, jobs, travel, health or safety - told so the viewer knows "
               "what it means for them before they leave the house, with a 'by the numbers' beat; then the quick "
               "hits; then what to watch today. Brisk and forward-looking",
     "beat": "US morning briefing: developments that affect Americans' day ahead - money and prices, jobs, "
             "travel disruption, product recalls and safety alerts, health, and the national stories people "
             "will talk about today. Not celebrity gossip, not weather (a separate edition covers it).",
     "queries": ["US news this morning", "economy prices consumers", "product recall warning",
                 "flight delays travel", "Congress White House today"],
     "include_trends": True, "archetypes": ["breaking_news", "explainer", "alert_panic"]},
    # Paused until it has its own design system and data source (NWS forecasts and alerts); --edition still makes one.
    {"slug": "us-weather", "name": "Weather Briefing", "at": "07:30", "runtime_s": [45, 60], "paused": True,
     "label": "Weather",
     "topic": "United States weather forecast today",
     "format": "the national weather briefing: a US overview first, then each affected region labeled by name "
               "(e.g. Northeast, Southeast, Midwest, Plains, West) with what to expect, when, and the practical "
               "precaution; only figures from official forecasts (National Weather Service); never one "
               "nationwide number that misleads most viewers",
     "beat": "US weather today: the national forecast with clearly labeled regional impacts - storms, snow, "
             "heat, cold, flooding, wildfire smoke - their timing, travel effects and precautions, from official "
             "National Weather Service forecasts and warnings.",
     "queries": ["National Weather Service forecast", "weather warning storm", "weather travel delays"],
     "include_trends": False, "archetypes": ["alert_panic", "explainer", "breaking_news"]},
    {"slug": "us-evening", "name": "Evening Briefing", "at": "20:00", "runtime_s": [75, 90],
     "label": "Tonight", "theme": "news_night",
     # Evening (NBC Nightly News / ABC World News Tonight / PBS NewsHour): calmer and explanatory.
     "rundown": {"quick_hits": 2, "close": "what to watch tomorrow",
                 "lead": ["WHAT CHANGED TODAY: what is different tonight from this morning, said plainly with when "
                          "it happened",
                          "WHY IT MATTERS: one beat the voice opens with \"Why it matters\" - what it means for the "
                          "viewer and what it sets in motion"],
                 "kicker": "inspiring human interest story"},
     "format": "the evening briefing, a news rundown: the lead is the day's biggest story - what changed today and "
               "why it matters; then the quick hits from the rest of the day; then a human-interest kicker; then "
               "what to watch tomorrow. Calmer and explanatory; a different lead or a clear new development, never "
               "a repeat of this morning's briefing",
     "beat": "US evening briefing: the day's most consequential development for Americans - what changed today, "
             "why it matters, and what comes next tomorrow (markets close, Washington decisions, court rulings, "
             "major events). Not weather (a separate edition covers it). A feel-good human-interest story is only "
             "ever the closing kicker, never the lead.",
     "queries": ["US news today", "stock market close today", "what to watch tomorrow"],
     "include_trends": True, "archetypes": ["breaking_news", "explainer", "human_interest"]},
)


def settings():
    cfg = plugins.config().get("editions") or {}
    return {"timezone": cfg.get("timezone", TIMEZONE), "lead_min": cfg.get("lead_min", LEAD_MIN),
            "grace_min": cfg.get("grace_min", GRACE_MIN), "max_attempts": cfg.get("max_attempts", MAX_ATTEMPTS),
            "list": list(cfg.get("list") or EDITIONS)}


def slugs():
    return [e["slug"] for e in settings()["list"]]


def scheduled(s=None):
    """The editions made on their own at their times (a paused one runs only when asked for by name)."""
    return [e for e in (s or settings())["list"] if not e.get("paused")]


def find(slug):
    for e in settings()["list"]:
        if e["slug"] == slug:
            return e
    raise KeyError(f"no edition '{slug}'; editions: {', '.join(slugs())}")


def local(now, s=None):
    """`now` in the editions' time zone (a naive `now` is the machine's local time)."""
    return now.astimezone(ZoneInfo((s or settings())["timezone"]))


def _window(edition, day, s):
    at = datetime.datetime.combine(day, datetime.time.fromisoformat(edition["at"]), ZoneInfo(s["timezone"]))
    return at - datetime.timedelta(minutes=s["lead_min"]), at + datetime.timedelta(minutes=s["grace_min"])


def attempts(slug, day, page=None):
    """The runs made for `slug` on `day` (the edition's local date) for this page, newest first."""
    out = []
    for row in memory.folders(limit=120):
        m = memory.manifest(row["run_id"]) or {}
        ed = m.get("edition") or {}
        if ed.get("slug") == slug and ed.get("date") == day.isoformat() and (m.get("page") or None) == (page or None):
            out.append(m)
    return out


def _open(edition, day, page, s):
    """Still to make today: nothing posted yet (a reel made but not posted does not count) and attempts left."""
    made = attempts(edition["slug"], day, page)
    return not any((m.get("publish") or {}).get("status") == "published" for m in made) \
        and len(made) < s["max_attempts"]


def due(now, page=None):
    """(edition, local date) whose run should start now, the earliest first; (None, None) when none is."""
    s = settings()
    t = local(now, s)
    for e in sorted(scheduled(s), key=lambda e: e["at"]):
        start, end = _window(e, t.date(), s)
        if start <= t < end and _open(e, t.date(), page, s):
            return e, t.date()
    return None, None


def pending(now, page=None):
    """How many editions today are still to come or still being made (budget is held back for them)."""
    s = settings()
    t = local(now, s)
    return sum(1 for e in scheduled(s) if t < _window(e, t.date(), s)[1] and _open(e, t.date(), page, s))


def record(edition, day):
    """What a run keeps in its manifest (run.json) to say which edition it is."""
    return {"slug": edition["slug"], "date": day.isoformat()}


def overrides(rec):
    """The config overlay an edition run works under: its beat, searches and playbooks over the page's."""
    e, page = find(rec["slug"]), plugins.config().get("page") or {}
    return {"region": "US",
            "edition": {**rec, "name": e["name"], "at": e["at"], "timezone": settings()["timezone"],
                        "format": e["format"], "runtime_s": list(e["runtime_s"]),
                        "label": e.get("label") or e["name"], "theme": e.get("theme"),
                        "rundown": dict(e["rundown"]) if e.get("rundown") else None},
            "page": {"slug": page.get("slug"), "name": page.get("name") or plugins.config()["channel"],
                     "beat": e["beat"], "queries": _queries(e),
                     "include_trends": bool(e.get("include_trends", not e.get("queries"))),
                     "archetypes": list(e.get("archetypes") or [])}}


def _queries(e):
    """The edition's news searches, plus its kicker's search (the kicker is picked from it; rundown.pick)."""
    queries = list(e.get("queries") or [])
    kicker = (e.get("rundown") or {}).get("kicker")
    return queries + [kicker] if kicker and kicker not in queries else queries


def activate(rec):
    """Context manager: the config as an edition run sees it. No record: the config unchanged."""
    return plugins.overlay(overrides(rec)) if rec else contextlib.nullcontext()


def topic(rec):
    """The edition's fixed subject (weather is always the story), or None to let the showrunner pick."""
    return find(rec["slug"]).get("topic") if rec else None


def fit(seconds, edition_cfg):
    """The treatment's runtime kept inside the edition's window (the edition's format, not a story limit)."""
    lo, hi = edition_cfg["runtime_s"]
    return min(max(seconds, lo), hi)
