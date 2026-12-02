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


def _importable(module):
    import importlib.util
    return importlib.util.find_spec(module) is not None


def _ollama(base, models):
    """The local model server answers and every model the roles name is pulled."""
    pulled = {m["name"] for m in _get(f"{base}/api/tags").get("models") or []}
    missing = sorted(m for m in models if m not in pulled and f"{m}:latest" not in pulled)
    if missing:
        raise RuntimeError(f"models not pulled: {', '.join(missing)} (ollama pull ...)")
    return f"{len(models)} model(s) ready"


def _searxng(base):
    if not _importable("trafilatura"):
        raise RuntimeError("trafilatura not installed (pip install -r requirements-free.txt)")
    hits = _get(f"{base}/search?" + urllib.parse.urlencode({"q": "weather", "format": "json"})).get("results") or []
    if not hits:
        raise RuntimeError("search returned no results (all upstream engines blocked?)")
    return f"{len(hits)} results"


def _kokoro():
    if not _importable("kokoro_onnx"):
        raise RuntimeError("kokoro-onnx not installed (pip install kokoro-onnx)")
    from .. import ai
    ai.registry._provider("kokoro")._engine()
    return "model loaded"


def _ai_probes():
    """Probes for the AI providers the configured roles use (OpenAI always: moderation is free there)."""
    from .. import ai
    cfg = ai.registry._config()
    roles = {r: ai.role_settings(r) for r in cfg["roles"]}
    used = {s["provider"] for r, s in roles.items() if r != "image"}
    out = [("openai", True, ("OPENAI_API_KEY",),
            lambda k: (_get("https://api.openai.com/v1/models", {"Authorization": f"Bearer {k[0]}"}), "")[1])]
    if "tavily" in used:
        out.append(("tavily", False, ("TAVILY_API_KEY",),
                    lambda k: (_get("https://api.tavily.com/usage", {"Authorization": f"Bearer {k[0]}"}), "")[1]))
    if "ollama" in used:
        base = cfg["providers"].get("ollama", {}).get("base_url", "http://localhost:11434").rstrip("/")
        models = sorted({s["model"] for s in roles.values() if s["provider"] == "ollama"})
        out.append(("ollama", True, (), lambda k, base=base, models=models: _ollama(base, models)))
    if "searxng" in used:
        base = cfg["providers"].get("searxng", {}).get("base_url", "http://localhost:8080").rstrip("/")
        out.append(("searxng", True, (), lambda k, base=base: _searxng(base)))
    if "kokoro" in used:
        out.append(("kokoro", True, (), lambda k: _kokoro()))
    return out


def _probes(publish):
    fb = plugins.config()["publish"]
    from .adapters.facebook_reels import _graph
    out = _ai_probes() + [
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
