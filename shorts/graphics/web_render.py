"""HyperFrames lane: renders an HTML/GSAP composition to a transparent 1080x1920 PNG sequence.

A web template is a folder under shorts/graphics/web/templates/<name>/ holding an index.html (one
paused GSAP timeline registered on window.__timelines["main"]), its local assets/ and a template.json
describing it to the director. The composition reads everything it shows from one `data` variable
(a JSON string), so the HTML stays static and every render is reproducible from (template, data).

Renders are offline (GSAP is vendored, telemetry and update checks are off) and cached by content
hash under media/web/, so a re-run of the same beat costs nothing.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile

from ..core import FPS, H, ROOT, W, log

WEB = os.path.join(ROOT, "shorts", "graphics", "web")
TEMPLATES = os.path.join(WEB, "templates")
BIN = os.path.join(WEB, "node_modules", ".bin", "hyperframes")
GSAP = os.path.join(WEB, "node_modules", "gsap", "dist", "gsap.min.js")
CACHE = os.path.join(ROOT, "media", "web")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
         "HYPERFRAMES_NO_AUTO_INSTALL": "1"}
TIMEOUT_S = 600


def available():
    return bool(shutil.which("node")) and os.path.exists(BIN) and os.path.exists(GSAP)


def env():
    out = {**os.environ, **QUIET}
    if "HYPERFRAMES_BROWSER_PATH" not in out and os.path.exists(CHROME):
        out["HYPERFRAMES_BROWSER_PATH"] = CHROME
    return out


def _digest(folder, data, duration, assets):
    h = hashlib.sha256(json.dumps([data, round(duration, 3)], sort_keys=True).encode())
    for base, _, files in sorted(os.walk(folder)):
        for name in sorted(files):
            with open(os.path.join(base, name), "rb") as f:
                h.update(name.encode() + f.read())
    for name, path in sorted(assets.items()):
        with open(path, "rb") as f:
            h.update(name.encode() + f.read())
    return h.hexdigest()[:20]


def stage(name, data, duration, assets, into):
    """Copy the template into a fresh project dir, vendor GSAP and the beat's assets, set the duration."""
    shutil.copytree(os.path.join(TEMPLATES, name), into, dirs_exist_ok=True)
    os.makedirs(os.path.join(into, "assets"), exist_ok=True)
    shutil.copy(GSAP, os.path.join(into, "assets", "gsap.min.js"))
    for target, path in assets.items():
        shutil.copy(path, os.path.join(into, "assets", target))
    page = os.path.join(into, "index.html")
    with open(page) as f:
        html = f.read()
    with open(page, "w") as f:
        f.write(html.replace("__DURATION__", f"{duration:.3f}").replace("__W__", str(W)).replace("__H__", str(H)))
    with open(os.path.join(into, "variables.json"), "w") as f:
        json.dump({"data": json.dumps(data)}, f)


def render(name, data, duration, assets=None, cache=CACHE, run=subprocess.run):
    """Frame paths (one per output frame) for template `name` showing `data` for `duration` seconds."""
    assets = assets or {}
    key = _digest(os.path.join(TEMPLATES, name), data, duration, assets)
    out = os.path.join(cache, f"{name}-{key}")
    frames = sorted(f for f in os.listdir(out) if f.endswith(".png")) if os.path.isdir(out) else []
    if not frames:
        with tempfile.TemporaryDirectory(prefix="hf-") as tmp:
            project = os.path.join(tmp, "project")
            stage(name, data, duration, assets, project)
            part = out + ".part"
            shutil.rmtree(part, ignore_errors=True)
            cmd = [BIN, "render", project, "--format", "png-sequence", "--fps", str(FPS), "--quiet",
                   "--variables-file", os.path.join(project, "variables.json"), "-o", part]
            p = run(cmd, cwd=project, env=env(), capture_output=True, text=True, timeout=TIMEOUT_S)
            if p.returncode:
                raise RuntimeError(f"hyperframes render failed: {(p.stderr or p.stdout or '').strip()[-600:]}")
            shutil.rmtree(out, ignore_errors=True)
            os.replace(part, out)
        frames = sorted(f for f in os.listdir(out) if f.endswith(".png"))
        log(f"    web: rendered {name} ({len(frames)} frames)")
    if not frames:
        raise RuntimeError(f"hyperframes produced no frames for {name}")
    return [os.path.join(out, f) for f in frames]



def lint(name, data=None, assets=None, run=subprocess.run):
    """HyperFrames lint of a staged template. Returns the error findings (warnings are not blockers)."""
    with tempfile.TemporaryDirectory(prefix="hf-lint-") as tmp:
        project = os.path.join(tmp, "project")
        stage(name, data or {}, 3.0, assets or {}, project)
        p = run([BIN, "lint", project, "--json"], cwd=project, env=env(), capture_output=True, text=True,
                timeout=120)
    try:
        report = json.loads(p.stdout[p.stdout.index("{"):])
    except ValueError:
        return [{"severity": "error", "message": f"lint did not run: {(p.stderr or p.stdout)[-300:]}"}]
    return [f for f in report.get("findings", []) if f.get("severity") == "error"]


def check(name, seconds=2.0):
    """Gate for a newly built web template: its prepare step runs, the staged project lints clean, and its
    own example renders frames in the browser without falling back. Returns problems (empty = ship it)."""
    from .generated import TEMPLATES
    if not available():
        return ["web lane not installed (node + shorts/graphics/web/node_modules)"]
    if name not in TEMPLATES:
        return [f"{name} is not registered (template.json missing or invalid)"]
    cls = TEMPLATES[name]
    try:
        tpl = cls(dict(cls.example), int(seconds * FPS))
        tpl.paths, tpl.delegate, tpl._img = [], None, (None, None)
        ready = tpl._prepare()
        try:
            data = {"title": cls.example.get("title", ""), "items": tpl.items, **ready.get("data", {})}
            problems = [f"lint: {f.get('code', '')} {f.get('message', '')}".strip()
                        for f in lint(name, data, ready.get("assets"))]
            if not problems:
                tpl._render(ready)
                problems = [] if tpl.paths else ["the example rendered no frames"]
        finally:
            for path in ready.get("cleanup", []):
                if os.path.exists(path):
                    os.remove(path)
    except Exception as e:  # noqa: BLE001 - any failure blocks the template
        problems = [f"example failed: {str(e)[-400:]}"]
    return problems
