"""Pages: one channel (a Facebook Page, a beat, a host, a region) run by the same pipeline.

A page is one JSON file, <pages_dir>/<slug>.json. Running with a page lays its settings over the studio config
for that run only (plugins.overlay), so nothing else in the pipeline knows about tenants:

    {"name": "Pitch Report",                       # the channel's name, spoken by the host
     "region": "GB",                               # trend region
     "beat": "Premier League and Champions League", # editorial focus the showrunner works to
     "queries": ["Premier League", "Champions League"],  # news searches that feed the scout (else: regional trends)
     "include_trends": false,                      # also scout the regional trending list when queries are set
     "archetypes": ["sport"],                      # storytelling playbooks this page may use (empty: all)
     "host": {"name": "Leo Brooks", "role": "Sport", "voice_persona": "energetic", "character": "..."},
     "hashtag": "PitchReport",
     "publish": {"enabled": true, "mode": "DRAFT", "places": {}, "page_id_env": "META_PAGE_ID_PITCH_REPORT",
                 "token_env": "META_PAGE_TOKEN_PITCH_REPORT"}}

Credentials are never stored in the page: it names the environment variables (.env) that hold them, by default
META_PAGE_ID_<SLUG> / META_PAGE_TOKEN_<SLUG>. A page never falls back to another page's credentials.
"""
import contextlib
import json
import os
import re

from . import playbook, plugins

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
PERSONAS = ("authoritative", "warm", "storyteller", "energetic", "playful")
HOST_KEYS = ("name", "role", "voice_persona", "character")
PUBLISH_KEYS = ("enabled", "mode", "places", "page_id_env", "token_env")
SCHEDULE_KEYS = ("enabled", "times")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
KEYS = ("name", "region", "beat", "queries", "include_trends", "archetypes", "host", "hashtag", "publish",
        "paused", "schedule", "queue", "run_budget_usd", "facebook_name")


class PageError(ValueError):
    pass


def _dir():
    return plugins.path(plugins.config()["pages_dir"])


def _text(value, field, limit, required=False):
    value = " ".join(str(value or "").split())
    if required and not value:
        raise PageError(f"{field} is required")
    if len(value) > limit:
        raise PageError(f"{field} is longer than {limit} characters")
    return value


def env_names(slug):
    suffix = slug.upper().replace("-", "_")
    return f"META_PAGE_ID_{suffix}", f"META_PAGE_TOKEN_{suffix}"


def validate(slug, data):
    """The page as it is stored: unknown keys refused, every field checked and normalised."""
    if not SLUG.match(slug or ""):
        raise PageError("slug must be 1-40 lowercase letters, digits or dashes")
    if not isinstance(data, dict):
        raise PageError("a page is a JSON object")
    unknown = sorted(set(data) - set(KEYS) - {"slug", "facebook_page"})
    if unknown:
        raise PageError(f"unknown field(s): {', '.join(unknown)}")
    page = {"name": _text(data.get("name"), "name", 60, required=True)}
    region = _text(data.get("region"), "region", 2).upper()
    if region and not re.fullmatch(r"[A-Z]{2}", region):
        raise PageError("region is a two-letter country code, e.g. GB")
    page["region"] = region
    page["beat"] = _text(data.get("beat"), "beat", 500)
    queries = data.get("queries") or []
    if not isinstance(queries, list) or len(queries) > 10:
        raise PageError("queries is a list of at most 10 news searches")
    page["queries"] = [q for q in (_text(q, "query", 80) for q in queries) if q]
    page["include_trends"] = bool(data.get("include_trends", not page["queries"]))
    allowed = data.get("archetypes") or []
    known = playbook.archetypes()
    bad = [a for a in allowed if a not in known]
    if bad:
        raise PageError(f"unknown archetype(s): {', '.join(map(str, bad))}; choose from {', '.join(known)}")
    page["archetypes"] = list(dict.fromkeys(allowed))
    host = data.get("host") or {}
    if host:
        unknown = sorted(set(host) - set(HOST_KEYS))
        if unknown:
            raise PageError(f"unknown host field(s): {', '.join(unknown)}")
        host = {k: _text(host.get(k), f"host {k}", 200, required=k in ("name", "voice_persona")) for k in HOST_KEYS}
        if host["voice_persona"] not in PERSONAS:
            raise PageError(f"host voice_persona must be one of {', '.join(PERSONAS)}")
        host["role"] = host["role"] or "Host"
        host["character"] = host["character"] or "a clear, curious presenter"
    page["host"] = host
    page["hashtag"] = re.sub(r"[^A-Za-z0-9]", "", str(data.get("hashtag") or page["name"]))
    publish = data.get("publish") or {}
    unknown = sorted(set(publish) - set(PUBLISH_KEYS))
    if unknown:
        raise PageError(f"unknown publish field(s): {', '.join(unknown)}")
    id_env, token_env = env_names(slug)
    out = {"enabled": bool(publish.get("enabled", True)), "mode": publish.get("mode") or "PUBLISHED",
           "places": dict(publish.get("places") or {}),
           "page_id_env": publish.get("page_id_env") or id_env, "token_env": publish.get("token_env") or token_env}
    if out["mode"] not in ("PUBLISHED", "DRAFT"):
        raise PageError("publish mode is PUBLISHED or DRAFT")
    for k in ("page_id_env", "token_env"):
        if not ENV_NAME.match(out[k]):
            raise PageError(f"publish {k} is an environment variable name like META_PAGE_ID_SPORTS")
    page["publish"] = out
    page["paused"] = bool(data.get("paused", False))
    page["schedule"] = _schedule(data.get("schedule") or {})
    queue = data.get("queue") or []
    if not isinstance(queue, list) or len(queue) > 50:
        raise PageError("queue is a list of at most 50 topics")
    page["queue"] = [t for t in (_text(t, "queue topic", 200) for t in queue) if t]
    page["run_budget_usd"] = _cap(data.get("run_budget_usd"))
    page["facebook_name"] = _text(data.get("facebook_name"), "facebook_name", 100)
    return page


