"""Connection check: one free, read-only call per integration (and the local tools), so a scheduled run that
would fail on a bad key, an expired token or a missing tool stops before it spends anything.

Required integrations stop the run; optional ones (research search, sound) only warn, because the
pipeline falls back without them. No result ever carries a secret: errors are scrubbed of every key."""
import json
import os
import shutil
import urllib.parse
import urllib.request

from . import plugins


def _get(url, headers=None):
    headers = {"User-Agent": "video-studio/1.0", **(headers or {})}      # Pexels' CDN refuses urllib's default
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
        return json.load(r)


def _probes(publish):
    fb = plugins.config()["publish"]
    from .adapters.facebook_reels import _graph
    out = [("openai", True, ("OPENAI_API_KEY",),
            lambda k: (_get("https://api.openai.com/v1/models", {"Authorization": f"Bearer {k[0]}"}), "")[1]),
           ("tavily", False, ("TAVILY_API_KEY",),
            lambda k: (_get("https://api.tavily.com/usage", {"Authorization": f"Bearer {k[0]}"}), "")[1]),
           ("pexels", True, ("PEXELS_API_KEY",),
            lambda k: (_get("https://api.pexels.com/videos/search?query=city&per_page=1",
                            {"Authorization": k[0]}), "")[1]),
           ("freesound", False, ("FREESOUND_API_KEY",),
            lambda k: (_get("https://freesound.org/apiv2/search/text/?" +
                            urllib.parse.urlencode({"query": "rain", "page_size": 1, "token": k[0]})), "")[1])]
    if publish:
        out.append(("facebook", True, (fb["page_id_env"], fb["token_env"]),
                    lambda k: _get(f"{_graph()}/{k[0]}?" + urllib.parse.urlencode(
                        {"fields": "name", "access_token": k[1]})).get("name", "")))
    return out


def _local():
    """ffmpeg and a usable font: the render needs both."""
    from ..core import font_file
    out = [{"name": tool, "required": True, "ok": bool(shutil.which(tool)), "detail": "" if shutil.which(tool)
            else "not installed"} for tool in ("ffmpeg", "ffprobe")]
    try:
        out.append({"name": "fonts", "required": True, "ok": True, "detail": os.path.basename(font_file("bold"))})
    except OSError as e:
        out.append({"name": "fonts", "required": True, "ok": False, "detail": str(e)})
    return out


def _scrub(text, secrets):
    for s in secrets:
        if s:
            text = text.replace(s, "***").replace(urllib.parse.quote(s, safe=""), "***")
    return text[:300]


def check(publish=True):
    """[{name, required, ok, detail}] for every integration this run needs, then the local tools."""
    results, probes = [], _probes(publish)
    secrets = [os.environ.get(e, "") for _, _, envs, _ in probes for e in envs]
    for name, required, envs, probe in probes:
        keys = [os.environ.get(e, "") for e in envs]
        missing = [e for e, k in zip(envs, keys) if not k]
        if missing:
            results.append({"name": name, "required": required, "ok": False, "detail": f"{', '.join(missing)} missing"})
            continue
        try:
            results.append({"name": name, "required": required, "ok": True, "detail": probe(keys) or "ok"})
        except Exception as e:  # noqa: BLE001 - any failure of the probe is the answer
            results.append({"name": name, "required": required, "ok": False,
                            "detail": _scrub(f"{type(e).__name__}: {e}", secrets)})
    return results + _local()


def ready(results):
    return all(r["ok"] for r in results if r["required"])