def _schedule(data):
    unknown = sorted(set(data) - set(SCHEDULE_KEYS))
    if unknown:
        raise PageError(f"unknown schedule field(s): {', '.join(unknown)}")
    times = data.get("times") or []
    if not isinstance(times, list) or any(not TIME.match(str(t)) for t in times):
        raise PageError("schedule times are 24-hour HH:MM, e.g. 09:00")
    times = sorted(set(times))
    if len(times) > 6:
        raise PageError("a page can post at most 6 times a day")
    return {"enabled": bool(data.get("enabled", False)), "times": times}


def _cap(value):
    if value in (None, ""):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise PageError("run_budget_usd is a dollar amount") from None
    if not 0 < value <= 50:
        raise PageError("run_budget_usd is between 0 and 50 dollars")
    return round(value, 4)


def _path(slug):
    if not SLUG.match(slug or ""):
        raise PageError("slug must be 1-40 lowercase letters, digits or dashes")
    return os.path.join(_dir(), f"{slug}.json")


def load(slug):
    path = _path(slug)
    if not os.path.exists(path):
        raise PageError(f"no page '{slug}'")
    return _view(slug, validate(slug, plugins.read_json(path)))


def _view(slug, page):
    """The stored page plus what is derived from the environment: which Facebook Page it is connected to."""
    id_env, token_env = page["publish"]["page_id_env"], page["publish"]["token_env"]
    connected = bool(os.environ.get(id_env) and os.environ.get(token_env))
    fb = {"id": os.environ.get(id_env, ""), "connected": connected}
    if page["facebook_name"]:
        fb["name"] = page["facebook_name"]
    return {"slug": slug, **page, "facebook_page": fb}


def slugs():
    root = _dir()
    return sorted(f[:-5] for f in os.listdir(root) if f.endswith(".json") and SLUG.match(f[:-5])) \
        if os.path.isdir(root) else []


def all_pages():
    out = []
    for slug in slugs():
        with contextlib.suppress(PageError, ValueError):     # one broken file never hides the others
            out.append(load(slug))
    return out


def save(slug, data, create=False):
    page = validate(slug, data)
    path = _path(slug)
    if create and os.path.exists(path):
        raise PageError(f"page '{slug}' already exists")
    os.makedirs(_dir(), exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(page, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    return _view(slug, page)


def remove(slug):
    path = _path(slug)
    if not os.path.exists(path):
        raise PageError(f"no page '{slug}'")
    os.remove(path)


def connect(slug, facebook_page_id, token, name=""):
    """Keep a Facebook Page's id and token for this page, in the env file under the page's variable names."""
    from . import envfile
    page = load(slug)
    envfile.set_values(plugins.path(plugins.config()["env_file"]),
                       {page["publish"]["page_id_env"]: str(facebook_page_id), page["publish"]["token_env"]: token})
    stored = {k: v for k, v in page.items() if k not in ("slug", "facebook_page")}
    return save(slug, {**stored, "facebook_name": name})


def disconnect(slug):
    from . import envfile
    page = load(slug)
    envfile.unset(plugins.path(plugins.config()["env_file"]), [page["publish"]["page_id_env"], page["publish"]["token_env"]])
    stored = {k: v for k, v in page.items() if k not in ("slug", "facebook_page")}
    return save(slug, {**stored, "facebook_name": ""})


def credentials(page):
    """Whether the page's posting credentials are present in the environment (never their values)."""
    return all(os.environ.get(page["publish"][k]) for k in ("page_id_env", "token_env"))


def overrides(page):
    """The config overlay a run for this page works under."""
    publish = {k: page["publish"][k] for k in PUBLISH_KEYS}
    publish["channel_hashtag"] = page["hashtag"]
    out = {"channel": page["name"], "publish": publish,
           "page": {k: page[k] for k in ("slug", "name", "beat", "queries", "include_trends", "archetypes", "host")}}
    if page["region"]:
        out["region"] = page["region"]
    if page["run_budget_usd"]:
        out["run_budget_usd"] = page["run_budget_usd"]
    return out


def activate(slug):
    """Context manager: the studio config as this page sees it. No slug: the config unchanged."""
    return plugins.overlay(overrides(load(slug))) if slug else contextlib.nullcontext()


def current():
    """The active page's slug, or None when running without one."""
    return (plugins.config().get("page") or {}).get("slug")
